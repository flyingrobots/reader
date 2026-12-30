"""The coding fixture must leave its caller's URL adapter intact even if setup fails."""
from contextlib import closing
from functools import partial
from pathlib import Path

import pytest

from coding_fixture import URL, World
from reader_mcp import repositories


@pytest.mark.parametrize('conflict', ['worktrees', 'vault/.reader'])
def test_failed_setup_preserves_the_url_adapter_for_the_next_world(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, conflict: str,
) -> None:
    # A distinct caller-owned adapter catches restoration to an import-time default.
    previous = partial(repositories.remote_urls)
    monkeypatch.setattr(repositories, 'remote_urls', previous)
    blocked = tmp_path / 'broken' / conflict
    blocked.parent.mkdir(parents=True)
    blocked.touch()

    with pytest.raises(FileExistsError) as error:
        World(tmp_path / 'broken')
    assert error.value.filename == str(blocked)
    assert repositories.remote_urls is previous

    fresh = tmp_path / 'fresh'
    fresh.mkdir()
    with closing(World(fresh)) as world:
        assert repositories.remote_urls(world.checkout, 'origin') == [URL]
    assert repositories.remote_urls is previous
