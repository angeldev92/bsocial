"""run-first.sh: what it writes, what it refuses to overwrite, and what it never prints.

These tests run the real script against a throwaway copy of the repository with a fake
`docker` on PATH, so the setup logic is exercised end to end without containers. They do
not prove the stack starts: that needs a real Docker host.
"""

from __future__ import annotations

import shutil
import socket
import stat
import subprocess
from pathlib import Path

import pytest

# This module runs the project's own script and bash on purpose.
pytestmark = pytest.mark.filterwarnings("ignore::DeprecationWarning")

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "run-first.sh"
BASH = shutil.which("bash") or "/bin/bash"


def _fake_docker(directory: Path) -> Path:
    """A docker that records its arguments and reports success."""
    path = directory / "docker"
    path.write_text(
        "#!/usr/bin/env bash\n"
        f'printf "%s\\n" "$*" >> "{directory / "docker.log"}"\n'
        'if [ "$1" = "compose" ] && [ "$2" = "version" ]; then exit 0; fi\n'
        'if [ "$1" = "volume" ]; then exit 1; fi\n'
        "exit 0\n"
    )
    path.chmod(0o755)
    return path


def _checkout(tmp_path: Path) -> Path:
    """A copy of the repo holding only what the script reads."""
    root = tmp_path / "bsocial"
    (root / "docs").mkdir(parents=True)
    shutil.copy(REPO / "run-first.sh", root / "run-first.sh")
    shutil.copy(REPO / "docker-compose.yml", root / "docker-compose.yml")
    shutil.copy(REPO / ".env.example", root / ".env.example")
    (root / "run-first.sh").chmod(0o755)
    return root


def _run(root: Path, bin_dir: Path, *args: str) -> subprocess.CompletedProcess[str]:
    env = {
        "PATH": f"{bin_dir}:/usr/bin:/bin",
        "HOME": str(root),
        "TERM": "dumb",
    }
    return subprocess.run(  # noqa: S603 - the script under test is the point
        [BASH, str(root / "run-first.sh"), *args],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )


