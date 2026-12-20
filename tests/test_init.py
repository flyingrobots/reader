"""Tests for `reader init` (#453)."""

import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from reader_mcp import vault_config


def _clean_env(tmp_path: Path, *, git_identity: bool = True) -> dict[str, str]:
    home = tmp_path / "home"
    home.mkdir(parents=True, exist_ok=True)
    cfg = tmp_path / "config"
    cfg.mkdir(parents=True, exist_ok=True)
    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(home),
        "READER_CONFIG_DIR": str(cfg),
        "GIT_CONFIG_NOSYSTEM": "1",
        "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src"),
    }
    if git_identity:
        env["GIT_AUTHOR_NAME"] = "Test User"
        env["GIT_AUTHOR_EMAIL"] = "test@example.invalid"
        env["GIT_COMMITTER_NAME"] = "Test User"
        env["GIT_COMMITTER_EMAIL"] = "test@example.invalid"
    return env


def _run_cli(args: list[str], env: dict[str, str], *, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "reader_mcp.cli", *args],
        env=env,
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=60,
    )


def _git(path: Path, *args: str, env: dict[str, str]) -> str:
    res = subprocess.run(["git", *args], cwd=path, env=env, capture_output=True, text=True, check=True)
    return res.stdout.strip()


def test_init_absent_directory_creates_ready_vault(tmp_path: Path) -> None:
    env = _clean_env(tmp_path)
    vault = tmp_path / "My Reader Vault"
    res = _run_cli(["init", str(vault), "--yes", "--no-open"], env)
    assert res.returncode == 0, res.stderr
    assert "reader web" in res.stdout

    assert (vault / "library").is_dir()
    assert (vault / "inbox").is_dir()
    assert (vault / "voices.json").is_file()
    assert (vault / "AGENTS.md").is_file()
    assert (vault / ".gitignore").is_file()
    assert (vault / ".git").is_dir()
    assert not (vault / ".obsidian").exists()

    # Exact starter voices template
    repo_root = Path(__file__).resolve().parents[1]
    assert (vault / "voices.json").read_text(encoding="utf-8") == (
        repo_root / "templates/voices.read-only.json"
    ).read_text(encoding="utf-8")

    # Single commit with only init-written files and no remote
    assert _git(vault, "rev-list", "--count", "HEAD", env=env) == "1"
    committed = set(_git(vault, "show", "--name-only", "--pretty=format:", "HEAD", env=env).splitlines())
    assert committed == {".gitignore", "AGENTS.md", "inbox/README.md", "library/.gitkeep", "voices.json"}
    assert _git(vault, "remote", env=env) == ""

    # Default vault recorded
    assert vault_config.read_default(env) == str(vault)

    # Keyword search works with no agent CLI or embedding model
    doc = vault / "library/hello.md"
    doc.write_text("# Hello Reader\n\nQuantum bananas explain local keyword search.\n", encoding="utf-8")
    idx = _run_cli(["--root", str(vault), "index", "--no-semantic"], env)
    assert idx.returncode == 0, idx.stderr
    srch = _run_cli(["--root", str(vault), "search", "quantum bananas", "--mode", "keyword"], env)
    assert srch.returncode == 0, srch.stderr
    payload = json.loads(srch.stdout)
    assert any(r["path"] == "library/hello.md" for r in payload["results"])


def test_init_second_run_writes_nothing_and_exits_zero(tmp_path: Path) -> None:
    env = _clean_env(tmp_path)
    vault = tmp_path / "vault"
    first = _run_cli(["init", str(vault), "--yes", "--no-open"], env)
    assert first.returncode == 0, first.stderr
    head_before = _git(vault, "rev-parse", "HEAD", env=env)

    second = _run_cli(["init", str(vault), "--yes", "--no-open"], env)
    assert second.returncode == 0, second.stderr
    assert _git(vault, "rev-parse", "HEAD", env=env) == head_before
    assert _git(vault, "status", "--porcelain", env=env) == ""


def test_init_refuses_non_empty_directory_without_adopt(tmp_path: Path) -> None:
    env = _clean_env(tmp_path)
    folder = tmp_path / "notes"
    folder.mkdir()
    existing = folder / "keep.md"
    existing.write_text("Pre-existing note.\n", encoding="utf-8")

    res = _run_cli(["init", str(folder), "--yes", "--no-open"], env)
    assert res.returncode != 0
    assert "--adopt" in res.stderr
    assert existing.read_text(encoding="utf-8") == "Pre-existing note.\n"
    assert not (folder / "library").exists()
    assert not (folder / ".git").exists()


