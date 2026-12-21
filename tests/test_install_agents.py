"""Tests for scripts/install.py --agent codex|claude|print (#455)."""
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys

REPO = Path(__file__).resolve().parents[1]


def _make_temp_code(tmp_path: Path) -> Path:
    code = tmp_path / "code"
    (code / "scripts").mkdir(parents=True)
    shutil.copy2(REPO / "scripts" / "install.py", code / "scripts" / "install.py")
    (code / "scripts" / "reader_paths.py").write_text(
        "from pathlib import Path\n", encoding="utf-8"
    )
    py_dir = code / ".venv" / "bin"
    py_dir.mkdir(parents=True)
    py = py_dir / "python"
    py.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    py.chmod(py.stat().st_mode | stat.S_IXUSR)
    for skill in ("reader", "upkeep", "reflective-reading", "you-got-mail"):
        d = code / "skills" / skill
        d.mkdir(parents=True)
        (d / "SKILL.md").write_text(f"# {skill}\n", encoding="utf-8")
    remote_dir = code / "skills" / "reader" / "scripts"
    remote_dir.mkdir(parents=True)
    shutil.copy2(REPO / "skills" / "reader" / "scripts" / "remote.py", remote_dir / "remote.py")
    (remote_dir / "reader.py").write_text("#!/usr/bin/env python3\n", encoding="utf-8")
    return code / "scripts" / "install.py"


