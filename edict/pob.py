"""Read Path of Building (PoE2) data files.

These are plain-Python readers with no database code, so they can be tested
on their own. Each returns simple dicts; build.py turns them into rows.
"""
import json
import re
from pathlib import Path

from .text import strip_markup

_STR = re.compile(r'"((?:[^"\\]|\\.)*)"')
_MOD_LINE = re.compile(r'^\s*\["([^"]+)"\]\s*=\s*\{(.*)\},?\s*$')


def _unescape(s: str) -> str:
    return s.replace("\\n", "\n").replace('\\"', '"').replace("\\\\", "\\")


def _field(body: str, name: str):
    m = re.search(rf'\b{name}\s*=\s*("((?:[^"\\]|\\.)*)"|-?[\d.]+)', body)
    if not m:
        return None
    return _unescape(m.group(2)) if m.group(2) is not None else m.group(1)


def _braced(body: str, name: str) -> str:
    m = re.search(rf"\b{name}\s*=\s*\{{([^}}]*)\}}", body)
    return m.group(1) if m else ""


# ---------------------------------------------------------------- affixes

def parse_mods(path) -> list:
    """Parse a Mod*.lua file (one modifier per line)."""
    mods = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        m = _MOD_LINE.match(line)
        if not m or "statOrder" not in m.group(2):
            continue
        mod_id, body = m.groups()
        # The modifier's text lines are the bare strings before statOrder.
        head = body.split("statOrder")[0]
        head = re.sub(r'\b(type|affix)\s*=\s*"(?:[^"\\]|\\.)*",?', "", head)
        lines = [_unescape(s) for s in _STR.findall(head)]
        keys = _STR.findall(_braced(body, "weightKey"))
        vals = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?", _braced(body, "weightVal"))]
        level = _field(body, "level")
        mods.append({
            "id": mod_id,
            "type": _field(body, "type"),
            "affix": _field(body, "affix"),
            "level": int(float(level)) if level else None,
            "group": _field(body, "group"),
            "lines": lines,
            "weights": list(zip(keys, vals)),
        })
    return mods


def deciding_weight(weights, base_tags):
    """PoE rule: walk the mod's weight keys in order; the first key the base
    has decides. Returns (key, weight) for that key, or None if none match."""
    for key, value in weights:
        if key in base_tags:
            return key, value
    return None


def can_roll(weights, base_tags) -> bool:
    """True if the deciding weight is positive."""
    decided = deciding_weight(weights, base_tags)
    return bool(decided and decided[1] > 0)


# Desecration: which lord or bone a desecrated modifier comes from.
# The Altered Collarbone adds the "breach_desecration" tag to the item it's
# used on (amulets, rings and belts), so that tag never appears on a base.
COLLARBONE_TAG = "breach_desecration"
COLLARBONE_ITEM_TYPES = {"Amulet", "Ring", "Belt"}


# Desecrated pools that belong to one unique item instead of a base type.
# Names come from the mod ids (UniqueHeart..., UniqueKulemak..., HistoricAbyssJewel...)
# and are checked against the game's unique stash list and PoB's uniques.
UNIQUE_DESECRATION_POOLS = {
    "heart_unique_jewel_prefix": ("Heart of the Well", "Jewel"),
    "heart_unique_jewel_suffix": ("Heart of the Well", "Jewel"),
    "kulemak_abyss_prefix": ("Grip of Kulemak", "Ring"),
    "kulemak_abyss_special_prefix": ("Grip of Kulemak", "Ring"),
    "historic_abyss_jewel_1": ("Undying Hate", "Jewel"),
    "historic_abyss_jewel_2": ("Undying Hate", "Jewel"),
    "historic_abyss_jewel_3": ("Undying Hate", "Jewel"),
    "historic_abyss_jewel_4": ("Undying Hate", "Jewel"),
}
# Pools no current item uses: the "Watcher" mods' unique isn't in the game's
# unique stash list, so they can't be obtained and are skipped.
UNUSED_DESECRATION_POOLS = {"watcher_abyss_suffix"}


def _active_tags(mod) -> set:
    return {k for k, v in mod["weights"] if v > 0}


def desecration_uniques(mod) -> list:
    """(name, item type) of each unique whose desecration pool holds this mod."""
    return sorted({UNIQUE_DESECRATION_POOLS[t] for t in _active_tags(mod) if t in UNIQUE_DESECRATION_POOLS})


def desecration_unused(mod) -> bool:
    """True when nothing can roll the mod: every weight is zero (disabled),
    or it only rolls in pools no current item uses."""
    return _active_tags(mod) <= UNUSED_DESECRATION_POOLS


def desecration_title(mod) -> str:
    keys = {k for k, _ in mod["weights"]}
    name = f"{mod['id']} {mod.get('affix') or ''}".lower()
    uniques = desecration_uniques(mod)
    if uniques:
        return " / ".join(n for n, _ in uniques)
    if COLLARBONE_TAG in keys:
        return "Altered Collarbone"
    for lord in ("Amanamu", "Kurgal", "Ulaman"):
        if lord.lower() in name or f"{lord.lower()}_mod" in keys:
            return lord
    return "Abyss"


