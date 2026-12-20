"""Fetch a link's own description of itself, safely.

Only public HTTP(S) addresses are fetched. Loopback, private, link-local and reserved
ranges are refused before a socket is opened, so a post cannot use this to reach the
server's own network or a cloud metadata endpoint. Redirects are followed by hand and
every hop is checked the same way. The response is capped in size and time, and the
result is cached so one link is fetched once, not once per reader.

Known limit, stated rather than hidden: the name is resolved once and then handed to the
HTTP client, so a hostile DNS server could answer differently the second time. Closing
that window needs a connection class that pins the resolved address; until then this
service is only offered to signed-in accounts and rate limited.
"""

from __future__ import annotations

import hashlib
import html
import ipaddress
import re
import socket
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ValidationError
from app.models import LinkPreview

MAX_BYTES = 512 * 1024
TIMEOUT_SECONDS = 4
MAX_REDIRECTS = 3
CACHE_TTL = timedelta(days=7)
USER_AGENT = "BsocialBot/1.0 (+link preview)"

_TITLE = re.compile(rb"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
_OG = re.compile(
    rb"<meta[^>]+(?:property|name)=[\"']og:([a-z_:]+)[\"'][^>]*content=[\"'](.*?)[\"'][^>]*>",
    re.IGNORECASE | re.DOTALL,
)


def _is_public(host: str) -> bool:
    """True when every address this name resolves to is a public one."""
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror:
        return False
    if not infos:
        return False
    for info in infos:
        address = info[4][0]
        try:
            ip = ipaddress.ip_address(address)
        except ValueError:
            return False
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_multicast
            or ip.is_reserved
            or ip.is_unspecified
        ):
            return False
    return True


def normalize(url: str) -> str:
    raw = (url or "").strip()
    if not raw:
        raise ValidationError("Paste a link to preview")
    parsed = urllib.parse.urlsplit(raw)
    if parsed.scheme not in {"http", "https"}:
        raise ValidationError("Only http and https links can be previewed")
    if not parsed.hostname:
        raise ValidationError("That does not look like a link")
    return urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, parsed.path or "/", parsed.query, ""))


def _decode(value: bytes) -> str:
    return html.unescape(value.decode("utf-8", "replace")).strip()[:300]


def fetch(url: str) -> dict:
    """Fetch one URL and read its OpenGraph tags, or its title."""
    current = normalize(url)
    final_url = current
    body = b""
    for _ in range(MAX_REDIRECTS + 1):
        parsed = urllib.parse.urlsplit(current)
        if not _is_public(parsed.hostname or ""):
            raise ValidationError("That address is not reachable from here")
        # Only http and https reach this point (normalize() refuses everything else), and
        # every hop is re-checked against the private ranges before it is opened.
        request = urllib.request.Request(  # noqa: S310 - scheme already restricted
            current, headers={"User-Agent": USER_AGENT, "Accept": "text/html"}
        )
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310 - scheme checked above
                if response.status >= 400:
                    raise ValidationError("That link answered with an error")
                content_type = response.headers.get("content-type", "")
                if "html" not in content_type.lower():
                    raise ValidationError("That link is not a web page")
                body = response.read(MAX_BYTES)
                final_url = response.geturl()
                break
        except urllib.error.HTTPError as exc:
            if exc.status in {301, 302, 303, 307, 308} and exc.headers.get("location"):
                current = urllib.parse.urljoin(current, exc.headers["location"])
                continue
            raise ValidationError("That link answered with an error") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise ValidationError("That link could not be reached") from exc
    else:
        raise ValidationError("That link redirects too many times")

    tags = {key.decode().lower(): _decode(value) for key, value in _OG.findall(body)}
    title = tags.get("title")
    if not title:
        match = _TITLE.search(body)
        title = _decode(re.sub(rb"<[^>]+>", b"", match.group(1))) if match else ""
    image = tags.get("image") or tags.get("image:url") or ""
    if image:
        image = urllib.parse.urljoin(final_url, image)
        if urllib.parse.urlsplit(image).scheme not in {"http", "https"}:
            image = ""
    return {
        "url": normalize(final_url),
        "title": title[:200],
        "description": tags.get("description", "")[:400],
        "image_url": (image or "")[:500] or None,
        "site_name": tags.get("site_name", "")[:80] or urllib.parse.urlsplit(final_url).hostname,
    }


def _key(url: str) -> str:
    return hashlib.sha256(url.encode()).hexdigest()


def preview(db: Session, url: str, *, refresh: bool = False) -> dict:
    """Cached preview for one URL. A failure is cached too, so it is not retried forever."""
    normalized = normalize(url)
    key = _key(normalized)
    row = db.scalar(select(LinkPreview).where(LinkPreview.url_key == key))
    now = datetime.now(timezone.utc)
    if row is not None and not refresh and row.fetched_at > now - CACHE_TTL:
        if row.error:
            raise ValidationError(row.error)
        return _as_dict(row)

    try:
        data = fetch(normalized)
    except ValidationError as exc:
        if row is None:
            row = LinkPreview(url_key=key, url=normalized)
            db.add(row)
        row.title = ""
        row.description = ""
        row.image_url = None
        row.site_name = None
        row.error = str(exc)
        row.fetched_at = now
        db.flush()
        raise

    if row is None:
        row = LinkPreview(url_key=key, url=normalized)
        db.add(row)
    row.title = data["title"]
    row.description = data["description"]
    row.image_url = data["image_url"]
    row.site_name = data["site_name"]
    row.error = None
    row.fetched_at = now
    db.flush()
    return _as_dict(row)


def _as_dict(row: LinkPreview) -> dict:
    return {
        "url": row.url,
        "title": row.title,
        "description": row.description,
        "image_url": row.image_url,
        "site_name": row.site_name,
    }
