from edict import pob


def test_parse_mods(pob_dir):
    mods = {m["id"]: m for m in pob.parse_mods(pob_dir / "Data" / "ModItem.lua")}
    assert set(mods) == {"Strength1", "Strength2", "MinionLevelBelt", "NoWhere"}
    s1 = mods["Strength1"]
    assert s1["type"] == "Suffix"
    assert s1["affix"] == "of the Brute"
    assert s1["lines"] == ["+(5-8) to Strength"]
    assert s1["level"] == 1
    assert s1["weights"] == [("belt", 1.0), ("default", 0.0)]


def test_can_roll_uses_first_matching_tag():
    weights = [("genesis_tree_minion", 1), ("belt", 0), ("default", 1)]
    assert pob.can_roll(weights, {"genesis_tree_minion", "belt"})
    assert not pob.can_roll(weights, {"belt", "default"})       # belt is checked first -> 0
    assert pob.can_roll(weights, {"ring", "default"})
    assert not pob.can_roll(weights, {"ring"})                  # no matching tag


def test_parse_bases(pob_dir):
    bases = {b["name"]: b for b in pob.parse_bases(pob_dir / "Data" / "Bases")}
    obi = bases["Golden Obi"]
    assert obi["type"] == "Belt"
    assert obi["tags"] == {"belt", "default", "genesis_tree_minion"}
    assert obi["implicits"] == ["(20-30)% increased Rarity of Items found", "Has (1-3) Charm Slot"]


def test_parse_uniques_keeps_current_variant(pob_dir):
    [u] = pob.parse_uniques(pob_dir / "Data" / "Uniques")
    assert u["name"] == "Byrnabas"
    assert u["base"] == "Wide Belt"
    assert u["implicits"] == ["Has (1-3) Charm Slot"]
    assert u["explicits"] == [
        "+(40-60) to maximum Mana",
        "+(30-40)% to Lightning Resistance",
        "Cannot be Shocked",
    ]


def test_parse_tree_skips_empty_and_ascendancy_start(pob_dir):
    nodes = {n["id"]: n for n in pob.parse_tree(pob_dir / "Tree" / "tree.json")}
    assert set(nodes) == {"1", "2", "3"}
    assert nodes["3"]["kind"] == "Notable"
    assert nodes["1"]["kind"] == "Small"
