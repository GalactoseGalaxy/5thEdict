"""Load modifier data into Postgres.

Usage:
    python -m edict.load --game ..\\gamedata --pob ..\\pob   # game files (+ PoB uniques)
    python -m edict.load --pob ..\\pob                       # Path of Building data only

--game reads the files exported from the game with tools\\extract*.bat. The
game doesn't store which modifiers each unique has, so uniques still come
from --pob when it's given.

Wipes the tables and reloads everything, so it is safe to rerun after a patch.
"""
import argparse
import time
from pathlib import Path

from .build import build
from .db import connect

SCHEMA = Path(__file__).with_name("schema.sql")

MOD_COLUMNS = ("key", "kind", "origin", "game_id", "affix_type", "level",
               "text", "template", "min_value", "max_value")
SOURCE_COLUMNS = ("key", "category", "name", "subtype")


def build_rows(game_dir=None, pob_dir=None):
    if game_dir:
        from .gamedata import build_from_game
        return build_from_game(game_dir, pob_dir)
    return build(pob_dir)


def load(game_dir=None, pob_dir=None) -> dict:
    started = time.perf_counter()
    rows = build_rows(game_dir, pob_dir)

    with connect() as conn:  # one transaction: all or nothing
        conn.execute(SCHEMA.read_text(encoding="utf-8"))
        with conn.cursor() as cur:
            with cur.copy(f"COPY modifiers ({', '.join(MOD_COLUMNS)}) FROM STDIN") as copy:
                for r in rows.modifiers.values():
                    copy.write_row([r[c] for c in MOD_COLUMNS])
            with cur.copy(f"COPY sources ({', '.join(SOURCE_COLUMNS)}) FROM STDIN") as copy:
                for r in rows.sources.values():
                    copy.write_row([r[c] for c in SOURCE_COLUMNS])

            mod_ids = dict(cur.execute("SELECT key, id FROM modifiers").fetchall())
            src_ids = dict(cur.execute("SELECT key, id FROM sources").fetchall())
            with cur.copy("COPY modifier_sources (modifier_id, source_id) FROM STDIN") as copy:
                for mod_key, src_key in rows.links:
                    if src_key in src_ids:
                        copy.write_row((mod_ids[mod_key], src_ids[src_key]))
        conn.execute("ANALYZE")

    return {
        "source": "game files" if game_dir else "Path of Building",
        "modifiers": len(rows.modifiers),
        "sources": len(rows.sources),
        "links": len(rows.links),
        "untranslated": len(getattr(rows, "untranslated", ())),
        "seconds": round(time.perf_counter() - started, 1),
    }


def main():
    parser = argparse.ArgumentParser(description="Load modifier data into Postgres.")
    parser.add_argument("--game", help="Folder with data exported from the game (tables/, statdescriptions/, items/, trees/)")
    parser.add_argument("--pob", help="Path of Building data folder (contains Data/); used for uniques with --game")
    args = parser.parse_args()
    if not args.game and not args.pob:
        parser.error("Give --game, --pob, or both.")
    if args.game and not (Path(args.game) / "tables").is_dir():
        parser.error(f"No tables folder found in {args.game}")
    if args.pob and not (Path(args.pob) / "Data").is_dir():
        parser.error(f"No Data folder found in {args.pob}")
    stats = load(args.game, args.pob)
    print(f"Loaded from {stats['source']}: {stats['modifiers']} modifiers, {stats['sources']} sources, "
          f"{stats['links']} links in {stats['seconds']}s")
    if stats["untranslated"]:
        print(f"Note: {stats['untranslated']} stats had no text template and were skipped.")


if __name__ == "__main__":
    main()
