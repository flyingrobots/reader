"""`reader doctor`: states, summary, exit status, JSON, deadlines and the no-effect promise.

Every program here is a stand-in shell script in the test's own folder. Nothing asks a real
tool, a daemon or the network."""
import hashlib
import json
import os
from pathlib import Path
from types import SimpleNamespace
import socket
import sys

import pytest

from reader_mcp import cli, doctor
from reader_mcp.companions import Companions, colorful_paths
from reader_mcp.prose import Prose
from reader_mcp.reading import REVISION

REQUIRED = ['python', 'uv', 'git', 'git-identity', 'vault', 'vault-permissions', 'disk']
OPTIONAL = ['cli-claude', 'cli-codex', 'cli-agy',
            'companion-ai-tts', 'companion-colorful', 'companion-wide-md', 'companion-git-locks']
GIT = ('case "$*" in "--version") echo "git version 2.50.0";; "config --get user.name") echo Synthetic;; '
       '"config --get user.email") echo s@example.invalid;; *) exit 1;; esac')
TOOLS = {'uv': 'echo "uv 0.9.0"', 'git': GIT}
AGENTS = {'claude': 'exit 0', 'codex': 'exit 0', 'agy': 'exit 0'}


class RunningSpeech:
    """The AI-TTS port, answering as a running daemon at the supported version."""
    socket_path = None

    def status(self):
        return {'version': '0.2.0', 'held': False, 'playback_state': 'idle'}


def stand_ins(folder, tools, mode=0o755):
    folder.mkdir(parents=True, exist_ok=True)
    for name, body in tools.items():
        (folder / name).write_text(f'#!/bin/sh\n{body}\n')
        (folder / name).chmod(mode)
    return folder


def make_vault(tmp_path):
    root = tmp_path / 'vault'
    (root / 'library').mkdir(parents=True)
    (root / 'inbox').mkdir()
    return root


def host(tmp_path, tools=TOOLS, **overrides):
    """A host with only the stand-ins on PATH, a private home, and every optional part hidden."""
    (tmp_path / 'home').mkdir(parents=True, exist_ok=True)
    environ = {'PATH': str(stand_ins(tmp_path / 'bin', tools)), 'HOME': str(tmp_path / 'home'),
               'READER_CLI_CANDIDATES': '', 'READER_GIT_LOCKS_CANDIDATES': ''}
    return doctor.Host(**({'environ': environ, 'disk_free': lambda _: 100 * 1024 ** 3} | overrides))


def with_every_part(tmp_path):
    """The vault and host of an installation that has every optional part."""
    root, here = make_vault(tmp_path), host(tmp_path, TOOLS | AGENTS | {
        'colorful': 'echo "colorful 0.4.0"', 'git-locks': 'echo "git-locks 0.7.0"', 'ai-tts': 'exit 0'})
    store = tmp_path / 'store'
    (store / 'objects').mkdir(parents=True)
    (store / 'HEAD').write_text('ref: refs/heads/main\n')
    here.environ['READER_GIT_LOCKS_STORE'] = str(store)
    wide = stand_ins(root / '.reader/tooling/bin', {'wide-md': 'exit 0'}) / 'wide-md'
    (root / '.reader/tooling/installed.json').write_text(json.dumps(
        {'revision': REVISION, 'executable_sha256': hashlib.sha256(wide.read_bytes()).hexdigest()}))
    return root, here


def states(report):
    return {check['id']: check['state'] for check in report['checks']}


def tree(folder):
    """Every path under `folder` with its kind, size, modification time and content hash."""
    return {str(path.relative_to(folder)): (path.is_dir(), path.lstat().st_size, path.lstat().st_mtime_ns,
                                            hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None)
            for path in sorted(folder.rglob('*'))}


def run_cli(monkeypatch, capsys, here, *argv):
    """Exit status and stdout of `reader <argv>` in the environment of `here`."""
    for name in ('READER_ROOT', 'READER_COLORFUL', 'READER_GIT_LOCKS', 'READER_GIT_LOCKS_STORE', 'GIT_LOCKS_STORE'):
        monkeypatch.delenv(name, raising=False)
    for name, value in here.environ.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv('AI_TTS_SOCKET', str(Path(here.environ['HOME']) / 'no-ai-tts.sock'))
    monkeypatch.setattr(doctor.shutil, 'disk_usage', lambda path: SimpleNamespace(free=here.disk_free(path)))
    monkeypatch.setattr(sys, 'argv', ['reader', *argv])
    with pytest.raises(SystemExit) as stop:
        cli.main()
    return stop.value.code, capsys.readouterr().out


def test_every_part_present_reports_every_check_ok(tmp_path):
    root, here = with_every_part(tmp_path)
    report = doctor.report(root, here, RunningSpeech())
    assert states(report) == dict.fromkeys(REQUIRED + OPTIONAL, 'ok')
    assert report['version'] == 1 and report['ready'] is True
    assert report['summary'] | {'text': None} == {
        'ok': 14, 'recommended': 0, 'not_configured': 0, 'problem': 0, 'text': None}


