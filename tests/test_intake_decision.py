"""Tests for deterministic inbox classification and minimal-choice LLM fallback."""
import json
from pathlib import Path
from uuid import uuid4

import pytest

from reader_mcp import intake, intake_decision, model_chain
from reader_mcp.portable_links import digest
from test_intake import vault  # noqa: F401


def _write_receipt_bundle(
    vault: Path, name: str, filename: str, content: str, provenance: dict[str, str], *, title: str = '',
) -> dict:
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
    if title:
        receipt['title'] = title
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
        def decide(self, prompt: str, schema: dict[str, object], validate: object, work: Path, role: str | None = None, only: object = None, *, task: str = 'filing', before_attempt=None):
            assert task == 'collection'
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
        def decide(self, prompt: str, schema: dict[str, object], validate: object, work: Path, role: str | None = None, only: object = None, *, task: str = 'filing', before_attempt=None):
            assert task == 'collection'
            return validate({'choice': 'notes', 'reason': ''}), 'local'

    monkeypatch.setattr(intake, 'model_chain_for', lambda *_args, **_kwargs: StubChain())

    decision = intake.classify(vault, vault / '.reader/inbox-runner', entry, 'unused')

    assert decision['title'] == 'Quick Observation'
    assert decision['slug'] == 'quick-observation'
    assert decision['summary'] == 'First paragraph explains the finding clearly.'
    assert decision['collection'] == 'notes'


@pytest.mark.parametrize(('filename', 'content'), [
    ('changes.diff', '--- old/item\n+++ new/item\n@@ -1 +1 @@\n-before\n+after\n'),
    ('inventory.json', '{"items": ["private example"]}\n'),
    ('procedure.zsh', '#!/bin/zsh\nexit 44\n'),
])
def test_receipted_text_artifact_uses_delivery_title_without_a_model(
    vault: Path, filename: str, content: str, monkeypatch: pytest.MonkeyPatch,
) -> None:
    (vault / 'library/example').mkdir()
    key = '00000000-0000-4000-8000-000000000123'
    entry = _write_receipt_bundle(vault, key, filename, content, {'project': 'Example'}, title='Review materials')
    monkeypatch.setattr(intake, 'model_call', lambda *_a, **_kw: pytest.fail('Unexpected model call'))

    decision = intake.classify(vault, vault / '.reader/inbox-runner', entry, 'unused')

    assert decision['disposition'] == 'file'
    assert decision['collection'] == 'example'
    assert decision['title'] == 'Review materials'
    assert decision['author'] == ''
    assert str(len(content.encode())) in decision['summary']
    assert content.strip() not in decision['summary']
    sample, = intake.model_context(vault, entry)['reading']
    assert sample['path'] == filename
    assert sample['excerpt'] == ''
    assert sample['complete'] is False
    assert intake.validate_decision(decision, entry) == decision


@pytest.mark.parametrize(('title', 'content'), [
    ('Review materials', ' \n'),
    ('Review materials', 'binary\x00data'),
    ('', '{"items": []}'),
])
def test_text_artifact_needs_readable_text_and_a_delivery_title(vault: Path, title: str, content: str) -> None:
    (vault / 'library/example').mkdir()
    entry = _write_receipt_bundle(
        vault, '00000000-0000-4000-8000-000000000124', 'data.json', content, {'project': 'Example'}, title=title,
    )
    context = intake.model_context(vault, entry)
    _, decision = intake_decision.resolve_deterministic(entry, context, {}, None, 'Example', 'data.json')
    assert decision is None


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


def test_bom_prefixed_frontmatter_is_stripped_before_extracting_summary() -> None:
    text = '\ufeff---\ntitle: BOM Note\ncollection: notes\nauthor: Ada\n---\n\nActual opening paragraph.\n'
    assert intake_decision.extract_summary({}, text, 'BOM Note') == 'Actual opening paragraph.'


