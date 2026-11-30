"""Share-link access: anyone with the link gets in, nobody else does.

Set ACCESS_KEY (environment or .env) and share a link like
    https://your-site/?key=<ACCESS_KEY>
The first visit with the right key sets a cookie and redirects to the same
page without the key, so the key doesn't linger in the address bar. Change
ACCESS_KEY to cut off everyone holding an old link (their cookies stop
matching too). With no ACCESS_KEY set, the site is open, which is handy
for local development.

The decision logic is plain functions so it can be tested without a server.
"""
import hashlib
import hmac

from .config import setting

COOKIE_NAME = "edict_access"
COOKIE_MAX_AGE = 60 * 60 * 24 * 90      # 90 days
OPEN_PATHS = {"/health"}                # the host's health checks must reach this

ALLOW, GRANT, DENY = "allow", "grant", "deny"


def access_key():
    return setting("ACCESS_KEY")


def cookie_token(key: str) -> str:
    """What the cookie stores: derived from the key, never the key itself."""
    return hmac.new(key.encode(), b"5thedict-access-cookie", hashlib.sha256).hexdigest()


def decide(path: str, query_key, cookie, key) -> str:
    """ALLOW: let the request through. GRANT: right key in the link, so set the
    cookie and redirect. DENY: show the access-denied page."""
    if not key or path in OPEN_PATHS:
        return ALLOW
    if query_key is not None and hmac.compare_digest(str(query_key), key):
        return GRANT
    if cookie and hmac.compare_digest(cookie, cookie_token(key)):
        return ALLOW
    return DENY


DENIED_PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="robots" content="noindex, nofollow">
<title>5thEdict</title>
<style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#121110;color:#e8e2d8;
font:16px/1.5 system-ui,sans-serif}main{text-align:center;padding:24px}h1{color:#c8a45c;font-size:22px}
p{color:#9a9186}</style></head>
<body><main><h1>5thEdict</h1><p>This site is private. Ask the owner for a share link.</p></main></body></html>"""
