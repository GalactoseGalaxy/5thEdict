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


def can_roll(weights, base_tags) -> bool:
    """PoE rule: walk the mod's weight keys in order; the first key the base
    has decides. A positive weight means it can roll there."""
    for key, value in weights:
        if key in base_tags:
            return value > 0
    return False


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
                "implicits": [l.strip() for l in implicit.split("\n") if l.strip()],
            })
    return bases


# ---------------------------------------------------------------- uniques

_META_PREFIXES = (
    "League:", "Source:", "Variant:", "Selected Variant:", "Selected Alt Variant",
    "Has Alt Variant", "Version:", "Sockets:", "Limited to:", "Radius:",
    "Right ring slot:", "Left ring slot:", "Crafted:", "Allow Duplicate Variants",
    "Requires Level", "LevelReq:",
)


def parse_unique_block(block: str):
    """Parse one [[ ... ]] unique block. Keeps only the current variant's lines."""
    lines = [l.strip() for l in block.strip().splitlines() if l.strip()]
    if len(lines) < 2:
        return None
    name, base, rest = lines[0], lines[1], lines[2:]

    variant_count, selected, implicit_count = 0, None, 0
    body = []
    for line in rest:
        if line.startswith("Variant:"):
            variant_count += 1
        elif line.startswith("Selected Variant:"):
            selected = int(line.split(":", 1)[1].strip() or 0)
        elif line.startswith("Implicits:"):
            implicit_count = int(line.split(":", 1)[1].strip() or 0)
        elif not line.startswith(_META_PREFIXES):
            body.append(line)

    current = selected or variant_count  # PoB lists the newest variant last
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


def parse_uniques(directory) -> list:
    """Parse Data/Uniques/*.lua (top level only; Special/ is generated data)."""
    uniques = []
    for path in sorted(Path(directory).glob("*.lua")):
        text = path.read_text(encoding="utf-8")
        for block in re.findall(r"\[\[(.*?)\]\]", text, re.S):
            parsed = parse_unique_block(block)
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
