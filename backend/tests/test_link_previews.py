"""Link previews: what is fetched, what is refused, and what is remembered."""

from __future__ import annotations

import pytest

from tests.conftest import auth_headers


def _preview(client, account, url: str):
    return client.post("/api/v1/links/preview", json={"url": url}, headers=auth_headers(account["access_token"]))


def test_preview_requires_signing_in(client):
    assert client.post("/api/v1/links/preview", json={"url": "https://example.com"}).status_code == 401


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1:8000/api/v1/health",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.1.2.3/",
        "http://192.168.1.1/",
        "http://[::1]/",
        "file:///etc/passwd",
        "javascript:alert(1)",
    ],
)
def test_private_and_non_web_addresses_are_refused(client, user, url):
    """The service must not become a way to reach the server's own network."""
    response = _preview(client, user, url)
    assert response.status_code == 422, response.text


def test_a_page_is_read_into_a_preview(client, user, monkeypatch):
    from app.services import link_preview

    monkeypatch.setattr(
        link_preview,
        "fetch",
        lambda url: {
            "url": "https://example.com/article",
            "title": "A useful article",
            "description": "What it is about",
            "image_url": "https://example.com/cover.png",
            "site_name": "Example",
        },
    )
    response = _preview(client, user, "https://example.com/article")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["title"] == "A useful article"
    assert body["image_url"] == "https://example.com/cover.png"


def test_the_same_link_is_fetched_once(client, user, monkeypatch):
    from app.services import link_preview

    calls = []

    def fake(url):
        calls.append(url)
        return {
            "url": url,
            "title": "Cached",
            "description": "",
            "image_url": None,
            "site_name": "Example",
        }

    monkeypatch.setattr(link_preview, "fetch", fake)
    assert _preview(client, user, "https://example.com/cached").status_code == 200
    assert _preview(client, user, "https://example.com/cached").status_code == 200
    assert len(calls) == 1


class _Response:
    def __init__(self, body: bytes, url: str):
        self.status = 200
        self.headers = {"content-type": "text/html; charset=utf-8"}
        self._body = body
        self._url = url

    def read(self, _size):
        return self._body

    def geturl(self):
        return self._url

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_open_graph_tags_are_parsed_from_html(monkeypatch):
    from app.services import link_preview

    html = b"""<html><head>
    <meta property="og:title" content="Nile Coffee">
    <meta property="og:description" content="Roasted in Alexandria">
    <meta property="og:image" content="/cover.jpg">
    <meta property="og:site_name" content="Nile Coffee">
    </head></html>"""
    monkeypatch.setattr(link_preview, "_is_public", lambda host: True)
    monkeypatch.setattr(
        link_preview.urllib.request, "urlopen", lambda request, timeout: _Response(html, "https://nile.example.com/menu")
    )
    data = link_preview.fetch("https://nile.example.com/menu")
    assert data["title"] == "Nile Coffee"
    assert data["description"] == "Roasted in Alexandria"
    assert data["image_url"] == "https://nile.example.com/cover.jpg"
    assert data["site_name"] == "Nile Coffee"


def test_a_title_element_is_used_when_there_is_no_open_graph(monkeypatch):
    from app.services import link_preview

    html = b"<html><head><title>Plain &amp; simple</title></head><body>x</body></html>"
    monkeypatch.setattr(link_preview, "_is_public", lambda host: True)
    monkeypatch.setattr(
        link_preview.urllib.request, "urlopen", lambda request, timeout: _Response(html, "https://example.org/")
    )
    assert link_preview.fetch("https://example.org/")["title"] == "Plain & simple"
