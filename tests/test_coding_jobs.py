"""Coding jobs end to end against a real local Git fixture, a fake coding CLI and a fake GitHub (RW-44).

No test reaches GitHub or the network: the "remote" is a bare repository in tmp_path, and every GitHub
call goes to tests/fake_github.py. A real GitHub sandbox run is a separate, separately authorized check."""
import gzip
import hashlib
import json
import re
import subprocess
import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

import pytest

from coding_fixture import REPO, World, git, snapshot
from reader_mcp import llm_logs
from reader_mcp.coding_api import CodingJobs


@pytest.fixture
def world(tmp_path):
    made = []

    def build(**options):
        folder = tmp_path / f'w{len(made)}'
        folder.mkdir()
        made.append(World(folder, **options))
        return made[-1]
    yield build
    for item in reversed(made):
        item.close()


def branch_changes(before, after):
    old = dict(line.split(' ') for line in before.splitlines())
    new = dict(line.split(' ') for line in after.splitlines())
    return {ref: sha for ref, sha in new.items() if old.get(ref) != sha}, set(old) - set(new)


def test_a_verified_change_becomes_a_pull_request_and_nothing_else_moves(world):
    w = world()
    run, admitted = w.run()
    assert admitted['status'] == 'queued' and admitted['active'] and not admitted['source']['path'].startswith('/')
    assert run['outcome'] == 'pr_opened', run['message']
    branch, head = run['git']['branch'], run['git']['head_sha']
    assert branch == f'reader/bound-parser-depth-{run["id"][:8]}'
    # The user's dirty checkout is byte-identical; its only new ref is the job's branch.
    after = snapshot(w.checkout)
    assert {k: v for k, v in after.items() if k != 'branches'} == {k: v for k, v in w.before.items() if k != 'branches'}
    changed, removed = branch_changes(w.before['branches'], after['branches'])
    assert changed == {f'refs/heads/{branch}': head} and not removed
    # The worktree was created from the pinned base and holds exactly the agent's commit.
    worktree = run['git']['worktree']
    assert worktree.startswith(str(w.worktrees)) and run['git']['base_sha'] == w.base_sha
    assert git('rev-parse', 'HEAD~1', cwd=worktree) == w.base_sha
    assert git('status', '--porcelain', cwd=worktree) == ''
    assert run['git']['changed_paths'] == ['src/depth.txt', 'tests/test_depth.txt']
    # Only the assigned branch reached the remote; main is untouched.
    assert w.remote_heads() == {'refs/heads/main': w.base_sha, f'refs/heads/{branch}': head}
    # The issue was verified, not created; the PR was read back with branch, base, head and issue.
    assert run['issue'] == {'number': 277, 'url': f'https://github.com/{REPO}/issues/277', 'state': 'open', 'created': False}
    pr = w.github.pulls[run['pr']['number']]
    assert (pr['head'], pr['base'], pr['head_sha']) == (branch, 'main', head) and 'Closes #277' in pr['body']
    assert f'reader-run:{run["id"]}' in pr['body'] and str(w.vault) not in pr['body'] and str(w.worktrees) not in pr['body']
    assert run['pr']['head_sha'] == head and run['push'] == {'sha': head, 'sent': True, 'verified': True}
    assert 'create_issue' not in w.github.calls and w.github.calls.count('create_pull_request') == 1
    # The agent ran once, in the worktree, with Reader's fixed argv and the brief plus the prompt on stdin.
    [call] = w.calls()
    assert call['cwd'] == worktree and call['argv'][:2] == ['exec', '--cd'] and '--sandbox' in call['argv']
    assert 'workspace-write' in call['argv'] and call['argv'][-1] == '-'
    assert 'This is a Reader coding job for the GitHub repository acme/widget' in call['stdin_head']
    # Verification ran in the worktree, after the agent.
    [verify] = [json.loads(line) for line in w.verify_record.read_text().splitlines()]
    assert verify['cwd'] == worktree


def test_host_job_selects_its_model_independently_of_container_jobs(world) -> None:
    w = world()
    (w.vault / '.reader/task-models.json').write_text('{"coding":{"codex":"host-id"},"container":{"codex":"other"}}')
    run, _ = w.run()
    assert run['outcome'] == 'pr_opened', run['message']
    args = w.calls()[0]['argv']
    assert args[:3] == ['exec', '--model', 'host-id']
    assert '--sandbox' in args and 'workspace-write' in args


def test_events_are_sequenced_and_the_archive_is_sealed_with_hashes(world):
    w = world()
    run, _ = w.run()
    events = w.events(run['id'])
    assert [e['seq'] for e in events] == list(range(1, len(events) + 1))
    assert all(e['run_id'] == run['id'] and e['at'] for e in events)
    kinds = [e['type'] for e in events]
    assert kinds[0] == 'phase' and kinds[-1] == 'outcome' and events[-1]['outcome'] == 'pr_opened'
    phases = [e['phase'] for e in events if e['type'] == 'phase' and e['state'] == 'started']
    assert phases == ['queued', 'preflight', 'worktree', 'agent', 'issue', 'verify', 'push', 'pull_request']
    actions = [e['action'] for e in events if e['type'] == 'github']
    assert actions == ['issue_linked', 'branch_pushed', 'pull_request_opened']
    agent = [e for e in events if e['type'] == 'agent']
    assert agent and all(e['stream'] == 'codex' for e in agent)
    assert not any('not json' in json.dumps(e) for e in events), 'unrecognized output stays in the raw log only'
    assert any(e['type'] == 'step' and e['title'].startswith('Verify:') and e['status'] == 'completed' and '3 passed' in e['output'] for e in events)
    # Sealed archive: every artifact gzipped with size and SHA-256 recorded; no .partial left.
    folder = w.vault / run['log']
    assert run['log'].startswith('logs/llm/coding-job/') and not list(folder.glob('*.partial'))
    meta = json.loads((folder / 'meta.json').read_text())
    assert meta['status'] == 'pr_opened' and meta['kind'] == 'coding-job' and meta['source']['block_id'] == 'bound-parser-depth'
    assert meta['source']['sha256'] == w.sha() and meta['prompt']['submitted_sha256'] == run['prompt']['submitted_sha256']
    assert meta['git']['base_sha'] == w.base_sha and meta['git']['head_sha'] == run['git']['head_sha'] and meta['pr']['number'] == run['pr']['number']
    assert meta['tools']['agent'] is not None or meta['tools']['gh'] == 'gh version 0.0.0-fake'
    for name in ('request.json', 'prompt.txt', 'system.txt', 'stdout.jsonl', 'stderr.log', 'events.jsonl', 'verify.log', 'git.log',
                 'last-message.md', 'result.json'):
        data = gzip.decompress((folder / (name + '.gz')).read_bytes())
        assert meta['files'][name]['sha256'] == hashlib.sha256(data).hexdigest() and meta['files'][name]['bytes'] == len(data), name
    request = json.loads(gzip.decompress((folder / 'request.json.gz').read_bytes()))
    assert request['original_prompt'] == request['submitted_prompt'] and request['block']['repo'] == REPO
    assert b'not json: a progress line' in gzip.decompress((folder / 'stdout.jsonl.gz').read_bytes())
    git_log = gzip.decompress((folder / 'git.log.gz').read_bytes()).decode()
    # The only push is create-only (an empty lease); nothing forces, resets or overwrites.
    assert '--force ' not in git_log and ' -f ' not in git_log and 'reset' not in git_log and '+refs/heads/reader' not in git_log
    assert f'push --porcelain --force-with-lease=refs/heads/{run["git"]["branch"]}: -- origin {run["git"]["head_sha"]}:refs/heads/reader/' in git_log


