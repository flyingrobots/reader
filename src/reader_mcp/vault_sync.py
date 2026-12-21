"""Trust-gated, fast-forward-only Git sync for vault inbox/ contributions (RFC 0009, ADR 0010)."""
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

from . import clock
from .companions import find_git_locks, repo_env
from .inbox_paths import DEFAULT as DEFAULT_INBOX, KEEP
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


def _resolved_inbox_dir(root, environ=None):
    source = os.environ if environ is None else environ
    return Path(root) / (source.get('READER_INBOX') or DEFAULT_INBOX)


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


def _waiting_inbox_entries(root, environ=None):
    """List regular entries currently waiting in inbox/ or inbox_dir(root) without moving anything."""
    seen = set()
    target = _resolved_inbox_dir(root, environ=environ)
    for base, is_legacy in ((root / 'inbox', True), (target, False)):
        if base.is_symlink() or not base.is_dir():
            continue
        if not is_legacy and base == root / 'inbox':
            continue
        for entry in sorted(base.iterdir()):
            if entry.name in KEEP or entry.name.startswith('.delivery-') or entry.is_symlink():
                continue
            seen.add('inbox/' + entry.name)
    return sorted(seen)


def _has_upkeep_claims(root):
    claims_path = root / '.reader/upkeep-claims.json'
    if not claims_path.exists():
        return False
    return bool(json.loads(claims_path.read_text(encoding='utf-8')))


