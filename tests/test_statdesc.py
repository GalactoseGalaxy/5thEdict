import pytest

from edict.statdesc import StatTranslator, condition_matches, format_range

CSD = '''no_description level

description
\t1 minion_skill_gem_level_+
\t1
\t\t# "{0:+d} to Level of all [Minion|Minion] Skills"
\tlang "Japanese"
\t1
\t\t# "ignored {0}"

description
\t1 base_fire_damage_resistance_%
\t1
\t\t# "{0:+d}% to [Resistances|Fire Resistance]"

description
\t1 attack_speed_+%
\t2
\t\t1|# "{0}% increased Attack Speed"
\t\t#|-1 "{0}% reduced Attack Speed" negate 1

description
\t2 local_minimum_added_physical_damage local_maximum_added_physical_damage
\t1
\t\t# # "Adds {0} to {1} [Physical] Damage"

description
\t1 mana_regeneration_rate_per_minute
\t1
\t\t# "Regenerate {0} Mana per second" per_minute_to_per_second 1

description
\t1 prefix_allowed
\t1
\t\t# "{0:+d} Prefix Modifier allowed"

description
\t1 debug_stat
\t1
\t\t# "Debug value@{0}"
'''

PASSIVE_CSD = '''include "Data/StatDescriptions/stat_descriptions.csd"

description
\t1 attack_speed_+%
\t1
\t\t# "{0}% faster attacks (passive wording)"
'''


@pytest.fixture
def translator(tmp_path):
    path = tmp_path / "stat_descriptions.csd"
    path.write_text(CSD, encoding="utf-16")   # the game's files are UTF-16
    return StatTranslator(path)


def test_conditions():
    assert condition_matches("#", -5)
    assert condition_matches("1|#", 3) and not condition_matches("1|#", 0)
    assert condition_matches("#|-1", -2) and not condition_matches("#|-1", 0)
    assert condition_matches("!0", 2) and not condition_matches("!0", 0)
    assert condition_matches("5", 5) and not condition_matches("5", 4)


def test_format_range():
    assert format_range(5, 8, "+d") == "+(5-8)"
    assert format_range(2, 2, "+d") == "+2"
    assert format_range(-10, -5, "+d") == "-(5-10)"
    assert format_range(1.5, 1.5) == "1.5"


def test_signed_value_and_markup(translator):
    assert translator.translate([("minion_skill_gem_level_+", 1, 2)]) == (
        ["+(1-2) to Level of all Minion Skills"], [])
    assert translator.translate([("base_fire_damage_resistance_%", 30, 35)])[0] == [
        "+(30-35)% to Fire Resistance"]


def test_picks_variant_by_sign_and_applies_negate(translator):
    assert translator.translate([("attack_speed_+%", 5, 10)])[0] == ["(5-10)% increased Attack Speed"]
    assert translator.translate([("attack_speed_+%", -10, -5)])[0] == ["(5-10)% reduced Attack Speed"]


def test_two_stat_description(translator):
    lines, _ = translator.translate([
        ("local_minimum_added_physical_damage", 3, 5),
        ("local_maximum_added_physical_damage", 8, 12),
    ])
    assert lines == ["Adds (3-5) to (8-12) Physical Damage"]


def test_value_handler(translator):
    assert translator.translate([("mana_regeneration_rate_per_minute", 120, 120)])[0] == [
        "Regenerate 2 Mana per second"]


def test_zero_values_hidden_and_order_follows_file(translator):
    lines, _ = translator.translate([
        ("prefix_allowed", 0, 0),                      # hidden: value 0
        ("base_fire_damage_resistance_%", 10, 10),     # later in file
        ("minion_skill_gem_level_+", 1, 1),            # earlier in file
    ])
    assert lines == ["+1 to Level of all Minion Skills", "+10% to Fire Resistance"]


def test_unknown_and_debug_stats(translator):
    lines, missing = translator.translate([("no_such_stat", 1, 1), ("debug_stat", 3, 3)])
    assert lines == []
    assert "no_such_stat" in missing


def test_include_and_override(tmp_path):
    (tmp_path / "stat_descriptions.csd").write_text(CSD, encoding="utf-16")
    passive = tmp_path / "passive_skill_stat_descriptions.csd"
    passive.write_text(PASSIVE_CSD, encoding="utf-16")
    t = StatTranslator(passive)
    # Included file supplies this one...
    assert t.translate([("minion_skill_gem_level_+", 1, 1)])[0] == ["+1 to Level of all Minion Skills"]
    # ...and the including file's own description wins over the included one.
    assert t.translate([("attack_speed_+%", 5, 5)])[0] == ["5% faster attacks (passive wording)"]
