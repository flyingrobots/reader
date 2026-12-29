"""The prescribed model order, with fake CLIs and fake local servers: no real provider is ever called."""
import gzip
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from reader_mcp import model_chain
from reader_mcp.model_chain import Chain, ModelFailure, checked_config, read_config, write_config

SCHEMA = {'type': 'object', 'properties': {'title': {'type': 'string'}}, 'required': ['title'], 'additionalProperties': False}
ANSWER = {'title': 'A title'}


def cli(path, body):
    path.write_text('#!' + sys.executable + '\nimport json, os, pathlib, sys\nargs = sys.argv\n' + body)
    path.chmod(0o755)
    return str(path)


def codex_ok(path):
    return cli(path, 'sys.stdin.read()\npathlib.Path(args[args.index("--output-last-message") + 1]).write_text(' + repr(json.dumps(ANSWER)) + ')\n')


def out_of_usage(path):
    return cli(path, 'sys.stdin.read()\nprint("You hit your usage limit", file=sys.stderr)\nsys.exit(1)\n')


def json_result(path, extra=''):
    result = json.dumps({'status': 'SUCCESS', 'structured_output': ANSWER})
    return cli(path, extra + '\nsys.stdin.read()\nprint(' + repr(result) + ')\n')


class FakeClient:
    loopback = True
    lmstudio = True
    port = 1234

    def __init__(self, text=json.dumps(ANSWER), up=True, loaded=()):
        self.text, self.up, self.loaded_models, self.asked = text, up, list(loaded), []

    def models(self, timeout=1.5):
        if not self.up:
            raise ConnectionError('down')
        return ['text-embedding-nomic', 'small-model']

    def native_models(self, timeout=1.5):
        return [{'id': m, 'state': 'loaded'} for m in self.loaded_models]

    def chat(self, model, messages, **options):
        self.asked.append((model, messages, options))
        return {'text': self.text}


class FakeCLI:
    path = "fake-lms"

    def __init__(self, client):
        self.client, self.calls = client, []

    def server_start(self, port):
        self.calls.append(('start', port))
        self.client.up = True

    def load(self, key):
        self.calls.append(('load', key))
        self.client.loaded_models.append(key)


def nullgpu(note):
    from contextlib import nullcontext
    return nullcontext({})


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.delenv('READER_MODEL_CHAIN', raising=False)
    root = tmp_path / 'vault'
    runtime = root / '.reader/inbox-runner'
    runtime.mkdir(parents=True)
    bin_dir = tmp_path / 'bin'
    bin_dir.mkdir()
    environ = {'PATH': str(bin_dir), 'HOME': str(tmp_path)}
    monkeypatch.setattr(model_chain, 'DIRECTORIES', ())

    def make(*, gpu=nullgpu, **options):
        return Chain(root, runtime, 'run-1', environ=environ, gpu=gpu, **options)
    return root, runtime, bin_dir, make


def decide(chain, runtime):
    work = runtime / 'editorial'
    work.mkdir(exist_ok=True)
    return chain.decide('Classify.', SCHEMA, lambda value: value, work)


def states(runtime):
    return [(s.get('provider'), s.get('state')) for s in json.loads((runtime / model_chain.STATE).read_text())['steps']]


def test_codex_answers_first_and_nothing_else_runs(setup):
    root, runtime, bin_dir, make = setup
    codex_ok(bin_dir / 'codex')
    cli(bin_dir / 'claude', 'pathlib.Path(' + repr(str(bin_dir / 'claude-ran')) + ').write_text("")\n')
    assert decide(make(), runtime) == (ANSWER, 'codex')
    assert not (bin_dir / 'claude-ran').exists()
    assert states(runtime) == [('codex', 'asking'), ('codex', 'answered')]


def test_exhausted_codex_falls_to_claude_and_says_why_in_order(setup, capsys):
    root, runtime, bin_dir, make = setup
    out_of_usage(bin_dir / 'codex')
    json_result(bin_dir / 'claude')
    assert decide(make(), runtime) == (ANSWER, 'claude')
    steps = json.loads((runtime / model_chain.STATE).read_text())['steps']
    assert steps[1]['reason'] == 'quota'
    assert steps[1]['message'] == 'Codex is out of usage. Trying Claude Code next.'
    transcript = [json.loads(line)['item']['text'] for line in capsys.readouterr().out.splitlines()]
    assert transcript == ['Asking Codex…', 'Codex is out of usage. Trying Claude Code next.', 'Asking Claude Code…', 'Claude Code answered.']


def test_claude_runs_with_no_tools_or_operator_configuration(setup):
    root, runtime, bin_dir, make = setup
    write_config(root, {'order': ['claude']})
    json_result(bin_dir / 'claude', 'pathlib.Path(' + repr(str(bin_dir / 'args.json')) + ').write_text(json.dumps(args))')
    decide(make(), runtime)
    args = json.loads((bin_dir / 'args.json').read_text())
    assert args[args.index('--tools') + 1] == '' and args[args.index('--setting-sources') + 1] == ''
    assert '--strict-mcp-config' in args and '--no-session-persistence' in args
    assert not {'--dangerously-skip-permissions', '--allowedTools', '--add-dir'} & set(args)


