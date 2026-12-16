"""Installation diagnostics for `reader doctor`: one fixed list of checks, their states and a summary.

The command only observes. It reads files, asks installed programs for their version under a
deadline, and may ask the AI-TTS daemon on its local Unix socket whether it is running. It
starts no server, writes no file and opens no network connection. Companion and agent CLI
checks call the probes in `companions.py` that Reader Admin's Companions panel shows, so a
part has one check, not two. Identifiers and the JSON layout are documented in docs/doctor.md."""
from dataclasses import asdict, dataclass, field
import json
import os
from pathlib import Path
import selectors
import shutil
import signal
import subprocess
import sys
import time
from typing import Callable, Mapping, Sequence

from .companions import MIN_FREE, VOICE_CLIS, Companions, colorful_paths
from .prose import Prose
from .speech import Speech

SCHEMA_VERSION = 1
MIN_PYTHON = (3, 11)
PROBE_SECONDS = 5
STATES = ('ok', 'recommended', 'not_configured', 'problem')
# Reader Admin's companion states. A companion is optional, so none of them is a `problem`.
COMPANION_STATES = {'installed': 'ok', 'missing': 'not_configured'}
ADMIN = 'Reader Admin, Service & tools, Companions (after `reader web` starts)'


@dataclass(frozen=True, slots=True)
class Host:
    """What the checks read from the machine; tests replace each part."""
    environ: Mapping[str, str] = field(default_factory=lambda: dict(os.environ))
    version_info: Sequence[int] = tuple(sys.version_info[:3])
    executable: str = sys.executable
    monotonic: Callable[[], float] = time.monotonic
    disk_free: Callable[[Path], int] = lambda path: shutil.disk_usage(path).free
    access: Callable[[Path, int], bool] = os.access


@dataclass(frozen=True, slots=True)
class Check:
    id: str
    name: str
    state: str
    detail: str
    enables: str
    repair: str


class ProbeFailed(Exception):
    """A program did not answer; the message says how."""


def ask(host: Host, argv: Sequence[str], cwd: Path | None = None) -> str:
    """The first output of a short read-only command. The command's process group is stopped
    when the host's clock passes the deadline, so a hanging program cannot hang the report."""
    deadline = host.monotonic() + PROBE_SECONDS
    try:
        process = subprocess.Popen(list(argv), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                   text=True, env=dict(host.environ), cwd=cwd, start_new_session=True)
    except OSError as error:
        raise ProbeFailed(f'it could not be started ({error.strerror or error})') from error
    def stop_if_expired():
        if host.monotonic() >= deadline:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            raise ProbeFailed(f'it did not answer within {PROBE_SECONDS} seconds and was stopped')

    captured = bytearray()
    with process, selectors.DefaultSelector() as readable:
        readable.register(process.stdout, selectors.EVENT_READ)
        while True:
            events = readable.select(timeout=0.05)
            stop_if_expired()
            if not events:
                continue
            chunk = os.read(process.stdout.fileno(), 2001 - len(captured))
            if not chunk:
                break
            captured.extend(chunk)
            if len(captured) > 2000:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                raise ProbeFailed('it printed more than 2000 bytes and was stopped')
        while True:
            try:
                process.wait(timeout=0.05)
                break
            except subprocess.TimeoutExpired:
                stop_if_expired()
    output = captured.decode(errors='replace').strip()
    if process.returncode != 0 or not output:
        raise ProbeFailed(f'it exited with status {process.returncode} and printed {"nothing" if not output else "an error"}')
    return output.splitlines()[0]


def program(host: Host, key: str, name: str, enables: str, repair: str) -> Check:
    """A required program: on PATH and answering `--version`."""
    path = shutil.which(key, path=host.environ.get('PATH') or os.defpath)
    if not path:
        return Check(key, name, 'problem', f'Looked for `{key}` on PATH and did not find it.', enables, repair)
    try:
        return Check(key, name, 'ok', f'{ask(host, [path, "--version"])} at {path}.', enables, repair)
    except ProbeFailed as error:
        return Check(key, name, 'problem', f'Ran `{path} --version`: {error}.', enables, repair)


def python(host: Host) -> Check:
    version = '.'.join(map(str, host.version_info[:3]))
    floor = '.'.join(map(str, MIN_PYTHON))
    state = 'ok' if tuple(host.version_info[:2]) >= MIN_PYTHON else 'problem'
    return Check('python', 'Python', state, f'Version {version} at {host.executable} runs Reader; it needs {floor} or newer.',
                 'Every Reader command.', f'Install Python {floor} or newer, then run `uv sync` in the Reader checkout.')


def git_identity(host: Host, git: str, root: Path | None) -> Check:
    missing = []
    for key in ('user.name', 'user.email'):
        try:
            ask(host, [git, 'config', '--get', key], cwd=root)
        except ProbeFailed:
            missing.append(key)
    detail = f'Ran `git config --get` for user.name and user.email{" in the vault" if root else ""}: ' + (
        f'{" and ".join(missing)} not set.' if missing else 'both are set.')
    return Check('git-identity', 'Git identity', 'recommended' if missing else 'ok', detail,
                 'Vault commits made for you: filed inbox arrivals, voice chats and writing.',
                 'git config --global user.name "Your Name" && git config --global user.email you@example.com')