def test_an_edited_prompt_is_archived_beside_the_original_and_the_article_is_unchanged(world):
    w = world()
    text_before = (w.vault / w.doc).read_bytes()
    run, _ = w.run(prompt='Edited by the reader: only bound the depth.\n')
    assert run['prompt']['edited'] and run['outcome'] == 'pr_opened'
    request = json.loads(llm_logs.read(w.vault, run['log'], 'request.json', 64 * 1024)[0])
    assert request['submitted_prompt'] == 'Edited by the reader: only bound the depth.\n'
    assert request['original_prompt'].startswith('Check issue #277')
    assert (w.vault / w.doc).read_bytes() == text_before
    assert 'Edited by the reader' in w.calls()[0]['stdin_head']


def test_a_null_issue_is_created_from_the_confirmed_task_and_linked(world):
    w = world(issue=None)
    run, _ = w.run()
    assert run['outcome'] == 'pr_opened', run['message']
    number = run['issue']['number']
    assert run['issue']['created'] and w.github.calls.count('create_issue') == 1
    issue = w.github.issues[number]
    assert f'reader-run:{run["id"]}' in issue['body'] and str(w.vault) not in issue['body']
    assert f'Closes #{number}' in w.github.pulls[run['pr']['number']]['body']


def test_already_fixed_links_evidence_and_publishes_nothing(world):
    w = world(scenario={'outcome': 'already_fixed', 'existing_pr': 'https://github.com/acme/widget/pull/5'})
    w.github.pulls[5] = {'number': 5, 'title': 'Earlier fix', 'body': '', 'base': 'main', 'head': 'fix', 'head_sha': 'a' * 40}
    run, _ = w.run()
    assert run['outcome'] == 'already_fixed' and run['existing_pr']['number'] == 5
    assert run['push'] is None and run['pr'] is None and 'create_pull_request' not in w.github.calls
    assert set(w.remote_heads()) == {'refs/heads/main'}


def test_the_claude_adapter_reads_its_final_result_event(world):
    w = world()
    run, _ = w.run(agent='claude')
    assert run['outcome'] == 'pr_opened', run['message']
    [call] = w.calls()
    assert call['argv'][:4] == ['-p', '--output-format', 'stream-json', '--verbose'] and 'acceptEdits' in call['argv']
    assert any(e['type'] == 'agent' and e['stream'] == 'claude' for e in w.events(run['id']))


def test_repeated_requests_return_the_same_run_and_different_input_conflicts(world):
    from reader_mcp.coding_jobs import JobConflict
    w = world(scenario={'sleep': 0.5})
    request = w.request()
    first = w.jobs.dispatch(dict(request))
    again = w.jobs.dispatch(dict(request))
    assert again['id'] == first['id'] and again['duplicate']
    with pytest.raises(JobConflict) as conflict:
        w.jobs.dispatch(dict(request, prompt='A different prompt under the same request ID.\n'))
    assert conflict.value.code == 'request-conflict'
    w.wait(first['id'])
    assert len(w.jobs.store.runs()) == 1 and len(w.calls()) == 1
    # After it finished, the same request is still the same run, never a rerun.
    assert w.jobs.dispatch(dict(request))['id'] == first['id'] and len(w.calls()) == 1


def test_a_rerun_gets_a_new_run_linked_to_its_predecessor_and_reuses_its_issue(world):
    w = world(issue=None)
    first, _ = w.run()
    second, _ = w.run(predecessor=first['id'])
    assert second['id'] != first['id'] and second['predecessor'] == first['id']
    assert second['source']['issue'] == first['issue']['number'] and w.github.calls.count('create_issue') == 1
    assert second['outcome'] == 'pr_opened' and second['git']['branch'] != first['git']['branch']


@pytest.mark.parametrize('field,value', [('block_id', 'another-block'), ('path', 'library/another.md')])
def test_a_rerun_refuses_a_predecessor_from_another_prompt_block(world, field, value):
    from reader_mcp.coding_jobs import JobConflict
    w = world(issue=None)
    first, _ = w.run()
    # A finished run of a different block or article is not this block's predecessor, so its issue is not inherited.
    record = w.jobs.store.load(first['id'])
    record['source'][field] = value
    w.jobs.store.save(record)
    with pytest.raises(JobConflict) as refused:
        w.jobs.dispatch(w.request(predecessor=first['id']))
    assert refused.value.code == 'predecessor' and len(w.jobs.store.runs()) == 1


@pytest.mark.parametrize('change,code', [
    ('stale', 'stale'), ('missing', 'missing-block'), ('example', 'missing-block'), ('unregistered', 'unregistered'), ('agent', 'agent')])
