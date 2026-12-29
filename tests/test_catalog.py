from copy import deepcopy
import hashlib
import json
import sqlite3
from pathlib import Path

import pytest

from reader_mcp.catalog import Catalog, Metadata, COLUMNS, frontmatter, emit


@pytest.fixture
def vault(tmp_path):
    (tmp_path / 'library').mkdir()
    (tmp_path / 'inbox').mkdir()
    (tmp_path / 'library/index.md').write_text('# Library\n\nKeep this body.\n')
    (tmp_path / 'library/note.md').write_text('---\ntitle: Notes\ntype: note\nadded: 2026-10-03\ntags: [evidence]\ncustom: {nested: [one, two]}\n---\n\n# A note\nBody stays intact.\n')
    (tmp_path / 'library/archive').mkdir()
    original = b'---\ntitle: Original\ntype: Feature\nadded: 2026-10-03\n---\n# Untouched\n'
    (tmp_path / 'library/archive/report.md').write_bytes(original)
    (tmp_path / 'library/archive/receipt.json').write_text(json.dumps({'files': [
        {'path': 'report.md', 'sha256': hashlib.sha256(original).hexdigest()}]}))
    (tmp_path / 'library/book.pdf').write_bytes(b'fake PDF bytes; catalog does not parse or rewrite')
    (tmp_path / 'library/.hidden').write_text('archive configuration\n')
    return tmp_path


def rows(vault):
    with sqlite3.connect(vault / '.reader/catalog.sqlite3') as db:
        db.row_factory = sqlite3.Row
        return {r['document_path']: dict(r) for r in db.execute('SELECT * FROM documents')}


def test_full_coverage_preservation_mirror_and_idempotence(vault):
    before = {p: p.read_bytes() for p in (vault / 'library').rglob('*') if p.is_file()}
    body = frontmatter((vault / 'library/note.md').read_bytes())[1]
    c = Catalog(vault)
    assert c.run('plan')['documents'] == 6
    assert not (vault / '.reader/catalog.sqlite3').exists()
    result = c.run('migrate')
    assert result['direct'] == 2 and result['placeholders'] == 4
    assert frontmatter((vault / 'library/note.md').read_bytes())[1] == body
    for p, data in before.items():
        if p.name not in ('note.md', 'index.md'):
            assert p.read_bytes() == data
    records = rows(vault)
    assert set(records) == {p.relative_to(vault).as_posix() for p in before}
    for path, row in records.items():
        meta = frontmatter((vault / row['metadata_path']).read_bytes())[0]
        assert json.loads(row['frontmatter_json']) == meta
        assert row['source_sha256'] == hashlib.sha256((vault / path).read_bytes()).hexdigest()
        if row['metadata_path'] != path:
            assert f'![[{path}]]' in (vault / row['metadata_path']).read_text()
    assert json.loads(records['library/note.md']['frontmatter_json'])['custom'] == {'nested': ['one', 'two']}
    assert records['library/index.md']['added'] is None  # No invented filing date.
    assert c.run('check')['status'] == 'valid'
    after = {p: p.read_bytes() for parent in ('library', 'catalog') for p in (vault / parent).rglob('*') if p.is_file()}
    assert c.run('migrate')['planned_writes'] == 0
    assert after == {p: p.read_bytes() for p in after}
    assert rows(vault) == records


def test_source_and_sql_drift_are_detected_and_repaired(vault):
    c = Catalog(vault); c.run('migrate')
    p = vault / 'library/note.md'; p.write_text(p.read_text().replace('title: Notes', 'title: Revised'))
    with pytest.raises(ValueError, match='differs'):
        c.run('check')
    c.run('sync'); assert rows(vault)['library/note.md']['title'] == 'Revised'
    with sqlite3.connect(c.db) as db:
        db.execute("UPDATE documents SET title='forged'")
    with pytest.raises(ValueError, match='differs'):
        c.run('check')
    c.run('sync'); c.run('check')


def test_invalid_metadata_does_not_replace_previous_sql_or_mutate_sources(vault):
    c = Catalog(vault); c.run('migrate'); before = rows(vault)
    p = vault / 'library/note.md'; p.write_text(p.read_text().replace('schema_version: 1', 'schema_version: 2'))
    bad = p.read_bytes()
    with pytest.raises(ValueError, match='schema_version'):
        c.run('migrate')
    assert rows(vault) == before and p.read_bytes() == bad