def test_choice_prompt_includes_files_and_unread_pdfs() -> None:
    context = {
        'source': 'inbox/mixed',
        'snapshot_sha256': 'abc',
        'files': [{'path': 'note.md'}, {'path': 'scan.pdf'}],
        'reading': [{'path': 'note.md', 'excerpt': 'Readable text.'}],
        'reading_scope': 'Unlisted PDFs have not been read.',
    }
    fields = {'title': 'Mixed', 'slug': 'mixed', 'author': '', 'project': '', 'summary': 'Readable text.', 'collection': ''}
    prompt = intake_decision.choice_prompt(context, fields, ['notes'])
    payload = json.loads(prompt.rsplit('\n\n', 1)[1])
    assert payload['files'] == [{'path': 'note.md'}, {'path': 'scan.pdf'}]
    assert payload['unread_pdfs'] == ['scan.pdf']
    assert 'unread_pdfs' in prompt


def test_defer_collection_does_not_collide_with_defer_action(vault: Path) -> None:
    (vault / 'inbox/note.md').write_text('# Note\n\nSome content.\n', encoding='utf-8')
    entry = intake.snapshot(vault, 'inbox/note.md')
    fields = {'title': 'Note', 'slug': 'note', 'author': '', 'project': '', 'summary': 'Some content.', 'collection': ''}
    schema = intake_decision.choice_schema(['defer'])
    assert schema['properties']['choice']['enum'] == ['collection:defer', 'defer']
    filed = intake_decision.assemble_choice_decision(entry, fields, {'choice': 'collection:defer', 'reason': ''}, ['defer'])
    assert filed['disposition'] == 'file'
    assert filed['collection'] == 'defer'
    deferred = intake_decision.assemble_choice_decision(entry, fields, {'choice': 'defer', 'reason': 'Unreadable.'}, ['defer'])
    assert deferred['disposition'] == 'defer'
    assert deferred['reason'] == 'Unreadable.'


def test_configured_librarian_name_is_excluded_from_deterministic_author(vault: Path) -> None:
    (vault / 'indexes/settings.json').parent.mkdir(parents=True, exist_ok=True)
    (vault / 'indexes/settings.json').write_text(json.dumps({'navigation_author': 'Aurora Archivist'}), encoding='utf-8')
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
            'excerpt': 'Readable paper.',
            'source_metadata': {'title': 'Paper', 'author': 'Aurora Archivist'},
        }],
    }
    fields, _, _ = intake._resolve_arrival_fields(vault, entry, context)
    assert fields['author'] == ''


def test_primary_rel_prefers_markdown_extension_consistently() -> None:
    entry = {'files': [{'path': '00.bin'}, {'path': 'report.markdown'}]}
    assert intake._primary_rel(entry) == 'report.markdown'


def test_pdf_opening_byline_is_extracted_when_metadata_author_missing(vault: Path) -> None:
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
            'excerpt': 'Paper Title\n\nWritten by Ada Lovelace\n\nThis paper explores engines.\n',
            'source_metadata': {'title': 'Paper Title'},
        }],
    }
    fields, _, _ = intake._resolve_arrival_fields(vault, entry, context)
    assert fields['author'] == 'Ada Lovelace'


def test_extract_summary_skips_fenced_code_contents() -> None:
    text = '# Example\n\n```json\n{"debug": true}\n```\n\nActual explanatory paragraph.\n'
    assert intake_decision.extract_summary({}, text, 'Example') == 'Actual explanatory paragraph.'


def test_project_aliases_resolve_before_deriving_collection_options(vault: Path) -> None:
    (vault / 'library/reports').mkdir(parents=True, exist_ok=True)
    (vault / 'indexes/settings.json').parent.mkdir(parents=True, exist_ok=True)
    (vault / 'indexes/settings.json').write_text(json.dumps({
        'projects': [{'name': 'Widget'}],
        'project_aliases': {'team/widget': 'Widget'},
    }), encoding='utf-8')
    (vault / 'inbox/note.md').write_text(
        '---\ntitle: Widget Note\nsummary: Alias test.\nproject: team/widget\n---\n\nBody.\n',
        encoding='utf-8',
    )
    entry = intake.snapshot(vault, 'inbox/note.md')
    context = intake.model_context(vault, entry)
    fields, _, fm_coll = intake._resolve_arrival_fields(vault, entry, context)
    assert fields['project'] == 'Widget'
    options = intake_decision.collection_options(context['existing_collections'], fields['project'], fm_coll)
    assert 'widget' in options