def test_install_with_no_ai_part_is_ready_and_exits_zero(tmp_path, monkeypatch, capsys):
    status, out = run_cli(monkeypatch, capsys, host(tmp_path), '--root', str(make_vault(tmp_path)), 'doctor', '--json')
    report = json.loads(out)
    assert states(report) == dict.fromkeys(REQUIRED, 'ok') | dict.fromkeys(OPTIONAL, 'not_configured')
    assert (status, report['ready'], report['summary']['not_configured'], report['summary']['problem']) == (0, True, 7, 0)
    assert report['summary']['text'].startswith('Reader is ready to use')


def test_missing_required_programs_are_problems_and_exit_one(tmp_path, monkeypatch, capsys):
    status, out = run_cli(monkeypatch, capsys, host(tmp_path, tools={}), '--root', str(make_vault(tmp_path)), 'doctor', '--json')
    report = json.loads(out)
    # git-identity is left out: it depends on the failed git check.
    assert states(report) == ({'python': 'ok', 'uv': 'problem', 'git': 'problem', 'vault': 'ok', 'vault-permissions': 'ok',
                               'disk': 'ok'} | dict.fromkeys(OPTIONAL, 'not_configured'))
    assert (status, report['ready'], report['summary']['problem']) == (1, False, 2)


def test_no_vault_is_a_problem_and_vault_checks_are_left_out(tmp_path, monkeypatch, capsys):
    status, out = run_cli(monkeypatch, capsys, host(tmp_path), 'doctor', '--json')
    assert states(json.loads(out)) == {'python': 'ok', 'uv': 'ok', 'git': 'ok', 'git-identity': 'ok', 'vault': 'problem'}
    assert status == 1



def test_doctor_uses_the_user_default_and_reports_damaged_settings(tmp_path, monkeypatch, capsys):
    from reader_mcp.vault_config import record_default

    here = host(tmp_path)
    here.environ['READER_CONFIG_DIR'] = str(tmp_path / 'settings')
    root = make_vault(tmp_path)
    settings = record_default(root, here.environ)
    status, out = run_cli(monkeypatch, capsys, here, 'doctor', '--json')
    assert status == 0 and states(json.loads(out))['vault'] == 'ok'
    settings.write_text('{invalid')
    status, out = run_cli(monkeypatch, capsys, here, 'doctor', '--json')
    report = json.loads(out)
    vault = next(check for check in report['checks'] if check['id'] == 'vault')
    assert status == 1 and vault['state'] == 'problem' and 'config.json' in vault['detail']


def test_vault_without_a_library_folder_is_a_problem(tmp_path):
    (tmp_path / 'empty').mkdir()
    assert states(doctor.report(tmp_path / 'empty', host(tmp_path)))['vault'] == 'problem'


def test_vault_reader_cannot_write_is_a_problem(tmp_path):
    here = host(tmp_path, access=lambda path, mode: not mode & os.W_OK)
    assert states(doctor.report(make_vault(tmp_path), here))['vault-permissions'] == 'problem'


def test_python_older_than_the_floor_is_a_problem(tmp_path):
    report = doctor.report(make_vault(tmp_path), host(tmp_path, version_info=(3, 9, 6)))
    assert (states(report)['python'], report['ready']) == ('problem', False)


def test_git_without_an_identity_is_a_recommendation_and_reader_stays_ready(tmp_path):
    tools = TOOLS | {'git': 'case "$*" in "--version") echo "git version 2.50.0";; *) exit 1;; esac'}
    report = doctor.report(make_vault(tmp_path), host(tmp_path, tools))
    assert (states(report)['git-identity'], report['ready'], report['summary']['recommended']) == ('recommended', True, 1)


def test_low_free_disk_is_a_recommendation(tmp_path):
    here = host(tmp_path, disk_free=lambda path: 1024 ** 3)
    assert states(doctor.report(make_vault(tmp_path), here))['disk'] == 'recommended'


def test_voice_command_on_path_that_is_not_executable_is_not_configured(tmp_path):
    here = host(tmp_path)
    stand_ins(tmp_path / 'bin', {'claude': 'exit 0'}, mode=0o644)
    report = doctor.report(make_vault(tmp_path), here)
    assert (states(report)['cli-claude'], report['ready']) == ('not_configured', True)


def test_programs_are_found_on_a_path_with_a_space(tmp_path):
    here = host(tmp_path / 'folder with space')
    report = doctor.report(make_vault(tmp_path), here)
    assert {key: states(report)[key] for key in ('uv', 'git', 'git-identity')} == dict.fromkeys(('uv', 'git', 'git-identity'), 'ok')


def test_program_that_outlasts_its_deadline_is_stopped_and_reported(tmp_path):
    # Without the deadline this stand-in would answer after 30 s and the check would read ok.
    ticks = iter(range(0, 10_000, 10))
    here = host(tmp_path, TOOLS | {'git': '/bin/sleep 30\necho "git version 2.50.0"'}, monotonic=lambda: next(ticks))
    assert states(doctor.report(make_vault(tmp_path), here))['git'] == 'problem'




