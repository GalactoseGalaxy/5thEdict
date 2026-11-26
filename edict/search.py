"""Modifier search.

Results are grouped by template, so all tiers of "+# to Strength" come back
as one result with the combined value range and every place it can appear.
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
    WHERE (m.template ILIKE %(like)s OR %(q)s <%% m.template)
      AND (%(kind)s::text IS NULL OR m.kind = %(kind)s)
      AND (%(min_value)s::float8 IS NULL OR m.max_value >= %(min_value)s)
      AND (%(item_type)s::text IS NULL OR EXISTS (
            SELECT 1 FROM modifier_sources ms
            JOIN sources s ON s.id = ms.source_id
            WHERE ms.modifier_id = m.id AND s.subtype ILIKE %(item_type)s))
)
SELECT kind, template,
       min(min_value)   AS min_value,
       max(max_value)   AS max_value,
       count(*)         AS variants,
       array_agg(id)    AS ids,
       bool_or(contains) AS contains,
       max(score)       AS score,
       count(*) OVER () AS total
FROM matched
GROUP BY kind, template
ORDER BY contains DESC, score DESC, template
LIMIT %(limit)s OFFSET %(offset)s
"""

SOURCES_SQL = """
SELECT ms.modifier_id, s.category, s.name, s.subtype
FROM modifier_sources ms
JOIN sources s ON s.id = ms.source_id
WHERE ms.modifier_id = ANY(%(ids)s)
"""


def _like_pattern(text: str) -> str:
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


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


def search(conn, q, kind=None, item_type=None, min_value=None, page=1, page_size=20) -> dict:
    from psycopg.rows import dict_row

    # Normalize the query the same way as stored text, so typing
    # "+2 to level of all minion skills" matches "+# to Level of all Minion Skills".
    q_template = template(q)
    params = {
        "q": q_template,
        "like": _like_pattern(q_template),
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
            all_ids = [i for g in groups for i in g["ids"]]
            by_mod = defaultdict(list)
            if all_ids:
                for r in cur.execute(SOURCES_SQL, {"ids": all_ids}).fetchall():
                    by_mod[r["modifier_id"]].append((r["category"], r["name"], r["subtype"]))

    results = []
    for g in groups:
        rows = [row for i in g["ids"] for row in by_mod[i]]
        results.append({
            "template": g["template"],
            "kind": g["kind"],
            "min_value": g["min_value"],
            "max_value": g["max_value"],
            "variants": g["variants"],
            "appears_on": summarize_sources(rows),
        })
    total = groups[0]["total"] if groups else 0
    return {"query": q, "page": page, "page_size": page_size, "total": total, "results": results}