def vault(root: Path | None, error: str | None = None) -> Check:
    enables = 'Everything Reader stores: the library, the inbox, annotations and settings.'
    repair = 'Pass --root or set READER_ROOT to a folder that contains library/ (docs/separate-vault.md).'
    if root is None:
        return Check('vault', 'Vault', 'problem', error or 'No vault was selected by the vault resolution rules.', enables, repair)
    library = root / 'library'
    try:
        if not root.is_dir():
            detail = f'{root} is not a folder.'
        elif library.is_symlink() or not library.is_dir():
            detail = f'{root} has no real library/ folder.'
        else:
            return Check('vault', 'Vault', 'ok', f'{root} has a library/ folder.', enables, repair)
    except OSError as error:
        detail = f'Could not inspect {root}: {error.strerror or error}.'
    return Check('vault', 'Vault', 'problem', detail, enables, repair)


def vault_checks(host: Host, root: Path) -> list[Check]:
    writable = host.access(root, os.R_OK | os.W_OK | os.X_OK)
    free = host.disk_free(root)
    return [
        Check('vault-permissions', 'Vault permissions', 'ok' if writable else 'problem',
              f'This user {"can" if writable else "cannot"} read, write and list {root}.',
              'Saving reading progress, annotations, deliveries and settings.', f'chmod u+rwx "{root}"'),
        Check('disk', 'Free disk space', 'ok' if free >= MIN_FREE else 'recommended',
              f'{free / 1024 ** 3:.1f} GiB free on the vault\'s disk; a companion install needs {MIN_FREE // 1024 ** 3} GiB.',
              'Companion installs, the search index and new deliveries.', 'Free disk space on the volume that holds the vault.'),
    ]


def optional_checks(root: Path, host: Host, speech: Speech | None) -> list[Check]:
    """Agent CLIs and companions, from the probes Reader Admin's Companions panel uses."""
    prose = Prose(environ=host.environ)
    prose.configured = lambda: colorful_paths(root)
    status = Companions(root, prose=prose, speech=speech, environ=host.environ).status()
    links = {name: link for name, _, link in VOICE_CLIS}
    checks = []
    for row in status['cli']:
        used = f' voices.json uses it for {", ".join(row["voices"])}.' if row['voices'] else ''
        found = f'Found at {row["path"]}.' if row['path'] else f'Looked for `{row["name"]}` on PATH and in the usual install folders; not found.'
        enables = f'Voices that run on {row["title"]}' + (', and the inbox runner that files arrivals.' if row['name'] == 'codex' else '.')
        checks.append(Check(f'cli-{row["name"]}', row['title'], 'ok' if row['path'] else 'not_configured', found + used, enables,
                            f'Install {row["title"]} and put `{row["name"]}` on PATH' + (f' ({links[row["name"]]}).' if links[row['name']] else '.')))
    for item in status['companions']:
        detail = ' '.join(part for part in (item['label'] + '.', item['message'], f'Path: {item["path"]}.' if item['path'] else '') if part)
        checks.append(Check(f'companion-{item["name"]}', item['title'], COMPANION_STATES.get(item['state'], 'recommended'), detail,
                            item['enables'], f'{ADMIN}, or {item["repo"]}'))
    return checks


def summary(checks: Sequence[Check]) -> dict[str, object]:
    counts = {state: sum(check.state == state for check in checks) for state in STATES}
    plural = lambda count, noun: f'{count} {noun}{"" if count == 1 else "s"}'
    notes = [text for count, text in ((counts['recommended'], plural(counts['recommended'], 'maintenance recommendation')),
                                      (counts['not_configured'], plural(counts['not_configured'], 'optional part') + ' not configured')) if count]
    failed = ', '.join(check.id for check in checks if check.state == 'problem')
    text = f'Reader is not ready to use: {plural(counts["problem"], "required check")} failed ({failed})' if failed else 'Reader is ready to use'
    return counts | {'text': text + (', with ' if notes and not failed else '; ' if notes else '') + ' and '.join(notes) + '.'}


def report(root: str | Path | None, host: Host | None = None, speech: Speech | None = None,
           *, vault_error: str | None = None) -> dict[str, object]:
    """Every check for the vault at `root` (None when no vault was given), as the documented JSON
    object. A check that depends on a failed one is left out. `speech` is the AI-TTS daemon to
    ask; with None the daemon is not asked and an installed AI-TTS reads as not running."""
    host = host or Host()
    root = Path(root) if root is not None else None
    git = program(host, 'git', 'Git', 'Vault history, and every commit Reader makes for you.', 'Install Git (macOS: xcode-select --install).')
    checks = [python(host),
              program(host, 'uv', 'uv', 'Installing and updating Reader and its Python packages.', 'Install uv: https://docs.astral.sh/uv/'),
              git]
    git_path = shutil.which('git', path=host.environ.get('PATH') or os.defpath)
    vault_check = vault(root, vault_error)
    if git.state == 'ok' and git_path and (root is None and vault_error is None or vault_check.state == 'ok'):
        checks.append(git_identity(host, os.path.abspath(git_path), root))
    checks.append(vault_check)
    if root is not None and vault_check.state == 'ok':
        checks += vault_checks(host, root) + optional_checks(root, host, speech)
    totals = summary(checks)
    return {'version': SCHEMA_VERSION, 'ready': totals['problem'] == 0, 'summary': totals, 'checks': [asdict(check) for check in checks]}


def main(root: str | None, as_json: bool) -> int:
    """Print the report for `reader doctor`; the exit status is 1 only when a required check failed."""
    from .vault_config import resolve

    try:
        selected = resolve(root)
    except (ValueError, OSError) as error:
        result = report(None, speech=Speech(), vault_error=str(error))
    else:
        result = report(selected.vault if selected else None, speech=Speech())
    if as_json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        for check in result['checks']:
            print(f'{check["state"]:<14} {check["id"]:<20} {check["name"]}: {check["detail"]} '
                  f'Enables: {check["enables"]} Repair: {check["repair"]}')
        print(result['summary']['text'])
    return 0 if result['ready'] else 1
