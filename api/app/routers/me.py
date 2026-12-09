"""Personal lists for any signed-in user (the Free tier): tracked bills and
starred races. Tables: user_tracked_bills, user_starred_races (auth_schema.sql)."""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from ..db import fetch_all, transaction
from ..legislation import bill_sort_key, session_name
from .auth import User, require_user

router = APIRouter(prefix="/api/me", tags=["me"])

# Generous caps; they only stop a runaway script from filling the tables
MAX_BILLS = 500
MAX_RACES = 200


# ---- tracked bills ---------------------------------------------------------------

@router.get("/bills")
def tracked_bills(user: User = Depends(require_user)) -> list[dict]:
    """Tracked bills, newest session first, with title and status."""
    rows = fetch_all(
        """SELECT t.year, t.bill_num, m.title, m.last_action,
                  (m.passed_house = '1' OR m.passed = '1') AS passed_house,
                  (m.passed_senate = '1' OR m.passed = '1') AS passed_senate,
                  m.passed = '1' AS passed, COALESCE(m.veto = 1, false) AS veto
           FROM user_tracked_bills t
           LEFT JOIN legislative_metadata m
             ON m.session = t.year || ' General Assembly' AND m.bill_num = t.bill_num
           WHERE t.user_id = %s""",
        (user.id,),
    )
    rows.sort(key=lambda r: (-r["year"], bill_sort_key(r["bill_num"])))
    return rows


def _bill_key(year: int, bill_num: str) -> tuple[int, str]:
    b = bill_num.lower()
    if not fetch_all("SELECT 1 FROM legislative_metadata WHERE session = %s AND bill_num = %s",
                     (session_name(year), b)):
        raise HTTPException(404, "No such bill")
    return year, b


@router.put("/bills/{year}/{bill_num}")
def track_bill(year: int, bill_num: str, user: User = Depends(require_user)) -> dict:
    year, b = _bill_key(year, bill_num)
    with transaction() as cur:
        cur.execute("SELECT count(*) AS n FROM user_tracked_bills WHERE user_id = %s", (user.id,))
        if cur.fetchone()["n"] >= MAX_BILLS:
            raise HTTPException(400, f"You can track up to {MAX_BILLS} bills.")
        cur.execute("""INSERT INTO user_tracked_bills (user_id, year, bill_num) VALUES (%s, %s, %s)
                       ON CONFLICT DO NOTHING""", (user.id, year, b))
    return {"year": year, "bill_num": b, "tracked": True}


@router.delete("/bills/{year}/{bill_num}")
def untrack_bill(year: int, bill_num: str, user: User = Depends(require_user)) -> dict:
    with transaction() as cur:
        cur.execute("DELETE FROM user_tracked_bills WHERE user_id = %s AND year = %s AND bill_num = %s",
                    (user.id, year, bill_num.lower()))
    return {"year": year, "bill_num": bill_num.lower(), "tracked": False}


# ---- starred races ---------------------------------------------------------------

class Race(BaseModel):
    race: str = Field(min_length=1, max_length=300)
    party: str | None = Field(default=None, max_length=20)
    counties: list[str] | None = Field(default=None, max_length=120)
    label: str = Field(min_length=1, max_length=400)
    year: int
    election: str = Field(pattern="^(general|primary)$")


def _race_row(r: dict) -> dict:
    return {"id": r["id"], "race": r["race"], "party": r["party"] or None,
            "counties": r["counties"].split(",") if r["counties"] else None,
            "label": r["label"], "year": r["year"], "election": r["election"]}


@router.get("/races")
def starred_races(user: User = Depends(require_user)) -> list[dict]:
    rows = fetch_all("SELECT * FROM user_starred_races WHERE user_id = %s ORDER BY lower(label)", (user.id,))
    return [_race_row(r) for r in rows]


@router.post("/races")
def star_race(body: Race, user: User = Depends(require_user)) -> dict:
    # Must be a race that exists that year (keeps the table to real races)
    if not fetch_all("SELECT 1 FROM election_data WHERE year = %s AND election = %s AND race = %s LIMIT 1",
                     (body.year, body.election, body.race)):
        raise HTTPException(404, "No such race")
    counties = ",".join(sorted({c.lower() for c in body.counties or []}))
    with transaction() as cur:
        cur.execute("SELECT count(*) AS n FROM user_starred_races WHERE user_id = %s", (user.id,))
        if cur.fetchone()["n"] >= MAX_RACES:
            raise HTTPException(400, f"You can star up to {MAX_RACES} races.")
        # Re-starring the same race updates where it links to (latest year starred)
        cur.execute(
            """INSERT INTO user_starred_races (user_id, race, party, counties, label, year, election)
               VALUES (%s, %s, %s, %s, %s, %s, %s)
               ON CONFLICT (user_id, race, party, counties)
               DO UPDATE SET label = EXCLUDED.label, year = EXCLUDED.year, election = EXCLUDED.election
               RETURNING *""",
            (user.id, body.race, body.party or "", counties, body.label, body.year, body.election))
        return _race_row(cur.fetchone())


@router.delete("/races/{race_id}")
def unstar_race(race_id: int, user: User = Depends(require_user)) -> dict:
    with transaction() as cur:
        cur.execute("DELETE FROM user_starred_races WHERE id = %s AND user_id = %s", (race_id, user.id))
    return {"id": race_id, "starred": False}
