"""Tests for trust-gated vault Git inbox sync (RFC 0009, ADR 0010)."""
import json
import os
from pathlib import Path
import subprocess
from unittest.mock import patch

import pytest

from reader_mcp import init as init_mod
from reader_mcp import intake
from reader_mcp import vault_config
from reader_mcp import vault_sync


def _git(cwd, *args, env=None):
    merged = {
        **os.environ,
        "GIT_AUTHOR_NAME": "Test Author",
        "GIT_AUTHOR_EMAIL": "test@example.com",
        "GIT_COMMITTER_NAME": "Test Author",
        "GIT_COMMITTER_EMAIL": "test@example.com",
        "GIT_TERMINAL_PROMPT": "0",
    }
    if env:
        merged.update(env)
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        env=merged,
        capture_output=True,
        text=True,
        check=True,
    )


def _setup_repo_with_remote(tmp_path):
    """Create a bare remote, a vault clone tracking origin/main, and a contributor clone."""
    remote = tmp_path / "remote.git"
    _git(tmp_path, "init", "--bare", "--initial-branch=main", str(remote))

    vault = tmp_path / "vault"
    _git(tmp_path, "clone", str(remote), str(vault))
    (vault / "inbox").mkdir(exist_ok=True)
    (vault / "inbox" / "README.md").write_text("# Inbox\n", encoding="utf-8")
    (vault / "library").mkdir(exist_ok=True)
    (vault / "library" / "existing.md").write_text("# Existing\n", encoding="utf-8")
    _git(vault, "add", ".")
    _git(vault, "commit", "-m", "initial")
    _git(vault, "push", "-u", "origin", "main")

    contrib = tmp_path / "contrib"
    _git(tmp_path, "clone", str(remote), str(contrib))
    return remote, vault, contrib


def _env(tmp_path, **extra):
    cfg = tmp_path / "cfg"
    cfg.mkdir(exist_ok=True)
    return {"READER_CONFIG_DIR": str(cfg), **extra}


def test_git_env_strips_override_vars_and_disables_prompts():
    source = {
        "PATH": "/usr/bin",
        "GIT_DIR": "/evil/.git",
        "GIT_WORK_TREE": "/evil",
        "GIT_INDEX_FILE": "/evil/index",
        "GIT_OBJECT_DIRECTORY": "/evil/objects",
        "GIT_ALTERNATE_OBJECT_DIRECTORIES": "/evil/alt",
        "GIT_COMMON_DIR": "/evil/common",
    }
    cleaned = vault_config.git_env(source)
    for key in vault_config.GIT_OVERRIDE_VARS:
        assert key not in cleaned
    assert cleaned["GIT_TERMINAL_PROMPT"] == "0"
    assert cleaned["PATH"] == "/usr/bin"


def test_untrusted_vault_runs_zero_git_commands(tmp_path):
    _, vault, _ = _setup_repo_with_remote(tmp_path)
    env = _env(tmp_path)
    with patch("reader_mcp.vault_sync.subprocess.run") as mock_run:
        res = vault_sync.sync_vault(vault, environ=env)
    assert res["status"] == "skipped_untrusted"
    assert mock_run.call_count == 0


def test_trusted_vault_persists_outside_vault(tmp_path):
    _, vault, _ = _setup_repo_with_remote(tmp_path)
    env = _env(tmp_path)
    assert not vault_config.is_trusted_repo(vault, environ=env)
    vault_config.record_trusted_repo(vault, environ=env)
    assert vault_config.is_trusted_repo(vault, environ=env)
    assert not (vault / ".reader" / "config.json").exists()
    stored = json.loads((Path(env["READER_CONFIG_DIR"]) / "config.json").read_text(encoding="utf-8"))
    assert str(vault.resolve()) in stored["trusted_repos"]


def test_no_remote_returns_skipped_no_remote(tmp_path):
    local = tmp_path / "local"
    local.mkdir()
    _git(local, "init", "--initial-branch=main")
    (local / "note.md").write_text("hi\n", encoding="utf-8")
    _git(local, "add", ".")
    _git(local, "commit", "-m", "init")
    env = _env(tmp_path)
    with patch("reader_mcp.vault_sync.find_git_locks", return_value=None):
        res = vault_sync.sync_vault(local, trust_repo=True, environ=env)
    assert res["status"] == "skipped_no_remote"


