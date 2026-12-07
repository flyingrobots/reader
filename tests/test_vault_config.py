"""Which vault `reader` uses without --root: READER_ROOT, the user-level default, then the checkout binding (#451).

Every case injects the configuration directory (READER_CONFIG_DIR) and the checkout, so none reads this
machine's settings."""
import json
import os

import pytest

from reader_mcp import cli, vault_config


def make_vault(path):
    (path / 'library').mkdir(parents=True)
    return path


@pytest.fixture
def world(tmp_path, monkeypatch):
    """Empty settings: no READER_ROOT, an empty configuration directory and an unbound checkout."""
    monkeypatch.delenv('READER_ROOT', raising=False)
    monkeypatch.setenv('HOME', str(tmp_path / 'home'))
    monkeypatch.setenv('READER_CONFIG_DIR', str(tmp_path / 'settings'))
    monkeypatch.setattr(vault_config, 'CHECKOUT', tmp_path / 'code')
    return tmp_path


def run(capsys, *argv):
    """(exit status, stdout as JSON or None) of `reader ARGV`."""
    status = 0
    try:
        cli.main(list(argv))
    except SystemExit as exc:
        status = exc.code
    out = capsys.readouterr().out
    return status, json.loads(out) if out.strip() else None


def bind_checkout(world, vault):
    (world / 'code/.reader').mkdir(parents=True)
    (world / 'code/.reader/config.json').write_text(json.dumps({'vault': str(vault)}))


def test_each_source_in_turn_selects_the_vault(world, capsys, monkeypatch):
    bound, default, named, option = (make_vault(world / name).resolve() for name in ('bound', 'default', 'named', 'option'))
    bind_checkout(world, bound)
    file = str(world / 'code/.reader/config.json')
    assert run(capsys, 'config', 'vault') == (0, {'vault': str(bound), 'rule': 'checkout', 'file': file})
    status, shown = run(capsys, 'config', 'vault', str(default))
    file = str(world / 'settings/config.json')
    assert (status, shown) == (0, {'vault': str(default), 'rule': 'user-default', 'file': file})
    assert run(capsys, 'config', 'vault') == (0, shown)
    monkeypatch.setenv('READER_ROOT', str(named))
    assert run(capsys, 'config', 'vault') == (0, {'vault': str(named), 'rule': 'READER_ROOT', 'file': None})
    assert run(capsys, '--root', str(option), 'config', 'vault') == (0, {'vault': str(option), 'rule': '--root', 'file': None})


def test_a_command_without_root_uses_the_user_default(world, capsys):
    """`reader status` answers from the default vault: an unknown receipt is that vault's answer, not a usage error."""
    vault = make_vault(world / 'vault')
    assert run(capsys, 'config', 'vault', str(vault))[0] == 0
    request = '00000000-0000-4000-8000-000000000000'
    expected = run(capsys, '--root', str(vault), 'status', request)
    assert expected[0] in (0, 1), 'the vault answered'
    assert run(capsys, 'status', request) == expected
    assert run(capsys, 'validate-metadata') == run(capsys, '--root', str(vault), 'validate-metadata')
    assert run(capsys, 'validate-metadata')[0] == 0


def test_no_vault_from_any_rule_names_init_and_root(world, capsys):
    with pytest.raises(SystemExit) as stopped:
        cli.main(['status', 'x'])
    message = capsys.readouterr().err
    assert stopped.value.code == 2
    assert 'reader init' in message and '--root' in message
    with pytest.raises(SystemExit) as stopped:
        cli.main(['config', 'vault'])
    assert stopped.value.code == 2 and 'reader init' in capsys.readouterr().err


def test_a_default_whose_directory_is_gone_stops_the_command(world, capsys):
    """It never falls through to the checkout binding: that would silently select another vault."""
    vault, bound = make_vault(world / 'vault'), make_vault(world / 'bound')
    bind_checkout(world, bound)
    run(capsys, 'config', 'vault', str(vault))
    (vault / 'library').rmdir()
    vault.rmdir()
    for argv in (['config', 'vault'], ['status', 'x']):
        with pytest.raises(SystemExit) as stopped:
            cli.main(argv)
        assert stopped.value.code == 1
        assert str(world / 'settings/config.json') in capsys.readouterr().err


def test_a_default_that_is_a_symbolic_link_follows_its_target(world, capsys):
    first, second = make_vault(world / 'first').resolve(), make_vault(world / 'second').resolve()
    link = world / 'current'
    link.symlink_to(first, target_is_directory=True)
    assert run(capsys, 'config', 'vault', str(link))[1]['vault'] == str(first)
    assert json.loads((world / 'settings/config.json').read_text())['vault'] == str(link), 'the link is recorded, not its target'
    link.unlink()
    link.symlink_to(second, target_is_directory=True)
    assert run(capsys, 'config', 'vault')[1]['vault'] == str(second)


def test_setting_the_default_refuses_what_is_not_a_directory(world, capsys):
    (world / 'note.txt').write_text('not a vault')
    for bad in (world / 'missing', world / 'note.txt'):
        assert run(capsys, 'config', 'vault', str(bad))[0] == 1
    assert not (world / 'settings/config.json').exists()


def test_record_default_keeps_other_settings_and_refuses_a_damaged_file(world):
    vault = make_vault(world / 'vault')
    settings = world / 'settings'
    settings.mkdir()
    (settings / 'config.json').write_text(json.dumps({'vault': '/old', 'later': {'kept': True}}))
    assert vault_config.record_default(vault) == settings / 'config.json'
    assert json.loads((settings / 'config.json').read_text()) == {'vault': str(vault), 'later': {'kept': True}}
    assert os.listdir(settings) == ['config.json'], 'no temporary file is left behind'
    (settings / 'config.json').write_text('{not json')
    with pytest.raises(ValueError):
        vault_config.record_default(vault)
    with pytest.raises(ValueError):
        vault_config.resolve()
    assert (settings / 'config.json').read_text() == '{not json'


@pytest.mark.parametrize('environ, platform, expected', [
    ({'READER_CONFIG_DIR': '/chosen', 'XDG_CONFIG_HOME': '/xdg', 'HOME': '/home/a'}, 'linux', '/chosen'),
    ({'XDG_CONFIG_HOME': '/xdg', 'HOME': '/home/a'}, 'darwin', '/xdg/reader'),
    ({'XDG_CONFIG_HOME': 'relative', 'HOME': '/home/a'}, 'linux', '/home/a/.config/reader'),
    ({'HOME': '/home/a'}, 'linux', '/home/a/.config/reader'),
    ({'HOME': '/Users/a'}, 'darwin', '/Users/a/Library/Application Support/Reader'),
])
def test_the_configuration_directory_follows_the_platform(environ, platform, expected):
    assert str(vault_config.config_dir(environ, platform)) == expected
