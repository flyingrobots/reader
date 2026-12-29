"""A model choice changes only the named call, and cannot enable a new provider."""
import json
from pathlib import Path

import pytest

from reader_mcp import task_models


def registry(root: Path) -> None:
    (root / 'voices.json').write_text(json.dumps({'schema_version': 1, 'voices': [
        {'name': 'Writer', 'cli': 'codex', 'argv': ['exec', '--sandbox', 'read-only', '-']},
        {'name': 'Note', 'cli': 'python', 'argv': ['-m', 'reader_mcp.llm_check', '--root', '{vault}']},
        {'name': 'Hand', 'manual': True},
        {'name': 'Other', 'cli': 'custom', 'argv': ['--read']},
    ]}))


def test_task_catalog_and_stale_save(tmp_path: Path) -> None:
    registry(tmp_path)
    view = task_models.view(tmp_path)
    rows = {task['name']: task['slots'] for task in view['tasks']}
    assert set(rows) == {'collection', 'filing', 'metadata', 'inventory', 'synthesis',
                         'turn', 'listen', 'chime_in', 'prompt', 'quiz', 'quiz-review',
                         'art_brief', 'art_scene', 'art_repair', 'sanity', 'coding', 'container'}
    assert set(rows['listen']) == {'voice:Writer', 'voice:Note'}
    assert set(rows['art_scene']) == {'voice:Writer', 'voice:Note', 'local'}
    assert set(rows['coding']) == {'codex', 'claude'}
    assert '--sandbox' not in json.dumps(view)
    assert not (tmp_path / task_models.FILE).exists()
    models = {'quiz': {'voice:Writer': 'fast'}, 'quiz-review': {'voice:Writer': 'careful'}}
    task_models.configure(tmp_path, {'models': models, 'previous': {}})
    with pytest.raises(ValueError, match='another window'):
        task_models.configure(tmp_path, {'models': {}, 'previous': {}})
    assert task_models.view(tmp_path)['models'] == models
    updated = task_models.configure(tmp_path, {'models': {'quiz': {'voice:Writer': ''}}, 'previous': models})
    assert updated['models'] == {}


@pytest.mark.parametrize('models', [
    {'unknown': {}}, {'sanity': {'codex': 'model'}}, {'prompt': {'voice:Hand': 'model'}},
    {'coding': {'local': 'never'}}, {'inventory': {'first': 'unknown'}},
    {'listen': {'voice:Writer': '--flag'}}, {'art_brief': {'local': 2}},
    {'collection': {'local': 'x\ny'}}, {'turn': {'voice:Other': 'unsupported'}},
])
def test_invalid_selection_does_not_write(tmp_path: Path, models: dict) -> None:
    registry(tmp_path)
    with pytest.raises(ValueError):
        task_models.configure(tmp_path, {'models': models, 'previous': {}})
    assert not (tmp_path / task_models.FILE).exists()


@pytest.mark.parametrize(('cli', 'args', 'expected'), [
    ('codex', ['exec', '--sandbox', 'read-only', '-'], ['exec', '--model', 'fast', '--sandbox', 'read-only', '-']),
    ('claude', ['-p', '--model', 'old'], ['-p', '--model', 'fast']),
    ('agy', ['-p', '{prompt}'], ['--model', 'fast', '-p', '{prompt}']),
    ('grok', ['-p', '--model=old'], ['-p', '--model=fast']),
    ('python', ['-m', 'reader_mcp.llm_check'], ['-m', 'reader_mcp.llm_check', '--model', 'fast']),
    ('python', ['-m', 'other', '--model', 'old'], ['-m', 'other', '--model', 'fast']),
    ('custom', ['--use', '{model}'], ['--use', 'fast']),
])
def test_voice_override_keeps_invocation_and_identity(tmp_path: Path, cli: str, args: list[str], expected: list[str]) -> None:
    voice = {'name': 'Writer', 'cli': cli, 'argv': args.copy(), 'model': 'old'}
    (tmp_path / '.reader').mkdir()
    (tmp_path / task_models.FILE).write_text('{"listen":{"voice:Writer":"fast"}}')
    result = task_models.routed_voice(tmp_path, voice, 'listen')
    assert result['argv'] == expected
    assert result['model'] == 'fast' and result['name'] == 'Writer'
    assert voice['argv'] == args
    assert task_models.routed_voice(tmp_path, voice, 'turn')['model'] == 'old'
