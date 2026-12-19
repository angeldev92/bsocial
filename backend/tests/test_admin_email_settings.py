"""Mail settings from the dashboard: stored encrypted, never echoed, and really used.

The delivery tests speak to a socket-level SMTP server written here, not to a mock: what
matters is that the product opens a connection, authenticates with the stored password and
hands over a message the server accepts.
"""

from __future__ import annotations

import base64
import socket
import threading

import pytest
from sqlalchemy import select

from tests.conftest import USER_AGENT, auth_headers, make_admin, register_user


class FakeSMTPServer:
    """A tiny SMTP server: enough of the protocol to accept one message and record it."""

    def __init__(self) -> None:
        self._socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._socket.bind(("127.0.0.1", 0))
        self._socket.listen(5)
        self.port: int = self._socket.getsockname()[1]
        self.messages: list[str] = []
        self.logins: list[tuple[str, str]] = []
        self.recipients: list[str] = []
        self._stopped = threading.Event()
        self._thread = threading.Thread(target=self._accept_loop, daemon=True)
        self._thread.start()

    def close(self) -> None:
        self._stopped.set()
        try:
            self._socket.close()
        except OSError:
            pass
        self._thread.join(timeout=2)

    def _accept_loop(self) -> None:
        while not self._stopped.is_set():
            try:
                connection, _ = self._socket.accept()
            except OSError:
                return
            threading.Thread(target=self._handle, args=(connection,), daemon=True).start()

    def _handle(self, connection: socket.socket) -> None:
        connection.settimeout(10)
        stream = connection.makefile("rwb", buffering=0)

        def send(line: str) -> None:
            stream.write((line + "\r\n").encode())

        send("220 fake ESMTP ready")
        collecting = False
        buffer: list[str] = []
        try:
            while True:
                raw = stream.readline()
                if not raw:
                    return
                line = raw.decode("utf-8", "replace").rstrip("\r\n")
                if collecting:
                    if line == ".":
                        collecting = False
                        self.messages.append("\n".join(buffer))
                        buffer = []
                        send("250 2.0.0 queued")
                    else:
                        buffer.append(line)
                    continue
                upper = line.upper()
                if upper.startswith(("EHLO", "HELO")):
                    stream.write(b"250-fake\r\n250-AUTH PLAIN LOGIN\r\n250 HELP\r\n")
                elif upper.startswith("AUTH PLAIN"):
                    parts = line.split()
                    if len(parts) > 2:
                        fields = base64.b64decode(parts[2]).decode().split("\x00")
                        self.logins.append((fields[-2], fields[-1]))
                    send("235 2.7.0 authenticated")
                elif upper.startswith("AUTH LOGIN"):
                    send("334 VXNlcm5hbWU6")
                    username = base64.b64decode(stream.readline().strip()).decode()
                    send("334 UGFzc3dvcmQ6")
                    password = base64.b64decode(stream.readline().strip()).decode()
                    self.logins.append((username, password))
                    send("235 2.7.0 authenticated")
                elif upper.startswith("MAIL FROM"):
                    send("250 2.1.0 ok")
                elif upper.startswith("RCPT TO"):
                    self.recipients.append(line)
                    send("250 2.1.5 ok")
                elif upper.startswith("DATA"):
                    collecting = True
                    send("354 end with <CRLF>.<CRLF>")
                elif upper.startswith("RSET"):
                    send("250 2.0.0 ok")
                elif upper.startswith("NOOP"):
                    send("250 2.0.0 ok")
                elif upper.startswith("QUIT"):
                    send("221 2.0.0 bye")
                    return
                else:
                    send("250 2.0.0 ok")
        except OSError:
            return
        finally:
            try:
                stream.close()
            finally:
                connection.close()


@pytest.fixture()
def smtp_server():
    server = FakeSMTPServer()
    try:
        yield server
    finally:
        server.close()


def _staff(client, db) -> dict:
    account = register_user(client)
    make_admin(db, account["user"]["id"])
    return account


