"""READER_TEST_CLOCK pins every calendar timestamp Reader writes or returns (docs/web.md lists them).

Durations, deadlines, rate-limit windows, lock ages and file times keep the real clocks; the guard at the end lists
the few wall-clock reads left under src/reader_mcp/ and why."""
import ast
from datetime import timedelta
import hashlib
import io
import json
import os
from contextlib import contextmanager
from pathlib import Path
import subprocess
import time
from uuid import uuid4

import pytest
import yaml

from reader_mcp import art, clock, coding_store, companions, intake, links, llm_logs, local_model, reading, search, themes, uploads, voice_runner
from reader_mcp.browse import Browse
from reader_mcp.demo.build import Builder
from reader_mcp.model_chain import Chain
from reader_mcp.store import Store, Submission
from reader_mcp.catalog import Catalog
from reader_mcp.chats import Chats
from reader_mcp.maintenance import Maintenance
from reader_mcp.reading import reading_copy
from reader_mcp.service import health
from reader_mcp.web import WebLibrary, WebServer
from test_art import scene_file as art_scene_file, vault as art_vault, wait as art_wait

PINNED = '2026-10-21T12:00:00Z'
DAY = '2026-10-21'
GIT_ENV = {'PATH': os.environ.get('PATH', os.defpath), 'GIT_CONFIG_GLOBAL': '/dev/null', 'GIT_CONFIG_NOSYSTEM': '1', 'HOME': '/dev/null'}


@pytest.fixture(autouse=True)
def pinned(monkeypatch):
    """Pin the clock, and run in UTC so local calendar days don't depend on the runner's zone."""
    monkeypatch.setenv('READER_TEST_CLOCK', PINNED)
    with local_zone('UTC'):
        yield


def test_a_new_chat_is_created_at_the_pinned_instant(tmp_path):
    (tmp_path / 'library').mkdir()
    chats = Chats(tmp_path)
    chat = chats.create('library/a.md', 'a' * 64, 'Title', 'You')
    stored = json.loads((tmp_path / 'chats' / (chat['id'] + '.json')).read_text())
    assert stored['created_at'].startswith(DAY + 'T12:00:')
    chats.append(chat['id'], {'author': 'You', 'body': 'Hello'})
    stored = json.loads((tmp_path / 'chats' / (chat['id'] + '.json')).read_text())
    assert stored['messages'][-1]['created_at'].startswith(DAY + 'T12:00:')


def test_a_saved_notebook_piece_uses_the_pinned_day(tmp_path):
    root = tmp_path / 'vault'
    for name in ('library', 'writings', 'indexes'):
        (root / name).mkdir(parents=True)
    (root / 'library/index.md').write_text('# Index\n')
    (root / 'writings/index.md').write_text('# Writings\n')
    for args in (('init', '-q', '-b', 'main'), ('config', 'user.name', 'S'), ('config', 'user.email', 's@example.invalid'),
                 ('add', '-A'), ('commit', '-q', '-m', 'Synthetic vault')):
        subprocess.run(['git', '-C', str(root), *args], env=GIT_ENV, check=True, capture_output=True)
    writing = WebLibrary(root, writing_options={'git_locks': False}).writing
    result = writing.dispatch({'action': 'save', 'request_id': str(uuid4()), 'title': 'On time', 'slug': 'on-time',
                               'status': 'draft', 'body': '# On time\n\nText.\n'}, 'You')
    assert result['path'] == f'library/notebook/{DAY}-on-time.md'
    assert f'\ndate: {DAY}\n' in (root / result['path']).read_text()


def test_a_reading_copy_records_the_pinned_day(tmp_path, monkeypatch):
    tool = tmp_path / '.reader/tooling/bin/wide-md'
    tool.parent.mkdir(parents=True)
    tool.write_text('#!/bin/sh\ncat\nprintf "Unwrapped.\\n"\n')
    tool.chmod(0o755)
    (tmp_path / '.reader/tooling/installed.json').write_text(json.dumps(
        {'revision': reading.REVISION, 'executable_sha256': hashlib.sha256(tool.read_bytes()).hexdigest()}))
    (tmp_path / 'library').mkdir()
    (tmp_path / 'library/a.md').write_text('---\ntitle: A\n---\n\n# A\n\nBody.\n')
    written = {}
    reading_copy(tmp_path, 'library/a.md', writer=lambda path, data: written.update(path=path, data=data))
    fields = yaml.safe_load(written['data'].split(b'---\n')[1])
    assert str(fields['metadata_created']) == DAY and str(fields['added']) == DAY