def test_detached_head_returns_blocked_detached(tmp_path):
    _, vault, _ = _setup_repo_with_remote(tmp_path)
    head = _git(vault, "rev-parse", "HEAD").stdout.strip()
    _git(vault, "checkout", "--detach", head)
    env = _env(tmp_path)
    with patch("reader_mcp.vault_sync.find_git_locks", return_value=None):
        res = vault_sync.sync_vault(vault, trust_repo=True, environ=env)
    assert res["status"] == "blocked_detached"


def test_dirty_vault_returns_blocked_dirty(tmp_path):
    _, vault, _ = _setup_repo_with_remote(tmp_path)
    (vault / "library" / "existing.md").write_text("modified\n", encoding="utf-8")
    env = _env(tmp_path)
    with patch("reader_mcp.vault_sync.find_git_locks", return_value=None):
        res = vault_sync.sync_vault(vault, trust_repo=True, environ=env)
    assert res["status"] == "blocked_dirty"


def test_updated_fast_forwards_and_filters_deletions_and_non_ascii(tmp_path):
    _, vault, contrib = _setup_repo_with_remote(tmp_path)
    # Add one ASCII arrival, one non-ASCII arrival, and remove an old tracked file in inbox/
    (contrib / "inbox" / "old.md").write_text("old\n", encoding="utf-8")
    _git(contrib, "add", ".")
    _git(contrib, "commit", "-m", "add old")
    _git(contrib, "push")
    _git(vault, "pull", "--ff-only")

    (contrib / "inbox" / "old.md").unlink()
    (contrib / "inbox" / "new-arrival.md").write_text("# New\n", encoding="utf-8")
    (contrib / "inbox" / "café-note.md").write_text("# Café\n", encoding="utf-8")
    _git(contrib, "add", "-A")
    _git(contrib, "commit", "-m", "inbox updates")
    _git(contrib, "push")

    env = _env(tmp_path, GIT_DIR=str(tmp_path / "wrong.git"), GIT_WORK_TREE=str(tmp_path))
    vault_config.record_trusted_repo(vault, environ=env)
    with patch("reader_mcp.vault_sync.find_git_locks", return_value=None):
        res = vault_sync.sync_vault(vault, environ=env)

    assert res["status"] == "updated"
    assert res["arrivals"] == ["inbox/café-note.md", "inbox/new-arrival.md"]
    assert "inbox/old.md" not in res["arrivals"]
    assert (vault / "inbox" / "new-arrival.md").is_file()
    assert (vault / "inbox" / "café-note.md").is_file()


def test_diverged_vault_returns_blocked_diverged(tmp_path):
    _, vault, contrib = _setup_repo_with_remote(tmp_path)
    # Simulate a local commit_pending_work() commit on vault
    (vault / "library" / "local.md").write_text("local edit\n", encoding="utf-8")
    _git(vault, "add", ".")
    _git(vault, "commit", "-m", "Commit pending library work")

    # Concurrent remote commit
    (contrib / "inbox" / "remote.md").write_text("remote arrival\n", encoding="utf-8")
    _git(contrib, "add", ".")
    _git(contrib, "commit", "-m", "remote arrival")
    _git(contrib, "push")

    env = _env(tmp_path)
    with patch("reader_mcp.vault_sync.find_git_locks", return_value=None):
        res = vault_sync.sync_vault(vault, trust_repo=True, environ=env)
    assert res["status"] == "blocked_diverged"


def test_git_locks_claimed_and_released_before_return(tmp_path):
    _, vault, _ = _setup_repo_with_remote(tmp_path)
    calls = []
    real_run = subprocess.run

    def spy_run(args, *a, **kw):
        if args and args[0] == "/fake/git-locks":
            calls.append(args[1])
            if args[1] == "claim":
                return subprocess.CompletedProcess(
                    args, 0, stdout=json.dumps({"event": "claimed", "acquisition": "acq-1"}), stderr=""
                )
            return subprocess.CompletedProcess(args, 0, stdout=json.dumps({"event": "released"}), stderr="")
        return real_run(args, *a, **kw)

    env = _env(tmp_path)
    with patch("reader_mcp.vault_sync.find_git_locks", return_value="/fake/git-locks"), \
         patch("reader_mcp.vault_sync.subprocess.run", side_effect=spy_run):
        res = vault_sync.sync_vault(vault, trust_repo=True, environ=env)

    assert res["status"] == "up_to_date"
    assert calls == ["claim", "release"]


