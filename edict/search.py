"""Modifier search.

Results are grouped by template, so "+# to Level of all Minion Skills" comes
back once, with a breakdown of every way to get it: normal affix, Genesis
Tree, desecration, corruption, base implicit, uniques and passives, each
with its own values and where it appears.

Matching happens in two passes:
  1. Every word you typed must appear in the modifier, in any order.
  2. Only if that finds nothing, fall back to typo-tolerant (trigram) matching.
Running fuzzy matching only as a fallback stops near-misses like
"+# to Level of all Melee Skills" from showing up when you searched for
"+# to Level of all Cold Spell Skills".
"""
from collections import Counter, defaultdict

from .text import template

# word_similarity threshold for typo matching (pg_trgm default is 0.6).
TYPO_THRESHOLD = "0.45"

SEARCH_SQL = """
WITH matched AS (
    SELECT m.id, m.kind, m.template, m.min_value, m.max_value,
           m.template ILIKE %(like)s AS contains,
           word_similarity(%(q)s, m.template) AS score
    FROM modifiers m
    WHERE (m.template ILIKE ALL(%(words)s) OR (%(fuzzy)s AND %(q)s <%% m.template))
      AND (%(kind)s::text IS NULL OR m.kind = %(kind)s)
      AND (%(min_value)s::float8 IS NULL OR m.max_value >= %(min_value)s)
      AND (%(item_type)s::text IS NULL OR EXISTS (
            SELECT 1 FROM modifier_sources ms
            JOIN sources s ON s.id = ms.source_id
            WHERE ms.modifier_id = m.id AND s.subtype ILIKE %(item_type)s))
)
SELECT template,
       min(min_value)   AS min_value,
       max(max_value)   AS max_value,
       array_agg(id)    AS ids,
       bool_or(contains) AS contains,
       max(score)       AS score,
       count(*) OVER () AS total
FROM matched
GROUP BY template
ORDER BY contains DESC, score DESC, template
LIMIT %(limit)s OFFSET %(offset)s
"""

DETAILS_SQL = """
SELECT id, kind, origin, affix_type, min_value, max_value
FROM modifiers
WHERE id = ANY(%(ids)s)
"""

# Display order for the breakdown inside one result.
KIND_ORDER = ["affix", "genesis", "desecrated", "corrupted", "essence", "verisium", "special",
              "implicit", "unique", "passive"]

SOURCES_SQL = """
SELECT ms.modifier_id, s.category, s.name, s.subtype
FROM modifier_sources ms
JOIN sources s ON s.id = ms.source_id
WHERE ms.modifier_id = ANY(%(ids)s)
"""


ITEM_TYPES_SQL = """
SELECT DISTINCT subtype FROM sources
WHERE category = 'base' AND subtype IS NOT NULL
ORDER BY subtype
"""


def item_types(conn) -> list:
    """Every item type that has a base, e.g. 'Belt', 'Body Armour'."""
    return [row[0] for row in conn.execute(ITEM_TYPES_SQL).fetchall()]


SUGGEST_SQL = """
SELECT template
FROM modifiers
WHERE template ILIKE ALL(%(words)s)
GROUP BY template
ORDER BY bool_or(template ILIKE %(prefix)s) DESC,  -- starts with what you typed
         count(*) DESC,                           -- common modifiers first
         length(template)                         -- then shorter ones
LIMIT %(limit)s
"""


def suggest(conn, q, limit=10) -> list:
    """Modifier templates containing what the user has typed so far."""
    q_template = template(q)
    escaped = _like_pattern(q_template)[1:]  # drop the leading %
    params = {"words": _word_patterns(q_template), "prefix": escaped, "limit": limit}
    return [row[0] for row in conn.execute(SUGGEST_SQL, params).fetchall()]


def _like_pattern(text: str) -> str:
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _word_patterns(text: str) -> list:
    """One ILIKE pattern per word, so all words must appear in any order."""
    return [_like_pattern(word) for word in text.split()] or ["%"]


