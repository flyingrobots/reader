"""The built wheel, installed outside the checkout, runs `reader` (#450).

`uv tool install` builds a wheel and installs it into its own environment, so the command then runs
without the checkout. These tests build the same wheel with the declared backend, install it with pip
into a fresh virtual environment under the test's temporary directory, and run the console script from
a working directory that is not a Git repository and has a space in its path.

Nothing here uses the network. The build backend comes from the development environment, and the
runtime dependencies are lent to the fresh environment by path. The checkout's `src` is never on that
path, so a file missing from the wheel is missing from the run.
"""
import os
from pathlib import Path
import re
import subprocess
import sys
import sysconfig
import tomllib
import venv
import zipfile

import pytest

CHECKOUT = Path(__file__).resolve().parents[1]
PACKAGE = 'src/reader_mcp/'


def clean_env(home):
    """The caller's environment without the checkout: conftest pins PYTHONPATH to `src` for other tests."""
    env = {k: v for k, v in os.environ.items() if k not in ('PYTHONPATH', 'READER_ROOT', 'VIRTUAL_ENV')}
    return dict(env, HOME=str(home))


def files(root):
    """Every file of a demo vault except Git's own store and rebuildable caches, whose names vary by run."""
    skip = {'.git', '.reader', '__pycache__'}
    stamp = re.compile(r'/\d{8}T\d{6}Z-([0-9a-f]+)/')
    return sorted(
        stamp.sub(r'/<timestamp>-\1/', str(p.relative_to(root)))
        for p in root.rglob('*')
        if p.is_file() and not skip & set(p.relative_to(root).parts)
    )


@pytest.fixture(scope='module')
def wheel(tmp_path_factory):
    out = tmp_path_factory.mktemp('dist')
    subprocess.run([sys.executable, '-m', 'hatchling', 'build', '-t', 'wheel', '-d', str(out)],
                   cwd=CHECKOUT, check=True, capture_output=True, text=True, timeout=300)
    [built] = out.glob('*.whl')
    return built


@pytest.fixture(scope='module')
def installed(wheel, tmp_path_factory):
    """A fresh environment holding only the wheel, plus the place to run it from."""
    base = tmp_path_factory.mktemp('install')
    home = base / 'home'
    work = base / 'not a repository'
    work.mkdir(parents=True)
    home.mkdir()
    target = base / 'env'
    venv.EnvBuilder(with_pip=True).create(target)
    python = target / 'bin/python'
    env = clean_env(home)
    subprocess.run([str(python), '-m', 'pip', 'install', '--quiet', '--no-index', '--no-deps', '--disable-pip-version-check', str(wheel)],
                   cwd=work, env=env, check=True, capture_output=True, text=True, timeout=300)
    site = Path(subprocess.run([str(python), '-c', 'import sysconfig; print(sysconfig.get_paths()["purelib"])'],
                               cwd=work, env=env, check=True, capture_output=True, text=True).stdout.strip())
    # Dependencies only: a path line adds the directory itself and does not run that directory's own
    # .pth files, so the development environment's editable link to `src` stays out.
    (site / 'reader-test-dependencies.pth').write_text(sysconfig.get_paths()['purelib'] + '\n')
    return {'reader': target / 'bin/reader', 'python': python, 'site': site, 'work': work, 'env': env}


def test_the_wheel_carries_every_tracked_package_file(wheel):
    # Oracle: Git's index. Hatch leaves out what .gitignore matches, so a tracked asset can still be dropped.
    tracked = subprocess.run(['git', '-C', str(CHECKOUT), 'ls-files', '-z', '--', PACKAGE], check=True, capture_output=True, text=True).stdout
    expected = {name[len('src/'):] for name in tracked.split('\0') if name}
    assert len(expected) > 400, 'the package and its web assets are tracked'
    with zipfile.ZipFile(wheel) as archive:
        packed = set(archive.namelist())
    assert sorted(expected - packed) == []


def test_the_installed_command_is_not_the_checkout(installed):
    where = subprocess.run([str(installed['python']), '-c', 'import reader_mcp; print(reader_mcp.__file__)'],
                           cwd=installed['work'], env=installed['env'], check=True, capture_output=True, text=True).stdout.strip()
    assert Path(where).resolve().is_relative_to(installed['site'].resolve())
    assert not Path(where).resolve().is_relative_to(CHECKOUT)


def test_help_runs_from_the_installed_wheel_outside_the_checkout(installed):
    inside = subprocess.run(['git', 'rev-parse', '--is-inside-work-tree'], cwd=installed['work'], env=installed['env'], capture_output=True, text=True)
    assert inside.returncode != 0, 'the working directory is not a Git repository'
    result = subprocess.run([str(installed['reader']), '--help'], cwd=installed['work'], env=installed['env'], capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, result.stderr
    assert 'demo' in result.stdout and 'web' in result.stdout, 'the help lists the commands'


def test_demo_builds_the_same_vault_from_the_installed_wheel(installed, tmp_path):
    packaged = installed['work'] / 'Reader Demo'
    result = subprocess.run([str(installed['reader']), 'demo', '--no-serve', '--dir', str(packaged)],
                            cwd=installed['work'], env=installed['env'], capture_output=True, text=True, timeout=300)
    assert result.returncode == 0, result.stderr
    source = tmp_path / 'Reader Demo'
    checkout = subprocess.run([sys.executable, '-m', 'reader_mcp.cli', 'demo', '--no-serve', '--dir', str(source)],
                              cwd=CHECKOUT, capture_output=True, text=True, timeout=300)
    assert checkout.returncode == 0, checkout.stderr
    assert files(source), 'the checkout run wrote a vault'
    assert files(packaged) == files(source)
    committed = subprocess.run(['git', '-C', str(packaged), 'status', '--porcelain', '--', 'library'], check=True, capture_output=True, text=True, env=installed['env'])
    assert committed.stdout == '', 'the installed build committed its library, as a checkout build does'


def test_the_installed_package_knows_its_version(installed):
    # Oracle: the project metadata the wheel was built from. /api/health reports this value.
    expected = tomllib.loads((CHECKOUT / 'pyproject.toml').read_text())['project']['version']
    result = subprocess.run([str(installed['python']), '-c', 'from reader_mcp.service import code_version; print(code_version())'],
                            cwd=installed['work'], env=installed['env'], capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == expected
