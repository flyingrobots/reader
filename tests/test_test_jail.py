"""The sandbox runner refuses to start when it cannot protect the live Reader (#247)."""
import importlib.util
import json
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location('test_jail', Path(__file__).resolve().parents[1] / 'scripts/test_jail.py')
test_jail = importlib.util.module_from_spec(spec)
spec.loader.exec_module(test_jail)


def test_a_checkout_inside_a_protected_path_is_refused(tmp_path):
    with pytest.raises(test_jail.JailError, match='overlap'):
        test_jail.protected_paths(root=tmp_path / 'checkout', extra=[tmp_path])


def test_an_unreadable_service_record_is_refused(tmp_path, monkeypatch):
    record = tmp_path / 'service.json'
    record.write_text('{not json')
    monkeypatch.setattr(test_jail, 'SERVICE', record)
    with pytest.raises(test_jail.JailError, match='service record'):
        test_jail.protected_paths(root=tmp_path / 'checkout')


def test_the_service_record_names_the_vault_and_port_to_protect(tmp_path, monkeypatch):
    record = tmp_path / 'service.json'
    record.write_text('{"vault": "/srv/example-vault", "live": "/srv/example-live", "port": 9123}')
    monkeypatch.setattr(test_jail, 'SERVICE', record)
    protected = test_jail.protected_paths(root=tmp_path / 'checkout')
    assert Path('/srv/example-vault') in protected and Path('/srv/example-live') in protected
    assert 9123 in test_jail.denied_ports()


def test_the_vault_this_checkout_is_bound_to_is_protected(tmp_path, monkeypatch):
    """A `reader` command without --root falls back to the checkout binding (#451), so a test must not reach it."""
    monkeypatch.setattr(test_jail, 'SERVICE', tmp_path / 'no-service.json')
    monkeypatch.delenv('READER_ROOT', raising=False)
    checkout = tmp_path / 'checkout'
    (checkout / '.reader').mkdir(parents=True)
    (checkout / '.reader/config.json').write_text('{"vault": "/srv/example-bound-vault"}')
    assert Path('/srv/example-bound-vault') in test_jail.protected_paths(root=checkout)
    (checkout / '.reader/config.json').write_text('{not json')
    with pytest.raises(test_jail.JailError, match='config.json'):
        test_jail.protected_paths(root=checkout)



def test_host_user_default_vault_and_settings_are_protected(tmp_path, monkeypatch):
    monkeypatch.setattr(test_jail, 'SERVICE', tmp_path / 'no-service.json')
    host_settings = tmp_path / 'host-settings'
    host_settings.mkdir()
    host_vault = tmp_path / 'private-example'
    binding = host_settings / 'config.json'
    binding.write_text(json.dumps({'vault': str(host_vault)}))
    monkeypatch.setenv('READER_CONFIG_DIR', str(host_settings))

    protected = test_jail.protected_paths(root=tmp_path / 'checkout')
    assert binding in protected and host_vault in protected

    monkeypatch.setattr(test_jail, 'toolchain_path', lambda _: '/bin')
    monkeypatch.setattr(test_jail, 'speech_socket', lambda: '')
    run = tmp_path / 'run'
    env = test_jail.environment(tmp_path / 'checkout', run, protected, (), ())
    assert Path(env['READER_CONFIG_DIR']).is_relative_to(run)


def test_a_nondefault_child_signal_disposition_is_refused_before_launch(monkeypatch: pytest.MonkeyPatch) -> None:
    import signal
    monkeypatch.setattr(test_jail.signal, 'getsignal', lambda signum: signal.SIG_IGN)
    monkeypatch.setattr(test_jail, 'prepare', lambda *args: pytest.fail('Refusal must precede run preparation'))
    with pytest.raises(test_jail.JailError, match='SIGCHLD must use its default disposition'):
        test_jail.run_jailed(['never-launched'])
