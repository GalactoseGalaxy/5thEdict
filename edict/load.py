"""Load Path of Building data into Postgres.

Usage:
    python -m edict.load --pob ..\\pob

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


def load(pob_dir) -> dict:
    started = time.perf_counter()
    rows = build(pob_dir)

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
        "modifiers": len(rows.modifiers),
        "sources": len(rows.sources),
        "links": len(rows.links),
        "seconds": round(time.perf_counter() - started, 1),
    }


def main():
    parser = argparse.ArgumentParser(description="Load PoB data into Postgres.")
    parser.add_argument("--pob", required=True, help="Path to the Path of Building data folder (contains Data/ and Tree/)")
    args = parser.parse_args()
    if not (Path(args.pob) / "Data").is_dir():
        parser.error(f"No Data folder found in {args.pob}")
    stats = load(args.pob)
    print(f"Loaded {stats['modifiers']} modifiers, {stats['sources']} sources, "
          f"{stats['links']} links in {stats['seconds']}s")


if __name__ == "__main__":
    main()