def test_admission_refuses_stale_forged_and_unregistered_requests(world, change, code):
    from reader_mcp.coding_jobs import JobConflict
    w = world()
    request = w.request()
    if change == 'stale':
        request['sha256'] = '0' * 64
    elif change in ('missing', 'example'):
        request['block_id'] = 'example' if change == 'example' else 'no-such-block'
    elif change == 'unregistered':
        (w.vault / w.doc).write_text((w.vault / w.doc).read_text().replace('"repo":"acme/widget","issue":277', '"repo":"other/repo","issue":277'))
        request['sha256'] = w.sha()
    elif change == 'agent':
        w.entry['agents'] = ['claude']
        w.entry['executables'] = {'claude': w.entry['executables']['claude']}
        w.write_registry()
    with pytest.raises(JobConflict) as refused:
        w.jobs.dispatch(request)
    assert refused.value.code == code
    assert w.jobs.store.runs() == [] and w.calls() == []
    assert not (w.vault / 'logs').exists()


def test_viewing_listing_and_streaming_never_start_anything(world):
    w = world()
    for _ in range(3):
        actions = w.jobs.actions(w.doc)
        w.jobs.runs()
        w.jobs.repositories()
    [block] = actions['blocks']
    assert block['id'] == 'bound-parser-depth' and block['registered'] and block['base'] == 'main'
    assert [a['name'] for a in block['agents']] == ['codex', 'claude'] and all(a['available'] for a in block['agents'])
    assert block['issue_url'] == 'https://github.com/acme/widget/issues/277' and block['runs'] == []
    assert w.jobs.store.runs() == [] and w.calls() == [] and w.github.calls == []
    assert not (w.vault / 'logs').exists()


@pytest.mark.parametrize('change', [
    {'state': 'closed', 'merged': False},          # closed straight after it was opened
    {'head_repository': 'other/fork'},             # the same branch name and SHA from another repository
])
def test_a_pull_request_that_does_not_read_back_as_ours_and_open_is_not_reported_opened(world, monkeypatch, change):
    w = world()
    original = w.github.pull_request
    monkeypatch.setattr(w.github, 'pull_request', lambda *a: dict(original(*a), **change))
    run, _ = w.run()
    assert run['outcome'] == 'needs_reconciliation', run['message']


def test_the_pull_request_must_close_exactly_the_jobs_issue(world, monkeypatch):
    w = world()
    original = w.github.pull_request
    # For issue 277, "Closes #2770" contains "#277" but links another issue.
    monkeypatch.setattr(w.github, 'pull_request', lambda *a: (lambda pr: dict(pr, body=pr['body'].replace('Closes #277', 'Closes #2770')))(original(*a)))
    run, _ = w.run()
    assert run['outcome'] == 'needs_reconciliation', run['message']


@pytest.mark.parametrize('text', ['Fixes #1', 'fixes: #1 and Resolves #2', 'Closes other/repo#3', 'resolved acme/widget#277'])
def test_the_agents_closing_keywords_close_no_issue(world, text):
    # GitHub closes every issue a merged body names after a closing keyword, in any repository.
    w = world(scenario={'pr_body': f'Adds a depth limit. {text}.'})
    run, _ = w.run()
    assert run['outcome'] == 'pr_opened', run['message']
    body = w.github.pulls[run['pr']['number']]['body']
    # GitHub's closing syntax, independent of Reader's own parser.
    closing = re.findall(r'(?i)\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\s*:?\s*((?:[\w.-]+/[\w.-]+)?#\d+)', body)
    assert closing == ['#277'], body
    assert re.search(r'(?m)^Closes #277$', body)


@pytest.mark.parametrize('extra', ['Fixes #1', 'resolves other/repo#3'])
def test_a_pull_request_that_also_closes_another_issue_is_not_reported_opened(world, monkeypatch, extra):
    w = world()
    original = w.github.pull_request
    monkeypatch.setattr(w.github, 'pull_request', lambda *a: (lambda pr: dict(pr, body=f'{extra}\n' + pr['body']))(original(*a)))
    run, _ = w.run()
    assert run['outcome'] == 'needs_reconciliation', run['message']


def test_a_published_run_completes_its_pull_request_phase(world):
    w = world()
    run, _ = w.run()
    assert run['outcome'] == 'pr_opened'
    phases = [(e['phase'], e['state']) for e in w.events(run['id']) if e['type'] == 'phase']
    assert phases[-1] == ('pull_request', 'completed')


def test_a_verification_command_named_without_a_path_is_found_on_path(world):
    w = world()
    # The documented form: a command name such as python3, not an absolute path.
    w.entry['verify']['argv'][0] = 'python3'
    (w.vault / '.reader/repositories.json').write_text(json.dumps({'schema_version': 1, 'repositories': {REPO: w.entry}}))
    run, _ = w.run()
    assert run['outcome'] == 'pr_opened', run['message']
    assert run['verification']['exit_code'] == 0


def test_a_verification_command_that_is_not_installed_blocks_the_job(world):
    w = world()
    w.entry['verify']['argv'][0] = 'no-such-verifier'
    (w.vault / '.reader/repositories.json').write_text(json.dumps({'schema_version': 1, 'repositories': {REPO: w.entry}}))
    run, _ = w.run()
    assert run['outcome'] == 'blocked' and 'no-such-verifier' in run['message'], run['message']
    assert run['phase'] == 'preflight' and not w.calls(), 'blocked before the agent ran'


def test_live_events_hide_host_folders_as_archived_events_do(world):
    from types import SimpleNamespace
    w = world()
    run, _ = w.run()
    seq = run['seq']
    # As while the run is active: its capture is open and a live event names a vault file by its host path.
    w.jobs.captures[run['id']] = SimpleNamespace(seq=seq + 1)
    w.jobs.live.push({'run_id': run['id'], 'seq': seq + 1, 'at': 'now', 'type': 'agent', 'stream': 'codex',
                      'event': {'command': f'cat {w.vault}/library/audit.md'}})
    page = w.jobs.events(run['id'], seq)
    assert page['source'] == 'live' and page['events'], page
    assert str(w.vault) not in json.dumps(page) and str(w.vault.parent) not in json.dumps(page['events'])


def test_finished_publication_already_has_released_live_events(world, monkeypatch) -> None:
    w = world()
    monkeypatch.setattr(w.jobs, 'work', lambda: None)
    run_id = w.jobs.submit(w.request())['id']
    store = w.jobs.store
    save = store.save
    observations = []

    def observe_save(record):
        save(record)
        # Read at the first opportunity after publication, before finish() can do any more cleanup.
        observations.append((store.load(run_id)['status'], run_id in w.jobs.live.events))

    monkeypatch.setattr(store, 'save', observe_save)
    assert run_id in w.jobs.live.events
    w.jobs.finish(store.load(run_id), 'failed', 'synthetic failure')
    assert observations == [('finished', False)]


