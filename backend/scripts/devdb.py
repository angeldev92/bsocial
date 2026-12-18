"""Start a local PostgreSQL instance (development and tests) and print its URL.

Uses the bundled `pgserver` binaries so no system PostgreSQL install is needed.
`cleanup_mode=None` keeps the server running after this script exits.
"""

from __future__ import annotations

import os
import sys

import pgserver

DATA_DIR = os.environ.get("BSOCIAL_PG_DIR", "/tmp/bsocial-pg")


def start() -> str:
    server = pgserver.get_server(DATA_DIR, cleanup_mode=None)
    server.ensure_postgres_running()
    return server.get_uri()


def main() -> None:
    uri = start()
    print(uri.replace("postgresql://", "postgresql+psycopg://", 1))


if __name__ == "__main__":
    sys.exit(main())
