# Kentucky Political Data — web app

The replacement for the golem/Shiny app in the `ky-political-data-app` repo
(split out of that repo's `web/` folder, history kept). The Shiny app keeps
running in production until each tab here reaches parity. Both apps read the
same `kypolitics` Postgres/PostGIS database.

```
api/       FastAPI (Python) — JSON + vector tiles straight from Postgres/PostGIS
frontend/  SvelteKit 3 + MapLibre GL — static SPA, talks only to /api
```

The R repo stays responsible for **data prep** (`ky-political-data-app/data-raw/`,
`ky-political-data-app/R/utils_office.R`); every loader and the auth schema live
there. The API
reads the tables it builds (`race_lookup`, `primary_party_lookup`, ...) and never
re-implements the office classification.

## Status

| Tab | Status |
| --- | --- |
| Elections | ported — precinct maps statewide (no 1,000-precinct limit), shareable URLs, CSV export |
| Legislation | ported — bill explorer with search/filters, bill pages (votes by party, member list, actions), legislator pages, daily actions; every view has its own URL |
| Fundraising | ported — elections → office leaderboard → candidate page (summary tiles, money over time, donor size, top contributors, giving by county / out of state, itemized contributions & expenditures with CSV) |
| Redistricting, Candidates 2026 | dropped from the new app |

## Run locally

The API needs the Postgres/PostGIS database on `127.0.0.1:5433`; in development
that's an SSH tunnel to the database server:

```sh
ssh -L 127.0.0.1:5433:127.0.0.1:5432 <user>@<database-server> -N
```

API (in dev, reads the database password from the same Windows Credential
Manager entry as the R app, or set `KPD_DATABASE_URL`):

```sh
cd api
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt -r requirements-dev.txt
.venv/Scripts/uvicorn app.main:app --port 8000      # http://127.0.0.1:8000/docs
.venv/Scripts/python -m pytest                       # unit tests (no DB needed)
```

Frontend (Node 22+; dev server proxies `/api` to port 8000):

```sh
cd frontend
npm install
npm run dev        # http://localhost:5173
npm run check      # type-check
npm run build      # static site -> build/
```

## Configuration (API)

Environment variables, or `api/.env`:

| Variable | Default | Notes |
| --- | --- | --- |
| `KPD_DATABASE_URL` | unset | Production: e.g. `postgresql:///<dbname>?host=/var/run/postgresql&user=<role>`. Unset = dev tunnel + keyring. |
| `KPD_CORS_ORIGINS` | Vite dev origins | Only needed if the frontend is served from another origin. |

## Production

nginx serves the static build and proxies `/api/` to uvicorn (systemd service
`kpd-web`, `127.0.0.1:8000`, one worker). Everything is in `deploy/`:

| File | What it does |
| --- | --- |
| `deploy.sh <user>@<server> [ssh opts]` | Run locally (Git Bash). Builds the frontend, uploads committed `api/` + `deploy/` + the build as a new release, runs `install.sh`. |
| `install.sh` | Runs on the server. First run: creates the `kpdweb` system user, `/etc/kpd-web.env` (session secret generated there), the `kpdweb` database role (`db_role.sql`, peer auth, read-only except the login tables). Every run: venv deps, systemd unit, switches `/opt/kpd-web/current`, restarts, health-checks, rolls back on failure, keeps 3 releases. |
| `switch_nginx.sh` | One-time cutover: installs `nginx-kypoliticaldata.com.conf` (backup first, restored if `nginx -t` fails). Old Shiny paths redirect to `/`. |
| `retire_legacy.sh archive` / `remove` | One-time, after the cutover: archives, then removes Shiny Server and its apps, RStudio Server and the old precinct-finder app; closes ports 3838 / 8787. R and database roles are left alone. |

Roll back a release: point `/opt/kpd-web/current` at an older directory in
`/opt/kpd-web/releases/` and `systemctl restart kpd-web`.

## Notes

- Legislation data quirks handled in the API (`app/legislation.py`,
  `app/routers/legislation.py`): scraped vote codes are normalized; bills
  flagged `passed` imply both chamber flags (the per-chamber flags are 0 on 60
  passed 2026 bills); members whose `img_src` holds a profile URL get their
  thumbnail derived as `house{district}` / `senate{100+district}`.
- `legislative_legislators` should hold every member since 2017. The 2026 roster
  refresh dropped former members; `ky-political-data-app/data-raw/restore_former_legislators.R` adds
  them back (run as the table owner). Ids still missing show as "Unknown member".
- Fundraising data: KREF is scraped and cleaned in kentucky-political-data
  (`FUNDRAISING/processing-scripts/claude_scrape/`), then loaded with
  `ky-political-data-app/data-raw/load_kref.R` (dry run by default; `--write` as the table owner). The
  loader also writes `fundraising_office_lookup` (office grouping, classified by
  `ky-political-data-app/R/utils_office.R`) and indexes the tables.
- LRC thumbnails and profile links are per seat, not per person, so only
  current members get a photo / LRC link.
- LRC returns 403 to the `HeadlessChrome` user agent, so legislator photos are
  blank in headless browser tests; they load in normal browsers.

- SvelteKit 3: config lives in `vite.config.ts` (no `svelte.config.js`), and
  `$lib` is replaced by the `#lib/*` subpath import in `package.json`.
- Basemap: OpenFreeMap (free, keyless). Carto's raster basemaps, used by the
  Shiny app, now require an API key.
- Colors are computed server-side (`app/colors.py`, a port of `pol_pal_xl`) and
  tested against R's `colorRamp` output.
