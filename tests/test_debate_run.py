"""Synthetic debate participants. No vault, live model or service."""

import json
import os
import shutil
import sys

import pytest

from reader_mcp.cli import main


def invoke(capsys, *modules, rounds=3, timeout=5, code=0):
    args = [
        "debate",
        "run",
        "--topic",
        "garden",
        "--rounds",
        str(rounds),
        "--timeout",
        str(timeout),
    ]
    for module in modules:
        args.extend(["--participant", str(module)])
    with pytest.raises(SystemExit) as result:
        main(args)
    assert result.value.code == code
    return json.loads(capsys.readouterr().out)


@pytest.fixture
def fake(tmp_path, monkeypatch):
    runtime = tmp_path / "wasmtime"
    runtime.write_text(f"""#!{sys.executable}
import json, os, sys, time
from pathlib import Path
assert 'DEBATE_SECRET' not in os.environ
assert os.getcwd() == '/'
module = Path(sys.argv[-1])
prompt = json.load(sys.stdin)
with module.with_suffix('.log').open('a') as stream:
    print(json.dumps([sys.argv[1:], prompt]), file=stream)
if prompt['round'] == 2:
    if module.stem == 'fail': sys.exit(4)
    if module.stem == 'big': print('x'*1000000)
    if module.stem == "blank": print(chr(160)); sys.exit(0)
    if module.stem == "padded": print(chr(160) + "yes "); sys.exit(0)
    if module.stem == 'slow': time.sleep(10)
    if module.stem == 'cancel':
        import signal
        assert os.getppid() == {os.getpid()}
        os.kill({os.getpid()}, signal.SIGINT)
        time.sleep(10)
print(module.stem + str(prompt['round']), end='')
""")
    runtime.chmod(0o700)
    monkeypatch.setenv("DEBATE_SECRET", "hidden")
    monkeypatch.setenv("PATH", str(tmp_path))

    def module(name):
        path = tmp_path / (name + ".wat")
        path.write_text("(module)")
        return path

    return module


def test_sealed_previous_only(fake, capsys):
    modules = [fake("a"), fake("b")]
    result = invoke(capsys, *modules)
    rounds = [
        [{"participant": i, "text": f"{name}{n}"} for i, name in enumerate("ab", 1)]
        for n in range(1, 4)
    ]
    assert result == {
        "version": 1,
        "topic": "garden",
        "status": "complete",
        "rounds": rounds,
    }
    for seat, module in enumerate(modules, 1):
        calls = [
            json.loads(line)
            for line in module.with_suffix(".log").read_text().splitlines()
        ]
        assert len(calls) == 3
        for n, (argv, prompt) in enumerate(calls, 1):
            assert argv[-1] == str(module)
            assert not any(arg.startswith(("--dir", "--env")) for arg in argv)
            assert "inherit-network=n,tcp=n,udp=n,allow-ip-name-lookup=n" in argv
            assert prompt == {
                "version": 1,
                "topic": "garden",
                "participant": seat,
                "round": n,
                "previous": rounds[n - 2] if n > 1 else [],
            }


@pytest.mark.parametrize(
    "name,reason",
    [
        ("fail", "exit"),
        ("big", "output"),
        ("blank", "output"),
        ("slow", "timeout"),
        ("cancel", "cancelled"),
    ],
)
def test_only_sealed_rounds_survive(fake, capsys, name, reason):
    result = invoke(
        capsys, fake("a"), fake(name), timeout=1, code=130 if name == "cancel" else 1
    )
    assert result["status"] == "partial"
    assert result["failure"] == {"round": 2, "participant": 2, "reason": reason}
    assert result["rounds"] == [
        [{"participant": 1, "text": "a1"}, {"participant": 2, "text": name + "1"}]
    ]


@pytest.mark.parametrize(
    "count,rounds,timeout",
    [(1, 1, 1), (9, 1, 1), (2, 0, 1), (2, 9, 1), (2, 1, 0), (2, 1, 61)],
)
def test_invalid_budget_never_starts(fake, capsys, count, rounds, timeout):
    module = fake("a")
    with pytest.raises(SystemExit) as error:
        main(
            [
                "debate",
                "run",
                "--topic",
                "garden",
                "--rounds",
                str(rounds),
                "--timeout",
                str(timeout),
            ]
            + ["--participant", str(module)] * count
        )
    assert error.value.code == 2
    assert "invalid debate budget" in capsys.readouterr().err
    assert not module.with_suffix(".log").exists()


@pytest.mark.skipif(not shutil.which("wasmtime"), reason="requires Wasmtime CLI")
def test_wasi_has_no_preopened_directory(tmp_path, capsys):
    module = tmp_path / "sealed.wat"
    module.write_text("""(module
        (import "wasi_snapshot_preview1" "fd_prestat_get" (func $stat (param i32 i32) (result i32)))
        (import "wasi_snapshot_preview1" "fd_write" (func $write (param i32 i32 i32 i32) (result i32)))
        (memory (export "memory") 1)
        (data (i32.const 32) "ok")
        (func (export "_start")
            (if (i32.eqz (call $stat (i32.const 3) (i32.const 0))) (then unreachable))
            (i32.store (i32.const 0) (i32.const 32))
            (i32.store (i32.const 4) (i32.const 2))
            (drop (call $write (i32.const 1) (i32.const 0) (i32.const 1) (i32.const 8)))))""")
    result = invoke(capsys, module, module, rounds=1)
    assert [turn["text"] for turn in result["rounds"][0]] == ["ok", "ok"]


def test_no_native_fallback_without_wasmtime(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(SystemExit) as error:
        main(
            [
                "debate",
                "run",
                "--topic",
                "garden",
                "--rounds",
                "1",
                "--timeout",
                "1",
                "--participant",
                "a.wasm",
                "--participant",
                "b.wasm",
            ]
        )
    assert error.value.code == 2
    assert "requires Wasmtime" in capsys.readouterr().err


def test_unicode_padding_is_preserved(fake, capsys):
    result = invoke(capsys, fake("a"), fake("padded"), rounds=2)
    assert result["rounds"][1][1]["text"] == "\u00a0yes \n"