def test_a_finished_run_releases_its_live_event_buffer(world):
    w = world()
    run, _ = w.run()
    # Finished runs are read from the archive; their in-memory events would otherwise stay for the server's lifetime.
    assert run['id'] not in w.jobs.live.events
    page = w.jobs.events(run['id'], 0)
    assert page['source'] == 'archive' and page['done'] and page['events']


def test_live_event_pages_keep_the_byte_cap(world):
    from reader_mcp import coding_store
    w = world()
    w.jobs.work = lambda: None  # Admitted but not started, so the run's live capture stays open.
    run = w.jobs.submit(w.request())
    capture = w.jobs.captures[run['id']]
    after = capture.seq
    for _ in range(4):
        capture.event(run['id'], 'agent', text='x' * 200_000)
    page = w.jobs.events(run['id'], after)
    assert sum(len(json.dumps(e, ensure_ascii=False).encode()) + 1 for e in page['events']) <= coding_store.MAX_PAGE_BYTES
    assert page['events'] and page['more']
    w.jobs.stop(run['id'])


def test_issue_and_pull_request_titles_hide_host_folders(world, monkeypatch):
    from coding_fixture import article
    from reader_mcp.coding_publish import Job
    w = world()
    (w.vault / w.doc).write_text(article(issue=None))
    agent = Job.agent
    monkeypatch.setattr(Job, 'agent', lambda self: dict(agent(self), issue_title=f'Fix {w.checkout}/src', pr_title=f'Fix {w.checkout}/src'))
    run, _ = w.run()
    assert run['outcome'] == 'pr_opened', run['message']
    assert str(w.checkout) not in w.github.issues[run['issue']['number']]['title']
    assert str(w.checkout) not in w.github.pulls[run['pr']['number']]['title']


def test_the_push_sends_the_verified_commit_even_if_the_branch_moves(world, monkeypatch):
    from reader_mcp.coding_publish import Job
    w = world()
    remote, moved = Job.remote_sha, []

    def move(self, ref):
        if self.run['phase'] == 'push' and not moved:
            moved.append(True)  # Something commits on the job's branch after verification.
            git('commit', '-q', '--allow-empty', '-m', 'unverified', cwd=self.run['git']['worktree'])
        return remote(self, ref)
    monkeypatch.setattr(Job, 'remote_sha', move)
    run, _ = w.run()
    assert w.remote_heads().get('refs/heads/' + run['git']['branch']) == run['git']['head_sha']


def test_stop_during_the_remote_lookup_starts_no_push(world, monkeypatch):
    from reader_mcp.coding_publish import Job
    w = world()
    remote = Job.remote_sha

    def stop(self, ref):
        if self.run['phase'] == 'push':
            self.jobs.cancels.add(self.run['id'])
        return remote(self, ref)
    monkeypatch.setattr(Job, 'remote_sha', stop)
    run, _ = w.run()
    assert run['outcome'] == 'cancelled' and 'refs/heads/' + run['git']['branch'] not in w.remote_heads()


def test_finish_keeps_the_runner_alive_when_the_final_record_cannot_be_written(world, monkeypatch):
    w = world()
    w.jobs.work = lambda: None
    run = w.jobs.submit(w.request())
    record = w.jobs.store.load(run['id'])
    write = w.jobs.store._write

    def full(path, data):
        if data.get('status') == 'finished':
            raise OSError(28, 'synthetic full runtime disk')
        write(path, data)
    monkeypatch.setattr(w.jobs.store, '_write', full)
    w.jobs.finish(record, 'failed', 'synthetic failure')  # Never raises.
    # Reads see the finished run although its file could not be written; a later save retries it.
    assert w.jobs.store.load(run['id'])['status'] == 'finished' and run['id'] not in w.jobs.live.events
    monkeypatch.setattr(w.jobs.store, '_write', write)
    w.jobs.store.retry()
    assert json.loads((w.jobs.store.runtime / 'runs' / (run['id'] + '.json')).read_text())['status'] == 'finished'


def test_stop_while_pull_requests_are_listed_opens_no_pull_request(world, monkeypatch):
    w = world()
    listing = w.github.pull_requests

    def stop(repo, branch):
        w.jobs.cancels.update(w.jobs.captures)  # Stop arrives while Reader waits for the listing.
        return listing(repo, branch)
    monkeypatch.setattr(w.github, 'pull_requests', stop)
    run, _ = w.run()
    assert run['outcome'] == 'cancelled' and 'create_pull_request' not in w.github.calls, run['message']


def test_a_failed_first_save_of_a_running_job_finishes_it_failed(world, monkeypatch):
    w = world()
    w.jobs.work = lambda: None
    admitted = w.jobs.submit(w.request())
    run = w.jobs.store.load(admitted['id'])
    save, failed = w.jobs.store.save, []

    def fail_once(record):
        if record['status'] == 'running' and not failed:
            failed.append(True)
            raise OSError(5, 'synthetic record write failure')
        return save(record)
    monkeypatch.setattr(w.jobs.store, 'save', fail_once)
    w.jobs.execute(run)  # Does not raise: the queue worker survives.
    done = w.jobs.store.load(run['id'])
    assert done['status'] == 'finished' and done['outcome'] == 'failed'


def test_a_stop_while_the_issue_intent_is_saved_creates_no_issue(world, monkeypatch):
    from coding_fixture import article
    w = world()
    (w.vault / w.doc).write_text(article(issue=None))
    save, stopped = w.jobs.store.save, []

    def stop_after_save(record):
        save(record)
        if record.get('issue_pending') and not stopped:
            stopped.append(True)
            assert w.jobs.stop(record['id'])['stopping']
    monkeypatch.setattr(w.jobs.store, 'save', stop_after_save)
    run, _ = w.run()
    assert run['outcome'] == 'cancelled' and 'create_issue' not in w.github.calls


def broad_change_agent(w: World) -> None:
    import sys
    from pathlib import Path
    fake = Path(__file__).with_name('fake_coding_cli.py')
    w.agent.write_text(f'#!{sys.executable}\nimport pathlib,runpy,subprocess,sys\ncode=0\n'
                       f'try: runpy.run_path({str(fake)!r},run_name="__main__")\n'
                       'except SystemExit as exc: code=exc.code\n'
                       'if sys.argv[1:] == ["--version"]: sys.exit(code)\n'
                       'for i in range(800): pathlib.Path("src/"+str(i)+"-"+"x"*96).write_text("synthetic\\n")\n'
                       'subprocess.run(["git","add","src"],check=True)\n'
                       'subprocess.run(["git","commit","-qm","Synthetic broad change"],check=True)\n'
                       'sys.exit(code)\n')