def test_duplicate_identity_rejected(vault):
    c = Catalog(vault); c.run('migrate')
    a = vault / 'library/index.md'; b = vault / 'library/note.md'
    first, _ = frontmatter(a.read_bytes()); second, body = frontmatter(b.read_bytes())
    second['document_id'] = first['document_id']; b.write_bytes(emit(second, body))
    with pytest.raises(ValueError, match='Duplicate document_id'):
        c.run('sync')


def test_orphan_and_moved_records_fail_explicitly(vault):
    c = Catalog(vault); c.run('migrate')
    (vault / 'library/book.pdf').rename(vault / 'library/moved.pdf')
    with pytest.raises(ValueError, match='Orphan'):
        c.run('check')


@pytest.mark.parametrize('header', ['title: x\ntitle: y', 'title: &x [*x]'])
def test_ambiguous_yaml_fails_before_any_migration(vault, header):
    p = vault / 'library/bad.md';p.write_text('---\n'+header+'\n---\nbody\n')
    before = (vault / 'library/index.md').read_bytes()
    with pytest.raises(ValueError):
        Catalog(vault).run('migrate')
    assert (vault / 'library/index.md').read_bytes() == before


def test_symlink_not_silently_omitted(vault):
    (vault / 'library/link').symlink_to(vault / 'library/note.md')
    with pytest.raises(ValueError, match='symlink'):
        Catalog(vault).run('plan')


def test_schema_sql_columns_agree():
    assert set(Metadata.model_fields) == set(COLUMNS)


def test_publication_rolls_back_on_insert_failure(vault):
    c = Catalog(vault);c.run('migrate');before = rows(vault)
    _, _, values = c.prepare()
    with pytest.raises(sqlite3.IntegrityError):
        c.publish(values + values)
    assert rows(vault) == before


def test_numeric_source_tags_keep_original_metadata(vault):
    p = vault / 'library/archive/odd.md'
    p.write_text('---\ntitle: Odd source\ntags: [1, 2, label]\n---\n# Original\n')
    original = p.read_bytes()
    c = Catalog(vault);c.run('migrate')
    assert p.read_bytes() == original
    meta = json.loads(rows(vault)['library/archive/odd.md']['frontmatter_json'])
    assert meta['tags'] == ['1', '2', 'label']
    assert meta['original_frontmatter']['tags'] == [1, 2, 'label']


def test_missing_embed_is_detected(vault):
    c = Catalog(vault);c.run('migrate')
    p = vault / rows(vault)['library/book.pdf']['metadata_path']
    p.write_text(p.read_text().replace('![[library/book.pdf]]', ''))
    with pytest.raises(ValueError, match='Missing Obsidian'):
        c.run('sync')


def test_direct_move_keeps_identity_but_requires_explicit_new_path(vault):
    c = Catalog(vault);c.run('migrate')
    before = rows(vault)['library/note.md']['document_id']
    p = vault / 'library/note.md'; moved = vault / 'library/renamed.md';p.rename(moved)
    with pytest.raises(ValueError, match='path mismatch'):
        c.run('sync')
    meta, body = frontmatter(moved.read_bytes());meta['document_path'] = 'library/renamed.md'
    moved.write_bytes(emit(meta, body));c.run('sync')
    assert 'library/note.md' not in rows(vault)
    assert rows(vault)['library/renamed.md']['document_id'] == before


def test_unrelated_database_is_not_replaced(vault):
    c = Catalog(vault);c.run('migrate')
    with sqlite3.connect(c.db) as db:db.execute('PRAGMA user_version=0')
    before = rows(vault)
    with pytest.raises(ValueError, match='unversioned nonempty'):
        c.run('sync')
    assert rows(vault) == before

def test_checked_in_schema_and_sql_match_executable_contract():
    from reader_mcp.catalog import DDL
    root = Path(__file__).resolve().parents[1]
    assert json.loads((root / 'schemas/catalog-envelope-v1.json').read_text()) == Metadata.model_json_schema()
    assert DDL + ';' in (root / 'schemas/catalog-v2.sql').read_text()