def test_init_adopt_leaves_existing_files_untouched_and_uncommitted(tmp_path: Path) -> None:
    env = _clean_env(tmp_path)
    folder = tmp_path / "existing-notes"
    folder.mkdir()
    existing = folder / "keep.md"
    existing.write_text("Pre-existing note.\n", encoding="utf-8")

    res = _run_cli(["init", str(folder), "--adopt", "--yes", "--no-open"], env)
    assert res.returncode == 0, res.stderr
    assert existing.read_text(encoding="utf-8") == "Pre-existing note.\n"
    committed = set(_git(folder, "show", "--name-only", "--pretty=format:", "HEAD", env=env).splitlines())
    assert "keep.md" not in committed
    assert "voices.json" in committed
    status = _git(folder, "status", "--porcelain", env=env)
    assert "keep.md" in status


def test_init_adopts_existing_git_repo_with_uncommitted_work(tmp_path: Path) -> None:
    env = _clean_env(tmp_path)
    repo = tmp_path / "existing-repo"
    repo.mkdir()
    _git(repo, "init", env=env)
    tracked = repo / "README.md"
    tracked.write_text("Initial.\n", encoding="utf-8")
    _git(repo, "add", "README.md", env=env)
    _git(repo, "commit", "-m", "Initial", env=env)
    tracked.write_text("Modified uncommitted work.\n", encoding="utf-8")

    res = _run_cli(["init", str(repo), "--adopt", "--trust-repo", "--yes", "--no-open"], env)
    assert res.returncode == 0, res.stderr
    assert tracked.read_text(encoding="utf-8") == "Modified uncommitted work.\n"
    committed = set(_git(repo, "show", "--name-only", "--pretty=format:", "HEAD", env=env).splitlines())
    assert "README.md" not in committed
    assert "voices.json" in committed
    assert _git(repo, "status", "--porcelain", env=env).endswith("M README.md")


def test_init_obsidian_creates_obsidian_directory(tmp_path: Path) -> None:
    env = _clean_env(tmp_path)
    vault = tmp_path / "obsidian-vault"
    res = _run_cli(["init", str(vault), "--obsidian", "--yes", "--no-open"], env)
    assert res.returncode == 0, res.stderr
    assert (vault / ".obsidian").is_dir()


def test_init_refuses_unrecognized_reader_data_without_repairing(tmp_path: Path) -> None:
    env = _clean_env(tmp_path)
    vault = tmp_path / "damaged"
    vault.mkdir()
    bad = vault / "voices.json"
    bad.write_text("{not valid json", encoding="utf-8")

    res = _run_cli(["init", str(vault), "--adopt", "--yes", "--no-open"], env)
    assert res.returncode != 0
    assert "voices.json" in res.stderr
    assert bad.read_text(encoding="utf-8") == "{not valid json"
    assert not (vault / "library").exists()


def test_init_missing_git_identity_refuses_and_leaves_no_partial_vault(tmp_path: Path) -> None:
    env = _clean_env(tmp_path, git_identity=False)
    vault = tmp_path / "no-identity"
    res = _run_cli(["init", str(vault), "--yes", "--no-open"], env)
    assert res.returncode != 0
    assert "user.name" in res.stderr or "user.email" in res.stderr
    assert not vault.exists()


def test_init_rejects_dangling_symlink_for_starter_file(tmp_path: Path) -> None:
    env = _clean_env(tmp_path)
    folder = tmp_path / "symlink-folder"
    folder.mkdir()
    outside = tmp_path / "outside.md"
    (folder / "AGENTS.md").symlink_to(outside)

    res = _run_cli(["init", str(folder), "--adopt", "--yes", "--no-open"], env)
    assert res.returncode != 0
    assert "AGENTS.md" in res.stderr
    assert not outside.exists()


def test_init_rejects_invalid_voices_schema(tmp_path: Path) -> None:
    env = _clean_env(tmp_path)
    folder = tmp_path / "bad-voices"
    folder.mkdir()
    (folder / "voices.json").write_text("{}", encoding="utf-8")

    res = _run_cli(["init", str(folder), "--adopt", "--yes", "--no-open"], env)
    assert res.returncode != 0
    assert "voices.json" in res.stderr
    assert not (folder / "library").exists()


def test_init_rolls_back_git_when_hook_rejects_commit(tmp_path: Path) -> None:
    env = _clean_env(tmp_path)
    folder = tmp_path / "ignored-voices"
    folder.mkdir()
    (folder / ".gitignore").write_text("voices.json\n", encoding="utf-8")

    res = _run_cli(["init", str(folder), "--adopt", "--yes", "--no-open"], env)
    assert res.returncode != 0
    assert not (folder / ".git").exists()
    assert not (folder / "library").exists()
    assert not (folder / "voices.json").exists()