def test_broad_change_agent_version_probe_preserves_invoking_repository(world: Callable[..., World]) -> None:
    w = world()
    broad_change_agent(w)
    before = snapshot(w.checkout)
    result = subprocess.run([str(w.agent), '--version'], cwd=w.checkout, env=w.environ,
                            stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10)
    assert snapshot(w.checkout) == before, 'A capability probe must preserve files, index, HEAD and branches'
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == 'fake-coding-cli 1.0'


def test_a_coding_job_with_hundreds_of_changed_files_stays_readable_in_the_log_inventory(world):
    from pathlib import Path
    from reader_mcp import llm_inventory
    w = world()
    broad_change_agent(w)
    run, _ = w.run()
    assert run['outcome'] == 'pr_opened', run['message']
    expected = {f'src/{index}-' + 'x' * 96 for index in range(800)}
    assert expected <= set(run['git']['changed_paths']), 'The intended task must retain all 800 broad changes'
    worktree = Path(run['git']['worktree'])
    assert all((worktree / name).read_bytes() == b'synthetic\n' for name in expected)
    assert llm_inventory.detail(w.vault, run['log'])['meta']['status'] == 'pr_opened'


@pytest.mark.parametrize('effect', ['push', 'pull_request'])
def test_a_stop_while_publication_intent_is_saved_publishes_nothing(world, monkeypatch, effect):
    w = world()
    save, stopped = w.jobs.store.save, []

    def stop_after_save(record):
        save(record)
        push = record.get('push') or {}
        pending = push.get('sent') and not push.get('verified') if effect == 'push' else record.get('pr_pending')
        if pending and not stopped:
            stopped.append(True)
            assert w.jobs.stop(record['id'])['stopping']
    monkeypatch.setattr(w.jobs.store, 'save', stop_after_save)
    run, _ = w.run()
    assert stopped and run['outcome'] == 'cancelled', run['message']
    if effect == 'push':
        assert 'refs/heads/' + run['git']['branch'] not in w.remote_heads() and run['push'] is None
    else:
        assert 'create_pull_request' not in w.github.calls and run['pr_pending'] is None


def test_a_remote_branch_created_between_the_lookup_and_the_push_is_kept(world, monkeypatch):
    from reader_mcp.coding_publish import Job
    w = world()
    invoke, raced = Job.git, []

    def race(self, args, *rest, **options):
        if args[0] == 'push' and not raced:  # Another writer creates the branch at an ancestor first.
            raced.append('refs/heads/' + self.run['git']['branch'])
            git('update-ref', raced[0], w.base_sha, cwd=w.bare)
        return invoke(self, args, *rest, **options)
    monkeypatch.setattr(Job, 'git', race)
    run, _ = w.run()
    assert raced and w.remote_heads()[raced[0]] == w.base_sha and run['outcome'] == 'needs_reconciliation'


def test_a_failed_request_receipt_leaves_no_orphan_run_and_a_retry_admits_one(world, monkeypatch):
    w = world()
    w.jobs.work = lambda: None
    remember, failed = w.jobs.store.remember, []

    def fail_once(*args):
        if not failed:
            failed.append(True)
            raise OSError(5, 'synthetic receipt write failure')
        return remember(*args)
    monkeypatch.setattr(w.jobs.store, 'remember', fail_once)
    request = w.request()
    with pytest.raises(OSError, match='receipt write failure'):
        w.jobs.submit(request)
    retried = w.jobs.submit(request)
    try:
        assert [r['id'] for r in w.jobs.store.runs()] == [retried['id']] and list(w.jobs.queue) == [retried['id']]
    finally:
        w.jobs.stop(retried['id'])


def test_a_failed_run_save_at_admission_leaves_no_queued_orphan(world, monkeypatch):
    w = world()
    w.jobs.work = lambda: None
    write, failed = w.jobs.store._write, []

    def fail_once(path, *rest):
        if path.parent.name == 'runs' and not failed:  # The real save must still fill its retry cache.
            failed.append(True)
            raise OSError(5, 'synthetic run write failure')
        return write(path, *rest)
    monkeypatch.setattr(w.jobs.store, '_write', fail_once)
    request = w.request()
    with pytest.raises(OSError, match='run write failure'):
        w.jobs.submit(request)
    assert w.jobs.store.unsaved == {} and not w.jobs.queue
    w.jobs.store.retry()  # The retry cache must not resurrect the discarded record.
    assert w.jobs.store.runs() == []
    retried = w.jobs.submit(request)
    try:
        assert [r['id'] for r in w.jobs.store.runs()] == [retried['id']] and list(w.jobs.queue) == [retried['id']]
    finally:
        w.jobs.stop(retried['id'])


def test_stop_does_not_acknowledge_a_run_that_is_neither_queued_nor_active(world):
    w = world()
    w.jobs.work = lambda: None
    run = w.jobs.submit(w.request())
    w.jobs.queue.remove(run['id'])  # A queued record that no worker will ever run.
    stopped = w.jobs.stop(run['id'])
    assert stopped['stopped'] is False and stopped['status'] == 'queued'


@pytest.mark.parametrize('effect', ['create_issue', 'push', 'create_pull_request'])
def test_an_archive_failure_after_a_github_write_needs_reconciliation_and_a_rerun_makes_no_second_issue(world, monkeypatch, effect):
    """#173: a failed archive write directly after a GitHub effect never ends the run `failed` with its intent lost."""
    from reader_mcp import coding_store
    w = world(issue=None)
    armed, write = [], coding_store.Capture.write

    def failing(self, name, data):
        if armed == [True]:
            raise coding_store.CaptureFailed('synthetic archive write failure')
        result = write(self, name, data)
        if effect == 'push' and name == 'git.log' and str(data).startswith('$ git push') and not armed:
            armed.append(True)
            raise coding_store.CaptureFailed('synthetic archive write failure')
        return result
    monkeypatch.setattr(coding_store.Capture, 'write', failing)
    if effect != 'push':
        create = getattr(w.github, effect)

        def created(*args, **options):
            value = create(*args, **options)
            armed.append(True)
            return value
        monkeypatch.setattr(w.github, effect, created)
    first, _ = w.run()
    assert armed and w.github.calls.count('create_issue') == 1
    if effect == 'create_issue':
        # The issue is recorded before the event that fails, so nothing is pending.
        assert first['issue'] and first['issue']['created'] and first['issue_pending'] is None
    elif effect == 'push':
        assert first['outcome'] == 'needs_reconciliation', first['message']
        assert first['push'] == {'sha': first['push']['sha'], 'sent': True, 'verified': False}
    else:
        assert first['outcome'] == 'needs_reconciliation', first['message']
        assert first['pr_pending'] and first['pr_pending']['number'] in w.github.pulls
    armed.append(False)  # Later archive writes succeed.
    if effect == 'create_pull_request':
        return  # The predecessor's branch already carries a pull request; the issue check above suffices.
    second, _ = w.run(predecessor=first['id'])
    assert w.github.calls.count('create_issue') == 1, second['message']
    assert second['source']['issue'] == first['issue']['number']