def test_claude_is_always_named_a_model_so_the_operators_default_cannot_break_intake(setup):
    root, runtime, bin_dir, make = setup
    write_config(root, {'order': ['claude']})
    json_result(bin_dir / 'claude', 'pathlib.Path(' + repr(str(bin_dir / 'args.json')) + ').write_text(json.dumps(args))')
    decide(make(), runtime)
    args = json.loads((bin_dir / 'args.json').read_text())
    assert args[args.index('--model') + 1] == model_chain.CLAUDE_DEFAULT_MODEL == 'opus'


def test_an_unrecognized_claude_model_retries_once_with_the_default_alias(setup):
    root, runtime, bin_dir, make = setup
    write_config(root, {'order': ['claude'], 'claude': {'model': 'claude-retired-model-1'}})
    seen = bin_dir / 'models.txt'
    cli(bin_dir / 'claude', 'sys.stdin.read()\nmodel = args[args.index("--model") + 1]\n'
        'open(' + repr(str(seen)) + ', "a").write(model + "\\n")\n'
        'if model != "opus":\n'
        '    print("[claude-code:unrecognized_model] " + json.dumps({"model": model}), file=sys.stderr)\n'
        '    print(json.dumps({"is_error": True, "result": "There is an issue with the selected model (" + model + "). It may not exist."}))\n'
        '    sys.exit(1)\n'
        'print(' + repr(json.dumps({'status': 'SUCCESS', 'structured_output': ANSWER})) + ')\n')
    assert decide(make(), runtime) == (ANSWER, 'claude')
    assert seen.read_text().split() == ['claude-retired-model-1', 'opus']
    assert ('claude', 'model-fallback') in states(runtime)


@pytest.mark.parametrize('model', ['', 'has space', 'x' * 101, '--dangerously-skip-permissions', 7])
def test_the_claude_model_is_a_plain_model_name(model):
    with pytest.raises(ValueError):
        checked_config({'claude': {'model': model}})


def test_settings_saved_without_a_claude_model_keep_the_saved_one(tmp_path, monkeypatch):
    monkeypatch.delenv('READER_MODEL_CHAIN', raising=False)
    (tmp_path / '.reader').mkdir()
    assert read_config(tmp_path)['claude']['model'] == 'opus'
    model_chain.configure(tmp_path, {'claude': {'model': 'sonnet'}})
    model_chain.configure(tmp_path, {'order': ['claude', 'local']})
    assert read_config(tmp_path)['claude']['model'] == 'sonnet'


def test_agy_runs_in_an_empty_workspace_that_denies_every_tool(setup):
    root, runtime, bin_dir, make = setup
    write_config(root, {'order': ['agy']})
    json_result(bin_dir / 'agy', 'pathlib.Path(' + repr(str(bin_dir / 'seen.json')) + ').write_text(json.dumps({"args": args, "cwd": os.getcwd(), "files": sorted(p.name for p in pathlib.Path(".").rglob("*") if p.is_file())}))')
    assert decide(make(), runtime) == (ANSWER, 'agy')
    seen = json.loads((bin_dir / 'seen.json').read_text())
    assert seen['files'] == ['hook.py', 'hooks.json']
    assert '--dangerously-skip-permissions' not in seen['args']
    place = Path(seen['cwd'])
    hooks = json.loads((place / '.agents/hooks.json').read_text())
    hook = hooks['reader-deny-tools']['PreToolUse'][0]
    assert hook['matcher'] == '*'
    for tool, decision in (('run_command', 'deny'), ('read_file', 'deny'), ('search_web', 'deny'), ('finish', 'allow')):
        done = subprocess.run([sys.executable, '-I', 'hook.py'], cwd=place / '.agents', input=json.dumps({'toolCall': {'name': tool}}),
                              capture_output=True, text=True, check=True)
        assert json.loads(done.stdout)['decision'] == decision


def test_agy_answer_is_discarded_if_it_changed_its_workspace(setup):
    root, runtime, bin_dir, make = setup
    write_config(root, {'order': ['agy']})
    json_result(bin_dir / 'agy', 'pathlib.Path("wrote.txt").write_text("hi")')
    with pytest.raises(ValueError, match='agy changed its workspace'):
        decide(make(), runtime)


def test_an_agy_run_with_no_structured_answer_falls_through(setup):
    root, runtime, bin_dir, make = setup
    write_config(root, {'order': ['agy', 'local']})
    cli(bin_dir / 'agy', 'sys.stdin.read()\nprint(json.dumps({"status": "SUCCESS", "structured_output": None}))\n')
    assert decide(make(client=FakeClient()), runtime) == (ANSWER, 'local')


def test_local_is_the_last_resort_and_skips_embedding_models(setup):
    root, runtime, bin_dir, make = setup
    client = FakeClient()
    assert decide(make(client=client), runtime) == (ANSWER, 'local')
    assert client.asked[0][0] == 'small-model'
    assert 'JSON Schema' in client.asked[0][1][0]['content']
    assert ('codex', 'failed') in states(runtime) and ('local', 'answered') in states(runtime)


