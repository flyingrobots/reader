"""One-shot WASI debate. Only a completed round can become prompt context."""

import argparse
import json
import os
import selectors
import shutil
import signal
import subprocess
import time
from collections.abc import Callable
from pathlib import Path

MAX_REPLY = 8192


def register(parser: argparse.ArgumentParser) -> None:
    command = parser.add_subparsers(required=True).add_parser("run")
    command.add_argument("--topic", required=True)
    command.add_argument("--rounds", type=int, required=True, help="1–8 rounds")
    command.add_argument(
        "--timeout", type=int, required=True, help="1–60 seconds per turn"
    )
    command.add_argument(
        "--participant",
        action="append",
        required=True,
        help="WASI module path, repeat for each of 2–8 seats",
    )


class TurnFailure(Exception):
    """A public reason code, never guest diagnostics."""


def _exchange(
    child: subprocess.Popen[bytes],
    prompt: bytes,
    deadline: float,
    cancelled: Callable[[], bool],
) -> str:
    writer, reader = child.stdin, child.stdout
    if writer is None or reader is None:
        raise TurnFailure("pipe")
    output = bytearray()
    with selectors.DefaultSelector() as events:
        os.set_blocking(writer.fileno(), False)
        events.register(writer, selectors.EVENT_WRITE)
        events.register(reader, selectors.EVENT_READ)
        while True:
            if cancelled():
                raise TurnFailure("cancelled")
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TurnFailure("timeout")
            if reader.closed and child.poll() is not None:
                break
            for key, _ in events.select(min(remaining, 0.05)):
                if key.fileobj is writer:
                    try:
                        prompt = prompt[os.write(writer.fileno(), prompt) :]
                    except BrokenPipeError:
                        prompt = b""
                    if not prompt:
                        events.unregister(writer)
                        writer.close()
                else:
                    data = os.read(reader.fileno(), MAX_REPLY + 1)
                    if not data:
                        events.unregister(reader)
                        reader.close()
                    output.extend(data)
                    if len(output) > MAX_REPLY:
                        raise TurnFailure("output")
    if child.returncode:
        raise TurnFailure("exit")
    try:
        reply = output.decode()
    except UnicodeDecodeError as exc:
        raise TurnFailure("output") from exc
    if not reply.strip():
        raise TurnFailure("output")
    return reply


def _turn(
    runtime: str,
    module: str,
    prompt: bytes,
    timeout: int,
    cancelled: Callable[[], bool],
) -> str:
    argv = [
        runtime,
        "run",
        "-C",
        "cache=n,parallel-compilation=n",
        "-W",
        "fuel=1000000000,max-memory-size=67108864,max-memories=1,threads=n",
        "-S",
        "inherit-network=n,tcp=n,udp=n,allow-ip-name-lookup=n",
        module,
    ]
    deadline = time.monotonic() + timeout
    with subprocess.Popen(
        argv,
        cwd="/",
        env={},
        start_new_session=True,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    ) as child:
        try:
            return _exchange(child, prompt, deadline, cancelled)
        finally:
            if child.poll() is None:
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass


def run(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    """Emit only sealed rounds, with a failure location for interrupted runs."""
    if not (
        1 <= args.rounds <= 8
        and 2 <= len(args.participant) <= 8
        and 1 <= args.timeout <= 60
        and args.topic.strip()
        and len(args.topic.encode(errors="surrogatepass")) <= 4096
    ):
        parser.error("invalid debate budget or topic")
    runtime = shutil.which("wasmtime")
    if not runtime:
        parser.error("debate run requires Wasmtime on PATH")
    runtime = os.path.abspath(runtime)
    modules = [Path(path).absolute() for path in args.participant]
    if any(
        not path.is_file() or path.suffix not in (".wasm", ".wat") for path in modules
    ):
        parser.error("participants must be .wasm or .wat files")

    stopped = False

    def cancel(signum: int, frame: object) -> None:
        nonlocal stopped
        stopped = True

    rounds: list[list[dict[str, str | int]]] = []
    result = {"version": 1, "topic": args.topic, "rounds": rounds}
    handlers = {
        sig: signal.signal(sig, cancel) for sig in (signal.SIGINT, signal.SIGTERM)
    }
    try:
        for number in range(1, args.rounds + 1):
            pending = []
            previous = rounds[-1] if rounds else []
            for seat, module in enumerate(modules, 1):
                if stopped:
                    raise TurnFailure("cancelled")
                prompt = json.dumps(
                    {
                        "version": 1,
                        "topic": args.topic,
                        "round": number,
                        "participant": seat,
                        "previous": previous,
                    }
                ).encode()
                reply = _turn(
                    runtime, str(module), prompt, args.timeout, lambda: stopped
                )
                if stopped:
                    raise TurnFailure("cancelled")
                pending.append({"participant": seat, "text": reply})
            rounds.append(pending)
    except (TurnFailure, OSError) as exc:
        reason = str(exc) if isinstance(exc, TurnFailure) else "runtime"
        failure = {"round": number, "participant": seat, "reason": reason}
        print(json.dumps(dict(result, status="partial", failure=failure)))
        return 130 if reason == "cancelled" else 1
    finally:
        for sig, handler in handlers.items():
            signal.signal(sig, handler)
    print(json.dumps(dict(result, status="complete")))
    return 0
