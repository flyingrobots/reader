"""Versioned frontmatter and a rebuildable, exact SQLite metadata mirror."""
from collections.abc import Iterator
from contextlib import contextmanager
from copy import deepcopy
from . import clock
from .index_lock import acquire_index_lock
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
from .resources import has_capacity, minimum_free_bytes
import sqlite3
import tempfile
from typing import NamedTuple
from uuid import UUID, uuid4

import yaml

VERSION = 1
# Sources are hashed by streaming, so these bound work and time rather than memory.
MAX_FILES = 50_000
MAX_SOURCE_BYTES = 2 * 1024 ** 3
MAX_METADATA_BYTES = 512 * 1024
MAX_MANIFEST_BYTES = 64 * 1024 * 1024
MAX_GENERATED_BYTES = 256 * 1024 * 1024
MAX_SQL_PAGES = 131072  # 512 MiB at the standard page size.
BLOCK = 1024 * 1024
from .metadata import (CatalogEnvelope as Metadata,
                       MAX_HEADER, AuthoringStyleError, FrontmatterError, catalog_header_error, catalog_record, frontmatter,
                       source_frontmatter, validate_record, version_error)
from .junk import os_junk
from .source_dates import project_dates, date_notices

# Every schema field has its own SQL column. JSON columns preserve compound types;
# frontmatter_json also preserves all custom top-level properties without flattening.
COLUMNS = {
    'schema_version': 'INTEGER CHECK(schema_version = 1)',
    'document_id': 'TEXT PRIMARY KEY',
    'document_path': 'TEXT NOT NULL UNIQUE',
    'title': 'TEXT NOT NULL',
    'type': 'TEXT NOT NULL',
    'added': 'TEXT',
    'metadata_created': 'TEXT NOT NULL',
    'author': 'TEXT CHECK(author IS NULL OR json_valid(author))',
    'source': 'TEXT',
    'created': 'TEXT',
    'updated': 'TEXT',
    'kind': 'TEXT',
    'tags': "TEXT NOT NULL CHECK(json_valid(tags) AND json_type(tags) = 'array')",
    'frontmatter_schema_version': 'INTEGER CHECK(frontmatter_schema_version = 1)',
    'document_revision': 'INTEGER CHECK(document_revision >= 1)',
}
DDL = 'CREATE TABLE documents (' + ', '.join(f'"{k}" {v}' for k, v in COLUMNS.items()) + ''',
    frontmatter_json TEXT NOT NULL CHECK(json_valid(frontmatter_json)),
    metadata_path TEXT NOT NULL UNIQUE,
    source_sha256 TEXT NOT NULL,
    metadata_sha256 TEXT NOT NULL
)'''


def digest(data):
    return hashlib.sha256(data).hexdigest()


class Entry(NamedTuple):
    """What the catalog knows about a source without holding its bytes."""
    size: int
    mtime_ns: int
    sha256: str


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(',', ':'))


def _source_id(metadata):
    value = metadata.get('document_id')
    if isinstance(value, str):
        try:
            return UUID(value)
        except ValueError:
            pass
    return None


def validated(data, *, owner=None):
    # Old catalog aliases are explicit compatibility records, never invented revisions.
    if 'schema_version' not in data and 'frontmatter_schema_version' not in data:
        raise version_error(owner, 'frontmatter_schema_version',
                            'Missing frontmatter_schema_version; use catalog migrate for legacy records')
    result = validate_record(data, 'envelope', allow_legacy=True, owner=owner)
    canonical(result)
    return result


def emit(metadata, body):
    return ('---\n' + yaml.safe_dump(metadata, sort_keys=False, allow_unicode=True) + '---\n').encode() + body


