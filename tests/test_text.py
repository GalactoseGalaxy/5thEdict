from edict.text import first_range, strip_markup, template


def test_template_replaces_ranges_and_numbers():
    assert template("+(5-8) to Strength") == "+# to Strength"
    assert template("+2 to Level of all Minion Skills") == "+# to Level of all Minion Skills"
    assert template("Adds (1-2) to (3-4) Physical Damage") == "Adds # to # Physical Damage"


def test_template_handles_negative_and_decimal_values():
    assert template("(-10--5)% to Fire Resistance") == "#% to Fire Resistance"
    assert template("Regenerate 1.5% of maximum Life per second") == "Regenerate #% of maximum Life per second"


def test_first_range():
    assert first_range("+(5-8) to Strength") == (5, 8)
    assert first_range("+2 Charm Slots") == (2, 2)
    assert first_range("(-10--5)% to Fire Resistance") == (-10, -5)
    assert first_range("Cannot be Shocked") == (None, None)


def test_strip_markup():
    assert strip_markup("{variant:1,2}+(20-30)% to Lightning Resistance") == (
        "+(20-30)% to Lightning Resistance", {1, 2})
    assert strip_markup("{tags:life}+(50-100) to maximum Life") == ("+(50-100) to maximum Life", None)
    assert strip_markup("Cannot be Shocked") == ("Cannot be Shocked", None)