def test_init_already_initialized_qualifies_web_command_when_not_default(tmp_path: Path) -> None:
    import shlex

    env = _clean_env(tmp_path)
    v1 = tmp_path / 'vault "one"'
    v2 = tmp_path / "vault-two"
    assert _run_cli(["init", str(v1), "--yes", "--no-open"], env).returncode == 0
    assert _run_cli(["init", str(v2), "--yes", "--no-open"], env).returncode == 0

    again = _run_cli(["init", str(v1), "--yes", "--no-open"], env)
    assert again.returncode == 0, again.stderr
    assert f"--root {shlex.quote(str(v1))}" in again.stdout


def test_init_adopt_restores_existing_git_index_when_hook_rejects_commit(tmp_path: Path) -> None:
    env = _clean_env(tmp_path)
    repo = tmp_path / "hook-repo"
    repo.mkdir()
    _git(repo, "init", env=env)
    existing = repo / "note.md"
    existing.write_text("Pre-existing note.\n", encoding="utf-8")
    _git(repo, "add", "note.md", env=env)
    _git(repo, "commit", "-m", "Initial", env=env)
    # Pre-existing staged change that must remain untouched on rollback
    existing.write_text("Staged edit.\n", encoding="utf-8")
    _git(repo, "add", "note.md", env=env)
    # Pre-commit hook rejects the init commit
    hook = repo / ".git/hooks/pre-commit"
    hook.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    hook.chmod(0o755)

    res = _run_cli(["init", str(repo), "--adopt", "--trust-repo", "--yes", "--no-open"], env)
    assert res.returncode != 0
    assert not (repo / "voices.json").exists()
    assert not (repo / "AGENTS.md").exists()
    assert not (repo / ".reader").exists()
    status = _git(repo, "status", "--porcelain", env=env)
    assert "voices.json" not in status
    assert "AGENTS.md" not in status
    assert "M  note.md" in status


def test_init_adopt_refuses_pending_deletion_of_tracked_starter_file(tmp_path: Path) -> None:
    env = _clean_env(tmp_path)
    repo = tmp_path / "deleted-agents"
    repo.mkdir()
    _git(repo, "init", env=env)
    agents = repo / "AGENTS.md"
    agents.write_text("Custom instructions.\n", encoding="utf-8")
    _git(repo, "add", "AGENTS.md", env=env)
    _git(repo, "commit", "-m", "Add AGENTS", env=env)
    _git(repo, "rm", "AGENTS.md", env=env)

    res = _run_cli(["init", str(repo), "--adopt", "--trust-repo", "--yes", "--no-open"], env)
    assert res.returncode != 0
    assert "AGENTS.md" in res.stderr
    assert not agents.exists()
    assert "D  AGENTS.md" in _git(repo, "status", "--porcelain", env=env)


def test_init_adopts_existing_git_directory_without_trust_repo_skips_git(tmp_path: Path) -> None:
    env = _clean_env(tmp_path)
    repo = tmp_path / "untrusted-repo"
    repo.mkdir()
    _git(repo, "init", env=env)
    head_marker = repo / ".git/HEAD"
    head_before = head_marker.read_text(encoding="utf-8")
    sentinel_bin = tmp_path / "sentinel-bin"
    sentinel_bin.mkdir()
    called = tmp_path / "git-called"
    fake_git = sentinel_bin / "git"
    fake_git.write_text(f"#!/bin/sh\necho called > '{called}'\nexit 99\n", encoding="utf-8")
    fake_git.chmod(0o755)
    env["PATH"] = f"{sentinel_bin}:{env['PATH']}"

    res = _run_cli(["init", str(repo), "--adopt", "--yes", "--no-open"], env)
    assert res.returncode == 0, res.stderr
    assert not called.exists(), "must invoke zero git commands without --trust-repo"
    assert "Git integration skipped" in res.stdout
    assert "Starter files remain untracked" in res.stdout
    assert (repo / "library").is_dir()
    assert (repo / "voices.json").is_file()
    assert (repo / ".reader").is_dir()
    assert head_marker.read_text(encoding="utf-8") == head_before
    assert not (repo / ".git/index").exists()


