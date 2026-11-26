from edict.build import build
from edict.search import summarize_sources


def test_affixes_link_only_to_bases_they_roll_on(pob_dir):
    rows = build(pob_dir)
    links = rows.links
    assert ("affix:Strength1", "base:Golden Obi") in links
    assert ("affix:Strength1", "base:Linen Belt") in links
    # Genesis-tree mod only rolls on the base with that tag
    assert ("affix:MinionLevelBelt", "base:Golden Obi") in links
    assert ("affix:MinionLevelBelt", "base:Linen Belt") not in links
    # A mod with zero weight everywhere is kept but linked to nothing
    assert not any(m == "affix:NoWhere" for m, _ in links)


def test_modifier_rows_have_template_and_range(pob_dir):
    rows = build(pob_dir)
    s2 = rows.modifiers["affix:Strength2"]
    assert s2["template"] == "+# to Strength"
    assert (s2["min_value"], s2["max_value"]) == (9, 12)
    assert s2["affix_type"] == "Suffix"
    assert s2["level"] == 11


def test_shared_lines_become_one_modifier(pob_dir):
    rows = build(pob_dir)
    # "Has (1-3) Charm Slot" is an implicit on both belts: one row, two links
    key = "implicit:Has (1-3) Charm Slot"
    assert key in rows.modifiers
    assert {s for m, s in rows.links if m == key} == {"base:Golden Obi", "base:Linen Belt"}
    # Two small passives with the same stat share one modifier
    assert {s for m, s in rows.links if m == "passive:+8 to Strength"} == {"passive:1", "passive:2"}


def test_unique_source_uses_item_type_when_base_known(pob_dir):
    rows = build(pob_dir)
    # "Wide Belt" isn't in the fake bases, so the base name is kept as the subtype
    assert rows.sources["unique:Byrnabas"]["subtype"] == "Wide Belt"
    assert ("unique:Cannot be Shocked", "unique:Byrnabas") in rows.links


def test_summarize_sources():
    summary = summarize_sources([
        ("base", "Golden Obi", "Belt"),
        ("base", "Gold Ring", "Ring"),
        ("base", "Linen Belt", "Belt"),
        ("unique", "Byrnabas", "Belt"),
        ("passive", "Strength", "Small"),
        ("passive", "Strength", "Small"),
        ("passive", "Raw Power", "Notable"),
    ])
    assert summary["item_types"] == ["Belt", "Ring"]
    assert summary["uniques"] == [{"name": "Byrnabas", "item_type": "Belt"}]
    assert summary["passives"][0] == {"name": "Strength", "type": "Small", "count": 2}
