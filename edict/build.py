"""Turn parsed PoB data into database rows.

Three row types, matching the three tables:
  modifiers         one row per distinct modifier and way of getting it
  sources           anything a modifier can appear on (base, unique, passive)
  links             (modifier key, source key) pairs

Modifier kinds (how you get the modifier):
  affix       normal prefix/suffix               (ModItem.lua)
  genesis     only through the Genesis Tree      (ModItem.lua, genesis_tree_* tags)
  desecrated  desecration; origin = lord, bone or unique (ModVeiled.lua)
  corrupted   Vaal corruption implicit           (ModCorrupted.lua)
  essence     only from Essences
  verisium    only from Verisium alloys (runeforging)
  special     a pool a socketed rune opens, origin = pool and rune (Chronomancy...)
  implicit    a base item's implicit
  unique      a line on a unique item
  passive     a passive tree stat
"""
from pathlib import Path

from . import pob
from .text import first_range, template

GENESIS_PREFIX = "genesis_tree_"


class Rows:
    def __init__(self):
        self.modifiers = {}   # key -> row dict
        self.sources = {}     # key -> row dict
        self.links = set()    # (modifier_key, source_key)

    def add_modifier(self, key, kind, text, game_id=None, affix_type=None, level=None, origin=None):
        if key not in self.modifiers:
            low, high = first_range(text)
            self.modifiers[key] = {
                "key": key, "kind": kind, "origin": origin, "game_id": game_id,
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


def _affix_text(mod):
    return " / ".join(mod["lines"])


def _add_item_mods(rows, mods, bases):
    """Normal affixes, split by base into normal vs Genesis Tree.

    The same mod can be a normal affix on one base and Genesis-only on
    another; which tag decided (see pob.deciding_weight) tells them apart.
    """
    for mod in mods:
        text = _affix_text(mod)
        if not text:
            continue
        common = dict(game_id=mod["id"], affix_type=mod["type"], level=mod["level"])
        linked = False
        for b in bases:
            decided = pob.deciding_weight(mod["weights"], b["tags"])
            if not decided or decided[1] <= 0:
                continue
            tag = decided[0]
            if tag.startswith(GENESIS_PREFIX):
                branch = tag[len(GENESIS_PREFIX):].replace("_", " ").title()
                key = rows.add_modifier(f"genesis:{mod['id']}:{branch}", "genesis", text,
                                        origin=branch, **common)
            else:
                key = rows.add_modifier(f"affix:{mod['id']}", "affix", text, **common)
            rows.link(key, f"base:{b['name']}")
            linked = True
        if not linked:
            _add_unrollable_mod(rows, mod, text, common, bases)


# Tags that mark a special crafting source rather than an item type.
# Mod pools opened by a socketed rune ("Can roll Chronomancy modifiers"):
# tag -> (label, rune, item types the rune socket into). From PoB's ModRunes.lua.
_WEAPONS = {
    "Claw", "Dagger", "Wand", "Sceptre", "One Hand Sword", "One Hand Axe", "One Hand Mace",
    "Two Hand Sword", "Two Hand Axe", "Two Hand Mace", "Bow", "Crossbow", "Staff",
    "Quarterstaff", "Spear", "Flail", "Talisman",
}
SPECIAL_TAGS = {
    "chronomancy": ("Chronomancy", "Uhtred's Sidereus", {"Boots"}),
    "soul": ("Soul", "Medved's Tending", {"Body Armour"}),
    "berserking": ("Berserking", "Vorana's Carnage", {"Helmet"}),
    "decay": ("Decay", "Katla's Gloom", {"Gloves"}),
    "marksman": ("Marksman", "Kolr's Hunt", {"Gloves"}),
    "destruction": ("Destruction", "Thrud's Might", _WEAPONS),
}
_ITEM_TYPE_WORDS = ("Amulet", "Ring", "Belt")


def _add_unrollable_mod(rows, mod, text, common, bases):
    """A mod that can't roll on any base through normal spawn weights.

    These come from other crafting systems. Recognise the ones we can and
    label them by source; skip the rest, which can't appear on items at all
    (unused or unreleased mods such as HandWraps*).
    """
    mod_id = mod["id"]
    affix_name = (mod.get("affix") or "").lower()
    positive = [k for k, v in mod["weights"] if v > 0]

    if "GenesisTree" in mod_id:
        # Genesis Tree crafted versions: the id names the item type and branch,
        # e.g. GenesisTreeRingMinionPuppetMasterCrafted.
        branch = next((b for b in ("Minion", "Caster") if b in mod_id), None)
        key = rows.add_modifier(f"genesis:{mod_id}", "genesis", text, origin=branch, **common)
        types = {w for w in _ITEM_TYPE_WORDS if f"GenesisTree{w}" in mod_id}
        if not types:
            # e.g. GenesisTreeAdditionalMaximumSealsCrafted: weights {default 0, amulet 0}
            keys = {k for k, _ in mod["weights"]}
            types = {w for w in _ITEM_TYPE_WORDS if w.lower() in keys}
        for b in bases:
            if b["type"] in types:
                rows.link(key, f"base:{b['name']}")
    elif mod_id.startswith("Alloy"):
        rows.add_modifier(f"verisium:{mod_id}", "verisium", text, **common)
    elif "Essence" in mod_id or "essence" in affix_name:
        rows.add_modifier(f"essence:{mod_id}", "essence", text, **common)
    elif positive and positive[0] in SPECIAL_TAGS:
        label, rune, types = SPECIAL_TAGS[positive[0]]
        key = rows.add_modifier(f"special:{mod_id}", "special", text,
                                origin=f"{label} · {rune} rune", **common)
        for b in bases:
            if b["type"] in types:
                rows.link(key, f"base:{b['name']}")
    # else: can't appear on any item; leave it out.


def _add_desecrated(rows, mods, bases):
    for mod in mods:
        text = _affix_text(mod)
        if not text or pob.desecration_unused(mod):
            continue
        key = rows.add_modifier(
            f"desecrated:{mod['id']}", "desecrated", text, game_id=mod["id"],
            affix_type=mod["type"], level=mod["level"], origin=pob.desecration_title(mod),
        )
        for b in bases:
            if pob.can_roll(mod["weights"], pob.desecration_tags(b)):
                rows.link(key, f"base:{b['name']}")
        # Some pools belong to a single unique (Heart of the Well, Grip of Kulemak...).
        for name, item_type in pob.desecration_uniques(mod):
            rows.link(key, rows.add_source(f"unique:{name}", "unique", name, item_type))


def _add_corrupted(rows, mods, bases):
    for mod in mods:
        text = _affix_text(mod)
        if not text or not any(v > 0 for _, v in mod["weights"]):
            continue   # all weights zero: disabled, can't appear
        key = rows.add_modifier(f"corrupted:{mod['id']}", "corrupted", text,
                                game_id=mod["id"], level=mod["level"])
        for b in bases:
            if pob.can_roll(mod["weights"], b["tags"]):
                rows.link(key, f"base:{b['name']}")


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

    _add_item_mods(rows, pob.parse_mods(data / "ModItem.lua"), bases)
    if (data / "ModVeiled.lua").exists():
        _add_desecrated(rows, pob.parse_mods(data / "ModVeiled.lua"), bases)
    if (data / "ModCorrupted.lua").exists():
        _add_corrupted(rows, pob.parse_mods(data / "ModCorrupted.lua"), bases)

    # Uniques: identical lines on different uniques share one modifier row
    for u in pob.parse_uniques(data / "Uniques", base_names=set(base_type)):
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
