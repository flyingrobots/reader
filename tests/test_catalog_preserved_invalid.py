import hashlib
import json

import pytest

from reader_mcp.catalog import Catalog
from reader_mcp.metadata import source_frontmatter


@pytest.mark.parametrize('field', ['created', 'updated', 'added'])
@pytest.mark.parametrize('versioned', [False, True])
@pytest.mark.parametrize(('value', 'expected'), [
    ('2026-04-15T23:30:00-07:00', '2026-04-15'),
    ('2026-04-15T01:30:00+14:00', '2026-04-15'),
    ('2026-04-15T12:30:00Z', '2026-04-15'),
    ('2026-04-15 12:30:00', '2026-04-15'),
    ('04/05/2026', None),
    ('2026-02-30', None),
    ('2026-04-15T25:00:00Z', None),
    ('2026-04-15T12:30:00+01:99', None),
    (42, None),
    (['2026-04-15'], None),
])
def test_source_dates_are_projected_without_changing_originals(tmp_path, field, versioned, value, expected):
    bundle = tmp_path / 'library/archive/originals'
    bundle.mkdir(parents=True)
    version = 'frontmatter_schema_version: 1\ndocument_revision: 1\ntype: report\n' if versioned else ''
    source = ('---\n' + version + 'title: Source\n' + field + ': ' + json.dumps(value) + '\n---\n# Source\n').encode()
    (bundle / 'report.md').write_bytes(source)
    catalog = Catalog(tmp_path)
    catalog.run('migrate')
    owner = tmp_path / 'catalog/metadata/archive/originals/report.md.md'
    meta, body = source_frontmatter(owner.read_bytes())
    assert meta[field] == expected
    assert meta['original_frontmatter'][field] == value
    assert meta['source_date_diagnostics'][0]['field'] == field
    assert meta['source_date_diagnostics'][0]['original'] == value
    assert meta['source_date_diagnostics'][0]['normalized'] == expected
    assert b'Source date notices' in body
    assert (bundle / 'report.md').read_bytes() == source
    assert catalog.run('check')['status'] == 'valid'
    assert catalog.run('plan')['planned_writes'] == 0


@pytest.mark.parametrize('value', ['2026-04-15', None])
def test_valid_and_unknown_source_dates_need_no_projection(tmp_path, value):
    bundle = tmp_path / 'library/archive/originals'
    bundle.mkdir(parents=True)
    source = ('---\ntitle: Source\ncreated: ' + json.dumps(value) + '\n---\n# Source\n').encode()
    (bundle / 'report.md').write_bytes(source)
    Catalog(tmp_path).run('migrate')
    metadata, body = source_frontmatter((tmp_path / 'catalog/metadata/archive/originals/report.md.md').read_bytes())
    assert metadata['created'] == value
    assert 'source_date_diagnostics' not in metadata
    assert b'Source date notices' not in body
    assert (bundle / 'report.md').read_bytes() == source


@pytest.mark.parametrize('header', [
    'frontmatter_schema_version: 1\ndocument_revision: 1\ntitle: Source\n',
    'frontmatter_schema_version: 1\ndocument_revision: 1\ntitle: Source\ntype: report\ndocument_id: source-owned-name\n',
])
def test_receipted_invalid_header_gets_independent_catalog_owner(tmp_path, header):
    bundle = tmp_path / 'library/archive'
    bundle.mkdir(parents=True)
    source = ('---\n' + header + '---\n# Preserved source\n').encode()
    (bundle / 'report.md').write_bytes(source)
    (bundle / 'receipt.json').write_text(json.dumps({'files': [
        {'path': 'report.md', 'sha256': hashlib.sha256(source).hexdigest()}]}))
    catalog = Catalog(tmp_path)
    catalog.run('migrate')
    assert catalog.run('check')['status'] == 'valid'
    assert (bundle / 'report.md').read_bytes() == source
    owner = tmp_path / 'catalog/metadata/archive/report.md.md'
    assert owner.exists()
    assert ('original_metadata_diagnostics:' in owner.read_text()
            or 'original_frontmatter:' in owner.read_text())
    assert catalog.run('plan')['planned_writes'] == 0


@pytest.mark.parametrize('header', [
    'frontmatter_schema_version: 1\ndocument_revision: 1\ntitle: Invalid\n',
    'frontmatter_schema_version: 1\ndocument_revision: 1\ntitle: Invalid\ntype: report\ncreated: 2026-04-15T23:30:00-07:00\n',
])
def test_unprotected_invalid_header_still_refuses(tmp_path, header):
    (tmp_path / 'library').mkdir()
    (tmp_path / 'library/index.md').write_text(
        '---\n' + header + '---\n')
    with pytest.raises(ValueError):
        Catalog(tmp_path).run('migrate')
