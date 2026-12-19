"""Legal documents: serving, versions, and the record of acceptance."""

from __future__ import annotations

from sqlalchemy import select

from app.models import LegalAcceptance
from tests.conftest import auth_headers


def test_the_index_lists_every_document(client):
    response = client.get("/api/v1/legal")
    assert response.status_code == 200, response.text
    kinds = [row["kind"] for row in response.json()]
    assert kinds == ["terms", "privacy", "cookies", "community-standards", "data-deletion"]


def test_a_document_comes_back_in_the_language_asked_for(client):
    english = client.get("/api/v1/legal/terms?language=en").json()
    arabic = client.get("/api/v1/legal/terms?language=ar").json()
    assert english["version"] == arabic["version"]
    assert "Terms of Service" in english["title"]
    assert arabic["title"] != english["title"]
    assert len(arabic["body"]) > 200


def test_an_unknown_document_is_a_404(client):
    assert client.get("/api/v1/legal/nonsense").status_code == 404


def test_a_new_account_owes_the_documents_that_need_acceptance(client, user):
    response = client.get("/api/v1/me/legal", headers=auth_headers(user["access_token"]))
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["accepted"] == {}
    pending = [row["kind"] for row in body["pending"]]
    assert pending == ["terms", "privacy", "community-standards"]


def test_accepting_records_the_version_and_clears_it_from_pending(client, user, db):
    version = client.get("/api/v1/legal/terms").json()["version"]

    response = client.post(
        "/api/v1/legal/terms/accept",
        json={"version": version},
        headers=auth_headers(user["access_token"]),
    )

    assert response.status_code == 200, response.text
    assert response.json()["version"] == version
    row = db.scalar(select(LegalAcceptance).where(LegalAcceptance.user_id == user["user"]["id"]))
    assert row is not None and row.version == version
    pending = client.get("/api/v1/me/legal", headers=auth_headers(user["access_token"])).json()["pending"]
    assert "terms" not in [item["kind"] for item in pending]


def test_accepting_the_same_version_twice_is_harmless(client, user):
    version = client.get("/api/v1/legal/privacy").json()["version"]
    headers = auth_headers(user["access_token"])
    first = client.post("/api/v1/legal/privacy/accept", json={"version": version}, headers=headers)
    second = client.post("/api/v1/legal/privacy/accept", json={"version": version}, headers=headers)
    assert first.status_code == 200 and second.status_code == 200
    assert first.json()["accepted_at"] == second.json()["accepted_at"]


def test_a_version_that_is_not_published_is_refused(client, user):
    response = client.post(
        "/api/v1/legal/terms/accept",
        json={"version": "1999-01-01"},
        headers=auth_headers(user["access_token"]),
    )
    assert response.status_code == 422


def test_accept_all_clears_everything_waiting(client, user):
    headers = auth_headers(user["access_token"])
    response = client.post("/api/v1/legal/accept-all", headers=headers)
    assert response.status_code == 200, response.text
    pending = client.get("/api/v1/me/legal", headers=headers).json()["pending"]
    assert pending == []
