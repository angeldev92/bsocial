"""The Docker builds must not reference paths that do not exist.

A `COPY` of a missing path fails the whole image build, and with no Docker in CI that
failure reaches the user instead of us. This walks every COPY in both Dockerfiles and
checks the source exists in the build context.
"""

from __future__ import annotations

from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
CONTEXTS = {
    REPO / "backend" / "Dockerfile": REPO / "backend",
    REPO / "frontend" / "Dockerfile": REPO / "frontend",
}


def _copy_sources(dockerfile: Path) -> list[str]:
    sources: list[str] = []
    for line in dockerfile.read_text().splitlines():
        stripped = line.strip()
        if not stripped.upper().startswith("COPY "):
            continue
        parts = stripped.split()[1:]
        if any(part.startswith("--from=") for part in parts):
            continue  # copied from another build stage, not from the context
        # Drop remaining flags (--chown=...)
        parts = [part for part in parts if not part.startswith("--")]
        if len(parts) < 2:
            continue
        sources.extend(parts[:-1])
    return sources


@pytest.mark.parametrize("dockerfile,context", CONTEXTS.items(), ids=lambda value: str(value))
def test_every_copy_source_exists(dockerfile: Path, context: Path):
    missing = [
        source
        for source in _copy_sources(dockerfile)
        if not any(char in source for char in "*?[")
        and not (context / source).exists()
    ]
    assert missing == [], f"{dockerfile.name} copies paths that do not exist: {missing}"
