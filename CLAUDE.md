# CLAUDE.md: handoff for future sessions

## What this is
5thEdict is Hayden's backend portfolio project: a Path of Exile 2 modifier search service. Hayden makes the design decisions; Claude writes the code. Keep explanations plain and record every design choice in `docs/decisions.md`.

## Data sources
- **Game files (default):** exported with `scripts/export_game_data.bat` (poe_data_tools CLI v2.2.1, exe in `D:\Gaming\poe\tools`) from `D:\Gaming\Grinding Gear Games\Content.ggpk` into `D:\Gaming\poe\gamedata` (`tables/`, `statdescriptions/`, `items/`, `trees/`). Claude's shells can't run the Windows exe, so Hayden double-clicks the .bat; Claude reads the log/output through the connected folder.
- **Path of Building** (`D:\Gaming\poe\pob`): only for uniques now (the game has no unique → modifiers table), plus the old `--pob`-only loader for comparison.
- Load: `python -m edict.load --game ..\gamedata --pob ..\pob`

## Stack
Python, FastAPI, PostgreSQL (psycopg 3, plain SQL, pg_trgm), pytest. Hayden runs it on Windows (PowerShell, Python 3.14). Data comes from Path of Building PoE2 files at `D:\Gaming\poe\pob` (`Data/`, `Tree/tree.json`), which stay outside the repo.

## Commands
- Load data: `python -m edict.load --game ..\gamedata --pob ..\pob`
- Run API: `uvicorn edict.api:app --reload` → http://127.0.0.1:8000, /docs
- Tests: `pytest` (fake data in `tests/conftest.py`, no DB needed)

## Plan (levels)
1. **Done:** loader, schema, `/search`, `/health`, basic search page, tests.
2. Better search (in progress): **done** — autocomplete (`/suggest`, `/item-types`); all-words matching with fuzzy fallback; results grouped by template with a "ways" breakdown (affix, genesis, desecrated with lord/bone, corrupted, implicit, unique, passive). Next: runes/soul cores, tune ranking, `GET /modifiers/{id}` with all tiers, more data files (desecrated, corrupted, runes, jewels).
3. Deploy (Render/Railway/Fly.io) with Postgres, CI running tests.
4. Polish: connection pool, caching, rate limiting, reload-after-patch workflow; later swap PoB data for direct game-file extraction.

## Conventions
- `pob.py` / `build.py` / `text.py` stay free of database imports so they can be tested alone.
- New behaviour gets a test. Update this file and `docs/decisions.md` when something changes.