def desecration_tags(base) -> set:
    """A base's tags as a desecration sees them (the Collarbone adds its tag)."""
    if base["type"] in COLLARBONE_ITEM_TYPES:
        return base["tags"] | {COLLARBONE_TAG}
    return base["tags"]


# ------------------------------------------------------------------ bases

_BASE = re.compile(r'itemBases\["([^"]+)"\]\s*=\s*\{(.*?)\n\}', re.S)


def parse_bases(directory) -> list:
    """Parse every Data/Bases/*.lua file."""
    bases = []
    for path in sorted(Path(directory).glob("*.lua")):
        text = path.read_text(encoding="utf-8")
        for name, body in _BASE.findall(text):
            implicit = _field(body, "implicit") or ""
            bases.append({
                "name": name,
                "type": _field(body, "type") or path.stem.title(),
                "tags": set(re.findall(r"(\w+)\s*=\s*true", _braced(body, "tags"))),
                # Some bases list alternative implicits as {variant:N}lines;
                # each one is a possible implicit, so keep them all, minus the markup.
                "implicits": [strip_markup(l)[0] for l in implicit.split("\n") if l.strip()],
            })
    return bases


# ---------------------------------------------------------------- uniques

_META_PREFIXES = (
    "League:", "Source:", "Variant:", "Selected Variant:", "Selected Alt Variant",
    "Has Alt Variant", "Version:", "Sockets:", "Limited to:", "Radius:",
    "Right ring slot:", "Left ring slot:", "Crafted:", "Allow Duplicate Variants",
    "Requires Level", "LevelReq:",
)


def parse_unique_block(block: str, base_names=None):
    """Parse one [[ ... ]] unique block. Keeps only the current variant's lines.

    A unique can list several bases, one per variant, e.g.
        {variant:1,2}Plated Mace
        {variant:3}Marching Mace
    and they may come after metadata lines like "Variant:" or "Source:".
    With base_names (every known base), those lines are recognised as bases
    instead of being mistaken for modifiers.
    """
    lines = [l.strip() for l in block.strip().splitlines() if l.strip()]
    if len(lines) < 2:
        return None
    name, rest = lines[0], lines[1:]

    variant_count, selected, implicit_count = 0, None, 0
    body, base_candidates = [], []
    for line in rest:
        if line.startswith("Variant:"):
            variant_count += 1
        elif line.startswith("Selected Variant:"):
            selected = int(line.split(":", 1)[1].strip() or 0)
        elif line.startswith("Implicits:"):
            implicit_count = int(line.split(":", 1)[1].strip() or 0)
        elif not line.startswith(_META_PREFIXES):
            clean, variants = strip_markup(line)
            if base_names is None:
                is_base = not base_candidates and not body  # first content line
            else:
                is_base = clean in base_names
            if is_base and not body:  # bases come before any modifier line
                base_candidates.append((clean, variants))
            else:
                body.append(line)

    current = selected or variant_count  # PoB lists the newest variant last

    if not base_candidates and body:
        # Base not in our data: by PoB's format it's still the first content line.
        base_candidates.append(strip_markup(body.pop(0)))
    if not base_candidates:
        return None
    base = next((b for b, v in base_candidates if v is None or current in v),
                base_candidates[-1][0])
    kept = []
    for line in body:
        clean, variants = strip_markup(line)
        if variants is not None and current not in variants:
            continue
        if clean:
            kept.append(clean)
    return {
        "name": name,
        "base": base,
        "implicits": kept[:implicit_count],
        "explicits": kept[implicit_count:],
    }


def parse_uniques(directory, base_names=None) -> list:
    """Parse Data/Uniques/*.lua (top level only; Special/ is generated data)."""
    uniques = []
    for path in sorted(Path(directory).glob("*.lua")):
        text = path.read_text(encoding="utf-8")
        for block in re.findall(r"\[\[(.*?)\]\]", text, re.S):
            parsed = parse_unique_block(block, base_names)
            if parsed:
                uniques.append(parsed)
    return uniques


# --------------------------------------------------------------- passives

def parse_tree(path) -> list:
    """Parse Tree/tree.json into passive nodes that have stats."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    nodes = []
    for node_id, node in data.get("nodes", {}).items():
        stats = [s for line in node.get("stats", []) for s in line.split("\n") if s.strip()]
        if not stats or node.get("isAscendancyStart"):
            continue
        if node.get("isKeystone"):
            kind = "Keystone"
        elif node.get("isNotable"):
            kind = "Notable"
        else:
            kind = "Small"
        nodes.append({
            "id": str(node_id),
            "name": node.get("name", "?"),
            "kind": kind,
            "ascendancy": node.get("ascendancyName"),
            "stats": stats,
        })
    return nodes
