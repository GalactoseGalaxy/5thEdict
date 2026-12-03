"""The game-file loader, on a tiny fake export folder."""
import json

import pytest

from edict.gamedata import GameData, build_from_game

STAT_CSD = '''description
\t1 minion_skill_gem_level_+
\t1
\t\t# "{0:+d} to Level of all [Minion|Minion] Skills"

description
\t1 base_maximum_life
\t1
\t\t# "{0:+d} to maximum Life"

description
\t1 item_found_rarity_+%
\t1
\t\t# "{0}% increased Rarity of Items found"
'''

PASSIVE_CSD = 'include "Data/StatDescriptions/stat_descriptions.csd"\n'

IT_FILES = {
    "item.it": 'version 3\nextends "nothing"\n\nBase\n{\n\ttag = "default"\n}\n',
    "equipment.it": 'version 3\nextends "Metadata/Items/Item"\n',
    "belts/abstractbelt.it": 'version 3\nabstract\nextends "Metadata/Items/Equipment"\n\nBase\n{\n\ttag = "belt"\n}\n',
    "amulets/abstractamulet.it": 'version 3\nabstract\nextends "Metadata/Items/Equipment"\n\nBase\n{\n\ttag = "amulet"\n}\n',
}


def ref(table, ident):
    return {"TableName": table, "Id": ident}


def refs(table, ids):
    return {"TableName": table, "Ids": ids}


def mod(mod_id, domain, gen, stat, low, high, tags, values, name=""):
    return {
        "Id": mod_id, "Domain": ref("ModDomains", domain), "GenerationType": ref("ModGenerationType", gen),
        "Name": name, "Level": 1, "ModType": ref("ModType", mod_id),
        "Stat1": ref("Stats", stat), "Stat1Value": [low, high],
        "SpawnWeight_Tags": refs("Tags", tags), "SpawnWeight_Values": values,
    }


MODS = [
    mod("MinionLevelAmulet", "ITEM", "SUFFIX", "minion_skill_gem_level_+", 1, 2, ["amulet", "default"], [1, 0], "of the Taskmaster"),
    mod("MinionLevelBelt", "ITEM", "SUFFIX", "minion_skill_gem_level_+", 1, 2, ["ring", "genesis_tree_minion", "default"], [0, 1, 0]),
    mod("AmanamuLife", "UNVEILED", "PREFIX", "base_maximum_life", 30, 40, ["belt", "default", "amanamu_mod"], [1, 0, 1], "Amanamu's"),
    mod("AbyssMapThing", "UNVEILED", "PREFIX", "base_maximum_life", 1, 1, ["map", "default"], [1, 0]),
    mod("CorruptionLife", "ITEM", "CORRUPTED", "base_maximum_life", 5, 10, ["belt", "default"], [1, 0]),
    mod("ObiImplicit", "ITEM", "UNIQUE", "item_found_rarity_+%", 20, 30, [], []),
    mod("EssenceBeltLife", "ITEM", "SUFFIX", "base_maximum_life", 40, 50, ["default"], [0], "of the Essence"),
    mod("AlloyAmuletLife", "ITEM", "PREFIX", "base_maximum_life", 10, 20, ["default"], [0], "Verisium"),
    mod("EssenceStrengthOutcome", "ITEM", "SUFFIX", "base_maximum_life", 7, 10, ["default"], [0], "of the Essence"),
    mod("OldEssenceThing", "ITEM", "SUFFIX", "base_maximum_life", 1, 2, ["default"], [0], "of the Essence"),
]

BASES = [
    {"Id": "Metadata/Items/Belts/BeltDemigods1", "Name": "Golden Obi", "ItemClass": ref("ItemClasses", "Belt"),
     "InheritsFrom": "Metadata/Items/Belts/AbstractBelt", "Tags": refs("Tags", ["demigods"]),
     "Implicit_Mods": refs("Mods", ["ObiImplicit"])},
    {"Id": "Metadata/Items/Amulets/Amulet1", "Name": "Jade Amulet", "ItemClass": ref("ItemClasses", "Amulet"),
     "InheritsFrom": "Metadata/Items/Amulets/AbstractAmulet", "Tags": [], "Implicit_Mods": []},
    {"Id": "Metadata/Items/Currency/Orb", "Name": "Chaos Orb", "ItemClass": ref("ItemClasses", "StackableCurrency"),
     "InheritsFrom": "", "Tags": [], "Implicit_Mods": []},
    {"Id": "Metadata/Items/Currency/GreaterEssenceBody", "Name": "Greater Essence of the Body",
     "ItemClass": ref("ItemClasses", "StackableCurrency"), "InheritsFrom": "", "Tags": [], "Implicit_Mods": []},
    {"Id": "Metadata/Items/Currency/EssenceMind", "Name": "Essence of the Mind",
     "ItemClass": ref("ItemClasses", "StackableCurrency"), "InheritsFrom": "", "Tags": [], "Implicit_Mods": []},
    {"Id": "Metadata/Items/Currency/PerfectEssenceAttribute", "Name": "Perfect Essence of the Infinite",
     "ItemClass": ref("ItemClasses", "StackableCurrency"), "InheritsFrom": "", "Tags": [], "Implicit_Mods": []},
    {"Id": "Metadata/Items/Currency/AdaptiveAlloy", "Name": "Adaptive Alloy",
     "ItemClass": ref("ItemClasses", "StackableCurrency"), "InheritsFrom": "", "Tags": [], "Implicit_Mods": []},
]

