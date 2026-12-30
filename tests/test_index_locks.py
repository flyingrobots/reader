"""Exercise maintenance against a separate open file description holding an index lock."""

import fcntl
import os
import threading
import time
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from typing import TextIO

import pytest

from reader_mcp.browse import Browse
from reader_mcp.catalog import Catalog
from reader_mcp.maintenance import Maintenance


@pytest.fixture
def indexed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("READER_TEST_CLOCK", "2026-10-22T10:00:00Z")
    (tmp_path / "library").mkdir()
    (tmp_path / "library/note.md").write_text("# Note\n", encoding="utf-8")
    (tmp_path / "indexes").mkdir()
    (tmp_path / "indexes/settings.json").write_text("{}", encoding="utf-8")
    Catalog(tmp_path).run("migrate")
    Browse(tmp_path).run()
    return tmp_path


def watch_lock(
    path: Path, monkeypatch: pytest.MonkeyPatch, proceed: threading.Event | None = None
) -> Future[threading.Thread]:
    """Identify the actual lock contender even if it finishes before the test resumes."""
    attempted: Future[threading.Thread] = Future()
    owner = path.stat()
    flock = fcntl.flock

    def observe(file: TextIO | int, operation: int) -> None:
        fd = file if isinstance(file, int) else file.fileno()
        if not attempted.done() and os.path.samestat(os.fstat(fd), owner):
            attempted.set_result(threading.current_thread())
            if proceed is not None:
                assert proceed.wait(3), "Status or admission blocked on the index lock"
        flock(file, operation)

    monkeypatch.setattr(fcntl, "flock", observe)
    return attempted


@pytest.mark.parametrize("index", ["browse", "catalog"])
def test_full_audit_completes_while_index_is_busy(
    indexed: Path, monkeypatch: pytest.MonkeyPatch, index: str
) -> None:
    maintenance = Maintenance(indexed)
    assert maintenance.check((index,)) == {index: "current"}
    prior = maintenance.status()["checks"][index]
    monkeypatch.setenv("READER_TEST_CLOCK", "2026-10-22T11:00:00Z")
    path = indexed / ".reader" / f"{index}.lock"
    before = set(threading.enumerate())
    with path.open("a") as writer:
        fcntl.flock(writer, fcntl.LOCK_EX)
        proceed = threading.Event()
        attempted = watch_lock(path, monkeypatch, proceed)
        job = maintenance.start("check")
        worker = attempted.result(timeout=3)
        try:
            active = maintenance.status()
            assert active["checking"] and active["running"]["id"] == job["id"]
            assert active["checks"][index] == prior
            with pytest.raises(BlockingIOError, match="already running"):
                maintenance.start(index)
        finally:
            proceed.set()
        worker.join(2)
        assert not worker.is_alive(), f"{index} lock stalled the full audit"
        assert not set(threading.enumerate()) - before
        done = maintenance.status()
        assert not done["checking"] and done["running"] is None
        (completed,) = done["jobs"]
        assert completed["state"] == "succeeded"
        assert completed["result"] == {
            "search": "missing",
            "browse": "current",
            "catalog": "current",
            "links": "missing",
            "limits": "ok",
        } | {index: "busy"}
        busy = done["checks"][index]
        assert busy["state"] == "busy"
        assert index in busy["message"].lower() and "retry" in busy["message"].lower()
        assert prior["checked_at"] and prior["built_at"]
        assert busy == prior | {
            "state": "busy",
            "message": busy["message"],
            "attempted_at": busy["attempted_at"],
        }
        assert busy["attempted_at"] > prior["checked_at"]
        assert os.path.samestat(os.fstat(writer.fileno()), path.stat())

    retried = watch_lock(path, monkeypatch)
    maintenance.start("check")
    retry = retried.result(timeout=3)
    retry.join(3)
    assert not retry.is_alive()
    measured = maintenance.status()["checks"][index]
    assert measured["state"] == "current"
    assert measured["checked_at"] > prior["checked_at"]
    assert "attempted_at" not in measured


@pytest.mark.parametrize("index", ["browse", "catalog"])
def test_first_verification_cannot_claim_a_measurement_while_busy(
    indexed: Path, monkeypatch: pytest.MonkeyPatch, index: str
) -> None:
    # Another process owns the lock between publication and verification.
    maintenance = Maintenance(indexed, {index: lambda: {"published": True}})
    path = indexed / ".reader" / f"{index}.lock"
    with path.open("a") as writer:
        fcntl.flock(writer, fcntl.LOCK_EX)
        attempted = watch_lock(path, monkeypatch)
        started = time.monotonic()
        maintenance.start(index)
        worker = attempted.result(timeout=3)
        worker.join(2)
        assert not worker.is_alive(), f"{index} lock stalled verification"
        assert time.monotonic() - started >= 0.5, "Allow a short normal lock wait"
        status = maintenance.status()
        assert status["jobs"][0]["result"] == {"published": True}
        busy = status["checks"][index]
        assert busy["state"] == "busy" and busy["attempted_at"]
        assert busy.get("checked_at") is None and "built_at" not in busy


@pytest.mark.parametrize("previous", [(), ("browse",)], ids=["first", "previously-measured"])
def test_failed_probe_before_contention_never_supplies_a_measurement(
    indexed: Path, monkeypatch: pytest.MonkeyPatch, previous: tuple[str, ...]
) -> None:
    maintenance = Maintenance(indexed)
    assert maintenance.check(previous) == dict.fromkeys(previous, "current")
    prior = maintenance.status()["checks"].get("browse", {})
    settings = indexed / "indexes/settings.json"
    settings.write_text("[]", encoding="utf-8")
    monkeypatch.setenv("READER_TEST_CLOCK", "2026-10-22T11:00:00Z")
    assert maintenance.check(("browse",)) == {"browse": "error"}
    error = maintenance.status()["checks"]["browse"]
    assert "settings" in error["message"]

    with (indexed / ".reader/browse.lock").open("a") as owner:
        fcntl.flock(owner, fcntl.LOCK_EX)
        monkeypatch.setenv("READER_TEST_CLOCK", "2026-10-22T12:00:00Z")
        assert maintenance.check(("browse",)) == {"browse": "busy"}
        busy = maintenance.status()["checks"]["browse"]
    # Only the original successful check can supply a date and counts.
    assert busy.get("checked_at") == error.get("checked_at") == prior.get("checked_at")
    assert busy.get("works") == error.get("works") == prior.get("works")
    assert busy["attempted_at"] > error["attempted_at"]
    settings.write_text("{}", encoding="utf-8")
    assert maintenance.check(("browse",)) == {"browse": "current"}
    recovered = maintenance.status()["checks"]["browse"]
    assert recovered["checked_at"] == busy["attempted_at"]
    assert "attempted_at" not in recovered


@pytest.mark.parametrize("index", ["browse", "catalog"])
def test_writer_still_waits_past_the_check_deadline(
    indexed: Path, monkeypatch: pytest.MonkeyPatch, index: str
) -> None:
    path = indexed / ".reader" / f"{index}.lock"
    write = {
        "browse": Browse(indexed).run,
        "catalog": lambda: Catalog(indexed).run("sync"),
    }
    with ThreadPoolExecutor(max_workers=1) as executor:
        with path.open("a") as owner:
            fcntl.flock(owner, fcntl.LOCK_EX)
            attempted = watch_lock(path, monkeypatch)
            waiting = executor.submit(write[index])
            attempted.result(timeout=3)
            with pytest.raises(TimeoutError):
                waiting.result(timeout=0.7)
        assert waiting.result(timeout=3)["status"] in {"current", "synchronized"}
