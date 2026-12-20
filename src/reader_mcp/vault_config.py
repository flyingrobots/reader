"""Which vault a command uses (docs/separate-vault.md, ADR 0005).

The order is `--root`, `READER_ROOT`, the user-level default, then the checkout's `.reader/config.json` written by
scripts/install.py. Standard library only and self-contained: scripts/reader_paths.py loads this file by path.
"""
import json
import os
from pathlib import Path
import sys
import tempfile
from typing import NamedTuple, Optional

CHECKOUT = Path(__file__).resolve().parents[2]
LIMIT = 64 * 1024
GIT_OVERRIDE_VARS = (
    'GIT_DIR',
    'GIT_WORK_TREE',
    'GIT_INDEX_FILE',
    'GIT_OBJECT_DIRECTORY',
    'GIT_ALTERNATE_OBJECT_DIRECTORIES',
    'GIT_COMMON_DIR',
)


def git_env(environ=None):
    """Return a copy of the environment with inherited Git location overrides stripped and prompts disabled."""
    source = os.environ if environ is None else environ
    env = {k: v for k, v in source.items() if k not in GIT_OVERRIDE_VARS}
    env.setdefault('GIT_TERMINAL_PROMPT', '0')
    return env


class Resolved(NamedTuple):
    vault: Path
    rule: str  # '--root', 'READER_ROOT', 'user-default' or 'checkout'
    file: Optional[Path]  # the settings file that named the vault, for the last two rules


def config_dir(environ=None, platform=None):
    """The user's Reader settings directory: READER_CONFIG_DIR, else an absolute XDG_CONFIG_HOME, else the platform's."""
    environ = os.environ if environ is None else environ
    if environ.get('READER_CONFIG_DIR'):
        return Path(environ['READER_CONFIG_DIR']).expanduser()
    if os.path.isabs(environ.get('XDG_CONFIG_HOME') or ''):
        return Path(environ['XDG_CONFIG_HOME']) / 'reader'
    home = Path(environ.get('HOME') or Path.home())
    if (platform or sys.platform) == 'darwin':
        return home / 'Library/Application Support/Reader'
    return home / '.config/reader'


def default_file(environ=None):
    return config_dir(environ) / 'config.json'


def read_settings(file):
    """The settings object in `file`, or {} when there is no file. A damaged file is an error, never empty settings."""
    file = Path(file)
    if not file.exists():
        return {}
    try:
        text = file.read_text(encoding='utf-8') if file.stat().st_size <= LIMIT else None
        settings = json.loads(text) if text is not None else None
    except (OSError, ValueError) as exc:
        raise ValueError(f'Cannot read the Reader settings file {file}: {exc}') from exc
    if not isinstance(settings, dict) or not isinstance(settings.get('vault', ''), str):
        raise ValueError(f'The Reader settings file {file} is not a JSON object with a "vault" path')
    trusted = settings.get('trusted_repos')
    if trusted is not None and (not isinstance(trusted, list) or not all(isinstance(item, str) for item in trusted)):
        raise ValueError(f'The Reader settings file {file} has an invalid "trusted_repos" list')
    return settings


def _write_settings(file, settings):
    file = Path(file)
    file.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=file.parent, prefix='.config-', suffix='.tmp')
    try:
        with os.fdopen(handle, 'w', encoding='utf-8') as out:
            json.dump(settings, out, indent=2)
            out.write('\n')
            out.flush()
            os.fsync(out.fileno())
        os.replace(temporary, file)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise
    return file


def read_default(environ=None):
    """The vault path recorded as the user-level default, or None."""
    return read_settings(default_file(environ)).get('vault') or None


def record_default(vault, environ=None):
    """Make `vault` the user-level default and return the settings file. Other settings in the file are kept.

    The path is stored absolute but unresolved, so a default that is a symbolic link follows the link when used."""
    path = Path(os.path.abspath(Path(vault).expanduser()))
    if not path.is_dir():
        raise ValueError(f'{path} is not a directory')
    file = default_file(environ)
    settings = read_settings(file) | {'vault': str(path)}
    return _write_settings(file, settings)


def is_trusted_repo(vault, environ=None):
    """Return True only when `vault` is explicitly recorded in user-local trusted_repos."""
    resolved = str(Path(vault).expanduser().resolve())
    trusted = read_settings(default_file(environ)).get('trusted_repos') or []
    return any(str(Path(item).expanduser().resolve()) == resolved for item in trusted)


def record_trusted_repo(vault, environ=None):
    """Record `vault` as explicitly trusted for Reader Git operations outside the vault itself."""
    resolved = str(Path(vault).expanduser().resolve())
    file = default_file(environ)
    settings = read_settings(file)
    trusted = list(settings.get('trusted_repos') or [])
    if not any(str(Path(item).expanduser().resolve()) == resolved for item in trusted):
        trusted.append(resolved)
    return _write_settings(file, settings | {'trusted_repos': trusted})


def resolve(root=None, environ=None):
    """The vault and the rule that selected it, or None when no rule names one.

    A default that names a missing directory is an error: falling through would silently select another vault."""
    environ = os.environ if environ is None else environ
    for rule, value in (('--root', root), ('READER_ROOT', environ.get('READER_ROOT'))):
        if value:
            return Resolved(Path(value).expanduser().resolve(), rule, None)
    for rule, file in (('user-default', default_file(environ)), ('checkout', CHECKOUT / '.reader/config.json')):
        value = read_settings(file).get('vault')
        if value:
            vault = Path(value).expanduser().resolve()
            if not vault.is_dir():
                raise ValueError(f'The vault {value} named in {file} is not a directory. '
                                 'Run `reader config vault PATH` to choose another, or pass --root PATH.')
            return Resolved(vault, rule, file)
    return None
