"""Versioned document metadata and the stricter Reader catalog profile.

Files remain canonical. Legacy interpretation never rewrites their bytes.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
import json
import math
from pathlib import Path, PurePosixPath
import re
from uuid import UUID
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue, ValidationError, field_validator
import yaml
from .junk import os_junk

SCHEMA_VERSION = 1
CATALOG_TYPES = {'report', 'note', 'reference', 'document', 'book'}
MAX_HEADER = 16_384
CalendarDate = Annotated[str, Field(pattern=r"^\d{4}-\d{2}-\d{2}$",
                                    json_schema_extra={"format": "date"})]


class DocumentMetadata(BaseModel):
    """Shared v1 fields; document-specific JSON properties remain extensible."""

    model_config = ConfigDict(extra='allow', strict=True)
    __pydantic_extra__: dict[str, JsonValue] = Field(init=False)
    frontmatter_schema_version: Literal[1]
    document_revision: Annotated[int, Field(strict=True, ge=1, le=9223372036854775807)]
    title: Annotated[str, Field(min_length=1, max_length=1000, pattern=r"\S")]
    type: Annotated[str, Field(min_length=1, max_length=100, pattern=r"\S")]
    added: CalendarDate | None = None
    created: CalendarDate | None = None
    updated: CalendarDate | None = None
    author: str | list[str] | None = None
    source: str | None = None
    tags: list[str] | None = None

    @field_validator('frontmatter_schema_version', mode='before')
    @classmethod
    def exact_version(cls, value):
        if type(value) is not int or value != SCHEMA_VERSION:
            raise ValueError('supported schema version is integer 1')
        return value

    @field_validator('title', 'type')
    @classmethod
    def nonblank(cls, value):
        if not value.strip():
            raise ValueError('must not be blank')
        return value

    @field_validator('added', 'created', 'updated')
    @classmethod
    def calendar_date(cls, value):
        if value is not None:
            if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
                raise ValueError('use a calendar date in YYYY-MM-DD form')
            date.fromisoformat(value)
        return value


class CatalogMetadata(DocumentMetadata):
    """Curated catalog notes also need a filing date and Reader document kind."""

    added: CalendarDate
    type: Literal['report', 'note', 'reference', 'document', 'book']


class CatalogEnvelope(DocumentMetadata):
    """Catalog identity belongs to its metadata owner, which may be a sidecar."""

    document_id: Annotated[str, Field(json_schema_extra={'format': 'uuid'})]
    document_path: str
    metadata_created: CalendarDate
    kind: str | None = None
    tags: list[str] = Field(default_factory=list)
    # Accepted for old catalog records only; new records omit this alias.
    schema_version: Literal[1] | None = Field(default=None, deprecated=True)

    @field_validator('metadata_created')
    @classmethod
    def metadata_date(cls, value):
        date.fromisoformat(value)
        return value

    @field_validator('document_id')
    @classmethod
    def identity(cls, value):
        UUID(value)
        return value

    @field_validator('document_path')
    @classmethod
    def library_path(cls, value):
        path = PurePosixPath(value)
        if (not value.startswith('library/') or path.is_absolute() or '..' in path.parts
                or str(path) != value or '\\' in value or any(ord(c) < 32 for c in value)):
            raise ValueError('document_path must be a normalized library-relative path')
        return value

    @field_validator('schema_version', mode='before')
    @classmethod
    def legacy_alias(cls, value):
        if value is not None and (type(value) is not int or value != SCHEMA_VERSION):
            raise ValueError('legacy schema_version must be integer 1')
        return value


def catalog_record(raw):
    return all(key in raw for key in ('document_id', 'document_path', 'metadata_created'))


def version_error(owner, field, message):
    return ValueError(f'{owner}: $.{field}: {message}' if owner is not None else message)


def _field_error(exc, clean):
    errors = exc.errors(include_input=False, include_url=False, include_context=False)
    error = errors[0]
    loc = error['loc']
    if loc[:1] == ('author',):
        # Pydantic adds a synthetic path component for each union branch.
        if isinstance(clean.get('author'), list):
            index = next((e['loc'][-1] for e in errors
                          if e['loc'][:1] == ('author',) and isinstance(e['loc'][-1], int)), None)
            if index is not None:
                return f'$.author.{index}: expected a string'
        return '$.author: expected a string or list of strings'
    field = ascii('.'.join(map(str, loc)))[1:-1][:240]
    expected = {
        'frontmatter_schema_version': 'expected integer 1',
        'schema_version': 'expected integer 1',
        'document_id': 'expected a UUID',
        'document_path': 'expected a normalized library-relative path',
        **dict.fromkeys(('added', 'created', 'updated', 'metadata_created'), 'expected a YYYY-MM-DD calendar date'),
    }
    reason = 'required field missing' if error['type'] == 'missing' else expected.get(field, error['type'])
    return f'$.{field}: {reason}'


def validate_record(raw, profile='document', *, allow_legacy=False, owner=None):
    """One field validator for document, curated note, and catalog envelope data."""
    clean = _json_value(raw, owner=owner)
    legacy = not any(key in clean for key in ('frontmatter_schema_version', 'document_revision'))
    if legacy and profile == 'envelope' and (type(clean.get('schema_version')) is not int or clean.get('schema_version') != 1):
        raise version_error(owner, 'schema_version', 'Missing or unsupported legacy schema_version')
    if legacy and not allow_legacy:
        raise version_error(owner, 'frontmatter_schema_version', 'Missing frontmatter_schema_version and document_revision')
    if legacy:
        clean.update(frontmatter_schema_version=SCHEMA_VERSION, document_revision=1)
    model = {'document': DocumentMetadata, 'catalog': CatalogMetadata,
             'envelope': CatalogEnvelope}[profile]
    try:
        result = model.model_validate(clean).model_dump(exclude_unset=True)
    except ValidationError as exc:
        if owner is None:
            raise
        raise ValueError(f'{owner}: {_field_error(exc, clean)}') from None
    if legacy:
        result.pop('frontmatter_schema_version', None)
        result.pop('document_revision', None)
    return result


def schema(profile='document'):
    model = {'catalog': CatalogMetadata, 'envelope': CatalogEnvelope}.get(profile, DocumentMetadata)
    return model.model_json_schema()


@dataclass
class MetadataResult:
    metadata: dict = field(default_factory=dict)
    status: str = 'absent'
    profile: str = 'source'
    diagnostics: list[dict] = field(default_factory=list)

    def public(self):
        return {'metadata': self.metadata, 'metadata_status': self.status,
                'metadata_profile': self.profile, 'metadata_diagnostics': self.diagnostics}


class UniqueLoader(yaml.SafeLoader):
    """Reject duplicate keys instead of silently accepting the last value."""

    def construct_object(self, node, deep=False):
        try:
            return super().construct_object(node, deep=deep)
        except (ValueError, OverflowError) as exc:
            if node.tag != 'tag:yaml.org,2002:timestamp':
                raise
            raise yaml.constructor.ConstructorError(
                None, None, 'Invalid timestamp', node.start_mark) from exc

    def compose_node(self, parent, index):
        if self.check_event(yaml.AliasEvent):
            raise ValueError('YAML aliases are not supported')
        return super().compose_node(parent, index)

    def construct_mapping(self, node, deep=False):
        if any(key.tag == 'tag:yaml.org,2002:merge' for key, _ in node.value):
            raise ValueError('YAML merge keys are not supported')
        result = {}
        for key_node, value_node in node.value:
            key = self.construct_object(key_node, deep=deep)
            if not isinstance(key, str):
                raise ValueError('metadata property names must be strings')
            if key in result:
                raise ValueError(f'duplicate metadata property: {key}')
            result[key] = self.construct_object(value_node, deep=deep)
        return result


def _json_value(value, active=None, budget=None, depth=0, *, owner=None, path='$'):
    def invalid(reason):
        if owner is None:
            return ValueError(reason)
        return ValueError(f'{owner}: {ascii(path)[1:-1][:240]}: {reason}')

    active = set() if active is None else active
    budget = [10_000] if budget is None else budget
    budget[0] -= 1
    if budget[0] < 0 or depth > 20:
        raise invalid('metadata exceeds the supported depth or value count')
    if value is None or type(value) in (str, bool, int):
        return value
    if type(value) is float:
        if not math.isfinite(value):
            raise invalid('metadata numbers must be finite')
        return value
    if type(value) in (date, datetime):
        return value.isoformat()
    if isinstance(value, (dict, list)):
        if id(value) in active:
            raise invalid('cyclic YAML values are not supported')
        active.add(id(value))
        try:
            if isinstance(value, list):
                return [_json_value(v, active, budget, depth + 1, owner=owner, path=f'{path}.{i}')
                        for i, v in enumerate(value)]
            if not all(isinstance(k, str) for k in value):
                raise invalid('metadata property names must be strings')
            return {k: _json_value(v, active, budget, depth + 1, owner=owner, path=f'{path}.{k}')
                    for k, v in value.items()}
        finally:
            active.remove(id(value))
    raise invalid(f'unsupported YAML value type: {type(value).__name__}')


def _style_diagnostics(node: yaml.Node | None) -> list[dict[str, str]]:
    """Explicit v1 authoring uses block collections and plain property names."""
    findings, seen = [], set()

    def walk(item, path='$'):
        if id(item) in seen:
            return
        seen.add(id(item))
        if isinstance(item, yaml.MappingNode):
            if item.flow_style and item.value:
                findings.append({'field': path, 'code': 'yaml_style',
                                 'message': 'Use block mappings and plain property names.'})
            for key, value in item.value:
                # The emitter must quote strings like "yes" to prevent scalar coercion.
                if key.style is not None and yaml.compose(yaml.safe_dump(key.value)).style is None:
                    findings.append({'field': path, 'code': 'yaml_style',
                                     'message': 'Omit unnecessary quotes around property names.'})
                walk(value, path + '.' + key.value)
        elif isinstance(item, yaml.SequenceNode):
            if item.flow_style and item.value:
                findings.append({'field': path, 'code': 'yaml_style',
                                 'message': 'Use block lists; empty lists may use [].'})
            for index, value in enumerate(item.value):
                walk(value, path + '.' + str(index))
    walk(node)
    return findings


def catalog_header_error(owner, exc):
    """Only report known reasons or a parser location, never a YAML snippet."""
    cause = exc.__cause__
    mark = getattr(cause, 'problem_mark', None)
    detail = ''
    if mark is not None:
        detail = f' at line {mark.line + 2}, column {mark.column + 1}'
    elif exc.code == 'invalid_frontmatter':
        detail = ' (closing delimiter missing within 16 KiB)'
    elif isinstance(cause, ValueError):
        for reason in ('duplicate metadata property', 'YAML aliases', 'YAML merge keys',
                       'metadata property names must be strings', 'frontmatter must be a mapping'):
            if str(cause).startswith(reason):
                detail = f' ({reason})'
                break
    return ValueError(f'{owner}: {exc.code}{detail}')


class FrontmatterError(ValueError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


class SourceDateLoader(UniqueLoader):
    """Keep timestamp scalars lexical for source projection; retain safe YAML rules."""

    yaml_constructors = {
        **UniqueLoader.yaml_constructors,
        'tag:yaml.org,2002:timestamp': yaml.SafeLoader.construct_scalar,
    }


@dataclass(frozen=True, slots=True)
class _ParsedFrontmatter:
    body: bytes
    raw: dict[str, object] | None = None
    header: str = ''
    node: yaml.Node | None = None


def _parse_frontmatter(data: bytes, *, preserve_date_scalars: bool = False) -> _ParsedFrontmatter:
    """Keep the composed node for style checks alongside its constructed values."""
    offset = 3 if data.startswith(b'\xef\xbb\xbf') else 0
    payload = data[offset:]
    opening = re.match(rb'\A---\r?\n', payload)
    if opening is None:
        return _ParsedFrontmatter(data)
    bounded = payload[:MAX_HEADER]
    closing = re.search(rb'(?m)^---\r?(?:\n|$)', bounded[opening.end():])
    if closing is not None:
        end = opening.end() + closing.end()
        if end == len(bounded) and len(payload) > len(bounded) and not closing.group().endswith(b'\n'):
            closing = None
    if closing is None:
        raise FrontmatterError('invalid_frontmatter', 'Closing delimiter absent within 16 KiB.')
    try:
        header = bounded[opening.end():opening.end() + closing.start()].decode('utf-8')
    except UnicodeDecodeError as exc:
        raise FrontmatterError('invalid_encoding', 'Frontmatter must use valid UTF-8 bytes.') from exc
    try:
        loader = SourceDateLoader(header) if preserve_date_scalars else UniqueLoader(header)
        try:
            node = loader.get_single_node()
            raw = loader.construct_document(node) if node is not None else None
        finally:
            loader.dispose()
        if not isinstance(raw, dict):
            raise ValueError('frontmatter must be a mapping')
    except (yaml.YAMLError, ValueError, RecursionError) as exc:
        raise FrontmatterError('invalid_yaml', str(exc)) from exc
    return _ParsedFrontmatter(payload[end:], raw, header, node)


def decode_frontmatter(data, *, preserve_date_scalars=False):
    """Read a bounded UTF-8 header once; keep body bytes and source values intact."""
    parsed = _parse_frontmatter(data, preserve_date_scalars=preserve_date_scalars)
    return parsed.raw, parsed.body, parsed.header


def source_frontmatter(data, *, preserve_date_scalars=False, owner=None):
    """Decode safe source YAML; optionally retain date text for catalog projection."""
    raw, body, _ = decode_frontmatter(data, preserve_date_scalars=preserve_date_scalars)
    return ({}, body) if raw is None else (_json_value(raw, owner=owner), body)


class AuthoringStyleError(ValueError):
    """A rewrite would normalize noncanonical YAML formatting."""


def frontmatter(data, *, owner=None, check_style=True):
    """Shared strict codec for callers that require a complete valid header."""
    parsed = _parse_frontmatter(data)
    if parsed.raw is None:
        return {}, parsed.body
    clean = _json_value(parsed.raw, owner=owner)
    explicit = any(key in clean for key in ('frontmatter_schema_version', 'document_revision'))
    if explicit and check_style:
        issues = _style_diagnostics(parsed.node)
        if issues:
            issue = issues[0]
            if owner is not None:
                field = ascii(issue['field'])[1:-1][:240]
                raise AuthoringStyleError(f"{owner}: {field}: {issue['message']}")
            raise AuthoringStyleError(issue['message'])
    if explicit:
        validate_record(clean, 'envelope' if catalog_record(clean) else 'document', owner=owner)
    return clean, parsed.body


def parse_metadata(data: bytes, *, catalog=False, profile='auto') -> MetadataResult:
    """Diagnostics never discard source text; legacy versions remain source-absent."""
    result = MetadataResult(profile='catalog' if catalog or profile == 'catalog' else 'source')
    try:
        parsed = _parse_frontmatter(data)
    except FrontmatterError as exc:
        result.status = 'invalid'
        result.diagnostics.append({'field': '$', 'code': exc.code, 'message': str(exc)})
        return result
    raw = parsed.raw
    if raw is None:
        if catalog or profile in {'catalog', 'document', 'envelope'}:
            result.status = 'invalid'
            result.diagnostics.append({'field': '$', 'code': 'missing_frontmatter',
                                       'message': 'Required frontmatter is absent.'})
        return result
    versioned = 'frontmatter_schema_version' in raw or 'document_revision' in raw
    envelope = profile == 'envelope' or catalog_record(raw)
    curated = not envelope and (catalog or profile == 'catalog' or (profile == 'auto' and
               'added' in raw and isinstance(raw.get('type'), str) and raw['type'] in CATALOG_TYPES))
    constrained = versioned or curated or envelope or profile == 'document'
    result.profile = 'envelope' if envelope else ('catalog' if curated else ('document' if constrained else 'source'))
    clean = {}
    budget = [10_000]
    for key, value in raw.items():
        try:
            clean[key] = _json_value(value, budget=budget)
        except ValueError as exc:
            result.diagnostics.append({'field': key, 'code': 'invalid_value', 'message': str(exc)})
    if not constrained:
        result.metadata = clean
        result.status = 'source' if not result.diagnostics else 'invalid'
        return result
    if versioned:
        result.diagnostics.extend(_style_diagnostics(parsed.node))
    legacy = not versioned
    try:
        validated = validate_record(clean, result.profile, allow_legacy=True)
        if result.diagnostics:
            result.status = 'invalid'
            return result
        result.metadata = validated
        result.status = 'legacy' if legacy else 'valid'
        if legacy:
            result.diagnostics.append({'field': '$', 'code': 'legacy_metadata',
                'message': 'Validated with v1 rules; the source declares no canonical schema version or document revision.'})
    except (ValidationError, ValueError) as exc:
        result.status = 'invalid'
        if isinstance(exc, ValidationError):
            result.diagnostics.extend({'field': '.'.join(map(str, e['loc'])), 'code': e['type'],
                                       'message': e['msg']} for e in exc.errors())
        else:
            result.diagnostics.append({'field': '$', 'code': 'invalid_value', 'message': str(exc)})
    return result


def is_catalog(root: Path, relative: str) -> bool:
    """A delivery wrapper is a catalog; arbitrary originals are not wrappers."""
    path = root / relative
    receipt = path.parent / 'receipt.json'
    if path.name != 'index.md' or receipt.is_symlink() or not receipt.is_file():
        return False
    try:
        with receipt.open('rb') as stream:
            data = stream.read(128 * 1024 + 1)
        if len(data) > 128 * 1024:
            return False
        value = json.loads(data)
        return isinstance(value, dict) and value.get('reader_receipt') == 1
    except (OSError, ValueError):
        return False


def inspect_metadata(root: Path, relative: str, data: bytes) -> MetadataResult:
    if Path(relative).suffix.lower() != '.md':
        return MetadataResult()
    return parse_metadata(data, catalog=is_catalog(root, relative))


def validate_paths(root: Path, paths=(), *, allow_legacy=False, profile='auto') -> dict:
    """Read-only validation. Explicit paths remain confined to library/."""
    from .search import source_bytes
    selected = list(paths) or sorted(str(p.relative_to(root)) for p in
                                   (root / 'library').rglob('*')
                                   if p.is_file() and p.suffix.lower() == '.md' and not p.is_symlink() and not os_junk(p.name))
    entries = []
    for relative in selected:
        try:
            data = source_bytes(root, relative)
            result = parse_metadata(data, catalog=is_catalog(root, relative), profile=profile)
            valid = result.status not in {'invalid', 'legacy'} or (allow_legacy and result.status == 'legacy')
            entries.append({'path': relative, 'valid': valid, **result.public()})
        except (ValueError, OSError) as exc:
            entries.append({'path': relative, 'valid': False,
                            'metadata_diagnostics': [{'field': '$', 'code': 'unreadable', 'message': str(exc)}]})
    return {'valid': all(e['valid'] for e in entries), 'examined': len(entries),
            'invalid': sum(not e['valid'] for e in entries), 'documents': entries}


NEUTRAL_LIBRARIAN = 'Reader'


# Role labels written into catalogs before the librarian name became vault configuration (#139).
# Matched as a prefix so suffixed forms such as `... (curator)` stay recognised.
LEGACY_INTAKE_ROLES = ('Reader librarian', 'Reader intake')


def is_intake_role(name: str, librarian: str | None = None) -> bool:
    """True when an author label names the vault's librarian or the intake automation rather than a source writer.

    Recognised: the exact neutral name, the legacy role labels (prefix), and the configured librarian
    name (exact, or followed by a space or parenthesis; choose a distinctive name)."""
    configured = (librarian or '').strip()
    if configured != NEUTRAL_LIBRARIAN and configured and name.startswith((configured + ' ', configured + '(')):
        return True
    return name in {NEUTRAL_LIBRARIAN, configured} - {''} or name.startswith(LEGACY_INTAKE_ROLES)


_BYLINE_PLACEHOLDERS = {
    'unknown', 'unspecified', 'unspecified author', 'anonymous', 'anon',
    'none', 'n/a', 'na', 'tbd', 'todo', 'author', 'authors', 'your name',
    'someone', 'self', 'me', 'hand', 'a human',
}
_BYLINE_LOWER_STOPWORDS = {
    'a', 'an', 'the', 'this', 'that', 'these', 'those', 'my', 'our', 'your',
    'his', 'her', 'their', 'some', 'many', 'several', 'most', 'all', 'no', 'any',
    'default', 'design', 'contrast', 'comparison', 'extension', 'inspection',
    'definition', 'convention', 'way', 'now', 'then', 'chance', 'mistake',
    'accident', 'example', 'examples', 'far', 'hand', 'scripts', 'automation',
    'humans', 'machines', 'anyone', 'everyone', 'everybody',
}
_BARE_BY_PROSE_WORDS = {
    'is', 'are', 'was', 'were', 'be', 'been', 'being', 'have', 'has', 'had',
    'can', 'will', 'shall', 'should', 'could', 'would', 'may', 'might', 'must',
    'do', 'does', 'did', 'make', 'makes', 'made', 'use', 'uses', 'used', 'using',
    'check', 'checks', 'checking', 'checked', 'run', 'runs', 'running',
    'we', 'they', 'you', 'it', 'that', 'this', 'these', 'those',
}
_MONTH_OR_DAY = (
    r'(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|'
    r'Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?|'
    r'Mon(?:day)?|Tue(?:sday)?|Wed(?:nesday)?|Thu(?:rsday)?|Fri(?:day)?|Sat(?:urday)?|Sun(?:day)?)'
)
_TRAILING_ABBREVS = re.compile(r'(?:\b(?:[A-Za-z]|Jr|Sr|Dr|Mr|Ms|Mrs|Prof|Inc|Ltd|St)|\.\.)\.$')


def _strip_outer_emphasis(text):
    """Unwrap balanced Markdown emphasis/quotes and report whether the span was emphasized."""
    s = text.strip()
    emphasized = False
    while len(s) >= 2:
        for fence in ('**', '__', '*', '_', '`', '"', "'"):
            if s.startswith(fence) and s.endswith(fence) and len(s) > 2 * len(fence):
                inner = s[len(fence):-len(fence)].strip()
                if fence not in inner or (len(fence) == 1 and fence in ('*', '_') and inner.count(fence) % 2 == 0):
                    if fence in ('**', '__', '*', '_'):
                        emphasized = True
                    s = inner
                    break
        else:
            break
    return s, emphasized


def _clean_byline_candidate(raw, *, bare_by=False, librarian=None):
    s = re.sub(r'\[([^\]\r\n]+)\]\([^)\r\n]+\)', r'\1', raw).strip()
    s, _ = _strip_outer_emphasis(s)
    if bare_by:
        pre_delim = re.split(r'\s+(?:\||·|—|--)\s+', s, maxsplit=1)[0]
        if ',' in pre_delim:
            return None
    s = re.split(r'\s+(?:\||·|—|--)\s+', s, maxsplit=1)[0].strip()
    s = re.sub(rf'\s+-\s+(?:\d{{4}}\b|{_MONTH_OR_DAY}\b).*$', '', s, flags=re.IGNORECASE).strip()
    s = re.sub(
        rf'\s+(?:on|dated)\s+(?:\d{{4}}(?:-\d{{2}}(?:-\d{{2}})?)?|{_MONTH_OR_DAY}\b|\d{{1,2}}/\d{{1,2}}).*$',
        '', s, flags=re.IGNORECASE).strip()
    s = re.sub(rf',\s+(?:\d{{4}}\b|{_MONTH_OR_DAY}\b).*$', '', s, flags=re.IGNORECASE).strip()
    s = re.sub(rf'\s*\((?:\d{{4}}[^)]*|{_MONTH_OR_DAY}\b[^)]*)\)\s*$', '', s, flags=re.IGNORECASE).strip()
    s, _ = _strip_outer_emphasis(s)
    s = re.sub(r'\s+', ' ', s).strip()
    if s.endswith('.') and not _TRAILING_ABBREVS.search(s):
        s = s[:-1].rstrip()
    if not (2 <= len(s) <= 120) or any(ch in s for ch in '\r\n\t[]<>;!?#={}`|'):
        return None
    if s[0] in ',:-' or s[-1] in ',:-':
        return None
    if '@' not in s and re.search(r'\.\s+[a-z]', s):
        return None
    words = s.split()
    if not (1 <= len(words) <= 8):
        return None
    first = words[0].rstrip('.,').casefold()
    if s.casefold() in _BYLINE_PLACEHOLDERS or first in _BYLINE_PLACEHOLDERS or is_intake_role(s, librarian):
        return None
    if words[0].islower() and first in _BYLINE_LOWER_STOPWORDS and '@' not in s:
        return None
    if bare_by:
        if words[0][0].isdigit() or first in _BYLINE_LOWER_STOPWORDS:
            return None
        if words[0].islower() and '@' not in s:
            return None
        if len(words) == 1 and '@' not in s:
            return None
        if '@' not in s:
            capitalized = sum(1 for w in words if w[0].isupper())
            if capitalized < 2 or any(
                    w.rstrip('.,').casefold() in _BARE_BY_PROSE_WORDS
                    and not (w[0].isupper() and w.rstrip('.,').casefold() in {'will', 'may'})
                    for w in words):
                return None
    return s


def _match_byline_line(line, librarian=None):
    inner = re.sub(r'^\s*(?:>\s*)+', '', line).strip()
    if re.match(r'^[-*+]\s+', inner):
        inner = re.sub(r'^[-*+]\s+', '', inner).strip()
    unwrapped, emphasized = _strip_outer_emphasis(inner)
    for pattern, bare in (
        (r'^(?:(?:\*\*|__)?(?:written\s+by|authored\s+by|authors?)\s*:(?:\*\*|__)?|(?:\*\*|__)(?:written\s+by|authored\s+by|authors?)(?:\*\*|__)\s*:)\s*(.+)$', False),
        (r'^(?:\*\*|__)?(?:written|authored)\s+by(?:\*\*|__)?\s+(.+)$', False),
        (r'^(?:\*\*|__)?by(?:\*\*|__)?\s+(.+)$', True),
    ):
        m = re.match(pattern, unwrapped, flags=re.IGNORECASE)
        if m:
            emph_prefix = bool(re.match(r'^(?:\*\*|__)', unwrapped))
            return _clean_byline_candidate(m.group(1), bare_by=bare and not (emphasized or emph_prefix), librarian=librarian)
    if emphasized and len(unwrapped) <= 140:
        m = re.match(r'^.{1,100}?,\s*(?:written|authored)\s+by\s+(.+)$', unwrapped, flags=re.IGNORECASE)
        if m:
            return _clean_byline_candidate(m.group(1), bare_by=False, librarian=librarian)
    if re.match(r'^(?:\*\*|__)?(?:(?:report\s+)?date|created|updated|project|status)(?:\*\*|__)?\s*:', unwrapped, flags=re.IGNORECASE):
        m = re.search(
            r'(?:[.|·;])\s*(?:\*\*|__)?(?:authors?|written\s+by|authored\s+by)(?:\*\*|__)?\s*:\s*(.+?)(?=\.\s+[A-Za-z][A-Za-z ]{0,24}:|[|·;\r\n]|$)',
            unwrapped, flags=re.IGNORECASE)
        if m:
            return _clean_byline_candidate(m.group(1), bare_by=False, librarian=librarian)
    return None


def opening_byline(data: bytes | str, librarian: str | None = None) -> str | None:
    """Extract an explicit author from the opening header block when headers omit it.

    A byline naming the vault's librarian (`librarian`, see `is_intake_role`) is not a source author."""
    text = bytes(data[:4096]).decode('utf-8', 'replace') if isinstance(data, (bytes, bytearray)) else data[:4096]
    non_empty = 0
    unformatted_lines = 0
    in_comment = False
    for raw_line in text.splitlines()[:40]:
        s = raw_line.strip()
        if in_comment:
            if '-->' in s:
                in_comment = False
            continue
        if not s:
            continue
        if s.startswith('<!--'):
            if '-->' not in s:
                in_comment = True
            continue
        if s.startswith(('```', '~~~')):
            break
        if re.fullmatch(r'[-*_]{3,}|={3,}', s):
            if unformatted_lines > 1:
                break
            continue
        non_empty += 1
        if non_empty > 12:
            break
        if found := _match_byline_line(s, librarian):
            return found
        if s.startswith('#'):
            if re.match(r'^#{2,}\s', s) and non_empty > 2:
                break
            continue
        if s.startswith(('![', '[!')):
            continue
        if re.match(r'^(?:>\s*|[-*+]\s+)?(?:\*\*|__)?[A-Za-z][A-Za-z0-9 _/-]{1,24}:(?:\*\*|__)?\s+\S', s):
            continue
        _, emphasized = _strip_outer_emphasis(s)
        if emphasized and len(s) <= 120:
            continue
        unformatted_lines += 1
        if unformatted_lines >= 2 or len(s) >= 100 or s.endswith(('.', '!', '?', ':')):
            break
    return None
