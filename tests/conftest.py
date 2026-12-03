"""A tiny fake Path of Building folder, so tests don't need the real game data."""
import json

import pytest

MOD_ITEM = '''-- generated
return {
\t["Strength1"] = { type = "Suffix", affix = "of the Brute", "+(5-8) to Strength", statOrder = { 992 }, level = 1, group = "Strength", weightKey = { "belt", "default", }, weightVal = { 1, 0 }, modTags = { "attribute" }, },
\t["Strength2"] = { type = "Suffix", affix = "of the Wrestler", "+(9-12) to Strength", statOrder = { 992 }, level = 11, group = "Strength", weightKey = { "belt", "default", }, weightVal = { 1, 0 }, modTags = { "attribute" }, },
\t["MinionLevelBelt"] = { type = "Suffix", affix = "of the Taskmaster", "+2 to Level of all Minion Skills", statOrder = { 1 }, level = 64, group = "MinionLevel", weightKey = { "genesis_tree_minion", "default", }, weightVal = { 1, 0 }, modTags = { "minion" }, },
\t["EnergyShieldMixed"] = { type = "Prefix", affix = "Shining", "+(8-14) to maximum Energy Shield", statOrder = { 3 }, level = 1, group = "ES", weightKey = { "genesis_tree_minion", "belt", "default", }, weightVal = { 1, 1, 0 }, modTags = { }, },
\t["GenesisTreeSealsCrafted"] = { type = "Suffix", affix = "of Esh", "Sealed Skills have +1 to maximum Seals", statOrder = { 16 }, level = 1, group = "GS", weightKey = { "default", "amulet", }, weightVal = { 0, 0 }, modTags = { }, },
\t["GenesisTreeBeltThingCrafted"] = { type = "Suffix", affix = "of Unending", "(35-50)% to gain Something", statOrder = { 4 }, level = 1, group = "G", weightKey = { "default", "belt", }, weightVal = { 0, 0 }, modTags = { }, },
\t["AlloyThing1"] = { type = "Prefix", affix = "Verisium", "(30-50)% Surpassing Chance to gain a Thing", statOrder = { 5 }, level = 25, group = "AL", weightKey = { "default", }, weightVal = { 0 }, modTags = { }, },
\t["ChanceToAvoidShockEssence2_"] = { type = "Suffix", affix = "of the Essence", "(35-38)% chance to Avoid being Shocked", statOrder = { 6 }, level = 1, group = "ES", weightKey = { "default", }, weightVal = { 0 }, modTags = { }, },
\t["TimeInfluenceIncreasedDuration1"] = { type = "Suffix", affix = "of Chronomancy", "(15-19)% increased Skill Effect Duration", statOrder = { 7 }, level = 1, group = "TI", weightKey = { "chronomancy", "default", }, weightVal = { 1, 0 }, modTags = { }, },
\t["NoWhere"] = { type = "Prefix", affix = "Nowhere", "+(1-2) to Nothing", statOrder = { 2 }, level = 1, group = "X", weightKey = { "belt", "default", }, weightVal = { 0, 0 }, modTags = { }, },
}
'''

MOD_VEILED = '''-- generated
return {
\t["AbyssModBeltAmanamuPrefixCharms"] = { type = "Prefix", affix = "Amanamu's", "Charms gain (0.1-0.2) charges per Second", statOrder = { 10 }, level = 65, group = "A", weightKey = { "belt", "default", "amanamu_mod", }, weightVal = { 1, 0, 1 }, modTags = { "amanamu_mod" }, },
\t["UniqueHeartSuffixMinionCriticalStrikeChanceIncrease"] = { affix = "", "Minions have (6-12)% increased Critical Hit Chance", statOrder = { 13 }, level = 1, group = "D", weightKey = { "heart_unique_jewel_suffix", "default", }, weightVal = { 1, 0 }, modTags = { "unveiled_mod" }, },
\t["UniqueWatcherVeiledManaCostEfficiency"] = { type = "Suffix", affix = "", "(12-16)% increased Mana Cost Efficiency", statOrder = { 14 }, level = 1, group = "E", weightKey = { "watcher_abyss_suffix", "default", }, weightVal = { 1, 0 }, modTags = { "unveiled_mod" }, },
\t["AbyssModBootsUlamanSuffixDisabled"] = { type = "Suffix", affix = "Ulaman's", "(10-20)% reduced Movement Speed Penalty", statOrder = { 15 }, level = 1, group = "F", weightKey = { "default", }, weightVal = { 0 }, modTags = { }, },
\t["GenesisTreeBeltArchonUndeathOnOfferingUse"] = { type = "Suffix", affix = "of Unending", "(35-50)% to gain Archon of Undeath when you create an Offering", statOrder = { 11 }, level = 1, group = "B", weightKey = { "amulet", "ring", "breach_desecration", "default", }, weightVal = { 0, 0, 1, 0 }, modTags = { "minion" }, },
}
'''