def test_busy_when_voice_turn_running(tmp_path):
    _, vault, _ = _setup_repo_with_remote(tmp_path)
    env = _env(tmp_path)
    with patch("reader_mcp.vault_sync.chat_turn_running", return_value=True):
        res = vault_sync.sync_vault(vault, trust_repo=True, environ=env)
    assert res["status"] == "busy"


def test_deferred_tracked_arrival_restored_prevents_blocked_dirty(tmp_path, monkeypatch):
    monkeypatch.delenv("READER_INBOX", raising=False)
    _, vault, _ = _setup_repo_with_remote(tmp_path)
    (vault / "inbox" / "deferred.md").write_text("# Deferred\n", encoding="utf-8")
    _git(vault, "add", ".")
    _git(vault, "commit", "-m", "add tracked arrival")
    _git(vault, "push")

    # Simulate sweep() moving the tracked file into .reader/inbox/
    staged_dir = vault / ".reader" / "inbox"
    staged_dir.mkdir(parents=True, exist_ok=True)
    os.rename(vault / "inbox" / "deferred.md", staged_dir / "deferred.md")

    # Before restore, next sync fails closed with blocked_dirty
    env = _env(tmp_path)
    with patch("reader_mcp.vault_sync.find_git_locks", return_value=None):
        dirty = vault_sync.sync_vault(vault, trust_repo=True, environ=env)
    assert dirty["status"] == "blocked_dirty"

    # After restoring deferred tracked arrival, sync returns up_to_date cleanly
    restored = intake.restore_deferred_tracked_arrivals(vault, ["inbox/deferred.md"])
    assert restored == ["inbox/deferred.md"]
    assert (vault / "inbox" / "deferred.md").is_file()
    assert not (staged_dir / "deferred.md").exists()

    with patch("reader_mcp.vault_sync.find_git_locks", return_value=None):
        clean = vault_sync.sync_vault(vault, trust_repo=True, environ=env)
    assert clean["status"] == "up_to_date"


def test_reader_inbox_env_override_keeps_restore_noop(tmp_path, monkeypatch):
    _, vault, _ = _setup_repo_with_remote(tmp_path)
    (vault / "inbox" / "in-place.md").write_text("# In place\n", encoding="utf-8")
    _git(vault, "add", ".")
    _git(vault, "commit", "-m", "add in-place arrival")
    monkeypatch.setenv("READER_INBOX", "inbox")
    restored = intake.restore_deferred_tracked_arrivals(vault, ["inbox/in-place.md"])
    assert restored == []
    assert (vault / "inbox" / "in-place.md").is_file()


def test_init_records_trust_only_when_git_not_skipped(tmp_path, monkeypatch):
    cfg = tmp_path / "cfg"
    monkeypatch.setenv("READER_CONFIG_DIR", str(cfg))
    monkeypatch.setenv("GIT_AUTHOR_NAME", "Test")
    monkeypatch.setenv("GIT_AUTHOR_EMAIL", "test@example.com")
    monkeypatch.setenv("GIT_COMMITTER_NAME", "Test")
    monkeypatch.setenv("GIT_COMMITTER_EMAIL", "test@example.com")

    fresh = tmp_path / "fresh"
    res_fresh = init_mod.init_vault(fresh, no_open=True)
    assert res_fresh["git_skipped"] is False
    assert vault_config.is_trusted_repo(fresh)

    adopted_untrusted = tmp_path / "adopted-untrusted"
    adopted_untrusted.mkdir()
    _git(adopted_untrusted, "init", "--initial-branch=main")
    (adopted_untrusted / "notes.md").write_text("existing\n", encoding="utf-8")
    res_untrusted = init_mod.init_vault(adopted_untrusted, adopt=True, trust_repo=False, no_open=True)
    assert res_untrusted["git_skipped"] is True
    assert not vault_config.is_trusted_repo(adopted_untrusted)

    adopted_trusted = tmp_path / "adopted-trusted"
    adopted_trusted.mkdir()
    _git(adopted_trusted, "init", "--initial-branch=main")
    (adopted_trusted / "notes.md").write_text("existing\n", encoding="utf-8")
    res_trusted = init_mod.init_vault(adopted_trusted, adopt=True, trust_repo=True, no_open=True)
    assert res_trusted["git_skipped"] is False
    assert vault_config.is_trusted_repo(adopted_trusted)