def test_cli_from_external_directory(vault, tmp_path):
    import subprocess
    import sys
    command = [sys.executable, '-m', 'reader_mcp.cli', '--root', str(vault), 'catalog']
    result = subprocess.run(command + ['migrate'], cwd=tmp_path.parent, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)['documents'] == 6
    result = subprocess.run(command + ['check'], cwd=tmp_path.parent, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    (vault / 'library/new.txt').write_text('A new arrival after filing.')
    result = subprocess.run(command + ['check'], cwd=tmp_path.parent, capture_output=True, text=True)
    assert result.returncode == 1 and 'Missing versioned frontmatter' in result.stderr


def test_streaming_inventory_hashes_match_and_never_hold_whole_files(vault, monkeypatch):
    c = Catalog(vault)
    files = c.inventory()
    for path, entry in files.items():
        data = (vault / path).read_bytes()
        assert entry.sha256 == hashlib.sha256(data).hexdigest() and entry.size == len(data)
    big = vault / 'library/archive/large.bin'
    with big.open('wb') as stream:  # Sparse: no real disk for the 300 MiB.
        stream.truncate(300 * 1024 ** 2)
    original = Path.read_bytes
    def guarded(path):
        assert path != big, 'catalog read a whole non-Markdown source into memory'
        return original(path)
    monkeypatch.setattr(Path, 'read_bytes', guarded)
    entry = c.inventory()['library/archive/large.bin']
    assert entry.size == 300 * 1024 ** 2
    assert entry.sha256 == hashlib.sha256(b'\0' * (300 * 1024 ** 2)).hexdigest()


def test_inventory_above_the_old_10000_file_and_256_mib_caps_passes(vault):
    folder = vault / 'library/many'
    folder.mkdir()
    for index in range(10_001):
        (folder / f'{index:05}.txt').write_text(f'note {index}\n')
    with (vault / 'library/archive/large.bin').open('wb') as stream:
        stream.truncate(260 * 1024 ** 2)
    report = Catalog(vault).run('plan')
    assert report['documents'] == 10_008 and report['files'] == 10_008
    assert report['source_bytes'] > 256 * 1024 ** 2 and report['limits']['files'] == 50_000


def test_same_size_and_mtime_edit_between_plan_and_publish_is_detected(vault, monkeypatch):
    import os
    c = Catalog(vault); c.run('migrate')
    target = vault / 'library/book.pdf'
    before = target.stat()
    real = Catalog.prepare
    def edit_after_planning(self, migrate=False):
        result = real(self, migrate)
        # Same length, same mtime: only the SHA-256 tells them apart.
        target.write_bytes(target.read_bytes().replace(b'fake', b'FAKE'))
        os.utime(target, ns=(before.st_atime_ns, before.st_mtime_ns))
        return result
    monkeypatch.setattr(Catalog, 'prepare', edit_after_planning)
    with pytest.raises(ValueError, match='changed'):
        c.run('sync')


@pytest.mark.parametrize('path', ['library/note.md', 'catalog/metadata/book.pdf.md'])
def test_catalog_accepts_flow_collections_but_rejects_invalid_values(vault, path):
    import yaml

    catalog = Catalog(vault)
    catalog.run('migrate')
    owner = vault / path
    record, body = frontmatter(owner.read_bytes())

    def write_tags(tags):
        header = yaml.safe_dump(dict(record, tags=tags), default_flow_style=True)
        data = b'---\n' + header.encode() + b'---\n' + body
        owner.write_bytes(data)
        return data

    data = write_tags(['evidence'])
    catalog.run('sync')
    assert owner.read_bytes() == data
    invalid = write_tags([42])
    with pytest.raises(ValueError, match=rf'{path}: .*tags'):
        catalog.prepare(migrate=True)
    assert owner.read_bytes() == invalid


@pytest.mark.parametrize('path', ['library/note.md', 'catalog/metadata/book.pdf.md'])
def test_broken_yaml_reports_owner_without_echoing_source(vault, path):
    owner = vault / path
    owner.parent.mkdir(parents=True, exist_ok=True)
    owner.write_bytes(b'---\ntags: [private\n---\n')
    with pytest.raises(ValueError) as error:
        Catalog(vault).prepare(migrate=True)
    assert str(error.value).startswith(f'{path}: invalid_yaml at line ')
    assert 'private' not in str(error.value)


@pytest.mark.parametrize('path', ['library/note.md', 'catalog/metadata/book.pdf.md'])
@pytest.mark.parametrize('field', ['tags', 'metadata_created'])
def test_catalog_envelope_errors_hide_input_and_name_owner(vault, path, field):
    catalog = Catalog(vault)
    catalog.run('migrate')
    owner = vault / path
    record, body = frontmatter(owner.read_bytes())
    record['title'] = 'Sensitive title'
    if field == 'tags':
        del record['frontmatter_schema_version'], record['document_revision']
        record.update(schema_version=1, tags=['evidence'])
        owner.write_bytes(emit(record, body))
        catalog.prepare(migrate=True)
        record['tags'] = [42]
    else:
        del record[field]
    owner.write_bytes(emit(record, body))
    with pytest.raises(ValueError) as error:
        catalog.prepare(migrate=True)
    assert str(error.value).startswith(f'{path}: $.{field}')
    assert 'Sensitive title' not in str(error.value)
    assert 'input_value' not in str(error.value)
    assert owner.read_bytes() == emit(record, body)


@pytest.mark.parametrize(('field', 'value'), [('author', '{secret: private}'), ('source', '42')])
def test_new_record_redacts_invalid_fields(vault, field, value):
    path = 'library/note.md'
    data = f'---\n{field}: {value}\n---\nBody\n'.encode()
    (vault / path).write_bytes(data)
    with pytest.raises(ValueError) as error:
        Catalog(vault).prepare(migrate=True)
    assert str(error.value).startswith(f'{path}: $.{field}')
    assert 'private' not in str(error.value) and '42' not in str(error.value)
    assert (vault / path).read_bytes() == data


@pytest.mark.parametrize('version', [None, 2])
def test_version_errors_name_the_existing_sidecar(vault, version):
    catalog = Catalog(vault)
    catalog.run('migrate')
    path = 'catalog/metadata/book.pdf.md'
    record, body = frontmatter((vault / path).read_bytes())
    del record['frontmatter_schema_version'], record['document_revision']
    if version is not None:
        record['schema_version'] = version
    (vault / path).write_bytes(emit(record, body))
    with pytest.raises(ValueError) as error:
        catalog.prepare(migrate=True)
    assert str(error.value).startswith(f'{path}: $.')


@pytest.mark.parametrize('path', ['library/note.md', 'catalog/metadata/book.pdf.md'])
@pytest.mark.parametrize(('header', 'reason'), [
    ('extra: {nested: [.nan]}', '$.extra.nested.0'),
    ('extra: !!binary YQ==', '$.extra'),
    ('author: [42]', '$.author.0'),
    ('frontmatter_schema_version: 2', 'integer 1'),
    ('private: x\nprivate: y', 'duplicate'),
    ('private: &a secret\nb: *a', 'aliases'),
])
def test_catalog_validation_context(vault, path, header, reason):
    catalog = Catalog(vault)
    catalog.run('migrate')
    owner = vault / path
    record, body = frontmatter(owner.read_bytes())
    for key in ('author', 'frontmatter_schema_version'):
        if header.startswith(key + ':'):
            record.pop(key, None)
    data = emit(record, body).replace(b'---\n', b'---\n' + header.encode() + b'\n', 1)
    owner.write_bytes(data)
    with pytest.raises(ValueError) as error:
        catalog.prepare(migrate=True)
    assert str(error.value).startswith(path + ': ') and reason in str(error.value)
    assert 'private' not in str(error.value) and 'secret' not in str(error.value)
    assert owner.read_bytes() == data


def test_generated_header_size_error_names_output(vault):
    (vault / 'library/note.md').write_text('---\nextra: ' + 'x' * 16300 + '\n---\nBody')
    with pytest.raises(ValueError, match='catalog/metadata/note.md.md.*16 KiB'):
        Catalog(vault).prepare(migrate=True)


def test_empty_mapping_round_trip(vault):
    owner = vault / 'library/note.md'
    owner.write_bytes(b'---\nextra: {}\n---\nBody')
    catalog = Catalog(vault)
    catalog.run('migrate')
    sidecar = vault / 'catalog/metadata/note.md.md'
    data = sidecar.read_bytes()
    assert frontmatter(data)[0]['extra'] == {}
    catalog.run('sync')
    assert owner.read_bytes() == b'---\nextra: {}\n---\nBody'
    assert sidecar.read_bytes() == data


@pytest.mark.parametrize('missing_date', [False, True])
def test_conflicting_inline_direct_and_sidecar_owners(vault, missing_date):
    from uuid import uuid4

    catalog = Catalog(vault)
    catalog.run('migrate')
    path = 'library/note.md'
    record, body = frontmatter((vault / path).read_bytes())
    claim = dict(record, tags=[])
    if missing_date:
        del claim['metadata_created']
    direct = emit(claim, body).replace(b'tags: []', b'tags: [evidence]')
    (vault / path).write_bytes(direct)
    sidecar = vault / 'catalog/metadata/note.md.md'
    sidecar.write_bytes(emit(dict(record, document_id=str(uuid4())), f'![[{path}]]'.encode()))
    with pytest.raises(ValueError, match='both claim'):
        catalog.prepare(migrate=True)
    assert (vault / path).read_bytes() == direct
    if missing_date:
        # Older wrappers retained incomplete author headers as exact evidence.
        sidecar.write_bytes(emit(dict(record, document_id=str(uuid4()),
                                      original_frontmatter=frontmatter(direct, check_style=False)[0]), f'![[{path}]]'.encode()))
        catalog.prepare(migrate=True)
        sidecar.write_bytes(emit(dict(record, document_id=str(uuid4())), f'![[{path}]]'.encode()))
    (vault / 'library/SHA256SUMS').write_text(hashlib.sha256(direct).hexdigest() + '  note.md\n')
    catalog.prepare(migrate=True)


def test_impossible_yaml_date_reports_position(vault):
    (vault / 'library/note.md').write_bytes(b'---\nadded: 2026-02-30\n---\nBody')
    with pytest.raises(ValueError, match='library/note.md: invalid_yaml.*line 2'):
        Catalog(vault).prepare(migrate=True)


@pytest.mark.parametrize('moved', [None, 'block', 'inline'])
def test_preserved_edition_sidecar_records_exact_source_metadata(vault, moved):
    from uuid import uuid4

    catalog = Catalog(vault)
    catalog.run('migrate')
    path = 'library/note.md'
    record, _ = frontmatter((vault / path).read_bytes())
    sidecar = vault / 'catalog/metadata/note.md.md'
    if moved:
        record.update(document_path='library/old.md', tags=['evidence'])
        source = emit(record, b'Body')
        if moved == 'inline':
            source = source.replace(b'tags:\n  - evidence', b'tags: [evidence]').replace(b'tags:\n- evidence', b'tags: [evidence]')
            assert b'tags: [evidence]' in source
        (vault / path).write_bytes(source)
        sidecar.write_bytes(emit(dict(record, document_path=path, document_id=str(uuid4())), f'![[{path}]]'.encode()))
        with pytest.raises(ValueError, match='both claim'):
            catalog.prepare(migrate=True)
        assert (vault / path).read_bytes() == source
    metadata = dict(record, document_path=path, document_id=str(uuid4()), original_frontmatter=deepcopy(record),
                    catalog_identity_reason='Distinct editions share an author-supplied ID')
    sidecar.write_bytes(emit(metadata, f'![[{path}]]'.encode()))
    catalog.prepare(migrate=True)
    same_id = dict(metadata, document_id=record['document_id'].replace('-', ''))
    sidecar.write_bytes(emit(same_id, f'![[{path}]]'.encode()))
    with pytest.raises(ValueError, match='both claim'):
        catalog.prepare(migrate=True)
    metadata['original_frontmatter']['document_revision'] = True
    sidecar.write_bytes(emit(metadata, f'![[{path}]]'.encode()))
    with pytest.raises(ValueError, match='both claim'):
        catalog.prepare(migrate=True)
    metadata['original_frontmatter'] = dict(deepcopy(record), title='Different edition')
    sidecar.write_bytes(emit(metadata, f'![[{path}]]'.encode()))
    with pytest.raises(ValueError, match='both claim'):
        catalog.prepare(migrate=True)


@pytest.mark.parametrize('extra', [b'', b'tags: [evidence]\n', b'tags: [evidence]\ncreated: 2026-04-15T23:30:00-07:00\n'])
def test_protected_custom_kind_is_source_evidence(vault, extra):
    folder = vault / 'library/originals'
    folder.mkdir()
    data = (b'---\nfrontmatter_schema_version: 1\ndocument_revision: 1\ntitle: Source\n'
            b'type: report\nextra: {}\nkind: 42\n' + extra + b'---\nBody')
    (folder / 'note.md').write_bytes(data)
    catalog = Catalog(vault)
    catalog.run('migrate')
    meta, _ = frontmatter((vault / 'catalog/metadata/originals/note.md.md').read_bytes())
    assert meta['original_frontmatter']['kind'] == 42
    assert meta['original_frontmatter']['extra'] == {}
    assert (folder / 'note.md').read_bytes() == data
    assert catalog.run('check')['status'] == 'valid'


def test_protected_kind_and_tags_share_original_evidence(vault):
    folder = vault / 'library/originals'
    folder.mkdir()
    data = b'---\nkind: 42\ntags: [7]\n---\nBody'
    (folder / 'note.md').write_bytes(data)
    Catalog(vault).run('migrate')
    meta, _ = frontmatter((vault / 'catalog/metadata/originals/note.md.md').read_bytes())
    assert meta['original_frontmatter'] == {'kind': 42, 'tags': [7]}
    assert meta['tags'] == ['7']
    assert (folder / 'note.md').read_bytes() == data
    assert Catalog(vault).run('check')['status'] == 'valid'


def test_versioned_note_with_inline_style_gets_sidecar_without_losing_comments(vault):
    source = vault / 'library/index.md'
    data = (b'---\nfrontmatter_schema_version: 1\ndocument_revision: 7\ntitle: Note\n'
            b'original_frontmatter: {prior: true}\n'
            b'type: note\ntags: [evidence] # retain this comment\n---\nBody')
    source.write_bytes(data)
    catalog = Catalog(vault)
    catalog.run('migrate')
    assert source.read_bytes() == data
    meta, _ = frontmatter((vault / 'catalog/metadata/index.md.md').read_bytes())
    assert meta['tags'] == ['evidence']
    assert meta['document_revision'] == 1
    assert meta['original_frontmatter']['document_revision'] == 7
    assert meta['original_frontmatter']['original_frontmatter'] == {'prior': True}
    assert catalog.run('check')['status'] == 'valid'


def test_generated_header_preserves_required_yaml_quotes(vault):
    data = b'---\ncustom: {"yes": "value"}\n---\nBody'
    (vault / 'library/note.md').write_bytes(data)
    catalog = Catalog(vault)
    catalog.run('migrate')
    assert catalog.run('check')['status'] == 'valid'
    meta, _ = frontmatter((vault / 'catalog/metadata/note.md.md').read_bytes())
    assert meta['custom'] == {'yes': 'value'}
    assert (vault / 'library/note.md').read_bytes() == data


def test_protected_header_stays_fileable_when_evidence_exceeds_limit(vault):
    folder = vault / 'library/originals'
    folder.mkdir()
    data = (b'---\nfrontmatter_schema_version: 1\ndocument_revision: 1\ntitle: Source\n'
            b'type: report\nextra: {}\nkind: 42\nsummary: ' + b'x' * 9216 + b'\n---\nBody')
    (folder / 'note.md').write_bytes(data)
    catalog = Catalog(vault)
    catalog.run('migrate')
    assert catalog.run('check')['status'] == 'valid'
    assert (folder / 'note.md').read_bytes() == data
    meta, _ = frontmatter((vault / 'catalog/metadata/originals/note.md.md').read_bytes())
    assert meta['original_frontmatter']['kind'] == 42
    assert meta['original_frontmatter']['summary'] == 'x' * 9216


def test_compact_sidecar_omits_discarded_date_notices(vault):
    folder = vault / 'library/originals'
    folder.mkdir()
    data = (b'---\n'
            b'type: report\ncreated: 2026-04-15T23:30:00-07:00\nsummary: ' + b'x' * 9216 + b'\n---\nBody')
    (folder / 'note.md').write_bytes(data)
    catalog = Catalog(vault)
    catalog.run('migrate')
    assert catalog.run('check')['status'] == 'valid'
    assert (folder / 'note.md').read_bytes() == data
    meta, wrapper = frontmatter((vault / 'catalog/metadata/originals/note.md.md').read_bytes())
    assert b'source_date_diagnostics' not in wrapper
    assert meta['original_frontmatter']['summary'] == 'x' * 9216
