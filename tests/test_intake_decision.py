"""Tests for deterministic inbox classification and minimal-choice LLM fallback."""
import json
from pathlib import Path
from uuid import uuid4

import pytest

from reader_mcp import intake, intake_decision, model_chain
from reader_mcp.portable_links import digest
from test_intake import vault  # noqa: F401


def _write_receipt_bundle(vault: Path, name: str, filename: str, content: str, provenance: dict[str, str]) -> dict:
    bundle = vault / 'inbox' / name
    bundle.mkdir(parents=True, exist_ok=True)
    doc = bundle / filename
    doc.write_text(content, encoding='utf-8')
    raw = doc.read_bytes()
    receipt = {
        'reader_receipt': 1,
        'id': name,
        'document': filename,
        'provenance': provenance,
        'files': [{'path': filename, 'bytes': len(raw), 'sha256': digest(raw)}],
    }
    (bundle / 'receipt.json').write_text(json.dumps(receipt), encoding='utf-8')
    return intake.snapshot(vault, f'inbox/{name}')


def test_deterministic_filing_skips_llm_when_project_matches_existing_collection(
    vault: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    (vault / 'library/bijou').mkdir(parents=True, exist_ok=True)
    (vault / 'indexes/settings.json').parent.mkdir(parents=True, exist_ok=True)
    (vault / 'indexes/settings.json').write_text(json.dumps({'projects': [{'name': 'Bijou'}]}), encoding='utf-8')
    bundle_id = str(uuid4())
    entry = _write_receipt_bundle(
        vault,
        bundle_id,
        'beef-no-milestone.md',
        '---\ntitle: Beef on milestone grouping\nsummary: The DAG viewer groups by an empty field.\n---\n\nBody text.\n',
        {'author': 'Auto', 'project': 'bijou'},
    )
    monkeypatch.setattr(intake, 'model_call', lambda *_args, **_kwargs: pytest.fail('LLM must not be called'))

    decision = intake.classify(vault, vault / '.reader/inbox-runner', entry, 'unused')

    assert decision['disposition'] == 'file'
    assert decision['collection'] == 'bijou'
    assert decision['project'] == 'Bijou'
    assert decision['author'] == 'Auto'
    assert decision['title'] == 'Beef on milestone grouping'
    assert decision['slug'] == 'beef-on-milestone-grouping'
    assert decision['summary'] == 'The DAG viewer groups by an empty field.'
    assert intake.validate_decision(decision, entry) == decision


def test_unknown_collection_asks_llm_only_to_choose_from_enum_options(
    vault: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    (vault / 'library/bijou').mkdir(parents=True, exist_ok=True)
    (vault / 'library/briefings').mkdir(parents=True, exist_ok=True)
    (vault / 'indexes/settings.json').parent.mkdir(parents=True, exist_ok=True)
    (vault / 'indexes/settings.json').write_text(json.dumps({'projects': [{'name': 'Taskalisk'}]}), encoding='utf-8')
    bundle_id = str(uuid4())
    entry = _write_receipt_bundle(
        vault,
        bundle_id,
        'reflection.md',
        '---\ntitle: Reflection on Taskalisk\nsummary: Session record and live state.\nauthors: [GROK B]\n---\n\nDetails.\n',
        {'author': 'GROK B', 'project': 'taskalisk'},
    )
    captured: dict[str, object] = {}

    class StubChain:
        def decide(self, prompt: str, schema: dict[str, object], validate: object, work: Path, role: str | None = None, only: object = None):
            captured['schema'] = schema
            captured['prompt'] = prompt
            raw = {'choice': 'taskalisk', 'reason': ''}
            return validate(raw), 'local'

    monkeypatch.setattr(intake, 'model_chain_for', lambda *_args, **_kwargs: StubChain())

    decision = intake.classify(vault, vault / '.reader/inbox-runner', entry, 'unused')

    schema = captured['schema']
    assert isinstance(schema, dict)
    assert set(schema['properties']) == {'choice', 'reason'}
    assert schema['properties']['choice']['enum'] == ['bijou', 'briefings', 'taskalisk', 'defer']
    assert decision['disposition'] == 'file'
    assert decision['collection'] == 'taskalisk'
    assert decision['project'] == 'Taskalisk'
    assert decision['author'] == 'GROK B'
    assert decision['title'] == 'Reflection on Taskalisk'
    assert decision['slug'] == 'reflection-on-taskalisk'


def test_choice_schema_rejects_unlisted_collection_and_defer_without_reason(vault: Path) -> None:
    (vault / 'inbox/note.md').write_text('# Note\n\nSome content.\n', encoding='utf-8')
    entry = intake.snapshot(vault, 'inbox/note.md')
    fields = {'title': 'Note', 'slug': 'note', 'author': '', 'project': '', 'summary': 'Some content.', 'collection': ''}

    with pytest.raises(ValueError):
        intake_decision.assemble_choice_decision(entry, fields, {'choice': 'not-an-option', 'reason': ''}, ['briefings'])

    with pytest.raises(ValueError):
        intake_decision.assemble_choice_decision(entry, fields, {'choice': 'defer', 'reason': '   '}, ['briefings'])


def test_unstructured_markdown_extracts_heading_title_and_prose_summary(vault: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (vault / 'library/notes').mkdir(parents=True, exist_ok=True)
    (vault / 'inbox/raw.md').write_text('# Quick Observation\n\nFirst paragraph explains the finding clearly.\n\nSecond paragraph.\n', encoding='utf-8')
    entry = intake.snapshot(vault, 'inbox/raw.md')

    class StubChain:
        def decide(self, prompt: str, schema: dict[str, object], validate: object, work: Path, role: str | None = None, only: object = None):
            return validate({'choice': 'notes', 'reason': ''}), 'local'

    monkeypatch.setattr(intake, 'model_chain_for', lambda *_args, **_kwargs: StubChain())

    decision = intake.classify(vault, vault / '.reader/inbox-runner', entry, 'unused')

    assert decision['title'] == 'Quick Observation'
    assert decision['slug'] == 'quick-observation'
    assert decision['summary'] == 'First paragraph explains the finding clearly.'
    assert decision['collection'] == 'notes'


def test_binary_only_arrival_without_readable_text_calls_model(vault: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (vault / 'library/art').mkdir(parents=True, exist_ok=True)
    (vault / 'inbox/picture.png').write_bytes(b'\x89PNG\r\n\x1a\n')
    entry = intake.snapshot(vault, 'inbox/picture.png')
    called = []

    def fake_model(_root: Path, _runtime: Path, selected: dict, _codex: object, _context: dict) -> dict:
        called.append(selected['source'])
        return {
            'source': selected['source'],
            'snapshot_sha256': selected['snapshot_sha256'],
            'disposition': 'defer',
            'collection': '',
            'slug': '',
            'title': '',
            'author': '',
            'project': '',
            'summary': '',
            'reason': 'Binary image requires manual description.',
        }

    monkeypatch.setattr(intake, 'model_call', fake_model)
    decision = intake.classify(vault, vault / '.reader/inbox-runner', entry, 'unused')

    assert called == ['inbox/picture.png']
    assert decision['disposition'] == 'defer'


def test_pdf_source_metadata_author_is_preserved_when_provenance_missing(vault: Path) -> None:
    (vault / 'inbox/paper.pdf').write_bytes(b'%PDF-1.4\n')
    entry = intake.snapshot(vault, 'inbox/paper.pdf')
    context = {
        'source': 'inbox/paper.pdf',
        'snapshot_sha256': entry['snapshot_sha256'],
        'files': entry['files'],
        'existing_collections': ['research'],
        'existing_projects': [],
        'reading': [{
            'path': 'paper.pdf',
            'excerpt': 'Readable extracted text from the paper.',
            'source_metadata': {'title': 'Paper Title', 'author': 'Ada Lovelace'},
        }],
    }
    fields, _, _ = intake._resolve_arrival_fields(vault, entry, context)
    assert fields['author'] == 'Ada Lovelace'


def test_non_slug_frontmatter_collection_does_not_take_deterministic_path(vault: Path) -> None:
    (vault / 'library/Research Notes').mkdir(parents=True, exist_ok=True)
    (vault / 'inbox/note.md').write_text(
        '---\ntitle: Field Note\nsummary: Useful summary.\ncollection: Research Notes\n---\n\nBody.\n',
        encoding='utf-8',
    )
    entry = intake.snapshot(vault, 'inbox/note.md')
    context = intake.model_context(vault, entry)
    fields, decision, _ = intake._resolve_arrival_fields(vault, entry, context)
    assert fields['collection'] == ''
    assert decision is None


def test_multi_author_list_is_left_blank_in_decision_for_list_preserving_fallback(vault: Path) -> None:
    (vault / 'library/notes').mkdir(parents=True, exist_ok=True)
    (vault / 'inbox/coauthored.md').write_text(
        '---\ntitle: Joint Paper\nsummary: Two authors.\nauthor: [Ada Lovelace, Grace Hopper]\ncollection: notes\n---\n\nBody.\n',
        encoding='utf-8',
    )
    entry = intake.snapshot(vault, 'inbox/coauthored.md')
    context = intake.model_context(vault, entry)
    fields, decision, _ = intake._resolve_arrival_fields(vault, entry, context)
    assert fields['author'] == ''
    assert decision is not None
    assert decision['author'] == ''
    assert intake.fallback_author(entry, vault / 'inbox/coauthored.md') == ['Ada Lovelace', 'Grace Hopper']


def test_single_element_project_list_is_preserved_and_multi_project_list_stays_empty() -> None:
    assert intake_decision.canonical_project(['bijou'], ['Bijou']) == 'Bijou'
    assert intake_decision.canonical_project(['bijou', 'reader'], ['Bijou', 'Reader']) == ''


def test_inventoried_pdf_missing_from_reading_blocks_zero_model_filing(vault: Path) -> None:
    (vault / 'library/notes').mkdir(parents=True, exist_ok=True)
    (vault / 'inbox/mixed').mkdir(parents=True, exist_ok=True)
    (vault / 'inbox/mixed/note.md').write_text(
        '---\ntitle: Mixed Bundle\nsummary: Has an omitted PDF.\ncollection: notes\n---\n\nBody.\n',
        encoding='utf-8',
    )
    (vault / 'inbox/mixed/scan.pdf').write_bytes(b'%PDF-1.4\n')
    entry = intake.snapshot(vault, 'inbox/mixed')
    context = {
        'source': 'inbox/mixed',
        'snapshot_sha256': entry['snapshot_sha256'],
        'files': entry['files'],
        'existing_collections': ['notes'],
        'existing_projects': [],
        'reading': [{'path': 'note.md', 'excerpt': 'Readable markdown text.'}],
    }
    _, decision, _ = intake._resolve_arrival_fields(vault, entry, context)
    assert decision is None


def test_choice_assembler_rejects_full_decision_payload(vault: Path) -> None:
    (vault / 'inbox/note.md').write_text('# Note\n\nSome content.\n', encoding='utf-8')
    entry = intake.snapshot(vault, 'inbox/note.md')
    fields = {'title': 'Note', 'slug': 'note', 'author': '', 'project': '', 'summary': 'Some content.', 'collection': ''}
    forged = {
        'source': entry['source'],
        'snapshot_sha256': entry['snapshot_sha256'],
        'disposition': 'file',
        'collection': 'other',
        'slug': 'forged',
        'title': 'Forged Title',
        'author': 'Someone Else',
        'project': '',
        'summary': 'Forged summary.',
        'reason': '',
    }
    with pytest.raises(ValueError, match='schema'):
        intake_decision.assemble_choice_decision(entry, fields, forged, ['notes'])
