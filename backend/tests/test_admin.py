"""Administration endpoints, RBAC and the audit trail."""

from __future__ import annotations

from sqlalchemy import select

from app.models import AuditLog
from tests.conftest import auth_headers, register_user


def test_admin_endpoints_require_admin(client, user):
    response = client.get("/api/v1/admin/users", headers=auth_headers(user["access_token"]))
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"


def test_admin_endpoints_require_authentication(client):
    assert client.get("/api/v1/admin/users").status_code == 401


def test_admin_lists_users_with_search(client, admin, user):
    response = client.get("/api/v1/admin/users", headers=auth_headers(admin["access_token"]))
    assert response.status_code == 200
    assert response.json()["total"] == 2
    searched = client.get(
        f"/api/v1/admin/users?q={user['user']['username']}", headers=auth_headers(admin["access_token"])
    ).json()
    assert searched["total"] == 1
    assert searched["items"][0]["email"] == user["user"]["email"]


def test_suspend_blocks_login_and_reinstate_restores(client, admin, user):
    target_id = user["user"]["id"]
    suspended = client.post(
        f"/api/v1/admin/users/{target_id}/suspend",
        json={"reason": "Spam reports", "days": 3},
        headers=auth_headers(admin["access_token"]),
    )
    assert suspended.status_code == 200
    assert suspended.json()["status"] == "suspended"

    login = client.post(
        "/api/v1/auth/login", json={"email": user["_payload"]["email"], "password": user["password"]}
    )
    assert login.status_code == 403

    reinstated = client.post(
        f"/api/v1/admin/users/{target_id}/reinstate", headers=auth_headers(admin["access_token"])
    )
    assert reinstated.status_code == 200
    assert reinstated.json()["status"] == "active"
    assert client.post(
        "/api/v1/auth/login", json={"email": user["_payload"]["email"], "password": user["password"]}
    ).status_code == 200


def test_ban_blocks_login_permanently(client, admin, user):
    banned = client.post(
        f"/api/v1/admin/users/{user['user']['id']}/ban",
        json={"reason": "Harassment"},
        headers=auth_headers(admin["access_token"]),
    )
    assert banned.status_code == 200
    assert banned.json()["status"] == "banned"
    login = client.post(
        "/api/v1/auth/login", json={"email": user["_payload"]["email"], "password": user["password"]}
    )
    assert login.status_code == 403
    assert "banned" in login.json()["error"]["message"].lower()


def test_admin_cannot_moderate_self(client, admin):
    response = client.post(
        f"/api/v1/admin/users/{admin['user']['id']}/ban",
        json={"reason": "Testing"},
        headers=auth_headers(admin["access_token"]),
    )
    assert response.status_code == 422


def test_stats_and_audit_logs(client, admin, user, db):
    stats = client.get("/api/v1/admin/stats", headers=auth_headers(admin["access_token"])).json()
    assert stats["total_users"] == 2
    assert stats["new_users_7d"] == 2
    assert stats["active_users_30d"] >= 1
    assert stats["media_storage_bytes"] == 0

    client.post(
        f"/api/v1/admin/users/{user['user']['id']}/suspend",
        json={"reason": "Policy check"},
        headers=auth_headers(admin["access_token"]),
    )
    logs = client.get("/api/v1/admin/audit-logs", headers=auth_headers(admin["access_token"])).json()
    actions = [item["action"] for item in logs["items"]]
    assert "admin.user_suspended" in actions
    assert "auth.register" in actions

    db.expire_all()
    entries = list(db.scalars(select(AuditLog)))
    assert any(entry.action == "admin.user_suspended" and entry.metadata_json["reason"] == "Policy check" for entry in entries)


def test_admin_user_filter_by_status(client, admin, user):
    client.post(
        f"/api/v1/admin/users/{user['user']['id']}/suspend",
        json={"reason": "Spam"},
        headers=auth_headers(admin["access_token"]),
    )
    suspended = client.get(
        "/api/v1/admin/users?status=suspended", headers=auth_headers(admin["access_token"])
    ).json()
    assert suspended["total"] == 1
    assert suspended["items"][0]["id"] == user["user"]["id"]
