# CLAUDE.md: handoff for future sessions

## What this is
5thEdict is Hayden's backend portfolio project: a Path of Exile 2 modifier search service. Hayden makes the design decisions; Claude writes the code. Keep explanations plain and record every design choice in `docs/decisions.md`.

## Data sources
- **Game files (default):** exported with `scripts/export_game_data.bat` (poe_data_tools CLI v2.2.1, exe in `D:\Gaming\poe\tools`) from `D:\Gaming\Grinding Gear Games\Content.ggpk` into `D:\Gaming\poe\gamedata` (`tables/`, `statdescriptions/`, `items/`, `trees/`). Claude's shells can't run the Windows exe, so Hayden double-clicks the .bat; Claude reads the log/output through the connected folder.
- **Path of Building** (`D:\Gaming\poe\pob`): only for uniques now (the game has no unique → modifiers table), plus the old `--pob`-only loader for comparison.
- Load: `python -m edict.load --game ..\gamedata --pob ..\pob`

## Reloading the hosted database (remind Hayden of these steps when relevant)
Use the Railway tunnel, not public access: `railway connect Postgres --tunnel-only` in one window, then load with `DATABASE_URL=postgresql://postgres:PGPASSWORD@localhost:PORT/railway` in another (details in `docs/DEPLOY.md` step 3). If public access (TCP proxy) was used as a fallback, remind him to remove it afterwards.

## Stack
Python, FastAPI, PostgreSQL (psycopg 3, plain SQL, pg_trgm), pytest. Hayden runs it on Windows (PowerShell, Python 3.14). Game data and PoB data stay outside the repo.

## Commands
- Load data: `python -m edict.load --game ..\gamedata --pob ..\pob`
- Run API: `uvicorn edict.api:app --reload` → http://127.0.0.1:8000, /docs
- Tests: `pytest` (fake data in `tests/conftest.py`, no DB needed)

## Plan
**1.0 = modifier search, deployed (private, password-protected; Hayden may ask GGG before going public).**
- Done: loader (game files + PoB uniques), schema, `/search`, `/suggest`, `/item-types`, `/health`, search page, `start.bat`, tests; all-words matching with fuzzy fallback; results grouped by template with a "ways" breakdown (affix, genesis, desecrated with lord/bone, corrupted, essence, verisium, other crafting, implicit, unique, passive).
- Done for 1.0 (2026-11-30): Essences/Verisium alloys linked via `essencemods`; share-link access (`edict/access.py`, `ACCESS_KEY`); CI workflow (kept at `scripts/github-tests-workflow.yml` because Claude can't write into `.github/`; Hayden moves it); `Procfile` + `render.yaml`; `docs/DEPLOY.md`.
- Also done: GitHub Pages wake-up + landing page (`site/`, config in `site/config.js`, workflow at `scripts/github-pages-workflow.yml`), slow-search message. Host chosen: Railway Free.
- **1.0 shipped 2026-11-30.** Repo: github.com/GalactoseGalaxy/5thEdict (CI green). App: web-production-4be6dcb8.up.railway.app (Railway Free, Postgres via private `${{Postgres.DATABASE_URL}}`, `ACCESS_KEY`, `PORT=8080`). Project/wake-up page: galactosegalaxy.github.io/5thEdict/ (share links: `?key=…`; `#key=` still accepted). First load used temporary public access, since removed; next reload: set up the Railway CLI tunnel.
- Nice to have: runes/soul cores, `GET /modifiers/{id}` with all tiers, ranking tuning, connection pool, caching, rate limiting.

**2.0 = extra tabs for entities and spell data** (Hayden's idea, 2026-11-28): monsters/minions (e.g. which minions leave corpses) and skills/spells. Same pipeline: export tables with poe_data_tools, translate stats with `statdesc.py` (skill descriptions live in `skill_stat_descriptions.csd` / `active_skill_gem_stat_descriptions.csd`), new tables + endpoints + a tab each. Research started with `D:\Gaming\poe\tools\explore_minions.bat` (monster tables + `.ot` templates).

## Conventions
- `pob.py` / `build.py` / `text.py` stay free of database imports so they can be tested alone.
- New behaviour gets a test. Update this file and `docs/decisions.md` when something changes.
