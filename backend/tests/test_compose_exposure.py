"""What the compose file publishes to the network, and how it is bound.

A laptop install must not be reachable from the local network unless its owner asked
for it, so the web port binds to loopback by default and `WEB_BIND` is the explicit
opt-in. The override is a plain environment variable, so a deliberate bind is never
rewritten behind the user's back: whatever `WEB_BIND` says is what Docker gets.

The compose file is read as text on purpose: PyYAML is not a declared dependency, and
CI must not depend on something the project does not install.
"""

from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
COMPOSE = REPO / "docker-compose.yml"
ENV_EXAMPLE = REPO / ".env.example"


def _web_ports(text: str) -> list[str]:
    web = text.split("\n  web:\n", 1)[1]
    block = web.split("ports:", 1)[1].split("depends_on:", 1)[0]
    return [item.strip().strip('"') for item in re.findall(r"-\s*(.+)", block)]


def test_web_port_binds_to_loopback_by_default():
    ports = _web_ports(COMPOSE.read_text())
    assert ports == ["${WEB_BIND:-127.0.0.1}:${WEB_PORT:-8080}:80"], ports


def test_web_bind_is_an_override_not_a_hardcoded_address():
    # Anything other than an env-var prefix would stop a user from choosing the bind.
    published = _web_ports(COMPOSE.read_text())[0]
    assert published.startswith("${WEB_BIND:-"), published


def test_only_the_web_service_publishes_a_port():
    text = COMPOSE.read_text()
    assert text.count("ports:") == 1, "db and api must stay inside the compose network"


def test_env_example_documents_the_bind_and_the_port():
    text = ENV_EXAMPLE.read_text()
    assert "WEB_BIND=127.0.0.1" in text
    assert "WEB_PORT=8080" in text


# --------------------------------------------------------------- port and origins
def test_compose_keeps_the_default_origin_on_the_default_port():
    """WEB_PORT and PUBLIC_BASE_URL must agree out of the box, or links point nowhere."""
    text = COMPOSE.read_text()
    assert "${PUBLIC_BASE_URL:-http://localhost:8080}" in text
    assert "${CORS_ORIGINS:-http://localhost:8080}" in text
    assert "${WEB_PORT:-8080}" in text


def test_the_guides_explain_a_taken_port_and_the_origin_that_goes_with_it():
    """Changing WEB_PORT without the origin is a silent trap, so both guides say so."""
    for name in ("LOCAL-UBUNTU.md", "تنزيل و تسطيب السيستم علي سيرفر اخر محلي.md"):
        guide = (REPO / "docs" / name).read_text()
        assert "already in use" in guide or "مشغول" in guide, name
        assert "PUBLIC_BASE_URL" in guide and "CORS_ORIGINS" in guide, name
