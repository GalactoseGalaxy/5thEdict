from edict.access import ALLOW, DENY, GRANT, cookie_token, decide

KEY = "k7Qm2xV9pL"


def test_open_when_no_key_configured():
    assert decide("/", None, None, None) == ALLOW
    assert decide("/search", None, None, "") == ALLOW


def test_health_is_always_open():
    assert decide("/health", None, None, KEY) == ALLOW


def test_right_key_in_link_grants():
    assert decide("/", KEY, None, KEY) == GRANT


def test_wrong_or_missing_key_is_denied():
    assert decide("/", None, None, KEY) == DENY
    assert decide("/", "guess", None, KEY) == DENY
    assert decide("/search", None, "not-the-token", KEY) == DENY


def test_cookie_lets_you_back_in():
    assert decide("/search", None, cookie_token(KEY), KEY) == ALLOW


def test_changing_the_key_cuts_off_old_cookies():
    old_cookie = cookie_token(KEY)
    assert decide("/", None, old_cookie, "new-key-123") == DENY


def test_cookie_never_contains_the_key():
    assert KEY not in cookie_token(KEY)
