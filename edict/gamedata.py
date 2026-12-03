"""Build rows from the game's own files (exported with poe_data_tools).

Expected layout of the game data folder (what tools/extract*.bat produce):
    tables/data/balance/*.datc64.json         data tables (dump-tables --mode json)
    statdescriptions/data/statdescriptions/   stat text templates (.csd)
    items/metadata/items/**/*.it              item templates (base item tags)
    trees/metadata/passiveskillgraph.json     passive tree (dump-trees)

Uniques are not stored as "unique -> its modifiers" anywhere in the game
data, so they still come from Path of Building's unique files if a PoB
folder is given.

The parsed game data is converted into the same shapes pob.py produces, so
build.py's rules (Genesis per base, desecration titles, Collarbone) apply
to both sources unchanged.
"""
import json
import re
from pathlib import Path

from . import pob
from .build import Rows, _add_corrupted, _add_desecrated, _add_item_mods
from .statdesc import StatTranslator

# Item classes we treat as equipment, with the name shown to users.
ITEM_CLASSES = {
    "Amulet": "Amulet", "Ring": "Ring", "Belt": "Belt",
    "Helmet": "Helmet", "Body Armour": "Body Armour", "Gloves": "Gloves", "Boots": "Boots",
    "Shield": "Shield", "Buckler": "Buckler", "Focus": "Focus", "Quiver": "Quiver",
    "Claw": "Claw", "Dagger": "Dagger", "Wand": "Wand", "Sceptre": "Sceptre",
    "One Hand Sword": "One Hand Sword", "One Hand Axe": "One Hand Axe", "One Hand Mace": "One Hand Mace",
    "Two Hand Sword": "Two Hand Sword", "Two Hand Axe": "Two Hand Axe", "Two Hand Mace": "Two Hand Mace",
    "Bow": "Bow", "Crossbow": "Crossbow", "Staff": "Staff", "Warstaff": "Quarterstaff",
    "Spear": "Spear", "Flail": "Flail", "Talisman": "Talisman", "TrapTool": "Trap",
    "Jewel": "Jewel", "LifeFlask": "Life Flask", "ManaFlask": "Mana Flask", "UtilityFlask": "Charm",
}

# The Genesis Tree crafts on rings and belts and adds these tags while doing
# so; no base carries them in the game data (same idea as the Collarbone).
GENESIS_TAGS = {"genesis_tree_minion", "genesis_tree_caster"}
GENESIS_ITEM_TYPES = {"Ring", "Belt"}

_SKIP_NAME = re.compile(r"^\[|DNT|UNUSED|\bTest\b", re.I)


def _ref_id(ref):
    """Table references look like {"TableName": "Tags", "Id": "belt"}."""
    if isinstance(ref, dict):
        return ref.get("Id")
    return ref


def _ref_ids(ref):
    if isinstance(ref, dict):
        return list(ref.get("Ids") or [])
    return list(ref or [])


class GameData:
    def __init__(self, game_dir):
        self.root = Path(game_dir)
        self.tables_dir = self.root / "tables" / "data" / "balance"
        self.desc_dir = self.root / "statdescriptions" / "data" / "statdescriptions"
        self.items_dir = self.root / "items"
        self._it_cache = {}

    def table(self, name):
        path = self.tables_dir / f"{name}.datc64.json"
        return json.loads(path.read_text(encoding="utf-8"))

    def translator(self, filename="stat_descriptions.csd"):
        return StatTranslator(self.desc_dir / filename)

    # ------------------------------------------------- item template tags
    def inherited_tags(self, template_id):
        """Tags from an item template (.it file) and everything it extends."""
        if not template_id or template_id == "nothing":
            return set()
        key = template_id.lower()
        if key in self._it_cache:
            return self._it_cache[key]
        self._it_cache[key] = set()  # guards against loops
        path = self.items_dir / (key + ".it")
        tags, removed, parent = set(), set(), None
        if path.exists():
            raw = path.read_bytes()
            text = raw.decode("utf-16") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else raw.decode("utf-8", "replace")
            m = re.search(r'^extends\s+"([^"]+)"', text, re.M)
            parent = m.group(1) if m else None
            tags = set(re.findall(r'^\s*tag\s*=\s*"([^"]+)"', text, re.M))
            removed = set(re.findall(r'^\s*remove_tag\s*=\s*"([^"]+)"', text, re.M))
        result = (self.inherited_tags(parent) | tags) - removed
        self._it_cache[key] = result
        return result


