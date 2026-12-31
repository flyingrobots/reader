"""Contract tests for partitioned inbox decisions at the local model boundary."""
import json
from pathlib import Path
from uuid import UUID

import pytest

from reader_mcp import arrival_choices, intake, model_chain
from reader_mcp.store import Attachment, Provenance, Store, Submission
from test_intake import decision, vault  # noqa: F401
from test_model_chain import FakeClient, nullgpu


# The 1,700-byte samples overflow only after adding the local request framing.
@pytest.mark.parametrize('sample_size', [6500, 1700])
def test_private_bundle_over_local_choice_budget_is_classified_intact(
    vault: Path, monkeypatch: pytest.MonkeyPatch, sample_size: int,
) -> None:
    monkeypatch.setenv('READER_MODEL_CHAIN', 'codex,local')
    runtime = vault / '.reader/inbox-runner'
    sample = vault / 'sample.txt'
    sample.write_text('A' * sample_size)
    store = Store(vault)
    request_id = UUID('00000000-0000-4000-8000-000000000001')
    receipt = store.ingest(Submission(
        request_id=request_id, title='Field notes', markdown='# Field notes\n\nA survey of coastal birds.\n',
        attachments=[Attachment(source_path=str(sample), path=f'notes-{i:02}.txt') for i in range(50)],
        provenance=Provenance(project='Ornithology', privacy='no-cloud'),
    ))
    entry = intake.snapshot(vault, receipt['bundle_path'])
    context = intake.model_context(vault, entry)
    assert len(entry['files']) == 52
    assert len(json.dumps(context).encode()) < 192 * 1024
    client = FakeClient(json.dumps(decision(entry)))
    chain = model_chain.Chain(vault, runtime, 'fixture', client=client, gpu=nullgpu)
    monkeypatch.setitem(intake.CHAINS, str(runtime), chain)

    result = intake.classify(vault, runtime, entry, 'unused')

    assert result['disposition'] == 'file', result['reason']
    assert result['snapshot_sha256'] == entry['snapshot_sha256']
    assert store.status(str(request_id))['integrity'] == 'intact'
    assert {step['provider'] for step in chain.attempts} == {'local'}
    requests = [messages[0]['content'] for _, messages, _ in client.asked]
    assert len(requests) >= 3
    assert max(map(len, requests)) <= 96_000
    calls = [json.JSONDecoder().raw_decode(request[request.index('{'):])[0] for request in requests]
    assert [row for call in calls for row in call.get('files', [])] == entry['files']
    assert {r['path']: r for call in calls for r in call.get('reading', [])} == {
        row['path']: row for row in context['reading']
    }
    assert all(call['provenance'] == context['provenance'] for call in calls)
    assert len(calls[-1]['observations']) == len(calls) - 1
    assert intake.classify(vault, runtime, entry, 'unused') == result
    assert len(client.asked) == len(requests)


