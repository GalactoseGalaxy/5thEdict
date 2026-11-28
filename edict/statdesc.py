"""Turn game stat ids and values into readable text.

The game stores a modifier as stats, e.g. ("minion_skill_gem_level_+", 1, 2).
Its stat description files (.csd, UTF-16 text) hold templates that say how
to display them:

    description
        1 minion_skill_gem_level_+
        1
            # "{0:+d} to Level of all [Minion|Minion] Skills"
        lang "Japanese"
        ...

Each description covers one or more stats and lists variants. A variant has
one condition per stat ("#" = any value, "1|#" = 1 or more, "#|-1" = -1 or
less, "!0" = not 0, "5" = exactly 5), the English text, then optional value
handlers such as "negate 1" (negate stat 1 before showing it).
"""
import re
from pathlib import Path

# Value handlers: name -> function applied to the raw value.
HANDLERS = {
    "negate": lambda v: -v,
    "negate_and_double": lambda v: -2 * v,
    "double": lambda v: 2 * v,
    "divide_by_one_hundred": lambda v: v / 100,
    "divide_by_one_hundred_and_negate": lambda v: -v / 100,
    "divide_by_fifty": lambda v: v / 50,
    "divide_by_ten": lambda v: v / 10,
    "divide_by_five": lambda v: v / 5,
    "divide_by_four": lambda v: v / 4,
    "divide_by_three": lambda v: v / 3,
    "divide_by_two": lambda v: v / 2,
    "times_twenty": lambda v: v * 20,
    "per_minute_to_per_second": lambda v: v / 60,
    "milliseconds_to_seconds": lambda v: v / 1000,
    "deciseconds_to_seconds": lambda v: v / 10,
    "add_one": lambda v: v + 1,
    "subtract_one": lambda v: v - 1,
    "plus_two_hundred": lambda v: v + 200,
}

_VARIANT = re.compile(r'^(?P<conds>[^"]*)"(?P<text>(?:[^"\\]|\\.)*)"(?P<rest>.*)$')
_PLACEHOLDER = re.compile(r"\{(\d*)(?::([^}]*))?\}")
_MARKUP_PAIR = re.compile(r"\[([^\]|]*)\|([^\]]*)\]")
_MARKUP_ONE = re.compile(r"\[([^\]]*)\]")


def condition_matches(cond: str, value: float) -> bool:
    if cond == "#":
        return True
    if cond.startswith("!"):
        try:
            return value != float(cond[1:])
        except ValueError:
            return True
    if "|" in cond:
        low, high = cond.split("|", 1)
        try:
            return ((low == "#" or value >= float(low)) and
                    (high == "#" or value <= float(high)))
        except ValueError:
            return True
    try:
        return value == float(cond)
    except ValueError:
        return True  # unknown token, e.g. table_only: don't let it block a match


def format_number(v: float) -> str:
    v = round(v, 2)
    if v == int(v):
        return str(int(v))
    return f"{v:.2f}".rstrip("0").rstrip(".")


def format_range(low: float, high: float, spec: str = "") -> str:
    signed = "+" in (spec or "")
    if low == high:
        text = format_number(low)
        return f"+{text}" if signed and low >= 0 else text
    if signed and high < 0:
        # A negative range shown with its sign: "-(5-10)"
        return f"-({format_number(-high)}-{format_number(-low)})"
    text = f"({format_number(low)}-{format_number(high)})"
    return f"+{text}" if signed and low >= 0 else text


def clean_markup(text: str) -> str:
    """[Minion|Minions] -> Minions, [Attack] -> Attack."""
    text = _MARKUP_PAIR.sub(r"\2", text)
    return _MARKUP_ONE.sub(r"\1", text)


class Variant:
    def __init__(self, conditions, text, handlers):
        self.conditions = conditions    # one per stat
        self.text = text
        self.handlers = handlers        # list of (name, stat_index starting at 0)