def mod_stats(row):
    stats = []
    for i in range(1, 9):
        stat, value = row.get(f"Stat{i}"), row.get(f"Stat{i}Value")
        if stat and value:
            stats.append((_ref_id(stat), value[0], value[1]))
    return stats


def mod_as_pob(row, lines):
    """Convert a mods-table row to the dict shape pob.parse_mods returns."""
    gen = _ref_id(row.get("GenerationType")) or ""
    return {
        "id": row["Id"],
        "type": gen.title() if gen in ("PREFIX", "SUFFIX") else gen.title() or None,
        "affix": row.get("Name") or "",
        "level": row.get("Level"),
        "group": _ref_id(row.get("ModType")),
        "lines": lines,
        "weights": list(zip(_ref_ids(row.get("SpawnWeight_Tags")), row.get("SpawnWeight_Values") or [])),
    }


def load_bases(game, mods_by_id, translator):
    """Equipment bases as pob.parse_bases-shaped dicts."""
    bases, seen = [], set()
    for row in game.table("baseitemtypes"):
        item_class = _ref_id(row.get("ItemClass"))
        name = (row.get("Name") or "").strip()
        if item_class not in ITEM_CLASSES or not name or name in seen:
            continue
        if _SKIP_NAME.search(name) or "royale" in row["Id"].lower():
            continue
        seen.add(name)
        item_type = ITEM_CLASSES[item_class]
        tags = set(_ref_ids(row.get("Tags"))) | game.inherited_tags(row.get("InheritsFrom")) | {"default"}
        if item_type in GENESIS_ITEM_TYPES:
            tags |= GENESIS_TAGS
        implicits = []
        for mod_id in _ref_ids(row.get("Implicit_Mods")):
            mod = mods_by_id.get(mod_id)
            if mod:
                implicits.extend(translator.translate(mod_stats(mod))[0])
        bases.append({"name": name, "type": item_type, "tags": tags, "implicits": implicits})
    return bases


def load_passives(game):
    """Passive tree nodes as pob.parse_tree-shaped dicts."""
    tree_path = game.root / "trees" / "metadata" / "passiveskillgraph.json"
    if not tree_path.exists():
        return []
    tree = json.loads(tree_path.read_text(encoding="utf-8"))
    translator = game.translator("passive_skill_stat_descriptions.csd")
    # Ascendancy display names come from the ascendancy table if it was
    # exported; otherwise fall back to the internal id (e.g. "Witch1").
    names = {}
    if (game.tables_dir / "ascendancy.datc64.json").exists():
        names = {row.get("Id"): row.get("Name") for row in game.table("ascendancy")}

    def class_of(asc_id):
        # Ascendancy ids start with the class: Witch3 (Lich), Witch3b (Abyssal Lich), Druid1 (Oracle).
        m = re.match(r"[A-Za-z]+?(?=\d)", asc_id or "")
        return m.group(0) if m else None

    def ascendancy_label(asc_id):
        name, cls = names.get(asc_id) or asc_id, class_of(asc_id)
        return f"{cls} ascendancy · {name}" if cls and cls != name else name
    ascendancy, only_for = {}, {}
    for row in game.table("passiveskills"):
        asc_id = _ref_id(row.get("Ascendancy"))
        if asc_id:
            ascendancy[row["Id"]] = ascendancy_label(asc_id)
        # Main-tree nodes only one ascendancy can see and take (Oracle's
        # "Walk the Paths Not Taken" unlocks ~200 of them).
        visible = _ref_id(row.get("VisibleForAscendancy"))
        if visible:
            name, cls = names.get(visible) or visible, class_of(visible)
            only_for[row["Id"]] = f"{name} ({cls})" if cls and cls != name else name
    nodes = []
    for graph_id, info in tree.get("passive_info", {}).items():
        if info.get("is_ascendancy_starting_node") or info.get("is_jewel_socket") or info.get("is_icon_only"):
            continue
        stats = [(stat, value, value) for stat, value in (info.get("stats") or {}).items()]
        lines, _missing = translator.translate(stats)
        if not lines:
            continue
        if info.get("is_keystone"):
            kind = "Keystone"
        elif info.get("is_notable"):
            kind = "Notable"
        else:
            kind = "Small"
        nodes.append({
            "id": str(graph_id),
            "name": info.get("name") or "?",
            "kind": kind,
            "ascendancy": ascendancy.get(info.get("passive_id")),
            "only_for": only_for.get(info.get("passive_id")),
            "stats": lines,
        })
    return nodes


