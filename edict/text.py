"""Turn modifier text into a searchable template plus a numeric value range.

"+(5-8) to Strength"  ->  template "+# to Strength", values (5, 8)
"+2 Charm Slots"      ->  template "+# Charm Slots", values (2, 2)
"""
import re

_NUM = r"-?\d+(?:\.\d+)?"
# A rolled range like "(5-8)" or "(-10--5)", or a single fixed number.
_TOKEN = re.compile(rf"\(({_NUM})-({_NUM})\)|({_NUM})")

# PoB prefixes some lines with markup such as {variant:1,2} or {tags:life}.
_MARKUP = re.compile(r"^((?:\{[^}]*\})+)")


def template(text: str) -> str:
    """Replace every number or number range with '#'."""
    return _TOKEN.sub("#", text).strip()


def first_range(text: str):
    """Return (min, max) of the first number in the text, or (None, None)."""
    m = _TOKEN.search(text)
    if not m:
        return None, None
    if m.group(3) is not None:
        value = float(m.group(3))
        return value, value
    a, b = float(m.group(1)), float(m.group(2))
    return min(a, b), max(a, b)


def strip_markup(line: str):
    """Split PoB markup off a line.

    Returns (clean_text, variants) where variants is the set of variant
    numbers the line belongs to, or None if the line has no variant tag.
    """
    m = _MARKUP.match(line)
    if not m:
        return line.strip(), None
    variants = None
    for tag in re.findall(r"\{([^}]*)\}", m.group(1)):
        if tag.startswith("variant:"):
            variants = {int(v) for v in tag[len("variant:"):].split(",") if v.strip().isdigit()}
    return line[m.end():].strip(), variants