def test_escaped_excerpt_too_large_for_one_request_keeps_every_character(
    vault: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv('READER_MODEL_CHAIN', 'local')
    runtime = vault / '.reader/inbox-runner'
    text = 'A' + '\x01' * 15_998 + 'Z'
    (vault / 'inbox/source.txt').write_text(text)
    entry = intake.snapshot(vault, 'inbox/source.txt')
    client = FakeClient(json.dumps(decision(entry)))
    chain = model_chain.Chain(vault, runtime, 'fixture', client=client, gpu=nullgpu)
    monkeypatch.setitem(intake.CHAINS, str(runtime), chain)

    result = intake.classify(vault, runtime, entry, 'unused')

    assert result['disposition'] == 'file', result['reason']
    requests = [messages[0]['content'] for _, messages, _ in client.asked]
    assert len(requests) >= 3
    calls = [json.JSONDecoder().raw_decode(request[request.index('{'):])[0] for request in requests]
    readings = [row for call in calls for row in call.get('reading', [])]
    assert ''.join(row['excerpt'] for row in readings) == text
    assert all(row['complete'] is False for row in readings)
    assert 'observations' in calls[-1]


def test_unmergeable_local_observations_defer_without_resubmitting_singletons(
    vault: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv('READER_MODEL_CHAIN', 'local')
    runtime = vault / '.reader/inbox-runner'
    (vault / 'inbox/source.txt').write_text('\x01' * 16_000)
    entry = intake.snapshot(vault, 'inbox/source.txt')
    # A deferred response can contain an unused collection label of arbitrary size.
    response = dict(decision(entry), disposition='defer', reason='Unsure', collection='x' * 50_000)
    client = FakeClient(json.dumps(response))
    chain = model_chain.Chain(vault, runtime, 'fixture', client=client, gpu=nullgpu)
    monkeypatch.setitem(intake.CHAINS, str(runtime), chain)

    result = intake.classify(vault, runtime, entry, 'unused')

    assert result['disposition'] == 'defer'
    assert 'cannot combine' in result['reason']
    assert len(client.asked) >= 2
    assert all('"observations":' not in messages[0]['content'] for _, messages, _ in client.asked)


def test_large_collection_enum_cannot_turn_a_provisional_inventory_into_a_filing(
    vault: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv('READER_MODEL_CHAIN', 'local')
    runtime = vault / '.reader/inbox-runner'
    # Collection names occur twice in a choice request (payload and schema).
    # A single inventory call can therefore fit a bundle whose choice cannot.
    for index in range(290):
        (vault / 'library' / (f'notes-{index:03}-' + 'x' * 68)).mkdir()
    bundle = vault / 'inbox/notes'
    bundle.mkdir()
    (bundle / '0-primary.md').write_text('# Notes\n\nShort text.\n')
    for index in range(4):
        (bundle / f'{index}.md').write_text('B' * 14_000)
    entry = intake.snapshot(vault, 'inbox/notes')
    client = FakeClient(json.dumps(decision(entry)))
    chain = model_chain.Chain(vault, runtime, 'fixture', client=client, gpu=nullgpu)
    monkeypatch.setitem(intake.CHAINS, str(runtime), chain)

    result = intake.classify(vault, runtime, entry, 'unused')

    assert result['disposition'] == 'file'
    assert '"observations":' in client.asked[-1][1][0]['content'], 'Filing needs synthesis of the provisional inventory'


def test_hold_after_first_inventory_stops_the_entire_arrival(
    vault: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv('READER_MODEL_CHAIN', 'local')
    runtime = vault / '.reader/inbox-runner'
    (vault / 'inbox/source.txt').write_text('\x01' * 16_000)
    entry = intake.snapshot(vault, 'inbox/source.txt')
    client = FakeClient(json.dumps(decision(entry)))
    chain = model_chain.Chain(vault, runtime, 'fixture', client=client, gpu=nullgpu)
    monkeypatch.setitem(intake.CHAINS, str(runtime), chain)

    def hold() -> None:
        arrival_choices.choose(vault, 'source.txt', arrival_choices.HOLD)

    result = intake.classify(vault, runtime, entry, 'unused', checkpoint=hold)

    assert len(client.asked) == 1, 'A hold after inventory forbids further model calls'
    assert '"files":' in client.asked[0][1][0]['content']
    assert result['disposition'] == 'defer'
    assert result['reason'] == 'On hold.'


@pytest.mark.parametrize('failed_call', [1, 2])
def test_private_inventory_failure_stops_before_synthesis(
    vault: Path, monkeypatch: pytest.MonkeyPatch, failed_call: int,
) -> None:
    monkeypatch.setenv('READER_MODEL_CHAIN', 'local')
    monkeypatch.setenv('READER_UNMARKED_PRIVACY', 'no-cloud')
    runtime = vault / '.reader/inbox-runner'
    (vault / 'inbox/source.txt').write_text('\x01' * 16_000)
    entry = intake.snapshot(vault, 'inbox/source.txt')

    class InvalidOnce(FakeClient):
        def chat(self, model: str, messages: list[dict], **options: object) -> dict:
            reply = super().chat(model, messages, **options)
            return {'text': '{}'} if len(self.asked) == failed_call else reply

    client = InvalidOnce(json.dumps(decision(entry)))
    chain = model_chain.Chain(vault, runtime, 'fixture', client=client, gpu=nullgpu)
    monkeypatch.setitem(intake.CHAINS, str(runtime), chain)

    result = intake.classify(vault, runtime, entry, 'unused')

    assert result['disposition'] == 'defer', 'A missing observation cannot authorize filing'
    assert 'could not be accepted' in result['reason']
    assert len(client.asked) == failed_call
    assert len(entry['editorial_calls']) == failed_call - 1, 'Only validated observations may be cached'


def test_legacy_private_failure_is_not_replayed_as_an_observation(
    vault: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    import hashlib
    runtime = vault / '.reader/inbox-runner'
    (vault / 'inbox/source.txt').write_text('Source')
    entry = intake.snapshot(vault, 'inbox/source.txt')
    context = intake.model_context(vault, entry)
    context['provenance'] = {'source': 'M' * 205_000}
    monkeypatch.setattr(intake, 'model_context', lambda *_: context)
    observed = []

    def answer(root, runtime, entry, codex, data):
        observed.append(data)
        return decision(entry)

    monkeypatch.setattr(intake, 'model_call', answer)
    intake.classify(vault, runtime, entry, 'unused')
    first = observed[0]
    assert 'metadata_fragment' in first
    key = hashlib.sha256(json.dumps(first, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    failure = dict.fromkeys(intake.DECISION_FIELDS, '')
    failure.update(source=entry['source'], snapshot_sha256=entry['snapshot_sha256'],
                   disposition='defer', reason='No model could classify this arrival')
    resumed = intake.snapshot(vault, 'inbox/source.txt')
    resumed['editorial_calls'] = {key: failure}
    observed.clear()
    assert intake.classify(vault, runtime, resumed, 'unused')['disposition'] == 'file'
    assert observed[0] == first


def test_hold_during_local_request_prevents_cloud_fallback(
    vault: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv('READER_MODEL_CHAIN', 'local,codex')
    monkeypatch.setenv('READER_UNMARKED_PRIVACY', 'normal')
    runtime = vault / '.reader/inbox-runner'
    (vault / 'inbox/source.txt').write_text('Sample text')
    entry = intake.snapshot(vault, 'inbox/source.txt')

    class HoldDuringRequest(FakeClient):
        def chat(self, model: str, messages: list[dict], **options: object) -> dict:
            arrival_choices.choose(vault, 'source.txt', 'hold')
            return {'text': '{}'}

    calls = []
    chain = model_chain.Chain(vault, runtime, 'fixture', client=HoldDuringRequest(), gpu=nullgpu)
    monkeypatch.setitem(intake.CHAINS, str(runtime), chain)
    monkeypatch.setattr(chain, 'skip_reason', lambda name: None)
    monkeypatch.setattr(chain, 'call_cli', lambda name, *_: calls.append(name) or {'choice': 'defer', 'reason': 'Unreadable'})
    result = intake.classify(vault, runtime, entry, 'unused')
    assert calls == []
    assert result['disposition'] == 'defer'
    assert chain.current is None
    assert len(chain.logs) == 1
    archived = vault / chain.logs[0]
    metadata = json.loads((archived / 'meta.json').read_bytes())
    assert metadata['status'] == 'stopped'
    assert 'steps.json' in metadata['files']
    assert not list(archived.glob('*.partial'))


def test_revoked_cloud_permission_stops_non_loopback_fallback(
    vault: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv('READER_MODEL_CHAIN', 'codex,local')
    monkeypatch.setenv('READER_UNMARKED_PRIVACY', 'no-cloud')
    runtime = vault / '.reader/inbox-runner'
    (vault / 'inbox/source.txt').write_text('Sample text')
    entry = intake.snapshot(vault, 'inbox/source.txt')
    arrival_choices.choose(vault, 'source.txt', 'cloud')
    client = FakeClient(json.dumps({'choice': 'defer', 'reason': 'No usable text'}))
    client.loopback = False
    chain = model_chain.Chain(vault, runtime, 'fixture', client=client, gpu=nullgpu)
    monkeypatch.setitem(intake.CHAINS, str(runtime), chain)
    monkeypatch.setattr(chain, 'skip_reason', lambda name: None)

    def revoke(*args):
        arrival_choices.choose(vault, 'source.txt', None)
        raise ValueError('Invalid provider reply')

    monkeypatch.setattr(chain, 'call_cli', revoke)
    result = intake.classify(vault, runtime, entry, 'unused')
    assert not client.asked
    assert result['disposition'] == 'defer' and 'privacy' in result['reason']
