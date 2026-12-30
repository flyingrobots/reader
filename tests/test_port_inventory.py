"""Exercise the inventory writer against Reader's dispatch tables and routes."""

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_port_inventory_writes_accepted_fields(tmp_path: Path) -> None:
    # The script locates both inputs and output relative to its own file.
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
    page = (tmp_path / "docs/port/surface.md").read_text(encoding="utf-8")
    assert "`list`: path;" in page
    assert "`reply`: author, body, reply_to, request_id, thread_id;" in page
    assert "`cancel`: id, turn_id;" in page
    assert "## Contract coverage" in page