class Catalog:
    def __init__(self, root):
        self.root = Path(root).resolve(strict=True)
        for name in ('library', '.reader', 'catalog', 'catalog/metadata'):
            p = self.root / name
            if p.is_symlink():
                raise ValueError(f'Symlink not allowed: {name}')
        if not (self.root / 'library').is_dir():
            raise ValueError('Missing library directory')
        self.state = self.root / '.reader'
        self.db = self.state / 'catalog.sqlite3'
        if self.db.is_symlink():
            raise ValueError('Catalog database must not be a symlink')

    @contextmanager
    def locked(self, *, check: bool = False) -> Iterator[None]:
        self.state.mkdir(exist_ok=True)
        lock = self.state / 'catalog.lock'
        if lock.is_symlink():
            raise ValueError('Catalog lock must not be a symlink')
        with lock.open('a') as stream:
            acquire_index_lock(stream, 'Catalog', check=check)
            yield

    def inventory(self):
        """{path: Entry(size, mtime_ns, sha256)}, hashed by streaming one block at a time."""
        files, size = {}, 0
        for p in sorted((self.root / 'library').rglob('*')):
            if os_junk(p.name):
                continue
            if p.is_symlink():
                raise ValueError(f'Library symlink requires explicit disposition: {p}')
            if p.is_dir():
                continue
            if not p.is_file():
                raise ValueError(f'Unsupported library entry: {p}')
            info = p.stat()
            size += info.st_size
            if size > MAX_SOURCE_BYTES or len(files) >= MAX_FILES:
                raise ValueError(f'Catalog inventory exceeds {MAX_FILES:,} files or {MAX_SOURCE_BYTES // 1024 ** 3} GiB; '
                                 'no publication')
            hasher = hashlib.sha256()
            with p.open('rb') as stream:
                for block in iter(lambda: stream.read(BLOCK), b''):
                    hasher.update(block)
            after = p.stat()
            if (after.st_size, after.st_mtime_ns) != (info.st_size, info.st_mtime_ns):
                raise ValueError(f'Library changed during inventory: {p}; retry after the writer finishes')
            files[p.relative_to(self.root).as_posix()] = Entry(info.st_size, info.st_mtime_ns, hasher.hexdigest())
        return files

    def source(self, path, entry, limit=None):
        """The bytes of one inventoried source, refused if they no longer match its entry."""
        if limit is not None and entry.size > limit:
            raise ValueError(f'Source too large to parse ({entry.size:,} bytes): {path}')
        data = (self.root / path).read_bytes()
        if digest(data) != entry.sha256:
            raise ValueError(f'Library changed during planning: {path}; retry after the writer finishes')
        return data

    def sidecar_sources(self) -> dict[str, bytes]:
        """Read bounded sidecar bytes without parsing; reject unsafe inventory entries."""
        sources: dict[str, bytes] = {}
        total = 0
        parent = self.root / 'catalog/metadata'
        if not parent.exists():
            return sources
        for p in sorted(parent.rglob('*')):
            if p.is_symlink():
                raise ValueError(f'Metadata symlink: {p}')
            if not p.is_file():
                continue
            if p.suffix != '.md':
                raise ValueError(f'Unexpected metadata file: {p}')
            data = p.read_bytes()
            total += len(data)
            if total > MAX_GENERATED_BYTES or len(sources) >= MAX_FILES:
                raise ValueError(f'Metadata inventory exceeds {MAX_GENERATED_BYTES // 1024 ** 2} MiB or {MAX_FILES:,} records')
            if len(data) > MAX_METADATA_BYTES:
                raise ValueError(f'Metadata file too large: {p}')
            sources[p.relative_to(self.root).as_posix()] = data
        return sources

    def sidecars(self):
        records = {}
        for path, data in self.sidecar_sources().items():
            try:
                original, body = frontmatter(data, owner=path, check_style=False)
            except FrontmatterError as exc:
                raise catalog_header_error(path, exc) from None
            meta = validated(original, owner=path)
            target = meta['document_path']
            if f'![[{target}]]' not in body.decode('utf-8'):
                raise ValueError(f'Missing Obsidian source embed: {path}')
            if target in records:
                raise ValueError(f'Duplicate metadata owners: {target}')
            records[target] = (path, data, meta)
        return records

    def protected(self, files):
        """Conservatively protect every manifest-hashed byte sequence, irrespective of path."""
        hashes = set()
        for path, entry in files.items():
            if Path(path).name in ('preservation.json', 'receipt.json', 'SHA256SUMS'):
                hashes.update(re.findall(rb'\b[a-f0-9]{64}\b', self.source(path, entry, MAX_MANIFEST_BYTES)))
        return {p for p, entry in files.items() if entry.sha256.encode() in hashes
                or 'originals' in PurePosixPath(p).parts or 'snapshot' in PurePosixPath(p).parts}

    def new_record(self, path, original, body, *, markdown, direct, protected=False):
        """Build and validate the exact metadata owner before admitting its fields."""
        metadata = dict(original) if direct else project_dates(original)
        tags = metadata.get('tags', [])
        if tags is None and not direct:
            metadata.setdefault('original_frontmatter', deepcopy(original))
            metadata['tags'] = tags = []
        if not isinstance(tags, list) or any(not isinstance(t, str) for t in tags):
            if 'original_frontmatter' in original:
                raise ValueError(f'Original metadata preservation field already occupied: {path}')
            metadata['original_frontmatter'] = deepcopy(original)
            values = tags if isinstance(tags, list) else [tags]
            if any(type(t) not in (str, int, float, bool) for t in values):
                raise ValueError(f'Tags require manual normalization: {path}')
            metadata['tags'] = [str(t) for t in values]
        if protected and original.get('kind') is not None and not isinstance(original['kind'], str):
            metadata['original_frontmatter'] = deepcopy(original)
            del metadata['kind']
        title = original.get('title')
        if not isinstance(title, str) or not title.strip():
            heading = re.search(rb'^#\s+(.+?)\r?$', body, re.M) if markdown else None
            title = heading[1].decode('utf-8') if heading else Path(path).name
        if not direct and ('schema_version' in original or 'frontmatter_schema_version' in original):
            metadata['original_frontmatter'] = deepcopy(original)
        if direct and 'schema_version' in metadata:
            metadata.setdefault('original_frontmatter', deepcopy(original))
        metadata.pop('schema_version', None)
        metadata.update(frontmatter_schema_version=VERSION,
                        document_revision=original.get('document_revision', 1) if direct else 1,
                        document_id=str(uuid4()), document_path=path,
                        title=title, type=original.get('type') or ('document' if markdown else 'attachment'),
                        added=metadata.get('added'), metadata_created=clock.now().astimezone().date().isoformat())
        meta = validated(metadata, owner=path)
        if direct:
            owner, data = path, emit(meta, body)
        else:
            owner = 'catalog/metadata/' + path.removeprefix('library/') + '.md'
            # Vault-relative embeds avoid ambiguous basename resolution.
            if any(c in path for c in '[]|#'):
                raise ValueError(f'Path needs explicit Obsidian embed encoding: {path}')
            from urllib.parse import quote
            link = quote(os.path.relpath(self.root / path, (self.root / owner).parent))
            wrapper = ('\n# ' + title + '\n\nReader metadata for the unchanged original. '
                       'The embed depends on Obsidian support for this file format.\n\n'
                       f'![[{path}]]\n\n[Open the original]({link})\n').encode()
            if protected and len(emit(meta, b'')) > MAX_HEADER:
                # Keep the source evidence once. If that still does not fit, the
                # original remains available through the wrapper and its digest.
                compact = {key: meta[key] for key in (
                    'frontmatter_schema_version', 'document_revision', 'document_id',
                    'document_path', 'metadata_created', 'type')}
                compact.update(title=Path(path).name, original_metadata_diagnostics=[{
                    'field': '$', 'code': 'projection_too_large',
                    'message': 'Full projection exceeds 16 KiB. Refer to the protected original.',
                }])
                evidence = dict(compact, original_frontmatter=original)
                meta = validated(evidence if len(emit(evidence, b'')) <= MAX_HEADER else compact, owner=owner)
            notices = date_notices(meta)
            if notices:
                wrapper += ('\n## Source date notices\n\n' + '\n'.join('- ' + notice for notice in notices) + '\n').encode()
            data = emit(meta, wrapper)
        if len(data) > MAX_METADATA_BYTES and owner != path:
            raise ValueError(f'Metadata too large: {owner}')
        # Validate the exact emitted header before any migration writes.
        try:
            frontmatter(data, owner=owner)
        except FrontmatterError as exc:
            raise catalog_header_error(f'Generated header for {owner}', exc) from None
        return owner, data, meta

    def editable_source(self, path, original):
        return ('added' in original or Path(path).name in ('index.md', 'reading-record.md')
                or path.startswith(('library/reactions/', 'library/connections/', 'library/reflections/')))

    def prepare(self, migrate=False):
        files = self.inventory()
        sidecars = self.sidecars()
        protected = self.protected(files)
        rows, writes, ids = [], {}, set()
        stale = set(sidecars) - set(files)
        if stale:
            raise ValueError(f'Orphan metadata records: {sorted(stale)}; reconcile moves/deletions explicitly')
        for path, entry in files.items():
            markdown = Path(path).suffix.lower() == '.md'
            # Only Markdown carries direct frontmatter; other sources are known by their entry alone.
            source = self.source(path, entry) if markdown else None
            recovered_record = None
            try:
                original, body = source_frontmatter(source, preserve_date_scalars=True, owner=path) if markdown else ({}, None)
                # Unversioned independent sources are not metadata owners. Do not
                # let YAML date construction reject them before projection.
                source_only = (path not in protected and not self.editable_source(path, original)
                               and not any(key in original for key in (
                                   'schema_version', 'frontmatter_schema_version', 'document_revision', 'document_id')))
                if markdown and not source_only:
                    strict_original, body = frontmatter(source, owner=path, check_style=path in protected)
                    if path not in protected:
                        original = strict_original
            except ValueError as exc:
                if path not in protected:
                    if isinstance(exc, FrontmatterError):
                        raise catalog_header_error(path, exc) from None
                    raise
                # Receipt-protected source headers are evidence, not catalog owners.
                # Keep their bytes and give an independent sidecar the diagnostics.
                from .metadata import parse_metadata
                result = parse_metadata(source)
                original = {'original_metadata_status': result.status,
                            'original_metadata_diagnostics': result.diagnostics}
                body = source
                try:
                    candidate, candidate_body = source_frontmatter(source, preserve_date_scalars=True, owner=path)
                    if candidate.get('kind') is not None and not isinstance(candidate['kind'], str):
                        # Preserve decoded evidence alongside diagnostics when it fits.
                        evidence = dict(original, original_frontmatter=candidate)
                        recovered_record = self.new_record(
                            path, evidence, source, markdown=True, direct=False)
                    elif project_dates(candidate) != candidate:
                        # Use the same builder as migration, including emitted
                        # header limits. Retain the diagnostic fallback on failure.
                        recovered_record = self.new_record(
                            path, candidate, candidate_body, markdown=True, direct=False)
                        original, body = candidate, candidate_body
                except ValueError:
                    pass
            if path in sidecars:
                owner, data, meta = sidecars[path]
                direct_owner = (path not in protected and _source_id(original) is not None
                                and (catalog_record(original) or original.get('document_path') == path)
                                and ('schema_version' in original or 'frontmatter_schema_version' in original))
                # Older wrappers retained partial author identities verbatim.
                # Complete owners additionally require explicit reconciliation.
                reason = meta.get('catalog_identity_reason')
                reconciled = (direct_owner and canonical(meta.get('original_frontmatter')) == canonical(original)
                              and (not catalog_record(original) or (isinstance(reason, str) and reason.strip())))
                if (direct_owner and not reconciled) or _source_id(original) == UUID(meta['document_id']):
                    raise ValueError(f'Direct metadata and sidecar both claim {path}')
            elif path not in protected and 'document_id' in original and ('schema_version' in original or 'frontmatter_schema_version' in original):
                meta = validated(original, owner=path)
                owner, data = path, source
            elif not migrate:
                raise ValueError(f'Missing versioned frontmatter: {path}')
            else:
                # Only librarian-managed Markdown gets edited directly. Everything else
                # receives a wrapper, even if an unrecognized source has no manifest.
                direct = markdown and path not in protected and self.editable_source(path, original)
                if direct and ('frontmatter_schema_version' in original or 'document_revision' in original):
                    # Do not reserialize a valid but noncanonical header just to add catalog keys.
                    try:
                        frontmatter(source, owner=path)
                    except AuthoringStyleError:
                        direct = False
                if markdown and not direct and path not in protected:
                    original, body = source_frontmatter(source, preserve_date_scalars=True, owner=path)
                owner, data, meta = recovered_record or self.new_record(
                    path, original, body, markdown=markdown, direct=direct, protected=path in protected)
                writes[owner] = data
            if meta['document_path'] != path:
                raise ValueError(f'Metadata path mismatch: {path}; update document_path after moving')
            if UUID(meta['document_id']) in ids:
                raise ValueError(f'Duplicate document_id: {meta["document_id"]}')
            ids.add(UUID(meta['document_id']))
            source_sha = digest(writes[path]) if path in writes else entry.sha256
            values = [canonical(meta.get(k, [] if k == 'tags' else None)) if k in ('author', 'tags') and meta.get(k, [] if k == 'tags' else None) is not None else meta.get(k)
                      for k in COLUMNS]
            rows.append(tuple(values + [canonical(meta), owner, source_sha, digest(data)]))
        if sum(len(v) for v in writes.values()) > MAX_GENERATED_BYTES:
            raise ValueError(f'Planned catalog output exceeds {MAX_GENERATED_BYTES // 1024 ** 2} MiB')
        return files, writes, rows

    def atomic_write(self, relative, data, expected=None):
        p = self.root / relative
        # Reject any existing symlink parent before mkdir/replace.
        for parent in (p, *p.parents):
            if parent == self.root:
                break
            if parent.is_symlink():
                raise ValueError(f'Symlink output: {parent}')
        if (p.exists() and (expected is None or p.read_bytes() != expected)) or (expected is not None and not p.exists()):
            raise ValueError(f'Concurrent edit or output conflict: {relative}')
        p.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix='.reader-', dir=p.parent)
        try:
            with os.fdopen(fd, 'wb') as out:
                out.write(data)
                out.flush()
                os.fsync(out.fileno())
            os.replace(temporary, p)
        finally:
            Path(temporary).unlink(missing_ok=True)

    def publish(self, rows):
        self.state.mkdir(exist_ok=True)
        with sqlite3.connect(self.db) as db:
            if db.execute('PRAGMA page_size').fetchone()[0] != 4096:
                raise ValueError('Unexpected catalog page size; rebuild the disposable database')
            db.execute(f'PRAGMA max_page_count={MAX_SQL_PAGES}')
            version = db.execute('PRAGMA user_version').fetchone()[0]
            if version not in (0, 1, 2):
                raise ValueError(f'Unsupported catalog SQL schema {version}')
            if version == 0 and db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchone():
                raise ValueError('Refusing to replace an unversioned nonempty catalog database')
            db.execute('BEGIN IMMEDIATE')
            db.execute('DROP TABLE IF EXISTS documents')
            db.execute(DDL)
            db.executemany('INSERT INTO documents VALUES (' + ','.join('?' for _ in rows[0]) + ')', rows) if rows else None
            db.execute('PRAGMA user_version=2')
            db.commit()

    def navigation(self, rows):
        from urllib.parse import quote
        lines = ['# Document metadata placeholders', '',
                 'These notes carry versioned metadata and embed preserved originals. '
                 'Each note owns the catalog row for its source; it is not an additional source work.', '',
                 '[Library](../library/index.md) · [Metadata contract](../docs/metadata.md)', '']
        for row in rows:
            path, owner = row[2], row[-3]
            if owner != path:
                label = path.replace('[', '\\[').replace(']', '\\]')
                lines.append(f'- [{label}]({quote(owner.removeprefix("catalog/"))})')
        data = ('\n'.join(lines) + '\n').encode()
        p = self.root / 'catalog/index.md'
        old = p.read_bytes() if p.exists() else None
        if old != data:
            self.atomic_write('catalog/index.md', data, old)

    def run(self, action):
        with self.locked(check=action == 'check'):
            files, writes, rows = self.prepare(migrate=action in ('plan', 'migrate'))
            report = {'schema_version': VERSION, 'documents': len(rows), 'files': len(files),
                      'source_bytes': sum(e.size for e in files.values()),
                      'limits': {'files': MAX_FILES, 'source_bytes': MAX_SOURCE_BYTES}, 'direct': sum(r[-3] == r[2] for r in rows),
                      'placeholders': sum(r[-3] != r[2] for r in rows), 'planned_writes': len(writes),
                      'legacy_metadata': sum(json.loads(r[-4]).get('frontmatter_schema_version') is None for r in rows),
                      'catalog_sql_version': 2,
                      'database': str(self.db)}
            if action == 'plan':
                return report
            if action in ('migrate', 'sync'):
                used = sum(p.stat().st_size for p in self.state.rglob('*') if p.is_file())
                growth = sum(len(v) for v in writes.values()) + sum(files[p].size for p in writes if p in files)
                if used + growth + 256 * 1024 * 1024 > 4 * 1024**3 or not has_capacity(self.root):
                    raise ValueError('Metadata migration resource budget exceeded')
            if action == 'migrate':
                if self.inventory() != files:
                    raise ValueError('Library changed during planning; retry after the writer finishes')
                for path, data in writes.items():
                    old = self.source(path, files[path]) if path in files else None
                    if old is not None:
                        backup = '.reader/catalog-migration-backup/' + digest(old)
                        if not (self.root / backup).exists():
                            self.atomic_write(backup, old)
                    self.atomic_write(path, data, old)
                # Re-read and validate the resulting authoritative files before SQL publication.
                current, _, rows = self.prepare()
                expected = {p: digest(writes[p]) if p in writes else entry.sha256 for p, entry in files.items()}
                if {p: entry.sha256 for p, entry in current.items()} != expected:
                    raise ValueError('Library changed during migration; SQL not published; rerun after review')
            elif action not in ('sync', 'check'):
                raise ValueError('Unknown catalog operation')
            if action == 'check':
                if not self.db.is_file():
                    raise ValueError('Catalog SQL mirror missing; run catalog sync')
                with sqlite3.connect(f'{self.db.as_uri()}?mode=ro', uri=True) as db:
                    if db.execute('PRAGMA user_version').fetchone()[0] != 2:
                        raise ValueError('Catalog SQL schema version mismatch; run catalog sync')
                    stored = db.execute('SELECT * FROM documents ORDER BY document_path').fetchall()
                    names = [r[1] for r in db.execute('PRAGMA table_info(documents)')]
                    if names != list(COLUMNS) + ['frontmatter_json', 'metadata_path', 'source_sha256', 'metadata_sha256']:
                        raise ValueError('Catalog SQL columns differ from metadata schema')
                if stored != sorted(rows, key=lambda r: r[2]):
                    raise ValueError('SQL mirror differs from current frontmatter/source bytes; run catalog sync')
            else:
                if self.inventory() != (current if action == 'migrate' else files):
                    raise ValueError('Library changed before SQL publication')
                if self.prepare()[2] != rows:
                    raise ValueError('Metadata changed before SQL publication')
                self.publish(rows)
                self.navigation(rows)
            report['status'] = 'valid' if action == 'check' else 'synchronized'
            return report
