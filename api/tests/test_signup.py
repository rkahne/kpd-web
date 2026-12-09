"""Free-tier sign-up and personal lists, through the real routes with a fake DB."""

from contextlib import contextmanager

import pytest
from fastapi.testclient import TestClient

from app import auth as A
from app.main import app
from app.routers import auth, districts, me

PW = "a long passphrase"


class FakeDB:
    def __init__(self):
        self.users = {1: {"id": 1, "username": "boss", "password_hash": A.hash_password(PW), "is_admin": True}}
        self.bills: set[tuple] = set()
        self.races: dict[int, dict] = {}
        self.bills_exist = {("2026 General Assembly", "hb15")}

    def fetch_all(self, sql, params=None):
        s = " ".join(sql.split())
        if s.startswith("SELECT 1 FROM app_users WHERE lower(username)"):
            return [{"x": 1} for u in self.users.values() if u["username"].lower() == params[0].lower()]
        if s.startswith("SELECT id, password_hash FROM app_users WHERE lower(username)"):
            return [{"id": u["id"], "password_hash": u["password_hash"]}
                    for u in self.users.values() if u["username"].lower() == params[0].lower()]
        if s.startswith("SELECT id, username, password_hash, is_admin FROM app_users WHERE id"):
            return [self.users[params[0]]] if params[0] in self.users else []
        if s.startswith(("SELECT feature FROM user_features", "SELECT district_type")):
            return []
        if s.startswith("SELECT 1 FROM legislative_metadata"):
            return [{"x": 1}] if tuple(params) in self.bills_exist else []
        if s.startswith("SELECT t.year, t.bill_num"):
            return [{"year": y, "bill_num": b, "title": None, "last_action": None, "passed_house": False,
                     "passed_senate": False, "passed": False, "veto": False}
                    for (uid, y, b) in self.bills if uid == params[0]]
        if s.startswith("SELECT 1 FROM election_data"):
            return [{"x": 1}] if params[2] == "MAYOR" else []
        if s.startswith("SELECT * FROM user_starred_races"):
            return [r for r in self.races.values() if r["user_id"] == params[0]]
        raise AssertionError(f"unexpected query: {s[:80]}")

    @contextmanager
    def transaction(self):
        db = self

        class Cur:
            row = None

            def execute(self, sql, p=()):
                s = " ".join(sql.split())
                if s.startswith("INSERT INTO app_users"):
                    if any(u["username"] == p[0] for u in db.users.values()):
                        self.row = None
                        return
                    uid = max(db.users) + 1
                    db.users[uid] = {"id": uid, "username": p[0], "password_hash": p[1], "is_admin": False}
                    self.row = {"id": uid}
                elif s.startswith("SELECT count(*) AS n FROM user_tracked_bills"):
                    self.row = {"n": sum(1 for b in db.bills if b[0] == p[0])}
                elif s.startswith("INSERT INTO user_tracked_bills"):
                    db.bills.add(tuple(p))
                elif s.startswith("DELETE FROM user_tracked_bills"):
                    db.bills.discard(tuple(p))
                elif s.startswith("SELECT count(*) AS n FROM user_starred_races"):
                    self.row = {"n": sum(1 for r in db.races.values() if r["user_id"] == p[0])}
                elif s.startswith("INSERT INTO user_starred_races"):
                    uid, race, party, counties, label, year, election = p
                    rid = next((i for i, r in db.races.items()
                                if (r["user_id"], r["race"], r["party"], r["counties"]) == (uid, race, party, counties)),
                               len(db.races) + 1)
                    db.races[rid] = {"id": rid, "user_id": uid, "race": race, "party": party, "counties": counties,
                                     "label": label, "year": year, "election": election}
                    self.row = db.races[rid]
                elif s.startswith("DELETE FROM user_starred_races"):
                    if p[0] in db.races and db.races[p[0]]["user_id"] == p[1]:
                        del db.races[p[0]]
                else:
                    raise AssertionError(f"unexpected write: {s[:80]}")

            def fetchone(self):
                return self.row

        yield Cur()


@pytest.fixture(autouse=True)
def db(monkeypatch):
    d = FakeDB()
    for mod in (auth, me):
        monkeypatch.setattr(mod, "fetch_all", d.fetch_all)
        monkeypatch.setattr(mod, "transaction", d.transaction)
    monkeypatch.setattr(districts, "district_numbers", lambda: {"Council District": ["4"]})
    auth.limiter._fails.clear()
    auth.signup_limiter._fails.clear()
    return d


def signup(c, username="newbie", password=PW, **extra):
    return c.post("/api/auth/signup", json={"username": username, "password": password, **extra})


def test_signup_creates_free_account_and_signs_in():
    c = TestClient(app)
    r = signup(c)
    assert r.status_code == 200, r.text
    me_ = c.get("/api/auth/me").json()
    assert me_["username"] == "newbie" and me_["tier"] == "free" and not me_["is_admin"] and me_["features"] == []
    # free accounts can't open protected sections
    assert c.get("/api/districts/Council District/4/elections").status_code == 403
    assert c.get("/api/admin/users").status_code == 403


def test_signup_rejects_bad_input_taken_names_and_bots():
    c = TestClient(app)
    assert signup(c, username="ab").status_code == 400
    assert signup(c, username="has space").status_code == 400
    assert signup(c, password="short").status_code == 400
    assert signup(c, username="BOSS").status_code == 409            # case-insensitive
    assert signup(c, website="http://spam").status_code == 400      # honeypot


def test_signup_rate_limited_per_ip():
    c = TestClient(app)
    for i in range(5):
        assert signup(c, username=f"user{i}").status_code == 200
    assert signup(c, username="user6").status_code == 429


def test_lists_need_sign_in():
    c = TestClient(app)
    assert c.get("/api/me/bills").status_code == 401
    assert c.put("/api/me/bills/2026/hb15").status_code == 401
    assert c.get("/api/me/races").status_code == 401


def test_track_and_untrack_bills():
    c = TestClient(app)
    signup(c)
    assert c.put("/api/me/bills/2026/HB15").status_code == 200
    assert c.put("/api/me/bills/2026/hb999").status_code == 404
    assert [(b["year"], b["bill_num"]) for b in c.get("/api/me/bills").json()] == [(2026, "hb15")]
    assert c.delete("/api/me/bills/2026/hb15").status_code == 200
    assert c.get("/api/me/bills").json() == []


def test_star_races_are_per_user(db):
    a, b = TestClient(app), TestClient(app)
    signup(a, "alice")
    signup(b, "bob")
    body = {"race": "MAYOR", "party": None, "counties": ["Jefferson"], "label": "Mayor — Jefferson",
            "year": 2022, "election": "general"}
    assert a.post("/api/me/races", json={**body, "race": "NOPE"}).status_code == 404
    star = a.post("/api/me/races", json=body).json()
    assert star["counties"] == ["jefferson"] and star["party"] is None
    # re-starring in a later year updates the link instead of duplicating
    again = a.post("/api/me/races", json={**body, "year": 2026}).json()
    assert again["id"] == star["id"] and again["year"] == 2026
    assert b.get("/api/me/races").json() == []
    b.delete(f"/api/me/races/{star['id']}")                          # not bob's: no effect
    assert len(a.get("/api/me/races").json()) == 1
    a.delete(f"/api/me/races/{star['id']}")
    assert a.get("/api/me/races").json() == []