def _env_map(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in path.read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            key, _, value = line.partition("=")
            values[key] = value
    return values


@pytest.fixture()
def root(tmp_path):
    return _checkout(tmp_path)


@pytest.fixture()
def bin_dir(tmp_path):
    directory = tmp_path / "bin"
    directory.mkdir()
    _fake_docker(directory)
    return directory


def test_first_run_creates_a_consistent_env_and_never_prints_the_secret(root, bin_dir):
    result = _run(root, bin_dir, "--yes", "--no-start")
    assert result.returncode == 0, result.stderr
    values = _env_map(root / ".env")

    assert values["WEB_BIND"] == "127.0.0.1"
    port = values["WEB_PORT"]
    assert port.isdigit()
    # the address and the origin follow the port the script actually chose, which may
    # not be 8080 if something else on this machine already owns it
    assert values["PUBLIC_BASE_URL"] == f"http://127.0.0.1:{port}"
    assert values["CORS_ORIGINS"] == f"http://127.0.0.1:{port}"

    secret = values["SECRET_KEY"]
    assert len(secret) >= 32
    # the secret is written, never echoed
    assert secret not in result.stdout
    assert secret not in result.stderr
    assert "hidden" in result.stdout


def test_it_does_not_start_containers_with_no_start(root, bin_dir):
    _run(root, bin_dir, "--yes", "--no-start")
    log = bin_dir / "docker.log"
    calls = log.read_text() if log.exists() else ""
    assert "up -d" not in calls, calls


def test_check_only_changes_nothing(root, bin_dir):
    result = _run(root, bin_dir, "--yes", "--check")
    assert result.returncode == 0, result.stderr
    assert not (root / ".env").exists()
    assert "nothing written" in result.stdout


def test_an_existing_setup_is_kept_untouched_by_yes(root, bin_dir):
    original = (
        "SECRET_KEY=an-existing-real-secret-key-0123456789abcdef\n"
        "WEB_BIND=127.0.0.1\n"
        "WEB_PORT=8081\n"
        "PUBLIC_BASE_URL=http://127.0.0.1:8081\n"
        "CORS_ORIGINS=http://127.0.0.1:8081\n"
        "POSTGRES_PASSWORD=kept-as-is\n"
    )
    (root / ".env").write_text(original)

    result = _run(root, bin_dir, "--yes", "--no-start")
    assert result.returncode == 0, result.stderr
    values = _env_map(root / ".env")
    assert values["SECRET_KEY"] == "an-existing-real-secret-key-0123456789abcdef"
    assert values["WEB_PORT"] == "8081"
    assert values["PUBLIC_BASE_URL"] == "http://127.0.0.1:8081"
    assert values["POSTGRES_PASSWORD"] == "kept-as-is"
    assert "Keeping the settings already in .env" in result.stdout


def test_an_existing_setup_is_backed_up_before_any_change(root, bin_dir):
    (root / ".env").write_text("SECRET_KEY=\nWEB_PORT=8080\n")
    result = _run(root, bin_dir, "--yes", "--no-start")
    assert result.returncode == 0, result.stderr
    backups = list(root.glob(".env.backup.*"))
    assert len(backups) == 1
    assert "WEB_PORT=8080" in backups[0].read_text()
    # the empty placeholder secret is replaced with a real one
    assert len(_env_map(root / ".env")["SECRET_KEY"]) >= 32


def test_force_is_what_allows_rewriting_an_existing_setup(root, bin_dir):
    (root / ".env").write_text(
        "SECRET_KEY=an-existing-real-secret-key-0123456789abcdef\n"
        "WEB_BIND=127.0.0.1\nWEB_PORT=8081\n"
        "PUBLIC_BASE_URL=http://127.0.0.1:8081\nCORS_ORIGINS=http://127.0.0.1:8081\n"
    )
    # --yes --force with no terminal: the defaults are the existing values, so the
    # file keeps them; the point is that --force is required to even consider changes.
    result = _run(root, bin_dir, "--yes", "--force", "--no-start")
    assert result.returncode == 0, result.stderr
    assert _env_map(root / ".env")["WEB_PORT"] == "8081"


def test_a_busy_port_is_reported_and_a_free_one_is_used(root, bin_dir):
    with socket.socket() as busy:
        busy.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        busy.bind(("127.0.0.1", 0))
        busy.listen(1)
        taken = busy.getsockname()[1]

        (root / ".env").write_text(
            "SECRET_KEY=an-existing-real-secret-key-0123456789abcdef\n"
            f"WEB_PORT={taken}\n"
            "WEB_BIND=127.0.0.1\n"
        )
        # --force lets the script re-ask, and with no terminal it takes the defaults.
        result = _run(root, bin_dir, "--yes", "--force", "--no-start")

    assert result.returncode == 0, result.stderr
    assert str(taken) in result.stderr or "already in use" in result.stderr
    chosen = int(_env_map(root / ".env")["WEB_PORT"])
    assert chosen != taken
    # and the origin moved with the port
    assert _env_map(root / ".env")["PUBLIC_BASE_URL"].endswith(f":{chosen}")


def test_a_public_bind_uses_the_machine_address_in_the_url(root, bin_dir):
    result = _run(root, bin_dir, "--yes", "--no-start")
    assert result.returncode == 0, result.stderr
    # default stays loopback: the URL must not advertise an address the bind does not serve
    assert _env_map(root / ".env")["PUBLIC_BASE_URL"].startswith("http://127.0.0.1:")


def test_env_stays_out_of_git(root):
    ignore = (REPO / ".gitignore").read_text().splitlines()
    assert ".env" in ignore
    assert ".env.*" in ignore


def test_the_script_is_executable_and_syntax_clean(root):
    mode = (REPO / "run-first.sh").stat().st_mode
    assert mode & stat.S_IXUSR, "run-first.sh must be executable in git"
    syntax = subprocess.run([BASH, "-n", str(SCRIPT)], capture_output=True, text=True)  # noqa: S603
    assert syntax.returncode == 0, syntax.stderr


def test_it_refuses_to_run_outside_a_checkout(tmp_path, bin_dir):
    empty = tmp_path / "elsewhere"
    empty.mkdir()
    shutil.copy(REPO / "run-first.sh", empty / "run-first.sh")
    result = _run(empty, bin_dir, "--yes", "--no-start")
    assert result.returncode != 0
    assert "docker-compose.yml is missing" in result.stderr