def load_tree_variants(pob_dir):
    """Per-class and per-ascendancy versions of passive nodes, from PoB's tree.json.

    Class starts are shared (Witch/Sorceress, Ranger/Huntress...), and some nodes
    there do something else for one class: "Spell Damage" is "Spell and Minion
    Damage" for a Witch. Abyssal Lich likewise swaps some Lich nodes. The game
    export doesn't include this mapping, so it comes from PoB.

    Returns {graph id: [option dict]}, each option with "for" (class or
    ascendancy name), "ascendancy" (bool), and "id"/"name"/"stats" if it changes the node.
    """
    path = Path(pob_dir) / "Tree" / "tree.json" if pob_dir else None
    if not path or not path.exists():
        return {}
    nodes = json.loads(path.read_text(encoding="utf-8")).get("nodes", {})
    variants = {}
    for graph_id, node in nodes.items():
        options = node.get("options")
        if not isinstance(options, dict):   # a list means "pick an attribute", not a variant
            continue
        variants[str(graph_id)] = [
            {"for": key, "ascendancy": "ascendancyName" in opt,
             "id": opt.get("id"), "name": opt.get("name"), "stats": opt.get("stats") or []}
            for key, opt in options.items()
        ]
    return variants


_ESSENCE_TIER = re.compile(r"^(Lesser|Greater|Perfect)\s+")


def load_essence_links(game, mods_by_id):
    """Which item types each Essence or Verisium alloy puts each mod on.

    Yields (mod_row, source_name, kind, item_types, needs_weight_check):
    - source_name: the essence or alloy without its tier ("Essence of Hysteria").
    - kind: "verisium" for alloys (their items are named "... Alloy"), else "essence".
    - needs_weight_check: True for "outcome" mods, where the essence picks one of
      several mods depending on the base (e.g. armour vs evasion), so a mod only
      applies to bases it could normally roll on. Outcome mods with no positive
      weight anywhere (e.g. Essence of the Infinite's % attributes) are picked at
      random, not by base, so they apply to every targeted item type.
    """
    if not (game.tables_dir / "essencemods.datc64.json").exists():
        return
    names = {row["Id"]: (row.get("Name") or "").strip() for row in game.table("baseitemtypes")}
    categories = {
        row["Id"]: {ITEM_CLASSES[c] for c in _ref_ids(row.get("ItemClasses")) if c in ITEM_CLASSES}
        for row in game.table("essencetargetitemcategories")
    }
    for row in game.table("essencemods"):
        essence = row.get("Essence") or {}
        item_id = _ref_id(essence.get("Id")) if isinstance(essence.get("Id"), dict) else essence.get("Id")
        name = _ESSENCE_TIER.sub("", names.get(item_id, "") or "")
        if not name:
            continue
        kind = "verisium" if name.endswith("Alloy") else "essence"
        types = categories.get(_ref_id(row.get("TargetItemCategory")), set())
        direct = _ref_id(row.get("Mod"))
        if direct and direct in mods_by_id:
            yield mods_by_id[direct], name, kind, types, False
        for outcome in _ref_ids(row.get("OutcomeMods")):
            if outcome in mods_by_id:
                weighted = any(v > 0 for v in mods_by_id[outcome].get("SpawnWeight_Values") or [])
                yield mods_by_id[outcome], name, kind, types, weighted