def _make_fake_cli(bin_dir: Path, name: str, log_path: Path):
    cli = bin_dir / name
    cli.write_text(
        f"""#!/usr/bin/env python3
import json, sys
from pathlib import Path
args = sys.argv[1:]
log = Path({str(log_path)!r})
entries = json.loads(log.read_text()) if log.exists() else []
entries.append(({name!r}, args))
log.write_text(json.dumps(entries))
if args[:3] == ['mcp', 'get', 'reader']:
    sys.stderr.write('No MCP server named reader\\n')
    sys.exit(1)
sys.exit(0)
""",
        encoding="utf-8",
    )
    cli.chmod(cli.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def _vault(tmp_path: Path) -> Path:
    v = tmp_path / "vault"
    (v / "library").mkdir(parents=True)
    return v


def test_agent_print_outputs_config_without_mutating_home(tmp_path):
    script = _make_temp_code(tmp_path)
    vault = _vault(tmp_path)
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    env = {**os.environ, "HOME": str(fake_home), "PATH": "/usr/bin:/bin"}
    res = subprocess.run(
        [sys.executable, str(script), "--vault", str(vault), "--agent", "print"],
        capture_output=True, text=True, env=env,
    )
    assert res.returncode == 0, res.stderr
    payload = json.loads(res.stdout)
    assert "mcpServers" in payload
    assert "reader" in payload["mcpServers"]
    assert str(vault.resolve()) in payload["mcpServers"]["reader"]["args"]
    assert not list(fake_home.iterdir())


def test_non_tty_without_yes_refuses_before_modifying_agent(tmp_path):
    script = _make_temp_code(tmp_path)
    vault = _vault(tmp_path)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = tmp_path / "calls.json"
    _make_fake_cli(bin_dir, "claude", log)
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    env = {
        **os.environ,
        "HOME": str(fake_home),
        "PATH": f"{bin_dir}:/usr/bin:/bin",
        "CLAUDE_CONFIG_DIR": str(fake_home / ".claude"),
    }
    res = subprocess.run(
        [sys.executable, str(script), "--vault", str(vault), "--agent", "claude"],
        input="", capture_output=True, text=True, env=env,
    )
    assert res.returncode != 0
    assert str(vault.resolve()) in (res.stderr + res.stdout)
    assert not log.exists()


def test_claude_only_installs_mcp_and_skills_with_yes(tmp_path):
    script = _make_temp_code(tmp_path)
    vault = _vault(tmp_path)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = tmp_path / "calls.json"
    _make_fake_cli(bin_dir, "claude", log)
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    claude_dir = fake_home / ".claude"
    env = {
        **os.environ,
        "HOME": str(fake_home),
        "PATH": f"{bin_dir}:/usr/bin:/bin",
        "CLAUDE_CONFIG_DIR": str(claude_dir),
    }
    res = subprocess.run(
        [sys.executable, str(script), "--vault", str(vault), "--agent", "claude", "--yes"],
        capture_output=True, text=True, env=env,
    )
    assert res.returncode == 0, res.stderr
    calls = json.loads(log.read_text())
    assert any(name == "claude" and args[:5] == ["mcp", "add", "--scope", "user", "reader"] for name, args in calls)
    for skill in ("reader", "upkeep", "reflective-reading", "you-got-mail"):
        assert (claude_dir / "skills" / skill).is_symlink()


def test_combined_print_and_claude_keeps_stdout_valid_json(tmp_path):
    script = _make_temp_code(tmp_path)
    vault = _vault(tmp_path)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = tmp_path / "calls.json"
    _make_fake_cli(bin_dir, "claude", log)
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    env = {
        **os.environ,
        "HOME": str(fake_home),
        "PATH": f"{bin_dir}:/usr/bin:/bin",
        "CLAUDE_CONFIG_DIR": str(fake_home / ".claude"),
    }
    res = subprocess.run(
        [sys.executable, str(script), "--vault", str(vault), "--agent", "claude", "--agent", "print", "--yes"],
        capture_output=True, text=True, env=env,
    )
    assert res.returncode == 0, res.stderr
    payload = json.loads(res.stdout)
    assert "mcpServers" in payload
    assert "reader" in payload["mcpServers"]


def test_claude_prefix_collision_vault_is_refused(tmp_path):
    script = _make_temp_code(tmp_path)
    vault = _vault(tmp_path)
    other_vault = tmp_path / "vault-other"
    (other_vault / "library").mkdir(parents=True)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    cli = bin_dir / "claude"
    cli.write_text(
        f"""#!/usr/bin/env python3
import json, sys
args = sys.argv[1:]
if args[:3] == ['mcp', 'get', 'reader']:
    print(json.dumps({{'command': '/some/python', 'args': ['-m', 'reader_mcp.cli', '--root', {str(other_vault.resolve())!r}, 'serve']}}))
    sys.exit(0)
sys.exit(0)
""",
        encoding="utf-8",
    )
    cli.chmod(cli.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    env = {
        **os.environ,
        "HOME": str(fake_home),
        "PATH": f"{bin_dir}:/usr/bin:/bin",
        "CLAUDE_CONFIG_DIR": str(fake_home / ".claude"),
    }
    res = subprocess.run(
        [sys.executable, str(script), "--vault", str(vault), "--agent", "claude", "--yes"],
        capture_output=True, text=True, env=env,
    )
    assert res.returncode != 0
    assert "different Claude Code MCP server" in res.stderr


def test_claude_command_and_args_text_parsed(tmp_path):
    import importlib.util
    script = _make_temp_code(tmp_path)
    spec = importlib.util.spec_from_file_location("install_mod", script)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    out = "reader:\n  Command: /some/python\n  Args: -m reader_mcp.cli --root /v/mine serve\n"
    parsed = mod._parse_claude_command(out)
    assert parsed == ["/some/python", "-m", "reader_mcp.cli", "--root", "/v/mine", "serve"]
    assert mod._root_arg(parsed) == "/v/mine"
    assert mod._is_reader_command_for_vault(parsed, Path("/v/mine")) is True
    assert mod._is_reader_command_for_vault(["other-server", "--root", "/v/mine"], Path("/v/mine")) is False
    assert mod._parse_claude_scope("reader:\n  Scope: Local config (private to you in this project)\n") == "local"
    assert mod._parse_claude_scope("reader:\n  Scope: User config\n") == "user"