def test_local_answer_tolerates_a_code_fence(setup):
    root, runtime, _, make = setup
    reply = '```json\n' + json.dumps(ANSWER) + '\n```'
    assert decide(make(client=FakeClient(reply)), runtime)[0] == ANSWER
    archive, = (root / 'logs/llm/inbox').glob('*/*/*/*')
    response = json.loads(gzip.decompress((archive / 'local-response.json.gz').read_bytes()))
    assert response['text'] == reply


def test_reader_starts_lm_studio_when_it_is_down_and_loads_the_chosen_model(setup):
    root, runtime, bin_dir, make = setup
    write_config(root, {'order': ['local'], 'local': {'model': 'big-model'}})
    client = FakeClient(up=False)
    fake = FakeCLI(client)
    assert decide(make(client=client, cli=fake), runtime) == (ANSWER, 'local')
    assert fake.calls == [('start', 1234), ('load', 'big-model')]
    assert client.asked[0][0] == 'big-model'
    assert ('local', 'starting') in states(runtime)


class LoadedOnlyClient(FakeClient):
    """LM Studio with just-in-time loading disabled."""

    def models(self, timeout: float = 1.5) -> list[str]:
        return self.loaded_models.copy()


@pytest.mark.parametrize('provider', ['codex', 'claude', 'agy'])
def test_task_specific_cli_model_is_one_argument(setup, provider: str) -> None:
    root, runtime, bin_dir, make = setup
    write_config(root, {'order': ['local', provider]})
    selected = 'sonnet[1m]' if provider == 'claude' else 'small-1'
    config = {'metadata': {'first': provider, provider: selected}}
    (root / '.reader/task-models.json').write_text(json.dumps(config))
    record = bin_dir / 'args.json'
    check = 'pathlib.Path(' + repr(str(record)) + ').write_text(json.dumps(args))\n'
    if provider == 'codex':
        cli(bin_dir / provider, check + 'pathlib.Path(args[args.index("--output-last-message")+1]).write_text(' + repr(json.dumps(ANSWER)) + ')\n')
    else:
        json_result(bin_dir / provider, check)
    client = FakeClient()
    chain = make(client=client)
    assert chain.decide('Classify.', SCHEMA, lambda row: row, runtime, task='metadata') == (ANSWER, provider)
    args = json.loads(record.read_text())
    assert args[args.index('--model') + 1] == selected
    assert client.asked == []
    assert decide(chain, runtime) == (ANSWER, 'local')