def build_from_game(game_dir, pob_dir=None) -> Rows:
    """Read exported game data (plus PoB uniques, if given) and return all rows."""
    game = GameData(game_dir)
    translator = game.translator()
    mods = game.table("mods")
    mods_by_id = {m["Id"]: m for m in mods}
    rows = Rows()
    rows.untranslated = set()

    bases = load_bases(game, mods_by_id, translator)
    for b in bases:
        src = rows.add_source(f"base:{b['name']}", "base", b["name"], b["type"])
        for line in b["implicits"]:
            rows.link(rows.add_modifier(f"implicit:{line}", "implicit", line), src)

    def converted(domain, generation_types, id_prefix=None):
        out = []
        for m in mods:
            if _ref_id(m.get("Domain")) != domain or _ref_id(m.get("GenerationType")) not in generation_types:
                continue
            if id_prefix and not m["Id"].startswith(id_prefix):
                continue
            lines, missing = translator.translate(mod_stats(m))
            rows.untranslated.update(missing)
            if lines:
                out.append(mod_as_pob(m, lines))
        return out

    _add_item_mods(rows, converted("ITEM", {"PREFIX", "SUFFIX"}), bases)
    def on_some_base(mod_list):
        # The "special corruption" group also holds unique-item corruptions;
        # keep only ones that can roll on a base.
        return [m for m in mod_list if any(pob.can_roll(m["weights"], b["tags"]) for b in bases)]

    def not_map_mod(mod_list):
        # Desecration also covers Abyss mods for maps; those aren't item modifiers.
        return [m for m in mod_list
                if not any(v > 0 and (k == "map" or k.startswith("map_")) for k, v in m["weights"])]

    _add_desecrated(rows, not_map_mod(converted("UNVEILED", {"PREFIX", "SUFFIX", "UNIQUE"})), bases)
    _add_corrupted(rows, converted("ITEM", {"CORRUPTED"}) +
                   on_some_base(converted("ITEM", {"UNIQUE"}, id_prefix="Corruption")), bases)

    # Essences and Verisium alloys: link their mods to the item types they target.
    for mod, name, kind, types, check_weights in load_essence_links(game, mods_by_id):
        lines, missing = translator.translate(mod_stats(mod))
        rows.untranslated.update(missing)
        if not lines:
            continue
        pob_mod = mod_as_pob(mod, lines)
        key = rows.add_modifier(
            f"{kind}:{mod['Id']}:{name}", kind, " / ".join(lines), game_id=mod["Id"],
            affix_type=pob_mod["type"] if pob_mod["type"] in ("Prefix", "Suffix") else None,
            level=mod.get("Level"), origin=name,
        )
        # Replace the "item types not loaded yet" placeholder for this mod, if any.
        rows.modifiers.pop(f"{kind}:{mod['Id']}", None)
        for b in bases:
            if b["type"] in types and (not check_weights or pob.can_roll(pob_mod["weights"], b["tags"])):
                rows.link(key, f"base:{b['name']}")

    # Essence/Verisium mods that no current essence or alloy uses can't appear
    # on items (leftovers from older versions), so drop the placeholders.
    if (game.tables_dir / "essencemods.datc64.json").exists():
        linked = {m for m, _ in rows.links}
        for key in [k for k, m in rows.modifiers.items()
                    if m["kind"] in ("essence", "verisium") and m["origin"] is None and k not in linked]:
            del rows.modifiers[key]

    if pob_dir and (Path(pob_dir) / "Data" / "Uniques").is_dir():
        base_type = {b["name"]: b["type"] for b in bases}
        for u in pob.parse_uniques(Path(pob_dir) / "Data" / "Uniques", base_names=set(base_type)):
            src = rows.add_source(
                f"unique:{u['name']}", "unique", u["name"], base_type.get(u["base"], u["base"]),
            )
            for line in u["implicits"] + u["explicits"]:
                rows.link(rows.add_modifier(f"unique:{line}", "unique", line), src)

    variants = load_tree_variants(pob_dir)

    def add_passive(key, name, subtype, lines):
        src = rows.add_source(key, "passive", name, subtype)
        for line in lines:
            rows.link(rows.add_modifier(f"passive:{line}", "passive", line), src)

    for node in load_passives(game):
        kind = node["kind"]
        subtype = node["ascendancy"] or (f"{kind} · {node['only_for']} only" if node["only_for"] else kind)
        options = variants.get(node["id"], [])
        classes = [o for o in options if not o["ascendancy"]]
        if classes:
            # The node as shown applies to every class except the ones with their own version.
            subtype += " · not " + "/".join(o["for"] for o in classes)
            for o in classes:
                add_passive(f"passive:{o['id']}", o["name"], f"{kind} · {o['for']} only", o["stats"])
        for o in options:
            if not o["ascendancy"]:
                continue
            asc_label = subtype.rsplit(" · ", 1)[0] + " · " + o["for"] if " · " in subtype else o["for"]
            if o["stats"]:
                # A different node for that ascendancy (Abyssal Lich swaps some Lich nodes).
                add_passive(f"passive:{o['id']}", o["name"], asc_label, o["stats"])
            else:
                subtype += " / " + o["for"]   # same node, also available to it
        add_passive(f"passive:{node['id']}", node["name"], subtype, node["stats"])

    return rows