ESSENCE_CATEGORIES = [
    {"Id": "Belt", "ItemClasses": refs("ItemClasses", ["Belt"])},
    {"Id": "Amulet", "ItemClasses": refs("ItemClasses", ["Amulet"])},
    {"Id": "AllEquipment", "ItemClasses": refs("ItemClasses", ["Belt", "Amulet"])},
]


def essence_row(item_id, category, mod_id=None, outcomes=()):
    return {"Essence": {"TableName": "Essences", "Id": ref("BaseItemTypes", item_id)},
            "TargetItemCategory": ref("EssenceTargetItemCategories", category),
            "Mod": ref("Mods", mod_id) if mod_id else None, "DisplayMod": None,
            "OutcomeMods": refs("Mods", list(outcomes)) if outcomes else []}


ESSENCE_MODS = [
    essence_row("Metadata/Items/Currency/GreaterEssenceBody", "Belt", "EssenceBeltLife"),
    essence_row("Metadata/Items/Currency/AdaptiveAlloy", "Amulet", "AlloyAmuletLife"),
    # An "outcome" essence: the mod it gives depends on the base, so spawn weights decide
    essence_row("Metadata/Items/Currency/EssenceMind", "AllEquipment", outcomes=["MinionLevelAmulet"]),
    # Outcome mods with no spawn weights anywhere are random picks, not base-dependent
    essence_row("Metadata/Items/Currency/PerfectEssenceAttribute", "Amulet", outcomes=["EssenceStrengthOutcome"]),
]

PASSIVE_SKILLS = [
    {"Id": "minion_notable", "Ascendancy": None},
    {"Id": "lich_node", "Ascendancy": ref("Ascendancy", "Witch3")},
    {"Id": "oracle_node", "Ascendancy": None, "VisibleForAscendancy": ref("Ascendancy", "Druid1")},
]

TREE = {"passive_info": {
    "100": {"passive_id": "minion_notable", "name": "Lord of the Dead", "is_notable": True,
            "stats": {"minion_skill_gem_level_+": 1}},
    "200": {"passive_id": "lich_node", "name": "Lich Power", "stats": {"base_maximum_life": 20}},
    "400": {"passive_id": "oracle_node", "name": "Hidden Forms", "is_notable": True,
            "stats": {"base_maximum_life": 10}},
    "300": {"passive_id": "start", "name": "Start", "is_ascendancy_starting_node": True, "stats": {}},
}}


@pytest.fixture
def game_dir(tmp_path):
    tables = tmp_path / "tables" / "data" / "balance"
    tables.mkdir(parents=True)
    for name, data in [("mods", MODS), ("baseitemtypes", BASES), ("passiveskills", PASSIVE_SKILLS),
                       ("ascendancy", [{"Id": "Witch3", "Name": "Lich"}, {"Id": "Druid1", "Name": "Oracle"}]),
                       ("essencemods", ESSENCE_MODS), ("essencetargetitemcategories", ESSENCE_CATEGORIES)]:
        (tables / f"{name}.datc64.json").write_text(json.dumps(data), encoding="utf-8")
    desc = tmp_path / "statdescriptions" / "data" / "statdescriptions"
    desc.mkdir(parents=True)
    (desc / "stat_descriptions.csd").write_text(STAT_CSD, encoding="utf-16")
    (desc / "passive_skill_stat_descriptions.csd").write_text(PASSIVE_CSD, encoding="utf-16")
    items = tmp_path / "items" / "metadata" / "items"
    for rel, text in IT_FILES.items():
        (items / rel).parent.mkdir(parents=True, exist_ok=True)
        (items / rel).write_text(text, encoding="utf-16")
    trees = tmp_path / "trees" / "metadata"
    trees.mkdir(parents=True)
    (trees / "passiveskillgraph.json").write_text(json.dumps(TREE), encoding="utf-8")
    return tmp_path


def test_inherited_tags(game_dir):
    game = GameData(game_dir)
    assert game.inherited_tags("Metadata/Items/Belts/AbstractBelt") == {"belt", "default"}


