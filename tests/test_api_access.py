"""End-to-end check of the share-link gate through the real FastAPI app.

Skipped where FastAPI/httpx aren't installed; runs on your PC and in CI.
No database needed: the connection and the search call are replaced.
"""
import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402

from edict import access, api  # noqa: E402

KEY = "test-share-key"


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(access, "access_key", lambda: KEY)
    monkeypatch.setattr(api.search_module, "item_types", lambda conn: ["Belt", "Ring"])
    api.app.dependency_overrides[api.get_conn] = lambda: None
    yield TestClient(api.app)
    api.app.dependency_overrides.clear()


def test_no_link_no_access(client):
    r = client.get("/item-types")
    assert r.status_code == 403
    assert r.headers["X-Robots-Tag"] == "noindex, nofollow"


def test_link_sets_cookie_and_strips_key(client):
    r = client.get(f"/item-types?key={KEY}", follow_redirects=False)
    assert r.status_code == 303
    assert r.headers["location"] == "/item-types"
    assert access.COOKIE_NAME in r.cookies
    # The client keeps the cookie, so the next request gets through.
    r = client.get("/item-types")
    assert r.status_code == 200
    assert r.json() == ["Belt", "Ring"]


def test_other_query_parameters_survive_the_redirect(client):
    r = client.get(f"/item-types?a=1&key={KEY}&b=2", follow_redirects=False)
    assert r.headers["location"] == "/item-types?a=1&b=2"


def test_health_is_open_and_readable_from_the_wake_up_page(client, monkeypatch):
    class FakeConn:
        def execute(self, sql):
            class R:
                def fetchone(self):
                    return (7000,)
            return R()
    api.app.dependency_overrides[api.get_conn] = lambda: FakeConn()
    r = client.get("/health")
    assert r.status_code == 200
    assert r.headers["Access-Control-Allow-Origin"] == "*"