def test_recovery_settles_a_finished_runs_pending_pull_request(world, monkeypatch):
    """#173 (2): a run that ended with `pr_pending` after an archive failure is reconciled by the next recover()."""
    from reader_mcp import coding_store
    w = world(issue=None)
    armed, write, create = [], coding_store.Capture.write, w.github.create_pull_request

    def failing(self, name, data):
        if armed == [True]:
            raise coding_store.CaptureFailed('synthetic archive write failure')
        return write(self, name, data)

    def created(*args, **options):
        value = create(*args, **options)
        armed.append(True)
        return value
    monkeypatch.setattr(coding_store.Capture, 'write', failing)
    monkeypatch.setattr(w.github, 'create_pull_request', created)
    first, _ = w.run()
    assert first['outcome'] == 'needs_reconciliation' and first['pr_pending'], first['message']
    armed.append(False)
    w.jobs.recover()
    done = w.jobs.store.load(first['id'])
    # Oracle: the fake GitHub holds exactly one pull request, the one this run created.
    assert done['pr_pending'] is None, 'recover() left pr_pending on a finished run'
    assert done['pr'] and done['pr']['number'] == first['pr_pending']['number'] and done['outcome'] == 'pr_opened'
    assert w.github.calls.count('create_pull_request') == 1


def test_recovery_settles_a_finished_runs_pending_issue_by_marker(world):
    """#173 (2): an issue whose creation was unconfirmed at finish is found by marker by the next recover()."""
    w = world(issue=None)
    w.github.fail['create_issue'] = 'lost-ack'
    w.github.lag = True
    first, _ = w.run()
    assert first['outcome'] == 'needs_reconciliation' and first['issue_pending'], first['message']
    w.github.lag = False  # The search index catches up.
    w.jobs.recover()
    done = w.jobs.store.load(first['id'])
    # Oracle: the fake GitHub holds exactly one issue carrying this run's marker.
    [number] = [n for n, i in w.github.issues.items() if first['issue_pending']['marker'] in i['body']]
    assert done['issue_pending'] is None, 'recover() left issue_pending on a finished run'
    assert done['issue'] and done['issue']['number'] == number and done['outcome'] == 'needs_reconciliation'
    assert w.github.calls.count('create_issue') == 1


def test_a_rerun_settles_its_predecessors_pending_issue_by_marker_and_creates_no_second_issue(world):
    """#173 (3): a predecessor that ended with an unconfirmed issue creation lends that issue, found by marker, to its rerun."""
    w = world(issue=None)
    w.github.fail['create_issue'] = 'lost-ack'
    w.github.lag = True
    before = set(w.github.issues)
    first, _ = w.run()
    assert first['outcome'] == 'needs_reconciliation' and first['issue_pending'], first['message']
    w.github.fail.pop('create_issue')
    w.github.lag = False  # The search index catches up; no restart runs recover() in between.
    second, _ = w.run(predecessor=first['id'])
    # Oracle: the fake GitHub holds exactly one issue for the job, and the rerun's record names it.
    issues = [n for n, i in w.github.issues.items() if not i['pull'] and n not in before]
    assert len(issues) == 1, f'rerun created a second issue: {issues}'
    assert second['source']['issue'] == issues[0] and second['issue']['number'] == issues[0]


def test_a_stop_while_the_issue_intent_is_saved_leaves_no_issue_intent(world, monkeypatch):
    """#179 (Moriarty test_m4): a Stop acknowledged while the issue intent is saved clears that intent in the run record."""
    w = world(issue=None)
    save, stopped = w.jobs.store.save, []

    def stop_after_save(record):
        save(record)
        if record.get('issue_pending') and not stopped:
            stopped.append(w.jobs.stop(record['id']))
    monkeypatch.setattr(w.jobs.store, 'save', stop_after_save)
    run, _ = w.run()
    assert stopped and run['outcome'] == 'cancelled' and 'create_issue' not in w.github.calls, run['message']
    assert run['issue_pending'] is None, f'issue_pending outlived the Stop: {run["issue_pending"]}'


def test_a_stop_during_an_in_flight_pull_request_create_answers_stopping_and_records_the_pull_request(world, monkeypatch):
    """#179: Stop cannot recall a GitHub create already sent, so it answers `stopping`, and the record reports the PR."""
    w = world()
    create, replies = w.github.create_pull_request, []

    def blocking_create(repo, base, branch, title, body):
        # The forced interleaving: Stop arrives while the create request is in flight, before GitHub answers.
        [run_id] = [r['id'] for r in w.jobs.store.runs() if r.get('pr_pending')]
        replies.append(w.jobs.stop(run_id))
        return create(repo, base, branch, title, body)
    monkeypatch.setattr(w.github, 'create_pull_request', blocking_create)
    run, _ = w.run()
    [reply] = replies
    assert reply['stopping'] is True and reply['stopped'] is False, f'Stop answered {reply.get("stopped")=} {reply.get("stopping")=}'
    assert run['outcome'] == 'pr_opened' and run['pr'] and run['pr_pending'] is None, (run['outcome'], run['message'])
    assert run['pr']['number'] in w.github.pulls, 'The record must name the pull request that GitHub holds'


@pytest.fixture
def active_job(world: Callable[..., World], monkeypatch: pytest.MonkeyPatch) -> tuple[CodingJobs, str]:
    """Drive settlement directly so the worker cannot clear its active slot before Stop."""
    w = world()
    jobs = w.jobs
    monkeypatch.setattr(jobs, 'work', lambda: None)
    run_id = jobs.submit(w.request())['id']
    jobs.active = jobs.queue.popleft()
    run = jobs.store.load(run_id)
    run.update(status='running', phase='agent')
    jobs.store.save(run)
    return jobs, run_id


