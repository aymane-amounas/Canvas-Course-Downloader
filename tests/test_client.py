import pytest
from conftest import FakeResponse

from canvas_downloader import client as client_mod
from canvas_downloader.client import CanvasClient, host_is_public
from canvas_downloader.utils import CanvasError

BASE = "https://school.instructure.com"


def make_client() -> CanvasClient:
    return CanvasClient(BASE, "tok", timeout=5, retries=3)


def test_rejects_non_http_base_url():
    with pytest.raises(ValueError):
        CanvasClient("ftp://x", "tok", 5, 1)


def test_request_refuses_foreign_host():
    c = make_client()
    with pytest.raises(CanvasError):
        c.request("GET", "https://evil.example.com/api/v1/courses")


def test_pagination_follows_link_header():
    c = make_client()
    page1 = FakeResponse(
        json_data=[{"id": 1}, {"id": 2}],
        links={"next": {"url": f"{c.api}/courses?page=2"}},
    )
    page2 = FakeResponse(json_data=[{"id": 3}], links={})
    responses = iter([page1, page2])
    c.session.request = lambda *a, **k: next(responses)

    result = c.pages(f"{c.api}/courses")
    assert [r["id"] for r in result] == [1, 2, 3]


def test_pagination_rejects_non_list():
    c = make_client()
    c.session.request = lambda *a, **k: FakeResponse(json_data={"not": "a list"})
    with pytest.raises(CanvasError):
        c.pages(f"{c.api}/courses")


def test_retry_on_429_then_success(monkeypatch):
    monkeypatch.setattr(client_mod.time, "sleep", lambda *_: None)
    c = make_client()
    responses = iter([
        FakeResponse(status_code=429, headers={"Retry-After": "1"}),
        FakeResponse(status_code=200, json_data={"ok": True}),
    ])
    c.session.request = lambda *a, **k: next(responses)

    assert c.json(f"{c.api}/courses/1") == {"ok": True}


def test_retry_after_is_capped(monkeypatch):
    delays = []
    monkeypatch.setattr(client_mod.time, "sleep", delays.append)
    c = make_client()
    responses = iter([
        FakeResponse(status_code=503, headers={"Retry-After": "300"}),
        FakeResponse(status_code=200, json_data={"ok": True}),
    ])
    c.session.request = lambda *a, **k: next(responses)

    assert c.json(f"{c.api}/courses/1") == {"ok": True}
    assert delays == [30]


def test_json_raises_on_invalid_body():
    c = make_client()
    c.session.request = lambda *a, **k: FakeResponse(json_data=ValueError("bad json"))
    with pytest.raises(CanvasError):
        c.json(f"{c.api}/courses/1")


def test_download_on_host_uses_authenticated_session():
    c = make_client()
    captured: dict = {}
    c.session.get = lambda url, **kwargs: captured.update(url=url) or FakeResponse()
    c.download(f"{BASE}/files/1/download")
    assert captured["url"].startswith(BASE)
    # The session (and only the session) carries the bearer token.
    assert c.session.headers["Authorization"] == "Bearer tok"


def test_download_off_host_never_sends_token(monkeypatch):
    # Third-party media linked from course HTML must not receive the Canvas token.
    c = make_client()
    captured: dict = {}

    def fake_get(url, **kwargs):
        captured["url"] = url
        captured["headers"] = kwargs.get("headers", {})
        return FakeResponse()

    monkeypatch.setattr(client_mod.requests, "get", fake_get)
    c.download("https://cdn.thirdparty.example/video.mp4")
    assert captured["url"] == "https://cdn.thirdparty.example/video.mp4"
    assert "Authorization" not in captured["headers"]


def test_download_rejects_non_http_scheme():
    c = make_client()
    with pytest.raises(CanvasError):
        c.download("file:///etc/passwd")


def test_host_is_public_blocks_internal_addresses():
    assert host_is_public("127.0.0.1") is False
    assert host_is_public("169.254.169.254") is False  # cloud metadata endpoint
    assert host_is_public("10.0.0.5") is False
    assert host_is_public("::1") is False
    assert host_is_public("") is False


def test_download_refuses_off_host_private_address():
    # An attacker-authored embed pointing at an internal address must not be fetched.
    c = make_client()
    for url in (
        "http://127.0.0.1/video.mp4",
        "http://169.254.169.254/latest/meta-data/video.mp4",
        "http://10.1.2.3/x.mp4",
    ):
        with pytest.raises(CanvasError):
            c.download(url)