def test_maintenance_jobs_record_the_pinned_instant(tmp_path):
    (tmp_path / 'library').mkdir()
    (tmp_path / 'inbox').mkdir()
    (tmp_path / 'library/a.md').write_text('# A\n\nText.\n')
    m = Maintenance(tmp_path)
    m.check()
    stamps = [c['checked_at'] for c in m.status()['checks'].values()]
    assert stamps and all(s.startswith(DAY + 'T12:00:') for s in stamps)


def test_health_reports_the_pinned_instant(tmp_path):
    (tmp_path / 'library').mkdir()
    library = WebLibrary(tmp_path)
    assert health(library, 'then')['now'].startswith(DAY + 'T12:00:')


def test_a_new_catalog_record_carries_the_pinned_day(tmp_path):
    (tmp_path / 'library').mkdir()
    (tmp_path / 'library/a.md').write_text('# A\n')
    _, _, meta = Catalog(tmp_path).new_record('library/a.md', {'title': 'A'}, b'# A\n', markdown=True, direct=False)
    assert str(meta['metadata_created']) == DAY


@contextmanager
def local_zone(name):
    """Run with the process's local time zone set to name, then restore it."""
    previous = os.environ.get('TZ')
    os.environ['TZ'] = name
    time.tzset()
    try:
        yield
    finally:
        if previous is None:
            os.environ.pop('TZ', None)
        else:
            os.environ['TZ'] = previous
        time.tzset()


def test_a_catalog_record_keeps_the_local_calendar_day(tmp_path):
    # 12:00Z on 2026-10-21 is already 2026-10-22 in Auckland (UTC+13); the record was dated locally before #162.
    (tmp_path / 'library').mkdir()
    (tmp_path / 'library/a.md').write_text('# A\n')
    with local_zone('Pacific/Auckland'):
        _, _, meta = Catalog(tmp_path).new_record('library/a.md', {'title': 'A'}, b'# A\n', markdown=True, direct=False)
    assert str(meta['metadata_created']) == '2026-10-22'


def test_a_maintenance_job_records_its_start_and_finish_at_the_pinned_instant(tmp_path):
    (tmp_path / 'library').mkdir()
    (tmp_path / 'inbox').mkdir()
    (tmp_path / 'library/a.md').write_text('# A\n\nText.\n')
    m = Maintenance(tmp_path)
    m.start('check', quiet=True)
    deadline = time.monotonic() + 60
    while m.status()['running'] and time.monotonic() < deadline:
        time.sleep(0.05)
    job = m.status()['jobs'][0]
    assert job['started_at'].startswith(DAY + 'T12:00:') and job['finished_at'].startswith(DAY + 'T12:00:')


# Each module's stamp helper writes the stamps its records carry: art and local-model jobs, link-graph builds,
# companion checks, LLM run logs, coding runs, search index updates, voice turns, intake plans and theme saves.
STAMPS = [(art, 'stamp'), (coding_store, 'stamp'), (companions, 'stamp'), (intake, 'stamp'), (links, 'stamp'),
          (llm_logs, 'stamp'), (local_model, 'stamp'), (search, 'stamp'), (themes, 'now'), (voice_runner, 'stamp')]


@pytest.mark.parametrize('module,name', STAMPS, ids=[m.__name__.rsplit('.', 1)[1] for m, _ in STAMPS])
def test_a_module_stamp_reads_the_pinned_instant_in_utc(module, name):
    stamp = getattr(module, name)()
    assert stamp.startswith(DAY + 'T12:00:') and stamp.endswith('+00:00'), stamp


def test_an_intake_note_is_dated_the_pinned_day(tmp_path):
    fields = yaml.safe_load(intake.markdown('library/topics/a.md', 'A', '# A\n').decode().split('---\n')[1])
    assert str(fields['metadata_created']) == DAY and str(fields['added']) == DAY


def delivery_vault(tmp_path):
    for name in ('inbox', 'library', '.reader'):
        (tmp_path / name).mkdir(parents=True, exist_ok=True)
    return tmp_path


def test_a_delivery_is_received_at_the_pinned_instant(tmp_path):
    receipt = Store(delivery_vault(tmp_path)).ingest(Submission(request_id=uuid4(), title='A', markdown='# A\n'))
    assert receipt['received_at'].startswith(DAY + 'T12:00:')


