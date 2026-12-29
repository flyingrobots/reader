"""Model IDs at the point of use. A selection never enables a provider or grants tools."""
import fcntl
import json
from pathlib import Path
from threading import Lock

from . import voices
from .local_model import model_id
from .portable_links import atomic

FILE = '.reader/task-models.json'
LIMIT = 128 * 1024
_SAVE = Lock()
INBOX = {
    'collection': 'Choose a collection', 'filing': 'Classify a full arrival',
    'metadata': 'Read split metadata', 'inventory': 'Read large inventory parts',
    'synthesis': 'Combine observations',
}
TURNS = {
    'turn': 'Article reply', 'listen': 'Listen for a follow-up', 'chime_in': 'Join a conversation',
    'quiz': 'Write a quiz', 'quiz-review': 'Review quiz answers', 'prompt': 'Run an article prompt',
}
ART = {'art_brief': 'Write the brief', 'art_scene': 'Compose the scene', 'art_repair': 'Repair the scene'}
JOBS = {'coding': 'Host worktree', 'container': 'Devcontainer'}
AGENTS = {'codex': 'Codex', 'claude': 'Claude Code'}
PROVIDERS = {**AGENTS, 'agy': 'agy', 'local': 'Local model'}


def checked(value: object) -> dict[str, dict[str, str]]:
    """Accept sparse overrides only. A model is one argument, never a shell fragment."""
    if not isinstance(value, dict):
        raise ValueError('Expected a mapping of tasks to models')
    result = {}
    for task, entries in value.items():
        if task not in (*INBOX, *TURNS, *ART, *JOBS, 'sanity') or not isinstance(entries, dict):
            raise ValueError('Unknown task or malformed model selection')
        slots = {}
        for slot, model in entries.items():
            voice = isinstance(slot, str) and slot.startswith('voice:') and 6 < len(slot) <= 106
            if task in INBOX:
                valid = slot in PROVIDERS or (slot == 'first' and isinstance(model, str) and model in PROVIDERS)
            elif task in JOBS:
                valid = slot in AGENTS
            else:
                valid = (slot == 'local' and (task in ART or task == 'sanity')) or (voice and task != 'sanity')
            if not valid:
                raise ValueError('Unknown model slot for ' + task)
            if model != '':
                from .model_chain import CLAUDE_MODEL
                if slot == 'claude' and isinstance(model, str) and CLAUDE_MODEL.fullmatch(model):
                    slots[slot] = model
                else:
                    slots[slot] = model_id(model)
        if slots:
            result[task] = slots
    return result


def read(root: Path) -> dict[str, dict[str, str]]:
    path = Path(root) / FILE
    if path.is_symlink():
        raise ValueError('Task model settings cannot be a symbolic link')
    if not path.exists():
        return {}
    if not path.is_file() or path.stat().st_size > LIMIT:
        raise ValueError('Expected a small task model settings file')
    return checked(json.loads(path.read_text(encoding='utf-8')))


def selection(root: Path, task: str, slot: str) -> str:
    return read(root).get(task, {}).get(slot, '')


def adapter(voice: dict) -> str:
    """Never infer model flags from a stream format. Custom CLIs can declare a model argument."""
    args = voice.get('argv', [])
    if any(a == '-m' and b == 'reader_mcp.llm_check' for a, b in zip(args, args[1:])):
        return 'local'
    if '--model' in args or any(a.startswith('--model=') for a in args):
        return 'flag'
    if '{model}' in args and voice.get('model'):
        return 'placeholder'
    name = Path(voice.get('cli') or '').name
    return name if name in ('codex', 'claude', 'agy', 'grok') else ''


def routed_voice(root: Path, voice: dict, task: str) -> dict:
    """Copy the registry entry for this invocation. Preserve permission and prompt arguments."""
    kind = adapter(voice)
    if not kind:
        return voice
    model = selection(root, task, 'voice:' + voice['name'])
    args = voice['argv'].copy()
    if '{model}' in args:
        model = model or model_id(voice.get('model'))
        args = [model if arg == '{model}' else arg for arg in args]
    elif not model:
        return voice
    else:
        flags = ['--model', '-m'] if kind in ('codex', 'claude', 'grok') else ['--model']
        for index, arg in enumerate(args):
            if arg in flags:
                if index + 1 == len(args) or args[index + 1].startswith(('-', '{')):
                    raise ValueError('Missing model argument for ' + voice['name'])
                args[index + 1] = model
                break
            if arg.startswith('--model='):
                args[index] = '--model=' + model
                break
        else:
            offset = 1 if args[:1] == ['exec'] else 0
            if kind == 'local':
                offset = args.index('reader_mcp.llm_check') + 1
            args[offset:offset] = ['--model', model]
    return {**voice, 'argv': args, 'model': model}


def catalog(root: Path) -> list[dict]:
    """Offer only the callers that exist in this vault, without exposing CLI arguments."""
    rows = []

    def group(label: str, tasks: dict, slots: dict) -> None:
        if slots:
            for name, title in tasks.items():
                rows.append({'name': name, 'title': title, 'group': label, 'slots': slots})

    registered = voices.Registry(root).load()['voices']
    agents = {'voice:' + v['name']: v['name'] for v in registered if not v['manual'] and adapter(v)}
    group('Inbox', INBOX, PROVIDERS)
    group('Conversation', TURNS, agents)
    group('Article art', ART, {'local': 'Local model', **agents})
    group('Coding jobs', JOBS, AGENTS)
    group('Diagnostics', {'sanity': 'LLM Sanity Check'}, {'local': 'Local model'})
    return rows


def view(root: Path) -> dict:
    from .model_chain import saved_config
    filing = saved_config(root)
    return {'tasks': catalog(root), 'models': read(root), 'order': filing['order'],
            'defaults': {'local': filing['local']['model'], 'claude': filing['claude']['model']}}


def configure(root: Path, request: dict) -> dict:
    lock = Path(root) / '.reader/task-models.lock'
    lock.parent.mkdir(parents=True, exist_ok=True)
    with _SAVE, lock.open('a') as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError('Another server is saving task models. Reload before saving.') from None
        return _save(root, request)


def _save(root: Path, request: dict) -> dict:
    if not isinstance(request, dict) or set(request) != {'models', 'previous'}:
        raise ValueError('Expected task models and previous settings')
    models = checked(request['models'])
    tasks = catalog(root)
    available = {row['name']: row['slots'] for row in tasks}
    previous = read(root)
    if request['previous'] != previous:
        raise ValueError('Task models changed in another window. Reload before saving.')
    for task, entries in models.items():
        for slot, model in entries.items():
            if task in INBOX and slot == 'first':
                continue
            if slot not in available.get(task, {}) and previous.get(task, {}).get(slot) != model:
                raise ValueError('This model choice is no longer available')
    atomic(Path(root) / FILE, models, limit=LIMIT)
    return view(root)
