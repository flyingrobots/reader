"""READER_TEST_CLOCK pins the calendar timestamps #162 named (docs/web.md lists them; #442 has the rest).

Monotonic durations are not in scope."""
import hashlib
import json
import os
from contextlib import contextmanager
from pathlib import Path
import subprocess
import time
from uuid import uuid4

import pytest
import yaml

from reader_mcp import reading
from reader_mcp.catalog import Catalog
from reader_mcp.chats import Chats
from reader_mcp.maintenance import Maintenance
from reader_mcp.reading import reading_copy
from reader_mcp.service import health
from reader_mcp.web import WebLibrary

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