def test_missing_inbox_model_only_disables_that_selection(setup, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv('READER_LMS', str(tmp_path / 'missing-lms'))
    root, runtime, _, make = setup
    write_config(root, {'order': ['local'], 'local': {'model': 'small-model'}})
    (root / '.reader/task-models.json').write_text('{"collection":{"local":"unlisted"}}')
    client = FakeClient()
    chain = make(client=client)
    with pytest.raises(model_chain.NoModelAnswered, match='needs the lms command'):
        chain.decide('Choose.', SCHEMA, lambda row: row, runtime, only=('local',), task='collection')
    assert chain.decide('File.', SCHEMA, lambda row: row, runtime, only=('local',)) == (ANSWER, 'local')
    assert [call[0] for call in client.asked] == ['small-model']
    client.loaded_models.append('unlisted')
    with pytest.raises(model_chain.NoModelAnswered, match='needs the lms command'):
        chain.decide('Choose.', SCHEMA, lambda row: row, runtime, only=('local',), task='collection')
    assert len(client.asked) == 1


def test_private_task_cannot_reach_a_remote_compatible_endpoint(setup) -> None:
    root, runtime, _, make = setup
    write_config(root, {'order': ['local', 'codex']})
    (root / '.reader/task-models.json').write_text('{"collection":{"first":"codex","local":"selected"}}')
    client = FakeClient(loaded=['selected'])
    client.loopback = False
    with pytest.raises(model_chain.NoModelAnswered, match='on this machine'):
        make(client=client).decide('Private', SCHEMA, lambda row: row, runtime, only=('local',), task='collection')
    assert client.asked == []


def test_collection_choice_can_load_its_own_model_without_changing_privacy(setup) -> None:
    root, runtime, _, make = setup
    write_config(root, {'order': ['codex', 'local'], 'local': {'model': 'default-model'}})
    (root / '.reader/task-models.json').write_text(json.dumps({'collection': {'local': 'sorting-model'}}))
    client = LoadedOnlyClient()
    fake = FakeCLI(client)
    chain = make(client=client, cli=fake)
    value = chain.decide('Classify.', SCHEMA, lambda row: row, runtime, only=('local',), task='collection')
    assert value == (ANSWER, 'local')
    assert chain.order == ['local']
    assert fake.calls == [('load', 'sorting-model')]
    assert client.asked[0][0] == 'sorting-model'
    assert read_config(root)['local']['model'] == 'default-model'


def test_empty_model_list_explains_how_to_recover(setup) -> None:
    root, runtime, _, make = setup
    write_config(root, {'order': ['local']})
    client = LoadedOnlyClient()
    fake = FakeCLI(client)
    with pytest.raises(model_chain.NoModelAnswered, match=r'Load a text model or set local\.model'):
        decide(make(client=client, cli=fake), runtime)
    assert fake.calls == []
    assert client.asked == []


def test_reachable_empty_lm_studio_loads_the_configured_model(setup) -> None:
    root, runtime, _, make = setup
    write_config(root, {'order': ['local'], 'local': {'model': 'small-model'}})
    client = LoadedOnlyClient()
    fake = FakeCLI(client)

    assert decide(make(client=client, cli=fake), runtime) == (ANSWER, 'local')
    assert fake.calls == [('load', 'small-model')]
    assert client.models() == ['small-model']
    assert client.asked[0][0] == 'small-model'


def test_http_only_jit_uses_the_advertised_model(setup, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv('READER_LMS', str(tmp_path / 'missing-lms'))
    root, runtime, _, make = setup
    write_config(root, {'order': ['local'], 'local': {'model': 'small-model'}})
    client = FakeClient()

    assert decide(make(client=client), runtime) == (ANSWER, 'local')
    assert [model for model, *_ in client.asked] == ['small-model']


def test_http_only_jit_reports_server_rejection(setup, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from reader_mcp.local_model import Client

    class RefusingClient(FakeClient):
        def chat(self, model, messages, **options):
            raise Client(api_key='hidden-key').failure(400, b'{"error":{"message":"No models loaded. hidden-key"}}')

    monkeypatch.setenv('READER_LMS', str(tmp_path / 'missing-lms'))
    root, runtime, _, make = setup
    write_config(root, {'order': ['local'], 'local': {'model': 'small-model'}})
    with pytest.raises(model_chain.NoModelAnswered, match='400.*No models loaded') as error:
        decide(make(client=RefusingClient()), runtime)
    assert 'hidden-key' not in str(error.value)
    steps = json.loads((runtime / model_chain.STATE).read_text())['steps']
    assert next(step for step in steps if step['state'] == 'failed')['reason'] == 'unavailable'
    response = next((root / 'logs/llm/inbox').rglob('local-response.json.gz'))
    saved = json.loads(gzip.decompress(response.read_bytes()))
    assert saved['status'] == 400
    assert 'No models loaded' in saved['error'] and 'hidden-key' not in saved['error']


@pytest.mark.parametrize('reachable', [True, False])
def test_remote_provider_never_runs_workstation_cli(setup, reachable: bool) -> None:
    root, runtime, _, make = setup
    write_config(root, {'order': ['local'], 'local': {'model': 'small-model'}})
    client = FakeClient(up=reachable)
    client.loopback = False
    fake = FakeCLI(client)
    chain = make(client=client, cli=fake)
    if reachable:
        assert decide(chain, runtime) == (ANSWER, 'local')
        assert client.asked[0][0] == 'small-model'
    else:
        with pytest.raises(model_chain.NoModelAnswered):
            decide(chain, runtime)
        assert not client.asked
    assert not fake.calls


@pytest.mark.parametrize('over_limit', [False, True])
def test_clipped_error_cannot_archive_a_key_prefix(setup, over_limit: bool) -> None:
    from io import BytesIO
    from types import SimpleNamespace
    from reader_mcp.local_model import Client

    key = 'synthetic-test-credential'
    payload = b' ' * (4096 - len(key) + int(over_limit)) + key.encode()
    response = BytesIO(payload)
    connection = SimpleNamespace(sock=None, request=lambda *args: None, close=response.close,
                                 getresponse=lambda: SimpleNamespace(status=400, read=response.read))
    client = Client(api_key=key, connect=lambda _parts, _timeout: connection)
    client.models = lambda: ['small-model']
    root, runtime, _, make = setup
    write_config(root, {'order': ['local'], 'local': {'model': 'small-model'}})
    with pytest.raises(model_chain.NoModelAnswered, match='HTTP 400') as error:
        decide(make(client=client), runtime)
    assert key[:10] not in str(error.value)
    path = next((root / 'logs/llm/inbox').rglob('local-response.json.gz'))
    saved = json.loads(gzip.decompress(path.read_bytes()))
    assert key[:10] not in saved['error']
    assert ('omitted' if over_limit else '<redacted>') in saved['error']


@pytest.mark.parametrize('reachable', [True, False])
def test_remote_discovery_precedes_gpu_admission_but_chat_stays_guarded(setup, reachable: bool) -> None:
    from contextlib import contextmanager

    events = []

    class Remote(FakeClient):
        loopback = False

        def models(self, timeout: float = 1.5) -> list[str]:
            events.append('discover')
            return super().models(timeout)

        def chat(self, model, messages, **options):
            events.append('chat')
            return super().chat(model, messages, **options)

    @contextmanager
    def gpu(note: str):
        events.append('lock')
        try:
            yield
        finally:
            events.append('release')

    root, runtime, _, make = setup
    write_config(root, {'order': ['local'], 'local': {'model': 'small-model'}})
    chain = make(client=Remote(up=reachable), gpu=gpu)
    if reachable:
        assert decide(chain, runtime) == (ANSWER, 'local')
        assert events == ['discover', 'lock', 'chat', 'release']
    else:
        with pytest.raises(model_chain.NoModelAnswered, match='cannot reach'):
            decide(chain, runtime)
        assert events == ['discover']


def test_discovery_refusal_reports_http_status_without_starting_or_disabling(setup) -> None:
    from reader_mcp.local_model import Client

    class RefusingClient(FakeClient):
        def models(self, timeout: float = 1.5) -> list[str]:
            raise Client(api_key='hidden-key').failure(401, b'private detail hidden-key')

    root, runtime, _, make = setup
    write_config(root, {'order': ['local'], 'local': {'model': 'small-model'}})
    client = RefusingClient()
    fake = FakeCLI(client)
    chain = make(client=client, cli=fake)
    with pytest.raises(model_chain.NoModelAnswered, match='HTTP 401') as error:
        decide(chain, runtime)
    assert 'private detail' not in str(error.value)
    assert not fake.calls and not client.asked and 'local' not in chain.unusable
    response = next((root / 'logs/llm/inbox').rglob('local-response.json.gz'))
    saved = json.loads(gzip.decompress(response.read_bytes()))
    assert saved['status'] == 401 and 'hidden-key' not in saved['error']


def test_long_server_error_keeps_the_recovery_hint_and_bounds_details(setup) -> None:
    from reader_mcp.local_model import Client

    class RefusingClient(FakeClient):
        def chat(self, model, messages, **options):
            raise Client().failure(400, b'private detail ' * 40 + b'No models loaded')

    root, runtime, _, make = setup
    write_config(root, {'order': ['local'], 'local': {'model': 'small-model'}})
    client = RefusingClient(loaded=['small-model'])
    with pytest.raises(model_chain.NoModelAnswered, match='400.*No models loaded') as error:
        decide(make(client=client), runtime)
    assert 'private detail' not in str(error.value)
    response = next((root / 'logs/llm/inbox').rglob('local-response.json.gz'))
    assert len(json.loads(gzip.decompress(response.read_bytes()))['error']) <= 351


def test_http_only_jit_cannot_start_an_unlisted_model(setup, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv('READER_LMS', str(tmp_path / 'missing-lms'))
    root, runtime, _, make = setup
    write_config(root, {'order': ['local'], 'local': {'model': 'small-model'}})
    client = LoadedOnlyClient()

    with pytest.raises(model_chain.NoModelAnswered, match='needs the lms command'):
        decide(make(client=client), runtime)
    assert client.asked == []


@pytest.mark.parametrize('reachable', [True, False])
def test_denied_gpu_prevents_local_startup_and_chat(setup, reachable: bool) -> None:
    def deny_gpu(note: str) -> None:
        raise RuntimeError('GPU busy')

    root, runtime, _, make = setup
    write_config(root, {'order': ['local'], 'local': {'model': 'small-model'}})
    client = LoadedOnlyClient() if reachable else FakeClient(up=False)
    fake = FakeCLI(client)

    with pytest.raises(model_chain.NoModelAnswered):
        decide(make(client=client, cli=fake, gpu=deny_gpu), runtime)
    assert fake.calls == []
    assert client.asked == []


def test_local_start_uses_real_client_port(setup, tmp_path: Path,
                                         monkeypatch: pytest.MonkeyPatch) -> None:
    from reader_mcp.local_model import CLI, Client
    import fake_lmstudio

    root, runtime, _, make = setup
    state = tmp_path / 'lms-state'
    monkeypatch.setenv('FAKE_LMS_STATE', str(state))
    executable = fake_lmstudio.install(tmp_path / 'lms-bin')
    port = fake_lmstudio.free_port()
    client = Client(f'http://127.0.0.1:{port}/v1', lmstudio=True)
    chain = make(client=client, cli=CLI(str(executable)))
    write_config(root, {'order': ['local'], 'local': {'model': 'google/gemma-4-e4b'}})
    monkeypatch.setattr(client, 'chat', lambda model, messages, **options: {'text': json.dumps(ANSWER)})
    try:
        assert decide(chain, runtime) == (ANSWER, 'local')
        assert client.models() == ['google/gemma-4-e4b']
        calls = [json.loads(line) for line in (state / 'calls.jsonl').read_text().splitlines()]
        assert ['server', 'start', '--port', str(port), '--bind', '127.0.0.1'] in calls
    finally:
        fake_lmstudio.stop(state)


def test_starting_off_refuses_and_says_so(setup):
    root, runtime, bin_dir, make = setup
    write_config(root, {'order': ['local'], 'local': {'start': 'off'}})
    client = FakeClient(up=False)
    with pytest.raises(ValueError, match='not running and starting it is turned off'):
        decide(make(client=client, cli=FakeCLI(client)), runtime)
    assert client.asked == []


def test_a_custom_start_command_runs_as_argv_without_a_shell(setup, tmp_path):
    root, runtime, bin_dir, make = setup
    marker = tmp_path / 'started'
    script = cli(tmp_path / 'start-model', 'pathlib.Path(' + repr(str(marker)) + ').write_text(json.dumps(args[1:]))\n')
    write_config(root, {'order': ['local'], 'local': {'start': 'command', 'command': [script, 'qwen; touch ' + str(tmp_path / 'injected')], 'model': 'big-model'}})
    client = FakeClient(up=False)
    original = subprocess.run

    def bring_up(*args, **kwargs):
        done = original(*args, **kwargs)
        client.up = True
        return done
    model_chain.subprocess.run = bring_up
    try:
        assert decide(make(client=client), runtime) == (ANSWER, 'local')
    finally:
        model_chain.subprocess.run = original
    assert json.loads(marker.read_text()) == ['qwen; touch ' + str(tmp_path / 'injected')]
    assert not (tmp_path / 'injected').exists()


def test_a_failing_start_command_falls_out_with_its_status(setup, tmp_path):
    root, runtime, bin_dir, make = setup
    script = cli(tmp_path / 'broken', 'sys.exit(3)\n')
    write_config(root, {'order': ['local'], 'local': {'start': 'command', 'command': [script]}})
    with pytest.raises(ValueError, match='start command exited with status 3'):
        decide(make(client=FakeClient(up=False)), runtime)


def test_an_oversized_prompt_never_reaches_the_local_model(setup):
    root, runtime, bin_dir, make = setup
    write_config(root, {'order': ['local']})
    client = FakeClient()
    chain = make(client=client)
    (runtime / 'editorial').mkdir()
    with pytest.raises(ValueError, match='cannot fit this document'):
        chain.decide('x' * (model_chain.LOCAL_PROMPT_CHARS + 1), SCHEMA, lambda value: value, runtime / 'editorial')
    assert client.asked == []


def test_an_invalid_answer_falls_through_and_never_quotes_the_model(setup):
    root, runtime, bin_dir, make = setup
    json_result(bin_dir / 'claude')

    def reject_claude(value, seen=[]):
        seen.append(value)
        if len(seen) == 1:
            raise ValueError('source text SECRET-EXCERPT')
        return value
    write_config(root, {'order': ['claude', 'local']})
    work = runtime / 'editorial'
    work.mkdir()
    assert make(client=FakeClient()).decide('Classify.', SCHEMA, reject_claude, work) == (ANSWER, 'local')
    assert 'SECRET-EXCERPT' not in (runtime / model_chain.STATE).read_text()


@pytest.mark.parametrize(('reply', 'detail'), [
    ('I could not classify this document.', 'returned no JSON'),
    ('{"title": }', 'returned malformed JSON'),
    ('{"title": ""}', 'A title is required'),
    ('start of reply ' + '🙂' * 6000 + ' end of reply', 'returned no JSON'),
], ids=['no-json', 'malformed-json', 'validation-failed', 'truncated-unicode'])
def test_rejected_local_reply_reaches_run_details(setup, capsys, reply, detail):
    from reader_mcp.inbox_view import InboxView

    root, runtime, _, make = setup
    write_config(root, {'order': ['local']})

    def validate(value):
        if not value['title']:
            raise ValueError('A title is required')
        return value

    with pytest.raises(model_chain.NoModelAnswered, match='stays safely in the inbox'):
        make(client=FakeClient(reply)).decide('Classify.', SCHEMA, validate, runtime)
    captured = capsys.readouterr()
    (runtime / 'stderr.log').write_text(captured.err, encoding='utf-8')
    (runtime / 'events.jsonl').write_text(captured.out, encoding='utf-8')
    (runtime / 'state.json').write_text(json.dumps({'status': 'failed', 'message': 'Open run details.'}))

    stderr = InboxView(root).events()['stderr_tail']
    assert stderr is not None
    assert 'small-model' in stderr and detail in stderr
    if reply.startswith('start of reply'):
        assert 'start of reply' in stderr and 'end of reply' in stderr
        assert '[reply truncated]' in stderr
        assert (runtime / 'stderr.log').stat().st_size < 8 * 1024
    else:
        assert json.dumps(reply) in stderr
    assert reply not in (runtime / model_chain.STATE).read_text()
    archive, = (root / 'logs/llm/inbox').glob('*/*/*/*')
    request = json.loads(gzip.decompress((archive / 'local-request.json.gz').read_bytes()))
    response = json.loads(gzip.decompress((archive / 'local-response.json.gz').read_bytes()))
    assert request['model'] == 'small-model'
    assert request['messages'] == [{'role': 'user', 'content': (
        'Classify.\n\nAnswer with one JSON object and nothing else, matching this JSON Schema. '
        'Every field is required; use an empty string, never null, when one does not apply:\n' + json.dumps(SCHEMA)
    )}]
    assert response['text'] == reply


def test_local_schema_on_wire_and_reasoning_only_token_cap(setup):
    from fake_openai_servers import FakeServer, guarded_connect
    from reader_mcp.local_model import Client

    root, runtime, _, make = setup
    write_config(root, {'order': ['local'], 'local': {'start': 'off'}})
    with FakeServer('llamacpp', reasoning_only=True) as server:
        client = Client(server.url, connect=guarded_connect)
        with pytest.raises(model_chain.NoModelAnswered, match='token cap'):
            decide(make(client=client), runtime)
        call, = [request for request in server.requests if request['method'] == 'POST']
    assert call['response_format'] == {'type': 'json_schema', 'json_schema': {
        'name': 'reader_inbox_decision', 'strict': True, 'schema': SCHEMA,
    }}
    progress = json.loads((runtime / model_chain.STATE).read_text())
    assert [step['reason'] for step in progress['steps'] if step.get('state') == 'failed'] == ['token-cap']
    archive, = (root / 'logs/llm/inbox').glob('*/*/*/*')
    request = json.loads(gzip.decompress((archive / 'local-request.json.gz').read_bytes()))
    assert request['response_format'] == call['response_format']
    response = json.loads(gzip.decompress((archive / 'local-response.json.gz').read_bytes()))
    assert response == {'reason': 'token-cap', 'text': '', 'finish_reason': 'length',
                        'events': 2, 'reasoning_chars': 7, 'answer_chars': 0}


def test_a_provider_out_of_usage_is_not_retried_this_run_but_a_timeout_is(setup):
    root, runtime, bin_dir, make = setup
    counter = bin_dir / 'count'
    cli(bin_dir / 'codex', 'c = pathlib.Path(' + repr(str(counter)) + ')\nc.write_text(c.read_text() + "x" if c.exists() else "x")\nsys.stdin.read()\nprint("quota exceeded", file=sys.stderr)\nsys.exit(1)\n')
    json_result(bin_dir / 'claude')
    chain = make()
    decide(chain, runtime)
    decide(chain, runtime)
    assert counter.read_text() == 'x'


def test_every_provider_failing_keeps_the_work_and_names_each_reason(setup):
    root, runtime, bin_dir, make = setup
    out_of_usage(bin_dir / 'codex')
    write_config(root, {'order': ['codex', 'claude', 'local'], 'local': {'start': 'off'}})
    with pytest.raises(ValueError) as caught:
        decide(make(client=FakeClient(up=False)), runtime)
    text = str(caught.value)
    assert 'Codex is out of usage' in text and 'Claude Code is not installed' in text and 'not running' in text
    assert 'stays safely in the inbox' in text


def test_each_step_renews_the_supervisors_progress_deadline(setup):
    root, runtime, bin_dir, make = setup
    out_of_usage(bin_dir / 'codex')
    json_result(bin_dir / 'claude')
    ticks = []
    decide(make(on_step=lambda: ticks.append(1)), runtime)
    assert len(ticks) >= 4


def test_every_call_is_archived_with_its_prompt_and_provider(setup):
    root, runtime, bin_dir, make = setup
    codex_ok(bin_dir / 'codex')
    chain = make()
    decide(chain, runtime)
    meta = next((root / 'logs/llm/inbox').rglob('meta.json'))
    data = json.loads(meta.read_text())
    assert data['status'] == 'done' and data['provider'] == 'codex' and data['order'] == list(model_chain.ORDER)


@pytest.mark.parametrize('value', [
    {'order': ['gemini']}, {'order': ['codex', 'codex']}, {'order': []}, {'other': 1},
    {'local': {'start': 'shell'}}, {'local': {'start': 'command'}},
    {'local': {'command': ['relative/path']}}, {'local': {'command': 'start-model'}}, {'local': {'command': ['/a', 'b\0c']}}])
def test_settings_refuse_what_they_cannot_honor(value):
    with pytest.raises(ValueError):
        checked_config(value)


def test_settings_default_to_the_prescribed_order_and_a_damaged_file_is_an_error(tmp_path, monkeypatch):
    monkeypatch.delenv('READER_MODEL_CHAIN', raising=False)
    (tmp_path / '.reader').mkdir()
    assert read_config(tmp_path)['order'] == ['codex', 'claude', 'agy', 'local']
    assert read_config(tmp_path)['local']['start'] == 'lmstudio'
    (tmp_path / model_chain.CONFIG).write_text('{"order": ["nope"]}')
    with pytest.raises(ValueError):
        read_config(tmp_path)


def test_only_this_macs_browser_sees_or_sets_the_start_command(tmp_path, monkeypatch):
    monkeypatch.delenv('READER_MODEL_CHAIN', raising=False)
    (tmp_path / '.reader').mkdir()
    local, tailnet = {'via': 'local'}, {'via': 'tailscale', 'login': 'a@example.com'}
    saved = {'start': 'command', 'command': ['/usr/local/bin/start-model', 'qwen'], 'model': ''}
    assert model_chain.configure(tmp_path, {'local': saved}, local)['config']['local']['command'] == saved['command']
    seen = model_chain.settings_view(tmp_path, tailnet)
    assert 'command' not in seen['config']['local'] and seen['can_edit_command'] is False
    with pytest.raises(ValueError, match='browser on this Mac'):
        model_chain.configure(tmp_path, {'local': {'start': 'command', 'command': ['/bin/sh', '-c', 'anything']}}, tailnet)
    assert read_config(tmp_path)['local']['command'] == saved['command']
    model_chain.configure(tmp_path, {'order': ['claude', 'local'], 'local': {'start': 'off'}}, tailnet)
    kept = read_config(tmp_path)
    assert kept['order'] == ['claude', 'local'] and kept['local']['start'] == 'off' and kept['local']['command'] == saved['command']


def test_a_fallback_is_told_it_stands_in_and_codex_is_not(setup):
    root, runtime, bin_dir, make = setup
    seen = bin_dir / 'prompt.txt'
    cli(bin_dir / 'codex', 'pathlib.Path(' + repr(str(bin_dir / 'codex-prompt.txt')) + ').write_text(sys.stdin.read())\nprint("usage limit", file=sys.stderr)\nsys.exit(1)\n')
    cli(bin_dir / 'claude', 'pathlib.Path(' + repr(str(seen)) + ').write_text(sys.stdin.read())\nprint(' + repr(json.dumps({'structured_output': ANSWER})) + ')\n')
    work = runtime / 'editorial'
    work.mkdir()
    assert make().decide('Classify.', SCHEMA, lambda value: value, work, role='librarian') == (ANSWER, 'claude')
    assert (bin_dir / 'codex-prompt.txt').read_text() == 'Classify.'
    prompt = seen.read_text()
    assert prompt.startswith('The usual Reader intake model is out of office') and 'You are not the librarian' in prompt and prompt.endswith('Classify.')
    assert ('claude', 'stand-in') in states(runtime)
    steps = json.loads((runtime / model_chain.STATE).read_text())['steps']
    assert 'Codex, the librarian, is away. Claude Code is standing in.' in [s['message'] for s in steps]
    assert json.loads(next((root / 'logs/llm/inbox').rglob('meta.json')).read_text())['stand_in'] is True


def test_no_role_means_no_stand_in_note(setup):
    root, runtime, bin_dir, make = setup
    seen = bin_dir / 'prompt.txt'
    cli(bin_dir / 'claude', 'pathlib.Path(' + repr(str(seen)) + ').write_text(sys.stdin.read())\nprint(' + repr(json.dumps({'structured_output': ANSWER})) + ')\n')
    write_config(root, {'order': ['claude']})
    decide(make(), runtime)
    assert seen.read_text() == 'Classify.'


def test_the_settings_page_shows_what_is_saved_not_a_process_override(tmp_path, monkeypatch):
    (tmp_path / '.reader').mkdir()
    monkeypatch.setenv('READER_MODEL_CHAIN', 'codex')
    assert model_chain.settings_view(tmp_path)['config']['order'] == list(model_chain.ORDER)
    assert read_config(tmp_path)['order'] == ['codex']


def test_only_limits_a_decision_to_the_named_providers(setup):
    root, runtime, bin_dir, make = setup
    json_result(bin_dir / 'claude', 'pathlib.Path(' + repr(str(bin_dir / 'claude-ran')) + ').write_text("")')
    work = runtime / 'editorial'
    work.mkdir()
    assert make(client=FakeClient()).decide('Classify.', SCHEMA, lambda value: value, work, only=('local',)) == (ANSWER, 'local')
    assert not (bin_dir / 'claude-ran').exists()
    write_config(root, {'order': ['claude']})
    with pytest.raises(ValueError, match='No permitted model'):
        make().decide('Classify.', SCHEMA, lambda value: value, work, only=('local',))


def test_a_local_null_for_a_string_field_becomes_empty_but_other_shapes_stay_wrong(setup):
    root, runtime, bin_dir, make = setup
    write_config(root, {'order': ['local']})
    schema = {'type': 'object', 'properties': {'title': {'type': 'string'}, 'reason': {'type': 'string'}}, 'required': ['title', 'reason']}
    work = runtime / 'editorial'
    work.mkdir()
    client = FakeClient(json.dumps({'title': 'T', 'reason': None}))
    assert make(client=client).decide('Classify.', schema, lambda value: value, work)[0] == {'title': 'T', 'reason': ''}
    assert 'never null' in client.asked[0][1][0]['content']
    assert make(client=FakeClient(json.dumps({'title': 7, 'reason': None}))).decide('Classify.', schema, lambda value: value, work)[0]['title'] == 7


def test_optional_native_timeout_still_tries_chat(setup) -> None:
    class Timeout(FakeClient):
        def native_models(self, timeout=1.5):
            raise TimeoutError('optional endpoint')

    root, runtime, _, make = setup
    write_config(root, {'order': ['local'], 'local': {'model': 'small-model'}})
    client = Timeout()
    assert decide(make(client=client), runtime) == (ANSWER, 'local')
    assert client.asked[0][0] == 'small-model'


def test_oversize_hint_without_server_text() -> None:
    from io import BytesIO
    from types import SimpleNamespace
    from reader_mcp.local_model import Client

    for prefix, expected in [(b'No models loaded', True), (b'Unknown', False)]:
        response = SimpleNamespace(status=400, read=BytesIO(prefix + b' discarded' * 600).read)
        error = Client().http_failure(response)
        assert error.no_models_loaded is expected
        assert 'discarded' not in str(error) and 'omitted' in str(error)


def test_startup_limits_discovery_and_retry_to_remaining_budget(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from reader_mcp import model_chain
    elapsed = [0.0]
    timeouts = []

    def models(timeout=1.5):
        timeouts.append(timeout)
        if len(timeouts) == 1:
            return []
        raise ConnectionError('still starting')

    def sleep(seconds):
        elapsed[0] += seconds

    monkeypatch.setattr(model_chain, 'time', SimpleNamespace(monotonic=lambda: elapsed[0], sleep=sleep))
    client = SimpleNamespace(loopback=True, lmstudio=True, models=models,
                             native_models=lambda timeout=1.5: timeouts.append(timeout) or [])
    cli = SimpleNamespace(path='fake', load=lambda name: None)
    chain = model_chain.Chain(tmp_path, tmp_path, 'art', cli=cli, reporter=lambda _: None)
    with pytest.raises(TimeoutError):
        chain.start_local(client, {'start': 'lmstudio', 'model': 'writer'}, deadline=0.25)
    assert timeouts == [0.25, 0.25, 0.25]
    assert elapsed == [0.25]