MOD_CORRUPTED = '''-- generated
return {
\t["CorruptionDisabled"] = { type = "Corrupted", affix = "", "(20-30)% increased Weapon Swap Speed", statOrder = { 17 }, level = 1, group = "CD", weightKey = { "default", }, weightVal = { 0 }, modTags = { }, },
\t["CorruptionBeltStrength"] = { type = "Corrupted", affix = "", "+(5-10) to Strength", statOrder = { 12 }, level = 1, group = "C", weightKey = { "belt", "default", }, weightVal = { 1, 0 }, modTags = { }, },
}
'''

AMULET = '''-- generated
return function(itemBases)

itemBases["Jade Amulet"] = {
\ttype = "Amulet",
\ttags = { amulet = true, default = true, },
\timplicit = "+(10-15) to Dexterity",
\treq = { },
}
'''

BELT = '''-- generated
return function(itemBases)

itemBases["Golden Obi"] = {
\ttype = "Belt",
\ttags = { belt = true, default = true, genesis_tree_minion = true, },
\timplicit = "(20-30)% increased Rarity of Items found\\nHas (1-3) Charm Slot",
\treq = { },
}
itemBases["Linen Belt"] = {
\ttype = "Belt",
\ttags = { belt = true, default = true, },
\timplicit = "Has (1-3) Charm Slot",
\treq = { },
}
itemBases["Variant Belt"] = {
\ttype = "Belt",
\ttags = { belt = true, },
\timplicit = "{variant:1}Grants Skill: Level (1-20) Arctic Armour\\n{variant:2}Grants Skill: Level (1-20) Herald of Ash",
\treq = { },
}
'''

UNIQUE_BELT = '''-- Item data
return {
[[
Byrnabas
Wide Belt
Variant: Pre 0.1.1
Variant: Current
Implicits: 1
Has (1-3) Charm Slot
+(40-60) to maximum Mana
{variant:1}+(20-30)% to Lightning Resistance
{variant:2}+(30-40)% to Lightning Resistance
Cannot be Shocked
]],[[
Shifting Cord
Variant: Old
Variant: Current
Source: Drops somewhere
{variant:1}Linen Belt
{variant:2}Golden Obi
Implicits: 0
{variant:1}+(5-8) to Strength
{variant:2}+(9-12) to Strength
]],
}
'''

TREE = {
    "nodes": {
        "1": {"name": "Strength", "stats": ["+8 to Strength"]},
        "2": {"name": "Strength", "stats": ["+8 to Strength"]},
        "3": {"name": "Raw Power", "isNotable": True, "stats": ["+(10-15) to Strength", "5% increased Life"]},
        "4": {"name": "Ascendancy start", "isAscendancyStart": True, "stats": ["ignored"]},
        "5": {"name": "Empty", "stats": []},
    }
}


BOOTS = '''-- generated
return function(itemBases)

itemBases["Rough Greaves"] = {
\ttype = "Boots",
\ttags = { boots = true, default = true, },
\treq = { },
}
'''


@pytest.fixture
def pob_dir(tmp_path):
    data = tmp_path / "Data"
    (data / "Bases").mkdir(parents=True)
    (data / "Uniques").mkdir()
    (tmp_path / "Tree").mkdir()
    (data / "ModItem.lua").write_text(MOD_ITEM, encoding="utf-8")
    (data / "ModVeiled.lua").write_text(MOD_VEILED, encoding="utf-8")
    (data / "ModCorrupted.lua").write_text(MOD_CORRUPTED, encoding="utf-8")
    (data / "Bases" / "belt.lua").write_text(BELT, encoding="utf-8")
    (data / "Bases" / "amulet.lua").write_text(AMULET, encoding="utf-8")
    (data / "Bases" / "boots.lua").write_text(BOOTS, encoding="utf-8")
    (data / "Uniques" / "belt.lua").write_text(UNIQUE_BELT, encoding="utf-8")
    (tmp_path / "Tree" / "tree.json").write_text(json.dumps(TREE), encoding="utf-8")
    return tmp_path