def _configure(client, staff, server, **overrides) -> dict:
    payload = {
        "host": "127.0.0.1",
        "port": server.port,
        "username": "mailer",
        "password": "Sup3rSecretSmtp!",
        "encryption": "none",
        "from_name": "Bsocial Support",
        "from_address": "hello@example.com",
    }
    payload.update(overrides)
    response = client.put(
        "/api/v1/admin/email-settings", json=payload, headers=auth_headers(staff["access_token"])
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_only_an_administrator_can_touch_the_mail_settings(client, user):
    token = auth_headers(user["access_token"])
    assert client.get("/api/v1/admin/email-settings", headers=token).status_code == 403
    assert (
        client.put("/api/v1/admin/email-settings", json={"host": "mail.example.com"}, headers=token).status_code
        == 403
    )
    assert client.post("/api/v1/admin/email-settings/test", json={}, headers=token).status_code == 403
    assert client.get("/api/v1/admin/email-settings").status_code == 401


def test_the_password_is_stored_encrypted_and_never_returned(client, db):
    staff = _staff(client, db)
    secret = "Sup3rSecretSmtp!"
    response = client.put(
        "/api/v1/admin/email-settings",
        json={"host": "smtp.example.com", "username": "mailer", "password": secret},
        headers=auth_headers(staff["access_token"]),
    )
    assert response.status_code == 200, response.text

    read = client.get("/api/v1/admin/email-settings", headers=auth_headers(staff["access_token"]))
    assert read.status_code == 200
    body = read.json()
    assert "password" not in body
    assert body["password_set"] is True
    assert secret not in read.text

    from app.core.security import decrypt_secret
    from app.services.platform_settings import PlatformSetting

    row = db.scalar(select(PlatformSetting).where(PlatformSetting.key == "email_password"))
    assert row is not None
    assert row.value != secret
    assert decrypt_secret(row.value) == secret


def test_an_omitted_password_keeps_the_stored_one(client, db, smtp_server):
    staff = _staff(client, db)
    _configure(client, staff, smtp_server)
    # A second save that changes the sender name and sends no password at all.
    client.put(
        "/api/v1/admin/email-settings",
        json={"from_name": "Bsocial Team"},
        headers=auth_headers(staff["access_token"]),
    )
    result = client.post(
        "/api/v1/admin/email-settings/test",
        json={"to": "ops@example.com"},
        headers=auth_headers(staff["access_token"]),
    )
    assert result.status_code == 200, result.text
    assert result.json()["ok"] is True
    assert smtp_server.logins == [("mailer", "Sup3rSecretSmtp!")]


def test_an_empty_password_also_keeps_the_stored_one(client, db, smtp_server):
    staff = _staff(client, db)
    _configure(client, staff, smtp_server)
    client.put(
        "/api/v1/admin/email-settings",
        json={"password": "", "host": "127.0.0.1"},
        headers=auth_headers(staff["access_token"]),
    )
    result = client.post(
        "/api/v1/admin/email-settings/test", json={}, headers=auth_headers(staff["access_token"])
    )
    assert result.json()["ok"] is True
    assert smtp_server.logins == [("mailer", "Sup3rSecretSmtp!")]


def test_the_test_email_really_reaches_the_server(client, db, smtp_server):
    staff = _staff(client, db)
    _configure(client, staff, smtp_server)
    result = client.post(
        "/api/v1/admin/email-settings/test",
        json={"to": "ops@example.com"},
        headers=auth_headers(staff["access_token"]),
    )
    assert result.status_code == 200, result.text
    body = result.json()
    assert body["ok"] is True
    assert body["source"] == "dashboard"
    assert f"127.0.0.1:{smtp_server.port}" in body["detail"]

    assert len(smtp_server.messages) == 1
    message = smtp_server.messages[0]
    assert "Subject: Bsocial test email" in message
    assert "To: ops@example.com" in message
    assert "From: Bsocial Support <hello@example.com>" in message


def test_a_failed_test_says_why(client, db):
    staff = _staff(client, db)
    # Port 1 on loopback: nothing listens there, so the connection is refused immediately.
    client.put(
        "/api/v1/admin/email-settings",
        json={"host": "127.0.0.1", "port": 1, "encryption": "none"},
        headers=auth_headers(staff["access_token"]),
    )
    result = client.post(
        "/api/v1/admin/email-settings/test", json={}, headers=auth_headers(staff["access_token"])
    )
    body = result.json()
    assert body["ok"] is False
    assert "127.0.0.1:1" in body["detail"]
    assert body["error"] and "refused" in body["error"].lower()


def test_a_console_install_says_there_is_nothing_to_test(client, db):
    staff = _staff(client, db)
    result = client.post(
        "/api/v1/admin/email-settings/test", json={}, headers=auth_headers(staff["access_token"])
    )
    body = result.json()
    assert body["ok"] is False
    assert body["source"] == "console"
    assert "log and the outbox" in body["detail"]


def test_system_mail_uses_the_dashboard_settings(client, db, smtp_server, user):
    staff = _staff(client, db)
    _configure(client, staff, smtp_server)

    asked = client.post(
        "/api/v1/auth/password/forgot",
        json={"email": user["user"]["email"]},
        headers={"user-agent": USER_AGENT},
    )
    assert asked.status_code == 200, asked.text

    assert len(smtp_server.messages) == 1
    assert "Subject: Reset your Bsocial password" in smtp_server.messages[0]
    assert f"To: {user['user']['email']}" in smtp_server.messages[0]

    from app.models import EmailOutbox

    record = db.scalar(select(EmailOutbox).order_by(EmailOutbox.created_at.desc()))
    assert record is not None
    assert record.error is None
    assert record.sent_at is not None


def test_the_environment_is_the_fallback_when_the_dashboard_is_empty(client, db, smtp_server, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "email_backend", "smtp")
    monkeypatch.setattr(settings, "smtp_host", "127.0.0.1")
    monkeypatch.setattr(settings, "smtp_port", smtp_server.port)
    monkeypatch.setattr(settings, "smtp_username", "")
    monkeypatch.setattr(settings, "smtp_starttls", False)

    staff = _staff(client, db)
    # Registering the staff account already sent a verification email through this
    # server, which is the fallback working; clear it so the assertion below is about
    # the test button alone.
    smtp_server.messages.clear()
    read = client.get("/api/v1/admin/email-settings", headers=auth_headers(staff["access_token"])).json()
    assert read["source"] == "environment"
    assert read["configured"] is True
    assert read["env_available"] is True

    result = client.post(
        "/api/v1/admin/email-settings/test",
        json={"to": "ops@example.com"},
        headers=auth_headers(staff["access_token"]),
    ).json()
    assert result["ok"] is True
    assert result["source"] == "environment"
    assert len(smtp_server.messages) == 1


def test_the_dashboard_wins_over_the_environment(client, db, smtp_server, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "email_backend", "smtp")
    monkeypatch.setattr(settings, "smtp_host", "127.0.0.1")
    monkeypatch.setattr(settings, "smtp_port", 1)
    monkeypatch.setattr(settings, "smtp_starttls", False)

    staff = _staff(client, db)
    _configure(client, staff, smtp_server)
    result = client.post(
        "/api/v1/admin/email-settings/test", json={}, headers=auth_headers(staff["access_token"])
    ).json()
    assert result["ok"] is True
    assert result["source"] == "dashboard"


@pytest.mark.parametrize(
    "payload",
    [
        {"port": 0},
        {"port": 70000},
        {"from_address": "not-an-address"},
        {"encryption": "tls"},
        {"host": "http://smtp.example.com"},
        {"from_name": "Bad\r\nBcc: someone@example.com"},
    ],
)
def test_a_bad_value_is_rejected(client, db, payload):
    staff = _staff(client, db)
    response = client.put(
        "/api/v1/admin/email-settings", json=payload, headers=auth_headers(staff["access_token"])
    )
    assert response.status_code == 422, response.text


def test_the_generic_settings_endpoint_cannot_write_mail_keys(client, db):
    staff = _staff(client, db)
    response = client.patch(
        "/api/v1/admin/settings",
        json={"values": {"email_host": "smtp.attacker.example"}},
        headers=auth_headers(staff["access_token"]),
    )
    assert response.status_code == 422, response.text
    read = client.get("/api/v1/admin/email-settings", headers=auth_headers(staff["access_token"])).json()
    assert read["host"] == ""


def test_an_encryption_mode_is_actually_used(client, db, smtp_server):
    """starttls against a server that never offers it fails, and says so."""
    staff = _staff(client, db)
    _configure(client, staff, smtp_server, encryption="starttls")
    result = client.post(
        "/api/v1/admin/email-settings/test", json={}, headers=auth_headers(staff["access_token"])
    ).json()
    assert result["ok"] is False
    assert result["error"]
    assert smtp_server.messages == []