def test_stop_during_terminal_save_observes_the_finished_run(
    active_job: tuple[CodingJobs, str], monkeypatch: pytest.MonkeyPatch,
) -> None:
    jobs, run_id = active_job
    run = jobs.store.load(run_id)
    saving = threading.Barrier(2, timeout=5)
    save = jobs.store.save

    def terminal_save(record: dict[str, object]) -> None:
        saving.wait()
        save(record)

    monkeypatch.setattr(jobs.store, 'save', terminal_save)
    with ThreadPoolExecutor(max_workers=1) as worker:
        finished = worker.submit(jobs.finish, run, 'already_fixed', 'No change needed.')
        saving.wait()
        reply = jobs.stop(run_id)
        finished.result(timeout=5)

    assert (reply['status'], reply['outcome']) == ('finished', 'already_fixed')
    assert (reply['stopped'], reply['stopping'], run_id in jobs.cancels) == (False, False, False)


def test_stop_at_cancellation_cleanup_cannot_renew_the_request(active_job: tuple[CodingJobs, str]) -> None:
    jobs, run_id = active_job
    cleared = threading.Barrier(2, timeout=5)

    class PendingStops(set[str]):
        def discard(self, key: str) -> None:
            super().discard(key)
            # Start a separate Stop request here. Reentry could see state hidden by the runner lock.
            cleared.wait()

    jobs.cancels = PendingStops()
    assert jobs.stop(run_id)['stopping'] is True
    assert run_id in jobs.cancels
    run = jobs.store.load(run_id)
    with ThreadPoolExecutor(max_workers=1) as worker:
        finished = worker.submit(jobs.finish, run, 'cancelled', 'Stopped by you.')
        cleared.wait()
        reply = jobs.dispatch({'action': 'stop', 'id': run_id})
        finished.result(timeout=5)

    assert (reply['status'], reply['outcome']) == ('finished', 'cancelled')
    assert (reply['stopped'], reply['stopping'], run_id in jobs.cancels) == (False, False, False)


def test_stop_of_a_queued_run_answers_stopped_not_stopping(world):
    """#179: a queued run is cancelled at once, so Stop answers `stopped` and not `stopping`."""
    w = world()
    w.jobs.work = lambda: None
    run = w.jobs.submit(w.request())
    reply = w.jobs.stop(run['id'])
    assert (reply['stopped'], reply['stopping'], reply['outcome']) == (True, False, 'cancelled'), reply


def lost_final_save(w, monkeypatch, before_restart=None, **request):
    """Run a job whose archive is sealed but whose finished record never reaches the disk, then restart Reader.
    `before_restart(run_id, meta_path)` may change the archive or GitHub first."""
    write = w.jobs.store._write

    def full(path, data):
        if data.get('status') == 'finished':
            raise OSError(28, 'synthetic full runtime disk')
        write(path, data)
    monkeypatch.setattr(w.jobs.store, '_write', full)
    admitted = w.jobs.submit(w.request(**request))
    w.wait(admitted['id'])  # Finished in memory only.
    w.jobs.close()  # The process dies before a retry reaches the disk.
    monkeypatch.setattr(w.jobs.store, '_write', write)
    if before_restart:
        record = w.jobs.store.load(admitted['id'])
        before_restart(admitted['id'], llm_logs.safe_dir(w.vault, record['log']) / 'meta.json')
    return restart(w, admitted['id'])


def restart(w, run_id):
    w.jobs = w.make()
    assert w.jobs.own()  # Taking ownership runs recovery.
    return w.jobs.store.load(run_id)


def github_down(w, monkeypatch):
    from reader_mcp.github import GitHubError

    def down(*args, **options):
        raise GitHubError('synthetic GitHub outage')
    for name in ('pull_requests', 'pull_request', 'find_issues', 'issue'):
        monkeypatch.setattr(w.github, name, down)


def test_recovery_keeps_the_outcome_a_sealed_archive_already_records(world, monkeypatch):
    """#178 (Moriarty test_m5): a crash between sealing the archive and saving the record keeps the sealed outcome."""
    w = world(scenario={'outcome': 'already_fixed', 'commit': False})
    run = lost_final_save(w, monkeypatch)
    meta = json.loads((llm_logs.safe_dir(w.vault, run['log']) / 'meta.json').read_text())
    assert meta['status'] == 'already_fixed', meta['status']
    assert (run['status'], run['outcome']) == ('finished', 'already_fixed'), (run['status'], run['outcome'], run['message'])


def test_recovery_of_a_sealed_run_with_a_pending_pull_request_still_settles_it(world, monkeypatch):
    """#178 with #173 (2): adopting the sealed outcome keeps the archive's message and the pending intent; a later
    recovery settles it, so the record may advance to `pr_opened` while the sealed archive keeps `needs_reconciliation`."""
    from reader_mcp import coding_store
    w = world(issue=None)
    armed, capture_write, create = [], coding_store.Capture.write, w.github.create_pull_request

    def failing(self, name, data):
        if armed:
            raise coding_store.CaptureFailed('synthetic archive write failure')
        return capture_write(self, name, data)

    def created(*args, **options):
        value = create(*args, **options)
        armed.append(True)
        return value
    monkeypatch.setattr(coding_store.Capture, 'write', failing)
    monkeypatch.setattr(w.github, 'create_pull_request', created)
    with monkeypatch.context() as outage:
        run = lost_final_save(w, monkeypatch, before_restart=lambda *_: github_down(w, outage))
    meta = json.loads((llm_logs.safe_dir(w.vault, run['log']) / 'meta.json').read_text())
    assert meta['status'] == 'needs_reconciliation', meta['status']
    # GitHub was down: the record holds exactly what the sealed archive holds, with the intent still pending.
    assert (run['status'], run['outcome'], run['message']) == ('finished', 'needs_reconciliation', meta['message']), run['message']
    assert run['pr_pending'], 'adoption dropped the pending pull request intent'
    w.jobs.close()
    run = restart(w, run['id'])
    assert (run['status'], run['outcome'], run['pr_pending']) == ('finished', 'pr_opened', None), (run['outcome'], run['message'])
    assert run['pr']['number'] in w.github.pulls and len(w.github.pulls) == 1


