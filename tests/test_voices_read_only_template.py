"""The starter registry template gives every voice read-only authority (#452).

The rules below come from each CLI's own `--help` text, for the versions that
docs/web.md names. A voice whose CLI has no rule here fails the test: add a CLI
only with arguments its help text shows to be read-only.
"""
import json
from pathlib import Path
import shutil

import pytest

from reader_mcp import voices as voice_tools

TEMPLATES = Path(__file__).resolve().parents[1] / 'templates'
# Arguments and values that grant writing, approval or a wider sandbox in Claude Code, Codex or agy.
GRANTS = {
    '--dangerously-skip-permissions', '--allow-dangerously-skip-permissions', '--dangerously-bypass-approvals-and-sandbox',
    '--dangerously-bypass-hook-trust', '--approve-for-me', '--full-auto', '--yolo', '--trust', '--add-dir', '{sandbox_add_dirs}',
    '--permission-mode', '--allowedTools', '--allowed-tools', '--mode', '--settings', '--mcp-config', '--plugin-dir',
    '--plugin-url', '--agents', '--enable', '--profile', 'workspace-write', 'danger-full-access',
    'bypassPermissions', 'acceptEdits', 'accept-edits', 'dontAsk',
}


def value(argv, flag):
    """The single value of `flag`; a repeated flag is ambiguous, so it is refused."""
    assert argv.count(flag) == 1, f'{flag} must appear exactly once'
    return argv[argv.index(flag) + 1]


def codex_is_read_only(argv):
    assert argv[0] == 'exec' and value(argv, '--sandbox') == 'read-only'
    # Every -c override is listed here, so a new one cannot widen the sandbox unseen.
    assert [argv[i + 1] for i, a in enumerate(argv) if a in ('-c', '--config')] == ['approval_policy="never"']
    assert not any(a == '-s' or a.startswith(('--sandbox=', '--config=')) for a in argv), 'one spelling of each option'


def claude_is_read_only(argv):
    assert value(argv, '--tools') == 'Read', 'only the built-in Read tool is available'
    assert '--strict-mcp-config' in argv, 'no MCP server is loaded'
    assert value(argv, '--permission-prompts') == 'none', 'nothing can approve a permission request'


READ_ONLY = {'codex': codex_is_read_only, 'claude': claude_is_read_only}


def load(tmp_path, name):
    shutil.copy(TEMPLATES / name, tmp_path / 'voices.json')
    return voice_tools.Registry(tmp_path).load()


def test_read_only_template_passes_registry_validation(tmp_path):
    registry = load(tmp_path, 'voices.read-only.json')
    assert registry['configured'] and registry['workstation_lock_store'] is None
    voices = registry['voices']
    assert any(not v['manual'] for v in voices), 'the template configures at least one CLI voice'
    assert all(v['enabled'] for v in voices)
    for voice in (v for v in voices if not v['manual']):
        assert voice['stream'] == voice['cli'] and not voice['sandbox_add_dirs']
        assert voice['persona'].get('text') and not voice['persona'].get('agents_md_section'), 'a new vault has no AGENTS.md sections'


def test_read_only_template_grants_no_write_or_commit_authority(tmp_path):
    for voice in load(tmp_path, 'voices.read-only.json')['voices']:
        if voice['manual']:
            assert voice['argv'] == []
            continue
        assert voice['cli'] in READ_ONLY, f'{voice["cli"]} has no established read-only arguments; omit the voice'
        argv = voice['argv']
        granted = [a for a in argv if a in GRANTS or a.startswith('--dangerously') or a.split('=', 1)[0] in GRANTS]
        assert not granted, f'{voice["name"]}: {granted}'
        READ_ONLY[voice['cli']](argv)


def test_read_only_template_omits_a_cli_without_a_read_only_argument(tmp_path):
    """agy 1.5.25 documents no read-only argument, so the starter template has no agy voice."""
    assert 'agy' not in {v['cli'] for v in load(tmp_path, 'voices.read-only.json')['voices']}


@pytest.mark.parametrize('cli,argv', [
    ('codex', ['exec', '--sandbox', 'workspace-write', '-c', 'approval_policy="never"', '-']),
    ('codex', ['exec', '--sandbox', 'read-only', '-c', 'approval_policy="never"', '-c', 'sandbox_mode="danger-full-access"', '-']),
    ('codex', ['exec', '-c', 'approval_policy="never"', '-']),
    ('claude', ['-p', '--tools', 'Read,Edit', '--strict-mcp-config', '--permission-prompts', 'none']),
    ('claude', ['-p', '--tools', 'Read', '--permission-prompts', 'none']),
    ('claude', ['-p', '--tools', 'Read', '--strict-mcp-config']),
])
def test_read_only_rules_refuse_a_wider_command(cli, argv):
    """The rules fail on the full-authority shapes, so they can tell the two templates apart."""
    with pytest.raises(AssertionError):
        READ_ONLY[cli](argv)


def test_full_authority_template_is_not_read_only(tmp_path):
    voices = load(tmp_path, 'voices.json')['voices']
    assert any(set(v['argv']) & GRANTS for v in voices), 'the full-authority example still grants writing'
    assert json.loads((TEMPLATES / 'voices.json').read_text())['schema_version'] == 1
