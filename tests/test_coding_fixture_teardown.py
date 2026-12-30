"""The HTTP and container fixtures must restore Git URL resolution, even on setup errors."""
from collections.abc import Iterator
from pathlib import Path
import subprocess

import pytest

from coding_fixture import URL
from reader_mcp import repositories
from test_coding_api import site
from test_coding_container import world
from test_container_registry import registered


@pytest.fixture(autouse=True)
def verify_adapter() -> Iterator[None]:
    previous = repositories.remote_urls
    try:
        yield
        assert repositories.remote_urls is previous
    finally:
        repositories.remote_urls = previous


def test_api_site_temporarily_reads_the_configured_url(site) -> None:
    fixture, _, _ = site
    assert repositories.remote_urls(fixture.checkout, 'origin') == [URL]


@pytest.mark.parametrize(('fixture', 'blocked'), [('world', 'locks.git'), ('registered', 'authority.git')])
def test_fixture_restores_url_adapter_when_store_setup_fails(
    tmp_path: Path, request: pytest.FixtureRequest, fixture: str, blocked: str,
) -> None:
    store = tmp_path / blocked
    store.touch()
    with pytest.raises(subprocess.CalledProcessError) as error:
        request.getfixturevalue(fixture)
    assert error.value.cmd == ['git', 'init', '--bare', str(store)]
