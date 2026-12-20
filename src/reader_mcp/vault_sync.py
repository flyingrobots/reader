"""Trust-gated, fast-forward-only Git sync for vault inbox/ contributions (RFC 0009, ADR 0010)."""
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import subprocess
from uuid import uuid4

from . import clock
from .companions import find_git_locks, repo_env
from .inbox_paths import KEEP, inbox_dir
from .inbox_runner import chat_turn_running
from .vault_config import git_env, is_trusted_repo

SYNC_LOCK_PATHS = (
    '.git/',
    'inbox/',
    'library/',
    'catalog/',
    'indexes/',
    'README.md',
    'activity/intake/',
    'link-repairs/',
    'writings/',
)


def _result(status, *, old_head=None, new_head=None, arrivals=None, message=''):
    return {
        'status': status,
        'old_head': old_head,
        'new_head': new_head,
        'arrivals': list(arrivals or []),
        'message': message,
        'timestamp': clock.now().isoformat(),
    }


def _git(root, *args, timeout=60, environ=None):
    return subprocess.run(
        ['git', '--literal-pathspecs', *args],
        cwd=root,
        env=git_env(environ),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def _parse_nul_paths(stdout):
    return [entry for entry in stdout.split('\0') if entry]


def _filter_arrivals(root, candidates):
    arrivals = []
    seen = set()
    for rel in candidates:
        if not rel.startswith('inbox/') or rel in seen:
            continue
        name = rel[len('inbox/'):].split('/', 1)[0]
        if name in KEEP or name.startswith('.delivery-'):
            continue
        path = root / rel
        if path.is_symlink() or not path.exists():
            continue
        seen.add(rel)
        arrivals.append(rel)
    return sorted(arrivals)


@contextmanager
def _runner_lock(root):
    lock_path = root / '.reader/inbox-runner/run.lock'
    if not lock_path.parent.exists():
        yield True
        return
    with lock_path.open('a') as handle:
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            yield False
            return
        try:
            yield True
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


@contextmanager
def _git_locks_claim(root, *, timeout=30):
    tool = find_git_locks(root=root)
    if not tool:
        yield None
        return
    job = 'reader-vault-sync-' + uuid4().hex
    env = repo_env()
    args = [tool, 'claim', '--job', job, '--holder', 'reader-vault-sync', '--ttl', '300',
            '--note', 'Reader vault Git sync', *SYNC_LOCK_PATHS]
    claimed = subprocess.run(args, cwd=root, env=env, stdin=subprocess.DEVNULL,
                             capture_output=True, text=True, timeout=timeout)
    if claimed.returncode:
        raise RuntimeError('Vault sync lock admission failed: ' + (claimed.stderr or claimed.stdout)[-1000:])
    receipt = json.loads(claimed.stdout)
    acquisition = receipt.get('acquisition')
    if receipt.get('event') != 'claimed' or not acquisition:
        raise RuntimeError('Vault sync lock did not return an acquisition identity')
    try:
        yield acquisition
    finally:
        released = subprocess.run([tool, 'release', '--job', job, '--acquisition', acquisition],
                                  cwd=root, env=env, stdin=subprocess.DEVNULL,
                                  capture_output=True, text=True, timeout=timeout)
        if released.returncode:
            raise RuntimeError(
                f'Vault sync lock release failed (acquisition {acquisition}): '
                + (released.stderr or released.stdout)[-500:]
            )


def _waiting_inbox_entries(root):
    """List regular entries currently waiting in inbox/ or inbox_dir(root) without moving anything."""
    seen = set()
    for base, is_legacy in ((root / 'inbox', True), (inbox_dir(root), False)):
        if base.is_symlink() or not base.is_dir():
            continue
        if not is_legacy and base == root / 'inbox':
            continue
        for entry in sorted(base.iterdir()):
            if entry.name in KEEP or entry.name.startswith('.delivery-') or entry.is_symlink():
                continue
            seen.add('inbox/' + entry.name)
    return sorted(seen)


def sync_vault(root, *, trust_repo=False, timeout=60, environ=None):
    """Fetch and fast-forward a trusted vault repository, returning a structured sync outcome.

    Always invokes zero Git commands when trust is absent. Releases any git-locks claim before
    returning so callers can hand off cleanly to `intake.locked_apply()`.
    """
    root = Path(root)
    if not trust_repo and not is_trusted_repo(root, environ=environ):
        return _result(
            'skipped_untrusted',
            message='Vault Git repository is not explicitly trusted; skipped Git sync without running Git.',
        )

    git_marker = root / '.git'
    if not (git_marker.exists() or git_marker.is_symlink()):
        return _result(
            'skipped_no_remote',
            message='No Git repository detected at vault root; continuing with local inbox.',
        )

    if chat_turn_running(root):
        return _result('busy', message='A voice chat turn is running in this vault.')

    with _runner_lock(root) as acquired:
        if not acquired:
            return _result('busy', message='An inbox run is already active in this vault.')
        try:
            with _git_locks_claim(root):
                return _sync_locked(root, timeout=timeout, environ=environ)
        except subprocess.TimeoutExpired as exc:
            return _result('error', message=f'Vault Git sync timed out after {exc.timeout}s.')
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
            return _result('error', message=str(exc)[-1000:])


def _sync_locked(root, *, timeout=60, environ=None):
    branch = _git(root, 'symbolic-ref', '--quiet', '--short', 'HEAD', timeout=timeout, environ=environ)
    if branch.returncode != 0:
        return _result(
            'blocked_detached',
            message='Vault HEAD is detached; checkout a branch with an upstream before syncing.',
        )

    upstream = _git(
        root, 'rev-parse', '--abbrev-ref', '--symbolic-full-name', '@{upstream}',
        timeout=timeout, environ=environ,
    )
    if upstream.returncode != 0:
        return _result(
            'skipped_no_remote',
            message='Current vault branch has no upstream tracking branch; continuing with local inbox.',
        )

    head_res = _git(root, 'rev-parse', 'HEAD', timeout=timeout, environ=environ)
    if head_res.returncode != 0:
        return _result('error', message=(head_res.stderr or head_res.stdout)[-1000:])
    old_head = head_res.stdout.strip()

    status_res = _git(root, 'status', '--porcelain', '--untracked-files=no', timeout=timeout, environ=environ)
    if status_res.returncode != 0:
        return _result('error', message=(status_res.stderr or status_res.stdout)[-1000:])
    if status_res.stdout.strip():
        return _result(
            'blocked_dirty',
            old_head=old_head,
            new_head=old_head,
            message='Uncommitted tracked changes prevent a safe fast-forward sync.',
        )

    fetch_res = _git(root, 'fetch', '--quiet', timeout=timeout, environ=environ)
    if fetch_res.returncode != 0:
        return _result(
            'error',
            old_head=old_head,
            new_head=old_head,
            message='git fetch failed: ' + (fetch_res.stderr or fetch_res.stdout)[-1000:],
        )

    remote_head_res = _git(root, 'rev-parse', '@{upstream}', timeout=timeout, environ=environ)
    if remote_head_res.returncode != 0:
        return _result('error', old_head=old_head, new_head=old_head,
                       message=(remote_head_res.stderr or remote_head_res.stdout)[-1000:])
    upstream_head = remote_head_res.stdout.strip()

    if old_head == upstream_head:
        return _result(
            'up_to_date',
            old_head=old_head,
            new_head=old_head,
            arrivals=_waiting_inbox_entries(root),
            message='Vault is already up to date.',
        )

    behind = _git(root, 'merge-base', '--is-ancestor', old_head, upstream_head, timeout=timeout, environ=environ)
    if behind.returncode != 0:
        ahead = _git(root, 'merge-base', '--is-ancestor', upstream_head, old_head, timeout=timeout, environ=environ)
        if ahead.returncode == 0:
            return _result(
                'up_to_date',
                old_head=old_head,
                new_head=old_head,
                arrivals=_waiting_inbox_entries(root),
                message='Vault is ahead of upstream; no remote commits to pull.',
            )
        return _result(
            'blocked_diverged',
            old_head=old_head,
            new_head=old_head,
            message='Local vault commits and upstream have diverged; resolve manually.',
        )

    merge_res = _git(root, 'merge', '--ff-only', '@{upstream}', timeout=timeout, environ=environ)
    if merge_res.returncode != 0:
        return _result(
            'error',
            old_head=old_head,
            new_head=old_head,
            message='git merge --ff-only failed: ' + (merge_res.stderr or merge_res.stdout)[-1000:],
        )

    new_head = _git(root, 'rev-parse', 'HEAD', timeout=timeout, environ=environ).stdout.strip()
    diff_res = _git(
        root, 'diff', '--name-only', '--diff-filter=AMR', '-z', f'{old_head}..{new_head}', '--', 'inbox/',
        timeout=timeout, environ=environ,
    )
    arrivals = _filter_arrivals(root, _parse_nul_paths(diff_res.stdout)) if diff_res.returncode == 0 else []
    return _result(
        'updated',
        old_head=old_head,
        new_head=new_head,
        arrivals=arrivals,
        message=f'Fast-forwarded vault to {new_head[:7]}; found {len(arrivals)} inbox arrival(s).',
    )