def test_a_machine_only_upload_is_received_at_the_pinned_instant(tmp_path):
    stored = {}

    class Private:  # The encrypted store's port: unlocked, and records what it is handed.
        def unlocked(self, session):
            return True

        def store(self, session, request_id, meta, payloads):
            stored.update(meta)
            return {'status': 'stored'}

    data = b'# Note\n'
    files = [{'path': 'note.md', 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}]
    uploads.receive_private(io.BytesIO(data), {'title': 'A note', 'request_id': str(uuid4())}, {}, files, len(data), 0,
                            {'via': 'local'}, Private(), 'session', float('inf'), time.monotonic)
    assert stored['received_at'].startswith(DAY + 'T12:00:')


def test_a_run_log_is_filed_under_the_pinned_day(tmp_path):
    log = llm_logs.RunLog(tmp_path, llm_logs.KINDS[0], 'run-1')
    assert log.meta['started_at'].startswith(DAY + 'T12:00:') and '/2026/10/21/' in log.relative


def test_a_model_chain_line_is_stamped_at_the_pinned_instant(tmp_path):
    lines = []
    Chain(tmp_path, tmp_path, 'run-1', reporter=lines.append).say('Trying the local model')
    assert lines[0]['at'].startswith(DAY + 'T12:00:')


def test_a_hand_raised_under_the_pinned_clock_is_not_stale_at_once():
    # Chats stamp a hand's created_at with the pinned clock (#382); its age must be measured on the same clock.
    assert not voice_runner.stale({'created_at': clock.now().isoformat()})
    assert voice_runner.stale({'created_at': (clock.now() - timedelta(seconds=voice_runner.HAND_TTL + 60)).isoformat()})


def test_health_starts_no_later_than_now(tmp_path):
    (tmp_path / 'library').mkdir()
    library = WebLibrary(tmp_path)
    server = WebServer(('127.0.0.1', 0), library)
    try:
        report = health(library, server.started_at)
    finally:
        server.server_close()
        library.close()
    assert report['started_at'].startswith(DAY + 'T12:00:') and report['started_at'] <= report['now']


def test_the_browse_dashboard_is_as_of_the_pinned_day(tmp_path):
    (tmp_path / 'inbox').mkdir()
    (tmp_path / 'library').mkdir()
    (tmp_path / 'README.md').write_text('# Reader\n')
    Browse(tmp_path).run()
    assert f'As of **{DAY} UTC**' in (tmp_path / 'README.md').read_text()


def test_the_demo_is_built_for_the_pinned_day(tmp_path):
    builder = Builder(tmp_path)
    assert builder.today.isoformat() == DAY and builder.now.isoformat().startswith(DAY + 'T12:00:')


def test_an_automatic_commission_does_not_retry_art_that_just_failed(tmp_path):
    # The failure's finished_at is a pinned stamp, so its age must be measured on the pinned clock too.
    broken = art_scene_file(tmp_path, 'broken.json', {'reader_scene': 1, 'objects': [{'type': 'mesh', 'geometry': {'type': 'teapot'}}]})
    _, library = art_vault(tmp_path, {'Claude': ['--art-scene', str(broken)]})
    try:
        done = art_wait(library.art, library.art.enqueue('library/essay.md', 'voice:Claude')['id'])
        assert done['state'] == 'failed' and done['finished_at'].startswith(DAY + 'T12:00:')
        skipped = library.art.commission(['library/essay.md'], 'voice:Claude')['skipped']
    finally:
        library.close()
    assert skipped == [{'path': 'library/essay.md', 'reason': 'failed-recently'}]


SRC = Path(__file__).parents[1] / 'src/reader_mcp'
# The wall-clock reads that stay, with the reason; each file's count must match exactly.
WALL_CLOCK = {
    'web.py': (4, 'deadlines that end long-lived streams after an hour: durations, not calendar answers'),
    'delivery_tokens.py': (2, 'the daily rate-limit window and token use times, behind its own injectable now'),
}


def wall_clock_reads(path):
    """Calls of datetime.now, datetime.utcnow or date.today (under any module prefix) in one source file."""
    found = 0
    for node in ast.walk(ast.parse(path.read_text(), str(path))):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in ('now', 'utcnow', 'today'):
            owner = node.func.value
            name = owner.attr if isinstance(owner, ast.Attribute) else getattr(owner, 'id', None)
            found += name in ('datetime', 'date')
    return found


def test_only_listed_sites_read_the_wall_clock_for_dates():
    files = [p for p in SRC.rglob('*.py') if p.name != 'clock.py']
    counts = {p.relative_to(SRC).as_posix(): n for p in files if (n := wall_clock_reads(p))}
    assert len(files) > 50, 'the guard found too few sources to scan'
    assert counts == {name: count for name, (count, _) in WALL_CLOCK.items()}
