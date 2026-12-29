"""Exercise the demo image context without a Docker daemon or a real vault."""
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def prepare(context: Path, vault: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(ROOT / "scripts/demo_image.py"), str(context)],
        env={**os.environ, "READER_ROOT": str(vault), "PYTHONPATH": str(ROOT / "src")},
        capture_output=True, text=True, timeout=120, check=False,
    )


def test_refuses_to_mix_files_into_an_existing_context(tmp_path: Path) -> None:
    sentinel = tmp_path / "unrelated"
    sentinel.write_text("leave me alone")
    result = prepare(tmp_path, tmp_path)
    assert result.returncode != 0
    assert "already exists" in result.stderr
    assert list(tmp_path.iterdir()) == [sentinel]


def test_context_only_packages_the_fresh_static_demo(tmp_path: Path) -> None:
    vault = tmp_path / "configured"
    (vault / "library").mkdir(parents=True)
    (vault / "library" / "unrelated.md").write_text("unrelated fixture")
    context = tmp_path / "context"
    result = prepare(context, vault)
    assert result.returncode == 0, result.stderr
    assert {item.name for item in context.iterdir()} == {"Dockerfile", "site"}
    site = context / "site"
    assert 'name="reader-static-demo"' in (site / "index.html").read_text()
    assert (site / "assets/static-demo.js").is_file()
    assert (site / "data/manifest.json").is_file()
    assert any((site / "files/library").rglob("*.md"))
    assert not list(context.rglob("unrelated.md"))
    assert not any(item.is_symlink() for item in context.rglob("*"))
