"""Turn parsed PoB data into database rows.

Three row types, matching the three tables:
  modifiers         one row per distinct modifier
  sources           anything a modifier can appear on (base, unique, passive)
  links             (modifier key, source key) pairs
"""
from pathlib import Path

from . import pob
from .text import first_range, template


class Rows:
    def __init__(self):
        self.modifiers = {}   # key -> row dict
        self.sources = {}     # key -> row dict
        self.links = set()    # (modifier_key, source_key)

    def add_modifier(self, key, kind, text, game_id=None, affix_type=None, level=None):
        if key not in self.modifiers:
            low, high = first_range(text)
            self.modifiers[key] = {
                "key": key, "kind": kind, "game_id": game_id,
                "affix_type": affix_type, "level": level, "text": text,
                "template": template(text), "min_value": low, "max_value": high,
            }
        return key

    def add_source(self, key, category, name, subtype):
        self.sources.setdefault(key, {
            "key": key, "category": category, "name": name, "subtype": subtype,
        })
        return key

    def link(self, modifier_key, source_key):
        self.links.add((modifier_key, source_key))


def build(pob_dir) -> Rows:
    """Read a Path of Building data folder and return all rows."""
    root = Path(pob_dir)
    data = root / "Data"
    rows = Rows()

    bases = pob.parse_bases(data / "Bases")
    base_type = {b["name"]: b["type"] for b in bases}

    # Base items and their implicits
    for b in bases:
        src = rows.add_source(f"base:{b['name']}", "base", b["name"], b["type"])
        for line in b["implicits"]:
            rows.link(rows.add_modifier(f"implicit:{line}", "implicit", line), src)

    # Normal prefixes/suffixes, linked to every base they can roll on
    for mod in pob.parse_mods(data / "ModItem.lua"):
        text = " / ".join(mod["lines"])
        if not text:
            continue
        key = rows.add_modifier(
            f"affix:{mod['id']}", "affix", text,
            game_id=mod["id"], affix_type=mod["type"], level=mod["level"],
        )
        for b in bases:
            if pob.can_roll(mod["weights"], b["tags"]):
                rows.link(key, f"base:{b['name']}")

    # Uniques: identical lines on different uniques share one modifier row
    for u in pob.parse_uniques(data / "Uniques"):
        src = rows.add_source(
            f"unique:{u['name']}", "unique", u["name"], base_type.get(u["base"], u["base"]),
        )
        for line in u["implicits"] + u["explicits"]:
            rows.link(rows.add_modifier(f"unique:{line}", "unique", line), src)

    # Passive tree: identical stats on many nodes share one modifier row
    tree = root / "Tree" / "tree.json"
    if tree.exists():
        for node in pob.parse_tree(tree):
            src = rows.add_source(
                f"passive:{node['id']}", "passive", node["name"],
                node["ascendancy"] or node["kind"],
            )
            for line in node["stats"]:
                rows.link(rows.add_modifier(f"passive:{line}", "passive", line), src)

    return rows