def test_bases_and_implicits(game_dir):
    rows = build_from_game(game_dir)
    assert rows.sources["base:Golden Obi"]["subtype"] == "Belt"
    assert "base:Chaos Orb" not in rows.sources  # not equipment
    assert ("implicit:(20-30)% increased Rarity of Items found", "base:Golden Obi") in rows.links


def test_affix_genesis_desecrated_corrupted(game_dir):
    rows = build_from_game(game_dir)
    assert ("affix:MinionLevelAmulet", "base:Jade Amulet") in rows.links
    # Genesis tags are added to belts (and rings), so the belt mod is Genesis
    assert ("genesis:MinionLevelBelt:Minion", "base:Golden Obi") in rows.links
    assert rows.modifiers["desecrated:AmanamuLife"]["origin"] == "Amanamu"
    assert ("desecrated:AmanamuLife", "base:Golden Obi") in rows.links
    assert "desecrated:AbyssMapThing" not in rows.modifiers  # map mod, not an item mod
    assert ("corrupted:CorruptionLife", "base:Golden Obi") in rows.links
    assert rows.modifiers["affix:MinionLevelAmulet"]["text"] == "+(1-2) to Level of all Minion Skills"


def test_passives_with_ascendancy_names(game_dir):
    rows = build_from_game(game_dir)
    assert rows.sources["passive:100"]["subtype"] == "Notable"
    assert rows.sources["passive:200"]["subtype"] == "Witch ascendancy · Lich"
    # Main-tree node only Oracle can see and allocate
    assert rows.sources["passive:400"]["subtype"] == "Notable · Oracle (Druid) only"
    assert "passive:300" not in rows.sources
    assert ("passive:+1 to Level of all Minion Skills", "passive:100") in rows.links


def test_essences_and_alloys_link_to_their_item_types(game_dir):
    rows = build_from_game(game_dir)
    body = rows.modifiers["essence:EssenceBeltLife:Essence of the Body"]   # tier word dropped
    assert (body["kind"], body["origin"]) == ("essence", "Essence of the Body")
    assert ("essence:EssenceBeltLife:Essence of the Body", "base:Golden Obi") in rows.links
    assert "essence:EssenceBeltLife" not in rows.modifiers          # placeholder replaced
    alloy = rows.modifiers["verisium:AlloyAmuletLife:Adaptive Alloy"]
    assert alloy["kind"] == "verisium"
    assert ("verisium:AlloyAmuletLife:Adaptive Alloy", "base:Jade Amulet") in rows.links


def test_outcome_essence_mods_respect_spawn_weights(game_dir):
    rows = build_from_game(game_dir)
    key = "essence:MinionLevelAmulet:Essence of the Mind"
    targets = {s for m, s in rows.links if m == key}
    assert targets == {"base:Jade Amulet"}   # the mod can't roll on belts, so no belt link


def test_unweighted_outcome_essence_mods_link_to_every_target(game_dir):
    rows = build_from_game(game_dir)
    key = "essence:EssenceStrengthOutcome:Essence of the Infinite"
    assert {s for m, s in rows.links if m == key} == {"base:Jade Amulet"}


def test_unused_essence_mods_are_dropped(game_dir):
    rows = build_from_game(game_dir)
    assert not any("OldEssenceThing" in k for k in rows.modifiers)


def test_class_and_ascendancy_variants_from_pob_tree(game_dir, tmp_path):
    pob = tmp_path / "pob"
    (pob / "Tree").mkdir(parents=True)
    (pob / "Tree" / "tree.json").write_text(json.dumps({"nodes": {
        # Shared start node: Witches get a different version
        "100": {"name": "Lord of the Dead", "options": {"Witch": {
            "id": 101, "name": "Spell and Minion Damage", "stats": ["Minions deal 8% increased Damage"]}}},
        # Lich node that Abyssal Lich can also take unchanged
        "200": {"name": "Lich Power", "options": {"Abyssal Lich": {"ascendancyName": "Abyssal Lich"}}},
        # Attribute choice lists are not variants
        "400": {"name": "Hidden Forms", "options": [{"id": 1, "name": "Strength", "stats": ["+5 to Strength"]}]},
    }}), encoding="utf-8")
    rows = build_from_game(game_dir, pob)
    assert rows.sources["passive:100"]["subtype"] == "Notable · not Witch"
    assert rows.sources["passive:101"]["subtype"] == "Notable · Witch only"
    assert ("passive:Minions deal 8% increased Damage", "passive:101") in rows.links
    assert rows.sources["passive:200"]["subtype"] == "Witch ascendancy · Lich / Abyssal Lich"
    assert rows.sources["passive:400"]["subtype"] == "Notable · Oracle (Druid) only"