def test_relative_git_on_path_is_used_from_the_vault(tmp_path, monkeypatch):
    here = host(tmp_path)
    here.environ['PATH'] = 'bin'
    monkeypatch.chdir(tmp_path)
    assert states(doctor.report(make_vault(tmp_path), here))['git-identity'] == 'ok'


def test_vault_lookup_permission_error_is_reported(tmp_path, monkeypatch):
    root = make_vault(tmp_path)
    is_symlink = Path.is_symlink

    def check(path):
        if path == root / 'library':
            raise PermissionError('search permission is missing')
        return is_symlink(path)

    monkeypatch.setattr(Path, 'is_symlink', check)
    report = doctor.report(root, host(tmp_path))
    assert states(report)['vault'] == 'problem'
    assert 'vault-permissions' not in states(report) and 'git-identity' not in states(report)
    assert not report['ready']



def test_probe_deadline_applies_to_readable_stdout(tmp_path, monkeypatch):
    here = host(tmp_path, monotonic=iter((0, 10, 20)).__next__)
    popen = doctor.subprocess.Popen

    def start_with_available_output(*args, **kwargs):
        process = popen(*args, **kwargs)
        assert process.wait(timeout=2) == 0
        return process

    monkeypatch.setattr(doctor.subprocess, 'Popen', start_with_available_output)
    with pytest.raises(doctor.ProbeFailed, match='did not answer'):
        doctor.ask(here, [str(tmp_path / 'bin/git'), '--version'])


def test_probe_deadline_covers_stdout_inherited_by_a_child(tmp_path, monkeypatch):
    tools = TOOLS | {'git': '/bin/sleep 1 &\necho "git version 2.50.0"'}
    popen = doctor.subprocess.Popen

    def start_with_exited_parent(*args, **kwargs):
        process = popen(*args, **kwargs)
        assert process.wait(timeout=2) == 0
        return process

    monkeypatch.setattr(doctor.subprocess, 'Popen', start_with_exited_parent)
    ticks = iter(range(0, 10_000, 10))
    here = host(tmp_path, tools, monotonic=lambda: next(ticks))
    with pytest.raises(doctor.ProbeFailed, match='did not answer'):
        doctor.ask(here, [str(tmp_path / 'bin/git'), '--version'])


def test_companion_states_come_from_the_probes_reader_admin_uses(tmp_path):
    root, here = with_every_part(tmp_path)
    (root / '.reader/tooling/installed.json').write_text('{}')  # wide-md no longer matches its pin
    (tmp_path / 'bin/git-locks').unlink()
    prose = Prose(environ=here.environ)
    prose.configured = lambda: colorful_paths(root)
    admin = {item['name']: item['state'] for item in Companions(root, prose=prose, environ=here.environ).status()['companions']}
    mine = states(doctor.report(root, here))
    # Oracle: the documented mapping of Reader Admin's companion states to doctor states.
    expected = {'installed': 'ok', 'missing': 'not_configured', 'too-old': 'recommended', 'not-running': 'recommended'}
    assert {name: mine['companion-' + name] for name in admin} == {name: expected[state] for name, state in admin.items()}
    assert set(admin.values()) == {'installed', 'missing', 'too-old', 'not-running'}, 'the fixture covers each mapped state'


def test_every_check_says_what_it_looked_for_enables_and_how_to_repair(tmp_path):
    report = doctor.report(make_vault(tmp_path), host(tmp_path))
    blank = [(check['id'], field) for check in report['checks'] for field in ('name', 'detail', 'enables', 'repair')
             if not check[field].strip()]
    assert len(report['checks']) == 14 and blank == []


def test_text_output_has_one_line_per_check_and_ends_with_the_summary(tmp_path, monkeypatch, capsys):
    root = make_vault(tmp_path)
    status, out = run_cli(monkeypatch, capsys, host(tmp_path), '--root', str(root), 'doctor')
    lines = out.splitlines()
    report = doctor.report(root, host(tmp_path))
    assert [line.split()[:2] for line in lines[:14]] == [[check['state'], check['id']] for check in report['checks']]
    assert (status, lines[-1]) == (0, report['summary']['text'])


@pytest.mark.parametrize('fixture', ['bare', 'every part'])
def test_doctor_changes_no_file_and_opens_no_network_socket(tmp_path, monkeypatch, fixture):
    root, here = with_every_part(tmp_path) if fixture == 'every part' else (make_vault(tmp_path), host(tmp_path))
    opened = []

    class Recorded(socket.socket):
        def __init__(self, family=socket.AF_INET, *args, **kwargs):
            opened.append(family)
            super().__init__(family, *args, **kwargs)

    monkeypatch.setattr(socket, 'socket', Recorded)
    monkeypatch.setattr(socket, 'getaddrinfo', lambda *args, **kwargs: opened.append('lookup') or [])
    before = tree(tmp_path)
    doctor.report(root, here)
    assert tree(tmp_path) == before, 'doctor created, removed or rewrote a file'
    assert len(before) >= 6 and [family for family in opened if family != socket.AF_UNIX] == []
