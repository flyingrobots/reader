#!/usr/bin/env python3
"""Bind this code checkout to a private vault and install its local MCP integrations (Codex, Claude Code, or print config)."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

SKILLS = ('reader', 'upkeep', 'reflective-reading', 'you-got-mail')


def _link_skills(code: Path, vault: Path, skills_dir: Path, *, replace_existing: bool):
    links = []
    for name in SKILLS:
        link, target = skills_dir / name, code / 'skills' / name
        if link.exists() or link.is_symlink():
            if not link.is_symlink() or link.resolve() not in (target, vault / 'skills' / name):
                sys.exit(f'Refusing to replace an unrelated skill: {link}')
            if link.resolve() != target and not replace_existing:
                sys.exit("Pass --replace-existing to migrate this vault's existing skills.")
        links.append((link, target))
    for link, target in links:
        link.parent.mkdir(parents=True, exist_ok=True)
        if link.is_symlink() and link.resolve() == target:
            continue
        pending = link.with_name(link.name + '.reader-install')
        if pending.exists() or pending.is_symlink():
            sys.exit(f'Existing installation temporary path: {pending}')
        pending.symlink_to(target, target_is_directory=True)
        os.replace(pending, link)


def _check_existing_codex(codex: str, command: list[str], vault: Path, *, replace_existing: bool) -> tuple[int, bool, list[str]]:
    existing = subprocess.run([codex, 'mcp', 'get', 'reader', '--json'], capture_output=True, text=True)
    old = [str(vault / '.venv/bin/python'), '-m', 'reader_mcp.cli', '--root', str(vault), 'serve']
    replace = False
    if existing.returncode == 0:
        transport = json.loads(existing.stdout).get('transport', {})
        if transport.get('command') != command[0] or transport.get('args') != command[1:]:
            if not replace_existing or transport.get('command') != old[0] or transport.get('args') != old[1:]:
                sys.exit('Refusing to replace a different MCP server named reader.')
            replace = True
    elif 'No MCP server named' not in existing.stderr:
        sys.exit(existing.stderr or 'Could not inspect MCP configuration.')
    return existing.returncode, replace, old


def _install_codex(code: Path, vault: Path, command: list[str], codex: str, *, replace_existing: bool):
    home = Path(os.environ.get('CODEX_HOME', str(Path.home() / '.codex')))
    rc, replace, old = _check_existing_codex(codex, command, vault, replace_existing=replace_existing)
    if replace:
        subprocess.run([codex, 'mcp', 'remove', 'reader'], check=True)
    if replace or rc:
        try:
            subprocess.run([codex, 'mcp', 'add', 'reader', '--', *command], check=True)
        except subprocess.CalledProcessError:
            if replace:
                subprocess.run([codex, 'mcp', 'add', 'reader', '--', *old], check=True)
            raise
    _link_skills(code, vault, home / 'skills', replace_existing=replace_existing)


def _install_claude(code: Path, vault: Path, command: list[str], claude: str, *, replace_existing: bool):
    home = Path(os.environ.get('CLAUDE_CONFIG_DIR', str(Path.home() / '.claude')))
    existing = subprocess.run([claude, 'mcp', 'get', 'reader'], capture_output=True, text=True)
    if existing.returncode == 0:
        output = existing.stdout + existing.stderr
        if str(vault) not in output:
            sys.exit('Refusing to replace a different Claude Code MCP server named reader.')
        if not replace_existing and command[0] not in output:
            sys.exit("Pass --replace-existing to migrate this vault's existing Claude Code MCP server.")
        subprocess.run([claude, 'mcp', 'remove', 'reader'], check=True)
    elif 'No MCP server named' not in existing.stderr and 'not found' not in existing.stderr.lower():
        sys.exit(existing.stderr or 'Could not inspect Claude Code MCP configuration.')
    subprocess.run([claude, 'mcp', 'add', 'reader', '--', *command], check=True)
    _link_skills(code, vault, home / 'skills', replace_existing=replace_existing)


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

    runtime = code / '.reader'
    runtime.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w', dir=runtime, delete=False) as out:
        json.dump({'vault': str(vault)}, out)
        temporary = Path(out.name)
    os.replace(temporary, runtime / 'config.json')

    for target in install_targets:
        if target == 'codex':
            _install_codex(code, vault, command, bins[target], replace_existing=args.replace_existing)
        elif target == 'claude':
            _install_claude(code, vault, command, bins[target], replace_existing=args.replace_existing)

    if 'print' in selected:
        print(json.dumps({'mcpServers': {'reader': {'command': command[0], 'args': command[1:]}}}, indent=2))

    # Reader SSH keys name this launcher, so moving the checkout only needs this step again.
    try:
        spec = importlib.util.spec_from_file_location('reader_remote', code / 'skills/reader/scripts/remote.py')
        remote = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(remote)
        launcher = remote.write_launcher(code / 'skills/reader/scripts/reader.py')
        print(f'Stable launcher: {launcher}')
    except (ValueError, OSError) as exc:
        print(f'Stable launcher not written: {exc}', file=sys.stderr)
    print(f"Reader code: {code}\nPrivate vault: {vault}\nMCP and four skills installed for: {', '.join(install_targets)}.")


if __name__ == '__main__':
    main()
