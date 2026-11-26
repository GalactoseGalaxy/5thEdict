# 5thEdict

Search a Path of Exile 2 modifier and see every item type, unique and passive that has it.

Type `minion skills` and get back `+# to Level of all Minion Skills` with its value range, how many tiers it has, which item types it can roll on, and which uniques and passives carry it. Search tolerates typos and partial words, and you can filter by modifier kind, item type and minimum value.

## How it works

```
Path of Building data files ──► loader ──► Postgres ──► FastAPI ──► search page / JSON API
   (Lua + JSON, from PoB2)     (python -m      (3 tables,     (/search,
                                edict.load)     trigram index)  /health, /docs)
```

1. **Load.** `edict.load` reads Path of Building's data: normal affixes (`ModItem.lua`), item bases and their implicits, uniques, and the passive tree. It converts every modifier into a *template* with the numbers replaced (`+(5-8) to Strength` → `+# to Strength`) plus the value range, works out which bases each affix can roll on, and bulk-loads everything with `COPY`.
2. **Store.** Three tables: `modifiers`, `sources` (anything a modifier appears on) and `modifier_sources` linking them, since one modifier appears on many things and one thing has many modifiers.
3. **Search.** `/search` matches templates with `ILIKE` for partial words and `pg_trgm` word similarity for typos, groups tiers of the same modifier into one result, and summarizes where it appears.

## Run it locally (Windows, PowerShell)

Needs Python 3.10+ and PostgreSQL.

```powershell
cd D:\Gaming\poe\5thEdict
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt

copy .env.example .env        # then put your Postgres password in .env
python -m edict.load --pob ..\pob
uvicorn edict.api:app --reload
```

Open <http://127.0.0.1:8000> for the search page or <http://127.0.0.1:8000/docs> to try the API.

Run the tests with `pytest`. They use a tiny fake data folder, so they don't need the database or game data.

## API

| Endpoint | What it does |
|---|---|
| `GET /search?q=...` | Search modifiers. Optional: `kind` (affix, implicit, unique, passive), `item_type` (e.g. Belt), `min_value`, `page`, `page_size` |
| `GET /health` | Confirms the service and database are up |
| `GET /docs` | Interactive API docs |

## Project layout

```
edict/
  text.py      templates and value ranges
  pob.py       readers for Path of Building's data files
  build.py     turns parsed data into table rows
  schema.sql   tables and indexes
  load.py      the loader command
  search.py    search query and result shaping
  api.py       FastAPI app
  static/      search page
tests/         pytest tests with a fake data folder
docs/decisions.md   why things are the way they are
```

## Data and credits

Game data © Grinding Gear Games. Data files come from [Path of Building Community (PoE2)](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2) and are not included in this repository. This project is not affiliated with or endorsed by Grinding Gear Games.

Built with AI writing most of the code; the design, decisions and review are mine. See `docs/decisions.md`.
