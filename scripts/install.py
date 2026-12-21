#!/usr/bin/env python3
"""Bind this code checkout to a private vault and install its local MCP integrations (Codex, Claude Code, or print config)."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile

SKILLS = ('reader', 'upkeep', 'reflective-reading', 'you-got-mail')


def _check_skills(code: Path, vault: Path, skills_dir: Path, *, replace_existing: bool) -> list[tuple[Path, Path]]:
    links = []
    for name in SKILLS:
        link, target = skills_dir / name, code / 'skills' / name
        if link.exists() or link.is_symlink():
            if not link.is_symlink() or link.resolve() not in (target, vault / 'skills' / name):
                sys.exit(f'Refusing to replace an unrelated skill: {link}')
            if link.resolve() != target and not replace_existing:
                sys.exit("Pass --replace-existing to migrate this vault's existing skills.")
        links.append((link, target))
    return links


def _apply_skills(links: list[tuple[Path, Path]]):
    for link, target in links:
        link.parent.mkdir(parents=True, exist_ok=True)
        if link.is_symlink() and link.resolve() == target:
            continue
        pending = link.with_name(link.name + '.reader-install')
        if pending.exists() or pending.is_symlink():
            sys.exit(f'Existing installation temporary path: {pending}')
        pending.symlink_to(target, target_is_directory=True)
        os.replace(pending, link)


def _check_existing_codex(codex: str, command: list[str], vault: Path, *, replace_existing: bool) -> tuple[bool, bool, list[str]]:
    """Return (needs_add, replace, old_command)."""
    existing = subprocess.run([codex, 'mcp', 'get', 'reader', '--json'], capture_output=True, text=True)
    old = [str(vault / '.venv/bin/python'), '-m', 'reader_mcp.cli', '--root', str(vault), 'serve']
    if existing.returncode == 0:
        transport = json.loads(existing.stdout).get('transport', {})
        if transport.get('command') == command[0] and transport.get('args') == command[1:]:
            return False, False, old
        if not replace_existing or transport.get('command') != old[0] or transport.get('args') != old[1:]:
            sys.exit('Refusing to replace a different MCP server named reader.')
        return True, True, old
    if 'No MCP server named' not in existing.stderr:
        sys.exit(existing.stderr or 'Could not inspect MCP configuration.')
    return True, False, old


def _parse_claude_command(output: str) -> list[str] | None:
    """Extract command argv from `claude mcp get reader` output (JSON or human text)."""
    stripped = output.strip()
    if stripped.startswith('{'):
        try:
            data = json.loads(stripped)
            cmd = data.get('command')
            args = data.get('args') or []
            if isinstance(cmd, str) and isinstance(args, list):
                return [cmd, *[str(a) for a in args]]
        except ValueError:
            pass
    cmd_tokens: list[str] = []
    args_tokens: list[str] = []
    for line in output.splitlines():
        s = line.strip()
        low = s.lower()
        if low.startswith('command:'):
            raw = s.split(':', 1)[1].strip()
            if raw:
                try:
                    cmd_tokens = shlex.split(raw)
                except ValueError:
                    cmd_tokens = raw.split()
        elif low.startswith('args:'):
            raw = s.split(':', 1)[1].strip()
            if raw:
                try:
                    args_tokens = shlex.split(raw)
                except ValueError:
                    args_tokens = raw.split()
    return (cmd_tokens + args_tokens) if cmd_tokens else None


def _root_arg(argv: list[str] | None) -> str | None:
    if not argv or '--root' not in argv:
        return None
    idx = argv.index('--root')
    return argv[idx + 1] if idx + 1 < len(argv) else None


def _parse_claude_scope(output: str) -> str | None:
    stripped = output.strip()
    if stripped.startswith('{'):
        try:
            data = json.loads(stripped)
            scope = data.get('scope')
            if isinstance(scope, str):
                return scope.strip().lower()
        except ValueError:
            pass
    for line in output.splitlines():
        s = line.strip()
        if s.lower().startswith('scope:'):
            return s.split(':', 1)[1].strip().lower().split()[0]
    return None


def _is_reader_command_for_vault(argv: list[str] | None, vault: Path) -> bool:
    return bool(argv and len(argv) == 6 and argv[1:] == ['-m', 'reader_mcp.cli', '--root', str(vault), 'serve'])


def _check_existing_claude(claude: str, command: list[str], vault: Path, *, replace_existing: bool) -> tuple[bool, bool, list[str] | None]:
    """Return (needs_add, replace, old_command)."""
    existing = subprocess.run([claude, 'mcp', 'get', 'reader'], capture_output=True, text=True)
    if existing.returncode == 0:
        combined = existing.stdout + '\n' + existing.stderr
        found = _parse_claude_command(combined)
        scope = _parse_claude_scope(combined)
        # Only skip or replace when the inspected registration is actually user-scoped.
        if scope is not None and scope != 'user':
            return True, False, None
        if found == command:
            return False, False, found
        if not _is_reader_command_for_vault(found, vault):
            sys.exit('Refusing to replace a different Claude Code MCP server named reader.')
        if not replace_existing:
            sys.exit("Pass --replace-existing to migrate this vault's existing Claude Code MCP server.")
        return True, True, found
    stderr_lower = existing.stderr.lower()
    if 'no mcp server named' not in stderr_lower and 'not found' not in stderr_lower:
        sys.exit(existing.stderr or 'Could not inspect Claude Code MCP configuration.')
    return True, False, None


def _apply_mcp(cli: str, command: list[str], *, needs_add: bool, replace: bool, old: list[str] | None, scope: str | None = None):
    scope_args = ['--scope', scope] if scope else []
    if replace:
        subprocess.run([cli, 'mcp', 'remove', *scope_args, 'reader'], check=True)
    if needs_add:
        try:
            subprocess.run([cli, 'mcp', 'add', *scope_args, 'reader', '--', *command], check=True)
        except subprocess.CalledProcessError:
            if replace and old:
                subprocess.run([cli, 'mcp', 'add', *scope_args, 'reader', '--', *old], check=True)
            raise


def _confirm(agents: list[str], vault: Path, *, yes: bool):
    summary = (
        f"Reader will register the MCP server and skills for: {', '.join(agents)}\n"
        f"Vault path: {vault}\n"
        "Authority: the registered agent can read and write this vault, and document text may be sent to that agent's provider.\n"
    )
    if yes:
        print(summary, file=sys.stderr)
        return
    if not sys.stdin.isatty():
        sys.exit(summary + 'Refusing to modify agent configuration without a terminal or --yes.')
    print(summary, file=sys.stderr)
    answer = input('Proceed? [y/N]: ').strip().lower()
    if answer not in ('y', 'yes'):
        sys.exit('Cancelled; no agent configuration was changed.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--vault', required=True, type=Path)
    parser.add_argument('--agent', action='append', choices=('codex', 'claude', 'print'),
                        help='Target agent (repeatable). Defaults to all supported agents found on PATH.')
    parser.add_argument('--replace-existing', action='store_true', help='Replace integrations belonging to this same vault')
    parser.add_argument('--yes', action='store_true', help='Confirm modifying agent configuration without prompting')
    args = parser.parse_args()

    code = Path(__file__).resolve().parents[1]
    vault = args.vault.expanduser().resolve(strict=True)
    if vault == code or not (vault / 'library').is_dir():
        sys.exit('Choose a separate existing vault with a library/ folder.')
    python = code / '.venv/bin/python'
    if not python.is_file():
        sys.exit('Run uv sync --locked in the code checkout first.')
    command = [str(python), '-m', 'reader_mcp.cli', '--root', str(vault), 'serve']

    selected = list(dict.fromkeys(args.agent)) if args.agent else None
    if selected is None:
        selected = []
        for candidate in ('codex', 'claude'):
            if shutil.which(candidate):
                selected.append(candidate)
            else:
                print(f'{candidate}: not found on PATH (skipped)', file=sys.stderr)
        if not selected:
            sys.exit('Neither codex nor claude was found on PATH. Pass --agent print for manual MCP configuration.')

    print_mode = 'print' in selected
    if selected == ['print']:
        print(json.dumps({'mcpServers': {'reader': {'command': command[0], 'args': command[1:]}}}, indent=2))
        return

    install_targets = [a for a in selected if a in ('codex', 'claude')]
    bins = {}
    for target in install_targets:
        found = shutil.which(target)
        if not found:
            sys.exit(f'{target} must be available on PATH.')
        bins[target] = found

    _confirm(install_targets, vault, yes=args.yes)

    # Preflight ALL registrations and skill paths BEFORE writing .reader/config.json.
    plans = {}
    for target in install_targets:
        if target == 'codex':
            home = Path(os.environ.get('CODEX_HOME', str(Path.home() / '.codex')))
            links = _check_skills(code, vault, home / 'skills', replace_existing=args.replace_existing)
            needs_add, replace, old = _check_existing_codex(bins[target], command, vault, replace_existing=args.replace_existing)
        else:
            home = Path(os.environ.get('CLAUDE_CONFIG_DIR', str(Path.home() / '.claude')))
            links = _check_skills(code, vault, home / 'skills', replace_existing=args.replace_existing)
            needs_add, replace, old = _check_existing_claude(bins[target], command, vault, replace_existing=args.replace_existing)
        plans[target] = (links, needs_add, replace, old)

    runtime = code / '.reader'
    runtime.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w', dir=runtime, delete=False) as out:
        json.dump({'vault': str(vault)}, out)
        temporary = Path(out.name)
    os.replace(temporary, runtime / 'config.json')

    for target in install_targets:
        links, needs_add, replace, old = plans[target]
        _apply_mcp(bins[target], command, needs_add=needs_add, replace=replace, old=old,
                   scope='user' if target == 'claude' else None)
        _apply_skills(links)

    if print_mode:
        print(json.dumps({'mcpServers': {'reader': {'command': command[0], 'args': command[1:]}}}, indent=2))

    info_stream = sys.stderr if print_mode else sys.stdout
    # Reader SSH keys name this launcher, so moving the checkout only needs this step again.
    try:
        spec = importlib.util.spec_from_file_location('reader_remote', code / 'skills/reader/scripts/remote.py')
        remote = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(remote)
        launcher = remote.write_launcher(code / 'skills/reader/scripts/reader.py')
        print(f'Stable launcher: {launcher}', file=info_stream)
    except (ValueError, OSError) as exc:
        print(f'Stable launcher not written: {exc}', file=sys.stderr)
    print(f"Reader code: {code}\nPrivate vault: {vault}\nMCP and four skills installed for: {', '.join(install_targets)}.", file=info_stream)


if __name__ == '__main__':
    main()
