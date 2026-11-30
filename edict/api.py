"""The 5thEdict web API.

Run locally:
    uvicorn edict.api:app --reload
Then open http://127.0.0.1:8000 (search page) or http://127.0.0.1:8000/docs (API docs).
"""
from pathlib import Path
from typing import Literal, Optional

from urllib.parse import urlencode

from fastapi import Depends, FastAPI, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse

from . import access
from . import search as search_module
from .db import connect

app = FastAPI(
    title="5thEdict",
    description="Search Path of Exile 2 modifiers and see every way to get them: affixes, "
                "Genesis Tree, desecration, corruption, essences, uniques and passives.",
    version="1.0.0",
)

STATIC = Path(__file__).with_name("static")


@app.middleware("http")
async def share_link_access(request: Request, call_next):
    """Only people with the share link (or its cookie) get in. See access.py."""
    key = access.access_key()
    decision = access.decide(
        request.url.path,
        request.query_params.get("key"),
        request.cookies.get(access.COOKIE_NAME),
        key,
    )
    if decision == access.DENY:
        response = HTMLResponse(access.DENIED_PAGE, status_code=403)
    elif decision == access.GRANT:
        # Same page, minus the key, so it doesn't stay in the address bar.
        rest = [(k, v) for k, v in request.query_params.multi_items() if k != "key"]
        target = request.url.path + (f"?{urlencode(rest)}" if rest else "")
        https = request.headers.get("x-forwarded-proto", request.url.scheme) == "https"
        response = RedirectResponse(target, status_code=303)
        response.set_cookie(access.COOKIE_NAME, access.cookie_token(key),
                            max_age=access.COOKIE_MAX_AGE, httponly=True,
                            samesite="lax", secure=https)
    else:
        response = await call_next(request)
    # Keep search engines out even if the link ends up somewhere public.
    response.headers["X-Robots-Tag"] = "noindex, nofollow"
    if request.url.path == "/health":
        # The GitHub Pages wake-up page polls this from another site.
        response.headers["Access-Control-Allow-Origin"] = "*"
    return response


def get_conn():
    # One connection per request keeps v1 simple; a connection pool is a later upgrade.
    with connect() as conn:
        yield conn


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health(conn=Depends(get_conn)):
    count = conn.execute("SELECT count(*) FROM modifiers").fetchone()[0]
    return {"status": "ok", "modifiers": count}


@app.get("/item-types")
def item_types(conn=Depends(get_conn)) -> list[str]:
    """All item types, for the search page's item type suggestions."""
    return search_module.item_types(conn)


@app.get("/suggest")
def suggest(
    q: str = Query(..., min_length=2, max_length=200),
    limit: int = Query(10, ge=1, le=25),
    conn=Depends(get_conn),
) -> list[str]:
    """Modifier names that contain the text typed so far, for autocomplete."""
    return search_module.suggest(conn, q, limit)


@app.get("/search")
def search(
    q: str = Query(..., min_length=2, max_length=200, description="Modifier text, e.g. 'minion skills'"),
    kind: Optional[Literal["affix", "genesis", "desecrated", "corrupted", "essence",
                           "verisium", "special", "implicit", "unique", "passive"]] = None,
    item_type: Optional[str] = Query(None, max_length=50, description="Only modifiers that appear on this item type, e.g. 'Belt'"),
    min_value: Optional[float] = Query(None, description="Only modifiers whose value can reach at least this much"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    conn=Depends(get_conn),
):
    return search_module.search(conn, q, kind, item_type, min_value, page, page_size)