class Description:
    def __init__(self, stats, variants, order=0):
        self.stats = stats
        self.variants = variants
        self.order = order  # position in the file = the game's display order

    def render(self, ranges):
        """ranges: list of (min, max), one per stat. Returns lines or []."""
        variant = (
            self._pick(ranges, lambda r: [r[0], r[1]])
            or self._pick(ranges, lambda r: [r[1]])
            or self._pick(ranges, lambda r: [r[0]])
        )
        if variant is None:
            return []

        values = [list(r) for r in ranges]
        for name, index in variant.handlers:
            fn = HANDLERS.get(name)
            if fn and 0 <= index < len(values):
                values[index] = [fn(values[index][0]), fn(values[index][1])]
        values = [sorted(v) for v in values]

        counter = iter(range(len(values)))

        def substitute(m):
            index = int(m.group(1)) if m.group(1) else next(counter, 0)
            if index >= len(values):
                return m.group(0)
            low, high = values[index]
            return format_range(low, high, m.group(2) or "")

        text = _PLACEHOLDER.sub(substitute, variant.text)
        # "\n" in a template is a tooltip line wrap, not a separate modifier,
        # so one description always becomes one searchable line.
        text = " ".join(clean_markup(text).replace("\\n", "\n").split())
        if not text or "@" in text:
            return []  # "@" marks internal debug text, not something players see
        return [text]

    def _pick(self, ranges, values_to_check):
        """First variant whose conditions accept the chosen values of every stat."""
        for variant in self.variants:
            if all(all(condition_matches(cond, v) for v in values_to_check(r))
                   for cond, r in zip(variant.conditions, ranges)):
                return variant
        return None


class StatTranslator:
    """Loads one .csd file (and the files it includes) and translates stats."""

    def __init__(self, path):
        self.by_stat = {}   # stat id -> Description
        self._count = 0
        self._load(Path(path), seen=set())

    # ------------------------------------------------------------ parsing
    def _load(self, path: Path, seen: set):
        if path.name.lower() in seen or not path.exists():
            return
        seen.add(path.name.lower())
        raw = path.read_bytes()
        text = raw.decode("utf-16") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else raw.decode("utf-8", "replace")
        lines = text.splitlines()

        i = 0
        while i < len(lines):
            line = lines[i]
            stripped = line.strip()
            top_level = line[:1] not in ("\t", " ")
            if top_level and stripped.startswith("include"):
                m = re.search(r'"([^"]+)"', stripped)
                if m:
                    self._load(path.parent / Path(m.group(1)).name, seen)
                i += 1
            elif top_level and stripped.startswith("description"):
                i = self._parse_description(lines, i + 1)
            else:
                i += 1

    def _parse_description(self, lines, i):
        header = lines[i].split()
        count = int(header[0])
        stats = header[1:1 + count]
        variant_count = int(lines[i + 1].strip())
        variants = []
        for line in lines[i + 2:i + 2 + variant_count]:
            v = self._parse_variant(line.strip(), count)
            if v:
                variants.append(v)
        desc = Description(stats, variants, order=self._count)
        self._count += 1
        for stat in stats:
            self.by_stat[stat] = desc   # later files override earlier ones
        return i + 2 + variant_count

    @staticmethod
    def _parse_variant(line, stat_count):
        m = _VARIANT.match(line)
        if not m:
            return None
        conditions = m.group("conds").split()[:stat_count]
        conditions += ["#"] * (stat_count - len(conditions))
        tokens = m.group("rest").split()
        handlers = []
        for j, token in enumerate(tokens):
            if j + 1 < len(tokens) and tokens[j + 1].isdigit() and not token.isdigit():
                handlers.append((token, int(tokens[j + 1]) - 1))
        return Variant(conditions, m.group("text"), handlers)

    # -------------------------------------------------------- translating
    def translate(self, stats):
        """stats: list of (stat_id, min, max). Returns (lines, untranslated_ids)."""
        given = {}
        order = []
        for stat_id, low, high in stats:
            if stat_id not in given:
                order.append(stat_id)
            given[stat_id] = (low, high)

        rendered_lines, done, missing = [], set(), []
        for stat_id in order:
            if stat_id in done:
                continue
            desc = self.by_stat.get(stat_id)
            if desc is None:
                missing.append(stat_id)
                continue
            ranges = [given.get(s, (0, 0)) for s in desc.stats]
            done.update(desc.stats)
            if all(r == (0, 0) for r in ranges):
                continue  # the game doesn't show stats whose value is 0
            rendered = desc.render(ranges)
            if rendered:
                rendered_lines.append((desc.order, rendered))
            else:
                missing.append(stat_id)
        # Show lines in the game's order, not the order the stats were listed in.
        rendered_lines.sort(key=lambda item: item[0])
        return [line for _, lines in rendered_lines for line in lines], missing