def test_truncated_frontmatter_is_not_treated_as_prose_summary() -> None:
    text = '---\ntitle: Synthetic Note\ncollection: notes\nextra: ' + ('x' * 16000)
    assert intake_decision.extract_summary({'title': 'Synthetic Note'}, text, 'Synthetic Note') == 'Synthetic Note'


def test_markdown_ast_handles_nested_fences_indented_code_and_inline_markup() -> None:
    text = (
        'Nested Fence Title\n'
        '==================\n\n'
        '````markdown\n'
        '```json\n'
        '{"debug": true}\n'
        '```\n'
        '````\n\n'
        '    indented_code()\n\n'
        'See the [Reader docs](https://example.com) for **AST** `parsing` details.\n'
    )
    assert intake_decision.extract_title({}, text, {}, 'doc.md') == 'Nested Fence Title'
    assert intake_decision.extract_summary({}, text, 'Nested Fence Title') == 'See the Reader docs for AST parsing details.'


def test_missing_primary_reading_does_not_substitute_attachment(vault: Path) -> None:
    (vault / 'library/notes').mkdir(parents=True, exist_ok=True)
    (vault / 'inbox/mixed').mkdir(parents=True, exist_ok=True)
    (vault / 'inbox/mixed/a-attachment.pdf').write_bytes(b'%PDF-1.4\n')
    (vault / 'inbox/mixed/note.md').write_text(
        '---\ntitle: Primary Note\ncollection: notes\n---\n\nPrimary body.\n',
        encoding='utf-8',
    )
    entry = intake.snapshot(vault, 'inbox/mixed')
    context = {
        'source': 'inbox/mixed',
        'snapshot_sha256': entry['snapshot_sha256'],
        'files': entry['files'],
        'existing_collections': ['notes'],
        'existing_projects': [],
        'reading': [{
            'path': 'a-attachment.pdf',
            'excerpt': 'Unrelated attachment prose.',
            'source_metadata': {'author': 'Wrong Author'},
        }],
    }
    fields, decision, _ = intake._resolve_arrival_fields(vault, entry, context)
    assert fields['summary'] == ''
    assert fields['author'] == ''
    assert decision is None


def test_extract_summary_skips_opening_byline_paragraph() -> None:
    text = '# Engine Note\n\nWritten by Ada Lovelace\n\nExplains the Bernoulli algorithm.\n'
    assert intake_decision.extract_summary({}, text, 'Engine Note') == 'Explains the Bernoulli algorithm.'
    emphasized = '# Engine Note\n\n**By codex — October 2026**\n\nExplains the emphasized byline case.\n'
    assert intake_decision.extract_summary({}, emphasized, 'Engine Note') == 'Explains the emphasized byline case.'


def test_primary_without_excerpt_blocks_zero_model_filing(vault: Path) -> None:
    (vault / 'library/notes').mkdir(parents=True, exist_ok=True)
    (vault / 'inbox/mixed').mkdir(parents=True, exist_ok=True)
    (vault / 'inbox/mixed/a-attachment.pdf').write_bytes(b'%PDF-1.4\n')
    (vault / 'inbox/mixed/note.md').write_text(
        '---\ntitle: Primary Note\nsummary: Primary summary.\ncollection: notes\n---\n\nPrimary body.\n',
        encoding='utf-8',
    )
    entry = intake.snapshot(vault, 'inbox/mixed')
    context = {
        'source': 'inbox/mixed',
        'snapshot_sha256': entry['snapshot_sha256'],
        'files': entry['files'],
        'existing_collections': ['notes'],
        'existing_projects': [],
        'reading': [{'path': 'a-attachment.pdf', 'excerpt': 'Readable PDF attachment.'}],
    }
    _, decision, _ = intake._resolve_arrival_fields(vault, entry, context)
    assert decision is None
