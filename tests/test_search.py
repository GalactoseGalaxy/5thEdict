from edict.search import _like_pattern, _word_patterns


def test_word_patterns_require_each_word():
    assert _word_patterns("+# to Level of all Cold Spell Skills") == [
        "%+#%", "%to%", "%Level%", "%of%", "%all%", "%Cold%", "%Spell%", "%Skills%",
    ]
    assert _word_patterns("minion   level") == ["%minion%", "%level%"]
    assert _word_patterns("   ") == ["%"]


def test_like_pattern_wraps_text():
    assert _like_pattern("minion") == "%minion%"


def test_like_pattern_escapes_wildcards():
    # A user typing % or _ should match those characters, not "anything"
    assert _like_pattern("#% increased") == "%#\\% increased%"
    assert _like_pattern("a_b") == "%a\\_b%"