def summarize_sources(rows) -> dict:
    """Collapse (category, name, subtype) rows into a readable summary."""
    item_types, uniques, passives = set(), set(), Counter()
    for category, name, subtype in rows:
        if category == "base":
            item_types.add(subtype)
        elif category == "unique":
            uniques.add((name, subtype))
        elif category == "passive":
            passives[(name, subtype)] += 1
    return {
        "item_types": sorted(item_types),
        "uniques": [{"name": n, "item_type": t} for n, t in sorted(uniques)],
        "passives": [
            {"name": n, "type": t, "count": c}
            for (n, t), c in sorted(passives.items(), key=lambda kv: (-kv[1], kv[0]))
        ],
    }


def _has_exact_match(cur, params) -> bool:
    """True if the all-words search finds anything at all (on any page).
    Stops an empty page 3 of exact results from turning into fuzzy results."""
    if params["offset"] == 0:
        return False  # page 1 was already empty
    first_page = dict(params, offset=0, limit=1)
    return bool(cur.execute(SEARCH_SQL, first_page).fetchall())


def build_ways(mod_rows, sources_by_mod) -> list:
    """Group one result's modifier rows into "ways to get it".

    mod_rows: dicts with id, kind, origin, affix_type, min_value, max_value.
    sources_by_mod: modifier id -> list of (category, name, subtype).
    One way per (kind, origin, affix_type), e.g. "desecrated / Amanamu / Suffix".
    """
    groups = defaultdict(list)
    for m in mod_rows:
        groups[(m["kind"], m["origin"], m["affix_type"])].append(m)

    def order(key):
        kind, origin, affix_type = key
        rank = KIND_ORDER.index(kind) if kind in KIND_ORDER else len(KIND_ORDER)
        return rank, origin or "", affix_type or ""

    ways = []
    for key in sorted(groups, key=order):
        kind, origin, affix_type = key
        mods = groups[key]
        lows = [m["min_value"] for m in mods if m["min_value"] is not None]
        highs = [m["max_value"] for m in mods if m["max_value"] is not None]
        sources = [s for m in mods for s in sources_by_mod.get(m["id"], [])]
        ways.append({
            "kind": kind,
            "origin": origin,
            "affix_type": affix_type,
            "min_value": min(lows) if lows else None,
            "max_value": max(highs) if highs else None,
            "tiers": len(mods),
            **summarize_sources(sources),
        })
    return ways


def search(conn, q, kind=None, item_type=None, min_value=None, page=1, page_size=20) -> dict:
    from psycopg.rows import dict_row

    # Normalize the query the same way as stored text, so typing
    # "+2 to level of all minion skills" matches "+# to Level of all Minion Skills".
    q_template = template(q)
    params = {
        "q": q_template,
        "like": _like_pattern(q_template),
        "words": _word_patterns(q_template),
        "fuzzy": False,
        "kind": kind,
        "item_type": item_type,
        "min_value": min_value,
        "limit": page_size,
        "offset": (page - 1) * page_size,
    }
    with conn.transaction():
        conn.execute("SELECT set_config('pg_trgm.word_similarity_threshold', %s, true)",
                     (TYPO_THRESHOLD,))
        with conn.cursor(row_factory=dict_row) as cur:
            groups = cur.execute(SEARCH_SQL, params).fetchall()
            if not groups and not _has_exact_match(cur, params):
                # Nothing contains every word: try typo-tolerant matching instead.
                params["fuzzy"] = True
                groups = cur.execute(SEARCH_SQL, params).fetchall()
            all_ids = [i for g in groups for i in g["ids"]]
            details, by_mod = {}, defaultdict(list)
            if all_ids:
                for r in cur.execute(DETAILS_SQL, {"ids": all_ids}).fetchall():
                    details[r["id"]] = r
                for r in cur.execute(SOURCES_SQL, {"ids": all_ids}).fetchall():
                    by_mod[r["modifier_id"]].append((r["category"], r["name"], r["subtype"]))

    results = []
    for g in groups:
        results.append({
            "template": g["template"],
            "min_value": g["min_value"],
            "max_value": g["max_value"],
            "ways": build_ways([details[i] for i in g["ids"] if i in details], by_mod),
        })
    total = groups[0]["total"] if groups else 0
    return {
        "query": q, "page": page, "page_size": page_size, "total": total,
        "fuzzy": params["fuzzy"],  # true when results are close matches, not exact ones
        "results": results,
    }