def test_recovery_refuses_a_symlinked_archive_meta_file(world, monkeypatch, tmp_path):
    """#178 review: a `meta.json` that is a symlink is never followed; its target's outcome never reaches the record."""
    w = world(scenario={'outcome': 'already_fixed', 'commit': False})
    outside = tmp_path / 'elsewhere.json'

    def link(run_id, meta):
        outside.write_text(json.dumps({'status': 'pr_opened', 'message': 'SECRET-OUTSIDE-TEXT'}))
        meta.unlink()
        meta.symlink_to(outside)
    run = lost_final_save(w, monkeypatch, before_restart=link)
    assert run['status'] == 'finished' and run['outcome'] != 'pr_opened', run['outcome']
    assert 'SECRET-OUTSIDE-TEXT' not in json.dumps(run), 'the symlink target leaked into the run record'
    assert json.loads(outside.read_text())['status'] == 'pr_opened', 'recovery wrote through the symlink'


def test_recovery_of_a_non_object_archive_meta_file_finishes_the_run(world, monkeypatch):
    """#178 review: a `meta.json` holding `[]` is not a sealed outcome and does not stop recovery or ownership."""
    w = world(scenario={'outcome': 'already_fixed', 'commit': False})
    run = lost_final_save(w, monkeypatch, before_restart=lambda run_id, meta: meta.write_text('[]'))
    assert (run['status'], run['outcome']) == ('finished', 'interrupted'), (run['status'], run['outcome'])
    assert run.get('archive_error'), 'the unreadable archive metadata was not recorded'


def test_recovery_adopts_an_oversized_sealed_message_truncated(world, monkeypatch):
    """#178 review: a sealed message over the record limit is cut and marked, so the adopted record can be saved."""
    from reader_mcp.coding_store import MAX_RECORD
    w = world(scenario={'outcome': 'already_fixed', 'commit': False})

    def huge(run_id, meta):
        data = json.loads(meta.read_text())
        meta.write_text(json.dumps(data | {'message': 'm' * (MAX_RECORD + 1024)}))
    run = lost_final_save(w, monkeypatch, before_restart=huge)
    assert (run['status'], run['outcome']) == ('finished', 'already_fixed'), (run['status'], run['outcome'])
    assert 'message' in run['truncated'] and len(run['message']) < MAX_RECORD, run.get('truncated')


def test_recovery_stops_a_live_agent_group_before_adopting_a_sealed_outcome(world, monkeypatch):
    """#178 review: adoption must not clear `process` before recovery stops the group the previous server left."""
    import os
    import signal
    from reader_mcp.coding_workflow import process_started
    w = world(scenario={'outcome': 'already_fixed', 'commit': False})
    leftover = subprocess.Popen(['sleep', '60'], start_new_session=True)
    try:
        def leave_group(run_id, meta):
            record = w.jobs.store.load(run_id)
            record.update(status='running', process={'group': leftover.pid, 'host': w.jobs.host, 'started': process_started(leftover.pid)})
            w.jobs.store.save(record)
        lost_final_save(w, monkeypatch, before_restart=leave_group)
        assert leftover.wait(timeout=10) == -signal.SIGTERM or leftover.returncode is not None
    finally:
        if leftover.poll() is None:
            os.killpg(leftover.pid, signal.SIGKILL)
            leftover.wait()
            raise AssertionError('recovery left the previous agent group running')


def test_recovery_keeps_the_verified_pull_request_across_a_second_restart(world, monkeypatch):
    """#178 review: recovery verifies a pending pull request and seals `pr_opened`, then dies before the save; the
    next recovery, with GitHub down, still records the verified pull request."""
    w = world()
    done, _ = w.run()
    assert done['outcome'] == 'pr_opened', done['message']
    number = done['pr']['number']
    meta = llm_logs.safe_dir(w.vault, done['log']) / 'meta.json'
    # The state a server leaves when it dies after the create: pending intent, unsealed archive.
    record = dict(done, status='running', outcome=None, pr=None, pr_pending={'branch': done['git']['branch']})
    w.jobs.store.save(record)
    meta.write_text(json.dumps(json.loads(meta.read_text()) | {'status': 'running'}))
    w.jobs.close()
    write = w.jobs.store._write

    def crash(path, data):
        if data.get('status') == 'finished':
            raise OSError(28, 'synthetic crash before the recovered record is saved')
        write(path, data)
    w.jobs = w.make()
    monkeypatch.setattr(w.jobs.store, '_write', crash)
    with pytest.raises(OSError):
        w.jobs.own()
    assert json.loads(meta.read_text())['status'] == 'pr_opened'
    github_down(w, monkeypatch)
    run = restart(w, done['id'])
    assert run['outcome'] == 'pr_opened' and (run['pr'] or {}).get('number') == number, (run['outcome'], run['pr'])


def test_finish_saves_an_oversized_record_truncated_instead_of_raising(world):
    """#178: a final record over the store's size limit is saved with its large fields cut and marked, never raised."""
    from reader_mcp.coding_store import MAX_RECORD
    w = world()
    w.jobs.work = lambda: None
    run = w.jobs.submit(w.request())
    record = w.jobs.store.load(run['id'])
    record['evidence'] = 'x' * (MAX_RECORD + 1024)
    w.jobs.finish(record, 'already_fixed', 'synthetic oversized evidence')  # Must not raise.
    saved = json.loads((w.jobs.store.runtime / 'runs' / (run['id'] + '.json')).read_text())
    assert (saved['status'], saved['outcome']) == ('finished', 'already_fixed'), (saved['status'], saved['outcome'])
    assert 'evidence' in saved['truncated'] and len(saved['evidence']) < MAX_RECORD, saved.get('truncated')


def test_a_job_that_raises_does_not_stop_the_queue_worker(world, monkeypatch):
    """#178: one job's unexpected exception finishes that job `failed`; the worker goes on to the next job."""
    w = world()
    execute, raised = w.jobs.execute, []

    def explode_once(run):
        if not raised:
            raised.append(run['id'])
            raise RuntimeError('synthetic job failure')
        return execute(run)
    monkeypatch.setattr(w.jobs, 'execute', explode_once)
    first, _ = w.run(timeout=20)
    second, _ = w.run()
    assert raised == [first['id']] and first['outcome'] == 'failed', (first['status'], first.get('outcome'))
    assert second['outcome'] == 'pr_opened', second['message']