@contextmanager
def _admit_sync(root):
    """Hold upkeep.lock for the full sync lifetime while checking claims, voice turn, and run.lock (non-blocking)."""
    reader_dir = root / '.reader'
    runner_dir = reader_dir / 'inbox-runner'
    reader_dir.mkdir(parents=True, exist_ok=True)
    runner_dir.mkdir(parents=True, exist_ok=True)
    coord_path = reader_dir / 'upkeep.lock'
    lock_path = runner_dir / 'run.lock'
    with coord_path.open('a') as coord:
        fcntl.flock(coord.fileno(), fcntl.LOCK_EX)
        if _has_upkeep_claims(root):
            yield 'Upkeep intake workers hold arrivals; finish their batches before syncing.'
            return
        if chat_turn_running(root):
            yield 'A voice chat turn is running in this vault.'
            return
        lock_handle = lock_path.open('a')
        try:
            fcntl.flock(lock_handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            lock_handle.close()
            yield 'An inbox run is already active in this vault.'
            return
        try:
            yield None
        finally:
            try:
                fcntl.flock(lock_handle.fileno(), fcntl.LOCK_UN)
            finally:
                lock_handle.close()


def _acquire_git_locks(root, *, timeout=30):
    tool = find_git_locks(root=root)
    if not tool:
        return None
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
    return tool, job, acquisition, env


def _release_git_locks(root, claim, *, timeout=30):
    if not claim:
        return None
    tool, job, acquisition, env = claim
    try:
        released = subprocess.run([tool, 'release', '--job', job, '--acquisition', acquisition],
                                  cwd=root, env=env, stdin=subprocess.DEVNULL,
                                  capture_output=True, text=True, timeout=timeout)
        if released.returncode:
            return (
                f'Vault sync lock release failed (acquisition {acquisition}): '
                + (released.stderr or released.stdout)[-500:]
            )
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        return f'Vault sync lock release failed (acquisition {acquisition}): {str(exc)[-500:]}'
    return None


def _blocked_reader_state_paths(root, old_head, upstream_head, *, timeout=60, environ=None):
    """Return any upstream paths targeting Reader-local `.reader/` state (case-insensitive for APFS)."""
    diff_res = _git(
        root, 'diff', '--name-only', '-z', f'{old_head}..{upstream_head}',
        timeout=timeout, environ=environ,
    )
    if diff_res.returncode != 0:
        raise RuntimeError('git diff failed: ' + (diff_res.stderr or diff_res.stdout)[-1000:])
    return [
        rel for rel in _parse_nul_paths(diff_res.stdout)
        if rel.lower() == '.reader' or rel.lower().startswith('.reader/')
    ]


def _colliding_local_paths(root, old_head, upstream_head, *, timeout=60, environ=None):
    """Return upstream added/renamed paths that would overwrite an untracked or ignored local file."""
    diff_res = _git(
        root, 'diff', '--name-only', '--diff-filter=AR', '-z', f'{old_head}..{upstream_head}',
        timeout=timeout, environ=environ,
    )
    if diff_res.returncode != 0:
        raise RuntimeError('git diff failed: ' + (diff_res.stderr or diff_res.stdout)[-1000:])
    candidates = _parse_nul_paths(diff_res.stdout)
    if not candidates:
        return []
    collisions = []
    for rel in candidates:
        local = root / rel
        if not (local.exists() or local.is_symlink()):
            continue
        tracked = _git(root, 'ls-files', '--error-unmatch', '--', rel, timeout=timeout, environ=environ)
        if tracked.returncode != 0:
            collisions.append(rel)
    return collisions


def sync_vault(root, *, trust_repo=False, timeout=60, environ=None):
    """Fetch and fast-forward a trusted vault repository, returning a structured sync outcome.

    Always invokes zero Git commands when trust is absent. Releases any git-locks claim before
    returning so callers can hand off cleanly to `intake.locked_apply()`.
    """
    root = Path(root)
    try:
        trusted = bool(trust_repo) or is_trusted_repo(root, environ=environ)
    except ValueError as exc:
        return _result('error', message=str(exc)[-1000:])
    if not trusted:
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

    try:
        with _admit_sync(root) as busy_reason:
            if busy_reason:
                return _result('busy', message=busy_reason)
            claim = _acquire_git_locks(root)
            outcome = None
            try:
                outcome = _sync_locked(root, timeout=timeout, environ=environ)
                return outcome
            finally:
                release_warning = _release_git_locks(root, claim)
                if release_warning:
                    print('Reader vault sync: ' + release_warning, file=sys.stderr)
                    if outcome is not None:
                        outcome['warning'] = release_warning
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
            arrivals=_waiting_inbox_entries(root, environ=environ),
            message='Vault is already up to date.',
        )

    behind = _git(root, 'merge-base', '--is-ancestor', old_head, upstream_head, timeout=timeout, environ=environ)
    if behind.returncode not in (0, 1):
        return _result(
            'error',
            old_head=old_head,
            new_head=old_head,
            message='git merge-base failed: ' + (behind.stderr or behind.stdout)[-1000:],
        )
    if behind.returncode == 1:
        ahead = _git(root, 'merge-base', '--is-ancestor', upstream_head, old_head, timeout=timeout, environ=environ)
        if ahead.returncode not in (0, 1):
            return _result(
                'error',
                old_head=old_head,
                new_head=old_head,
                message='git merge-base failed: ' + (ahead.stderr or ahead.stdout)[-1000:],
            )
        if ahead.returncode == 0:
            return _result(
                'up_to_date',
                old_head=old_head,
                new_head=old_head,
                arrivals=_waiting_inbox_entries(root, environ=environ),
                message='Vault is ahead of upstream; no remote commits to pull.',
            )
        return _result(
            'blocked_diverged',
            old_head=old_head,
            new_head=old_head,
            message='Local vault commits and upstream have diverged; resolve manually.',
        )

    reader_paths = _blocked_reader_state_paths(root, old_head, upstream_head, timeout=timeout, environ=environ)
    if reader_paths:
        return _result(
            'blocked_dirty',
            old_head=old_head,
            new_head=old_head,
            message='Upstream commit modifies Reader-local .reader/ state: ' + ', '.join(reader_paths[:5]),
        )

    collisions = _colliding_local_paths(root, old_head, upstream_head, timeout=timeout, environ=environ)
    if collisions:
        return _result(
            'blocked_dirty',
            old_head=old_head,
            new_head=old_head,
            message='Upstream commit would overwrite local untracked/ignored file(s): ' + ', '.join(collisions[:5]),
        )

    merge_res = _git(root, 'merge', '--ff-only', '--no-squash', '@{upstream}', timeout=timeout, environ=environ)
    if merge_res.returncode != 0:
        return _result(
            'error',
            old_head=old_head,
            new_head=old_head,
            message='git merge --ff-only failed: ' + (merge_res.stderr or merge_res.stdout)[-1000:],
        )

    new_head_res = _git(root, 'rev-parse', 'HEAD', timeout=timeout, environ=environ)
    if new_head_res.returncode != 0:
        return _result('error', old_head=old_head, new_head=old_head,
                       message='git rev-parse HEAD failed: ' + (new_head_res.stderr or new_head_res.stdout)[-1000:])
    new_head = new_head_res.stdout.strip()

    diff_res = _git(
        root, 'diff', '--name-only', '--diff-filter=AMR', '-z', f'{old_head}..{new_head}', '--', 'inbox/',
        timeout=timeout, environ=environ,
    )
    if diff_res.returncode != 0:
        return _result('error', old_head=old_head, new_head=new_head,
                       message='git diff failed: ' + (diff_res.stderr or diff_res.stdout)[-1000:])
    remote_arrivals = _filter_arrivals(root, _parse_nul_paths(diff_res.stdout))
    waiting_arrivals = _waiting_inbox_entries(root, environ=environ)
    arrivals = sorted(set(remote_arrivals) | set(waiting_arrivals))
    return _result(
        'updated',
        old_head=old_head,
        new_head=new_head,
        arrivals=arrivals,
        message=f'Fast-forwarded vault to {new_head[:7]}; found {len(arrivals)} inbox arrival(s).',
    )
