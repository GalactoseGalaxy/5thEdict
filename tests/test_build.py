from edict.build import build
from edict.search import build_ways, summarize_sources


def test_build_ways_groups_by_kind_origin_and_affix_type():
    mods = [
        {"id": 1, "kind": "affix", "origin": None, "affix_type": "Suffix", "min_value": 1, "max_value": 1},
        {"id": 2, "kind": "affix", "origin": None, "affix_type": "Suffix", "min_value": 2, "max_value": 2},
        {"id": 3, "kind": "desecrated", "origin": "Amanamu", "affix_type": "Suffix", "min_value": 1, "max_value": 2},
        {"id": 4, "kind": "genesis", "origin": "Minion", "affix_type": "Suffix", "min_value": 1, "max_value": 2},
        {"id": 5, "kind": "unique", "origin": None, "affix_type": None, "min_value": 1, "max_value": 2},
    ]
    sources = {
        1: [("base", "Jade Amulet", "Amulet")],
        2: [("base", "Iron Hat", "Helmet")],
        3: [("base", "Crystal Focus", "Focus")],
        4: [("base", "Golden Obi", "Belt")],
        5: [("unique", "Trenchtimbre", "Sceptre")],
    }
    ways = build_ways(mods, sources)
    assert [(w["kind"], w["origin"]) for w in ways] == [
        ("affix", None), ("genesis", "Minion"), ("desecrated", "Amanamu"), ("unique", None),
    ]
    normal = ways[0]
    assert (normal["min_value"], normal["max_value"], normal["tiers"]) == (1, 2, 2)
    assert normal["item_types"] == ["Amulet", "Helmet"]
    assert ways[3]["uniques"] == [{"name": "Trenchtimbre", "item_type": "Sceptre"}]


def test_affixes_link_only_to_bases_they_roll_on(pob_dir):
    rows = build(pob_dir)
    links = rows.links
    assert ("affix:Strength1", "base:Golden Obi") in links
    assert ("affix:Strength1", "base:Linen Belt") in links
    # Genesis-tree mod only rolls on the base with that tag, and is labelled Genesis
    assert ("genesis:MinionLevelBelt:Minion", "base:Golden Obi") in links
    assert not any(s == "base:Linen Belt" for m, s in links if "MinionLevelBelt" in m)
    assert "affix:MinionLevelBelt" not in rows.modifiers
    assert rows.modifiers["genesis:MinionLevelBelt:Minion"]["origin"] == "Minion"
    # A mod that can't roll anywhere and has no known special source is left out
    assert not any("NoWhere" in key for key in rows.modifiers)


def test_same_mod_can_be_normal_on_one_base_and_genesis_on_another(pob_dir):
    rows = build(pob_dir)
    # Golden Obi has genesis_tree_minion, which is checked first -> Genesis
    assert ("genesis:EnergyShieldMixed:Minion", "base:Golden Obi") in rows.links
    # Linen Belt only matches "belt" -> normal affix
    assert ("affix:EnergyShieldMixed", "base:Linen Belt") in rows.links
    assert ("affix:EnergyShieldMixed", "base:Golden Obi") not in rows.links


def test_desecrated_mods_get_titles_and_collarbone_rule(pob_dir):
    rows = build(pob_dir)
    charms = rows.modifiers["desecrated:AbyssModBeltAmanamuPrefixCharms"]
    assert charms["kind"] == "desecrated" and charms["origin"] == "Amanamu"
    archon = "desecrated:GenesisTreeBeltArchonUndeathOnOfferingUse"
    assert rows.modifiers[archon]["origin"] == "Altered Collarbone"
    # The Collarbone works on amulets, rings and belts; this mod zeroes amulets and rings
    archon_bases = {s for m, s in rows.links if m == archon}
    assert "base:Golden Obi" in archon_bases
    assert "base:Jade Amulet" not in archon_bases


def test_unique_desecration_pools_link_to_their_unique(pob_dir):
    rows = build(pob_dir)
    key = "desecrated:UniqueHeartSuffixMinionCriticalStrikeChanceIncrease"
    assert rows.modifiers[key]["origin"] == "Heart of the Well"
    assert {s for m, s in rows.links if m == key} == {"unique:Heart of the Well"}
    assert rows.sources["unique:Heart of the Well"]["subtype"] == "Jewel"
    # Pools no current item uses, and disabled mods (all weights zero), are skipped
    assert "desecrated:UniqueWatcherVeiledManaCostEfficiency" not in rows.modifiers
    assert "desecrated:AbyssModBootsUlamanSuffixDisabled" not in rows.modifiers


def test_genesis_craft_without_type_word_uses_its_weight_tag(pob_dir):
    rows = build(pob_dir)
    key = "genesis:GenesisTreeSealsCrafted"
    assert {s for m, s in rows.links if m == key} == {"base:Jade Amulet"}


def test_corrupted_mods(pob_dir):
    rows = build(pob_dir)
    assert "corrupted:CorruptionDisabled" not in rows.modifiers   # all weights zero
    key = "corrupted:CorruptionBeltStrength"
    assert rows.modifiers[key]["kind"] == "corrupted"
    assert ("corrupted:CorruptionBeltStrength", "base:Linen Belt") in rows.links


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


def test_unlinked_genesis_named_mods_stay_genesis(pob_dir):
    rows = build(pob_dir)
    assert rows.modifiers["genesis:GenesisTreeBeltThingCrafted"]["kind"] == "genesis"
    assert "affix:GenesisTreeBeltThingCrafted" not in rows.modifiers
    # The id names the item type, so it links to belts
    assert ("genesis:GenesisTreeBeltThingCrafted", "base:Golden Obi") in rows.links
    assert not any(s == "base:Jade Amulet" for m, s in rows.links if m == "genesis:GenesisTreeBeltThingCrafted")


def test_special_sources_are_labelled_not_called_normal_affixes(pob_dir):
    rows = build(pob_dir)
    assert rows.modifiers["verisium:AlloyThing1"]["kind"] == "verisium"
    assert rows.modifiers["essence:ChanceToAvoidShockEssence2_"]["kind"] == "essence"
    special = rows.modifiers["special:TimeInfluenceIncreasedDuration1"]
    assert (special["kind"], special["origin"]) == ("special", "Chronomancy · Uhtred's Sidereus rune")
    # The rune only goes in boots, so the mod links to boots and nothing else
    assert {s for m, s in rows.links if m == "special:TimeInfluenceIncreasedDuration1"} == {"base:Rough Greaves"}
    assert not any(k.startswith("affix:") and ("Alloy" in k or "Essence" in k or "Influence" in k)
                   for k in rows.modifiers)
