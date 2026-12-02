# 5thEdict

[![tests](https://github.com/GalactoseGalaxy/5thEdict/actions/workflows/tests.yml/badge.svg)](https://github.com/GalactoseGalaxy/5thEdict/actions/workflows/tests.yml)

**Project page:** https://galactosegalaxy.github.io/5thEdict/ · The live app is private; share links go through the project page.

Search a Path of Exile 2 modifier and see every way to get it.

Type `minion skills` and get back `+# to Level of all Minion Skills`, broken down by source:

| Way | Values | Where |
|---|---|---|
| Normal affix (suffix, 8 tiers) | 1–5 | Amulet, Helmet, Sceptre |
| Genesis Tree · Minion | 1–2 | Belt |
| Desecrated · Amanamu | 1–2 | Focus |
| Corruption | 1 | Helmet |
| Unique | 1–3 | Chober Chaber, Trenchtimbre |

Every word you type must appear (in any order); if nothing matches, it falls back to typo-tolerant matching. Both boxes autocomplete, and you can filter by source, item type and minimum value.

## How it works

```
Game files (Content.ggpk) ──► export script ──► loader ──► Postgres ──► FastAPI ──► search page / JSON API
                              (poe_data_tools)  (python -m   (3 tables,   (/search, /suggest,
                                                 edict.load)  trigram idx)  /health, /docs)
```

1. **Export.** `scripts/export_game_data.bat` uses [poe_data_tools](https://github.com/adamthedash/poe_data_tools) to pull the data tables, stat text templates, item templates and passive tree out of the installed game.
2. **Load.** `edict.load --game` reads that export:
   - **Modifiers** come from the `mods` table as stat ids and numbers. `statdesc.py` turns them into text using the game's own stat description templates (conditions per value, value handlers like "negate" or "per minute to per second", multi-stat lines, display order).
   - **Item bases** come from `baseitemtypes`; their tags are resolved by following each base's item-template inheritance chain (`.it` files), which decides where each affix can roll.
   - **Passives** come from the exported passive tree.
   - **Uniques** aren't stored as "unique → modifiers" anywhere in the game data, so they come from Path of Building's unique files (`--pob`).
   Every modifier gets a *template* with the numbers replaced (`+(5-8) to Strength` → `+# to Strength`) plus its value range, and everything is bulk-loaded with `COPY`. The older Path of Building-only loader (`--pob` alone) is kept for comparison.
3. **Store.** Three tables: `modifiers`, `sources` (anything a modifier appears on) and `modifier_sources` linking them, since one modifier appears on many things and one thing has many modifiers.
4. **Search.** `/search` matches templates with `ILIKE` for partial words and `pg_trgm` word similarity for typos, groups tiers of the same modifier into one result, and summarizes where it appears.

## Run it locally (Windows, PowerShell)

Needs Python 3.10+ and PostgreSQL.

```powershell
cd D:\Gaming\poe\5thEdict
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt

copy .env.example .env        # then put your Postgres password in .env
python -m edict.load --game ..\gamedata --pob ..\pob
uvicorn edict.api:app --reload
```

The `..\gamedata` folder comes from `scripts\export_game_data.bat` (edit the three paths at its top first). `..\pob` is a Path of Building PoE2 data folder, used only for uniques.

After the first setup, double-click `start.bat` to start the server and open the page.

To require a share link, set `ACCESS_KEY` in `.env`; links then look like `http://127.0.0.1:8000/?key=YOUR_KEY`. Deployment steps are in [`docs/DEPLOY.md`](docs/DEPLOY.md).

Open <http://127.0.0.1:8000> for the search page or <http://127.0.0.1:8000/docs> to try the API.

Run the tests with `pytest`. They use a tiny fake data folder, so they don't need the database or game data.

## API

| Endpoint | What it does |
|---|---|
| `GET /search?q=...` | Search modifiers. Optional: `kind` (affix, genesis, desecrated, corrupted, implicit, unique, passive), `item_type` (e.g. Belt), `min_value`, `page`, `page_size` |
| `GET /suggest?q=...` | Modifier names containing the text typed so far (autocomplete) |
| `GET /item-types` | Every item type, for the item type autocomplete |
| `GET /health` | Confirms the service and database are up (always open, for the host's health checks) |
| `GET /docs` | Interactive API docs |

## Project layout

```
edict/
  text.py      templates and value ranges
  statdesc.py  turns game stat ids + values into text (stat description templates)
  gamedata.py  reads the game export: mods, bases + inherited tags, passives
  pob.py       readers for Path of Building's data files (uniques; old loader)
  build.py     turns parsed data into table rows (rules shared by both sources)
  schema.sql   tables and indexes
  load.py      the loader command
  search.py    search query and result shaping
  api.py       FastAPI app
  static/      search page
scripts/       export_game_data.bat (game export)
tests/         pytest tests with fake data folders
docs/decisions.md   why things are the way they are
```

## Data and credits

Game data © Grinding Gear Games. Data is exported from the game client with [poe_data_tools](https://github.com/adamthedash/poe_data_tools); unique items come from [Path of Building Community (PoE2)](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2). No game data is included in this repository. This project is not affiliated with or endorsed by Grinding Gear Games.

Built with AI writing most of the code; the design, decisions and review are mine. See `docs/decisions.md`.
