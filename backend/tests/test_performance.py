"""The read paths stay flat: more rows must not mean more queries.

These are the shapes that go wrong quietly. A feed that is fine with five posts and
issues four queries per post at twenty passes every functional test and still melts the
database in production, so the assertion here is on the query count, not the response.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

import pytest

from app.db.session import engine
from tests.conftest import auth_headers, register_user


@contextmanager
def count_queries() -> Iterator[list[str]]:
    """Record every statement the request path sends to PostgreSQL."""
    from sqlalchemy import event

    statements: list[str] = []

    def record(conn, cursor, statement, parameters, context, executemany) -> None:  # noqa: ANN001
        statements.append(statement)

    target = getattr(engine, "sync_engine", engine)
    event.listen(target, "before_cursor_execute", record)
    try:
        yield statements
    finally:
        event.remove(target, "before_cursor_execute", record)


def _follow(client, follower: dict, target_username: str) -> None:
    response = client.post(
        f"/api/v1/users/{target_username}/follow", headers=auth_headers(follower["access_token"])
    )
    assert response.status_code == 200, response.text


def _post(client, account: dict, body: str) -> None:
    response = client.post(
        "/api/v1/posts", json={"body": body, "visibility": "public"}, headers=auth_headers(account["access_token"])
    )
    assert response.status_code == 201, response.text


@pytest.fixture()
def feed_author(client):
    author = register_user(client, display_name="Prolific Author")
    for index in range(12):
        _post(client, author, f"Post number {index}")
    return author


def test_the_feed_query_count_does_not_grow_with_the_page(client, feed_author):
    reader = register_user(client, display_name="Reader Person")
    _follow(client, reader, feed_author["user"]["username"])
    headers = auth_headers(reader["access_token"])

    with count_queries() as small:
        first = client.get("/api/v1/feed", params={"limit": 3}, headers=headers)
    with count_queries() as large:
        second = client.get("/api/v1/feed", params={"limit": 12}, headers=headers)

    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    assert len(second.json()["items"]) == 12
    # Four times the rows, the same number of round trips: no N+1 on the feed.
    assert len(large) == len(small), (
        f"feed issued {len(small)} queries for 3 posts and {len(large)} for 12:\n"
        + "\n".join(large[len(small):])
    )


def test_the_notification_list_query_count_does_not_grow_with_the_page(client, feed_author):
    reader = register_user(client, display_name="Notified Person")
    _follow(client, reader, feed_author["user"]["username"])
    headers = auth_headers(reader["access_token"])

    with count_queries() as small:
        first = client.get("/api/v1/notifications", params={"limit": 2}, headers=headers)
    with count_queries() as large:
        second = client.get("/api/v1/notifications", params={"limit": 12}, headers=headers)

    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    assert len(large) == len(small), (
        f"notifications issued {len(small)} queries for 2 rows and {len(large)} for 12:\n"
        + "\n".join(large[len(small):])
    )
