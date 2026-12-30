"""Exercise the inventory writer against Reader's dispatch tables and routes."""

import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def page(tmp_path_factory: pytest.TempPathFactory) -> str:
    # The script locates both inputs and output relative to its own file.
    tmp_path = tmp_path_factory.mktemp("port-inventory")
    shutil.copytree(ROOT / "scripts", tmp_path / "scripts")
    (tmp_path / "src").symlink_to(ROOT / "src", target_is_directory=True)
    (tmp_path / "pyproject.toml").symlink_to(ROOT / "pyproject.toml")

    result = subprocess.run(
        [sys.executable, "scripts/port_inventory.py", "--no-demo"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    return (tmp_path / "docs/port/surface.md").read_text(encoding="utf-8")


def test_port_inventory_writes_accepted_fields(page: str) -> None:
    assert "`list`: path;" in page
    assert "`reply`: author, body, reply_to, request_id, thread_id;" in page
    assert "`cancel`: id, turn_id;" in page
    assert "## Contract coverage" in page


def test_delegated_cli_arguments_stay_with_their_command(page: str) -> None:
    cli = page.split("## CLI\n", 1)[1].split("### ", 1)[0]
    options = re.findall(r"^\| (container|demo) \| `([^`]+)` \|", cli, re.MULTILINE)
    # The two parsers are registered by container_setup.arguments and demo.add_arguments.
    assert {flag for command, flag in options if command == "container"} == {
        "action", "repo", "--seconds", "--confirm-volume", "argv",
    }
    assert {flag for command, flag in options if command == "demo"} == {
        "--dir", "--port", "--open", "--keep", "--no-serve", "--semantic",
        "--export-static", "--base-path", "--site-url",
    }