def test_init_adopts_gitdir_pointer_file_without_trust_repo_skips_git(tmp_path: Path) -> None:
    env = _clean_env(tmp_path)
    folder = tmp_path / "pointer-repo"
    folder.mkdir()
    real_gitdir = tmp_path / "real-gitdir"
    real_gitdir.mkdir()
    (folder / ".git").write_text(f"gitdir: {real_gitdir}\n", encoding="utf-8")
    sentinel_bin = tmp_path / "sentinel-bin"
    sentinel_bin.mkdir()
    called = tmp_path / "git-called"
    fake_git = sentinel_bin / "git"
    fake_git.write_text(f"#!/bin/sh\necho called > '{called}'\nexit 99\n", encoding="utf-8")
    fake_git.chmod(0o755)
    env["PATH"] = f"{sentinel_bin}:{env['PATH']}"

    res = _run_cli(["init", str(folder), "--adopt", "--yes", "--no-open"], env)
    assert res.returncode == 0, res.stderr
    assert not called.exists(), "must invoke zero git commands on a .git pointer file without --trust-repo"
    assert "Git integration skipped" in res.stdout
    assert (folder / "library").is_dir()
    assert (folder / "voices.json").is_file()


def test_init_opens_browser_only_after_web_server_is_ready(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import argparse
    import reader_mcp.init as init_mod
    import reader_mcp.web as web_mod

    vault = tmp_path / "ready-vault"
    events: list[str] = []

    monkeypatch.setattr(
        init_mod,
        "init_vault",
        lambda *_a, **_kw: {
            "status": "initialized",
            "vault": str(vault),
            "created_files": [],
            "config_file": str(tmp_path / "config.json"),
            "web_command": "reader web",
            "obsidian": False,
            "no_open": False,
            "port": 0,
        },
    )
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr("builtins.input", lambda _prompt: "y")
    monkeypatch.setattr(init_mod.webbrowser, "open", lambda url: events.append(f"open:{url}"))

    def fake_serve_web(_root: Path, _port: int, _participant: str, *, on_ready=None):
        assert events == [], "browser must not open before serve_web is ready"
        events.append("bound")
        if on_ready is not None:
            on_ready("http://127.0.0.1:43210")

    monkeypatch.setattr(web_mod, "serve_web", fake_serve_web)
    args = argparse.Namespace(
        path=str(vault),
        adopt=False,
        trust_repo=False,
        obsidian=False,
        yes=False,
        no_open=False,
        port=0,
        json=False,
    )
    assert init_mod.main(args) == 0
    assert events == ["bound", "open:http://127.0.0.1:43210"]


def test_serve_web_closes_resources_when_on_ready_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    import reader_mcp.web as web_mod

    closed: list[str] = []

    class FakeLibrary:
        def close(self) -> None:
            closed.append("library")

    class FakeServer:
        server_port = 43210

        def __init__(self, _addr, library, _participant):
            self.library = library

        def serve_forever(self) -> None:
            raise AssertionError("serve_forever must not run if on_ready raises")

        def server_close(self) -> None:
            closed.append("server")

    monkeypatch.setattr(web_mod, "WebLibrary", lambda _root: FakeLibrary())
    monkeypatch.setattr(web_mod, "WebServer", FakeServer)

    def boom(_url: str) -> None:
        raise RuntimeError("browser failed")

    with pytest.raises(RuntimeError, match="browser failed"):
        web_mod.serve_web(Path("/tmp/unused"), 0, "You", on_ready=boom)
    assert closed == ["library", "server"]


def test_init_qualifies_web_command_when_reader_root_overrides_default(tmp_path: Path) -> None:
    env = _clean_env(tmp_path)
    other = tmp_path / "other-vault"
    other.mkdir()
    env["READER_ROOT"] = str(other)
    vault = tmp_path / "new-vault"
    res = _run_cli(["init", str(vault), "--yes", "--no-open", "--json"], env)
    assert res.returncode == 0, res.stderr
    payload = json.loads(res.stdout)
    assert f"--root {vault}" in payload["web_command"] or f"--root '{vault}'" in payload["web_command"]


def test_init_retry_records_default_when_previous_default_missing(tmp_path: Path) -> None:
    env = _clean_env(tmp_path)
    vault = tmp_path / "retry-vault"
    assert _run_cli(["init", str(vault), "--yes", "--no-open"], env).returncode == 0
    # Simulate a previous failed record_default() by removing config.json
    (tmp_path / "config/config.json").unlink()
    assert vault_config.read_default(env) is None

    again = _run_cli(["init", str(vault), "--yes", "--no-open"], env)
    assert again.returncode == 0, again.stderr
    assert vault_config.read_default(env) == str(vault)


def test_init_ignores_inherited_git_location_overrides(tmp_path: Path) -> None:
    env = _clean_env(tmp_path)
    other = tmp_path / "other-repo"
    other.mkdir()
    _git(other, "init", env=env)
    env["GIT_DIR"] = str(other / ".git")
    env["GIT_WORK_TREE"] = str(other)

    vault = tmp_path / "isolated-vault"
    res = _run_cli(["init", str(vault), "--yes", "--no-open"], env)
    assert res.returncode == 0, res.stderr
    assert (vault / ".git").is_dir()
    assert not (other / "voices.json").exists()
