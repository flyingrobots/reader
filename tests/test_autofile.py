"""Exercise the receipt boundary with synthetic vaults and the real supervisor."""
import json
from uuid import uuid4

import pytest

from reader_mcp import arrival_choices, inbox_runner
from reader_mcp.inbox_view import InboxView
from reader_mcp.store import Store, Submission
from test_inbox_runner import executable
from test_intake import vault


@pytest.fixture(autouse=True)
def installed_reader(monkeypatch, executable):
    monkeypatch.delenv("READER_INBOX", raising=False)
    monkeypatch.setenv("READER_CODEX", str(executable()))


def submit(root):
    request_id = str(uuid4())
    receipt = Store(root).ingest(Submission(request_id=request_id, title="Garden", filename="garden.md",
                                           markdown="# Garden\n\nHow to sow carrots.\n"))
    assert receipt["status"] == "awaiting_filing"
    return request_id


def test_automatic_selection_requires_a_complete_eligible_receipt(vault, executable):
    from reader_mcp.autofile import select
    one, held, changed = [submit(vault) for _ in range(3)]
    arrival_choices.choose(vault, held, "hold")
    (vault / ".reader/inbox" / changed / "garden.md").write_text("edited")
    # The fixture also leaves a plain text drop. It needs deliberate processing.
    view = InboxView(vault)
    assert select(view) == [one]
    assert select(view, {held}) == []
    arrival_choices.choose(vault, held, None)
    assert set(select(view)) == {one, held}


@pytest.mark.parametrize("reason", ["failed", "stopped", "interrupted", "running", "pending.json", "queue.json"])
def test_auto_start_never_resumes_or_overwrites_a_checkpoint(vault, executable, reason):
    request_id = submit(vault)
    runtime = vault / ".reader/inbox-runner"
    marker = runtime / (reason if reason.endswith(".json") else "state.json")
    before = json.dumps(dict(status=reason, message="operator action required"))
    marker.write_text(before)
    assert inbox_runner.run(vault, str(executable()), only={request_id}, automatic=True) == 2
    assert marker.read_text() == before
    assert Store(vault).status(request_id)["status"] == "awaiting_filing"


def test_auto_start_selects_once_and_preserves_receipts(vault, executable):
    from reader_mcp.autofile import select
    fake = executable()
    request_id = submit(vault)
    later = submit(vault)
    assert inbox_runner.run(vault, str(fake), only={request_id}, automatic=True) == 0
    receipt = Store(vault).status(request_id)
    assert (receipt["status"], receipt["integrity"]) == ("filed", "intact")
    assert select(InboxView(vault)) == [later]
    assert (vault / ".reader/inbox/test.md").exists()
    result = json.loads((vault / ".reader/inbox-runner/result.json").read_text())
    assert result["commit"] and result["status"] == "verified"


def test_deferred_bundle_does_not_loop_after_restart(vault):
    from reader_mcp.autofile import remember, select
    first = submit(vault)
    remember(InboxView(vault), [first])
    later = submit(vault)
    assert select(InboxView(vault)) == [later]
    remember(InboxView(vault), [later])
    assert select(InboxView(vault)) == []
    assert InboxView(vault).status()["blocked"] is None  # a manual retry is still possible


def test_unlisted_attachment_and_incomplete_receipt_are_not_submissions(vault):
    from reader_mcp.autofile import select
    extra, invalid = submit(vault), submit(vault)
    (vault / ".reader/inbox" / extra / "new.txt").write_text("still copying")
    (vault / ".reader/inbox" / invalid / "receipt.json").write_text(json.dumps({
        "id": invalid, "reader_receipt": 1, "files": [], "document": "missing.md",
    }))
    assert select(InboxView(vault)) == []


def test_background_consumer_is_opt_in_and_cancellable(vault, monkeypatch):
    from reader_mcp import autofile
    import threading
    checked = threading.Event()
    view = InboxView(vault, environ={})
    monkeypatch.setattr(autofile, "check", lambda inbox, stop: checked.set())
    monkeypatch.setattr(autofile, "INTERVAL", 0.01)
    with autofile.watch(view):
        assert not checked.is_set()
    view.environ["READER_AUTOFILE"] = "1"
    with autofile.watch(view):
        assert checked.wait(timeout=5)
    assert not any(t.name == "reader-autofile" for t in threading.enumerate())


def test_web_check_starts_the_actual_supervisor_and_verifies_delivery(vault):
    from reader_mcp.autofile import check
    from test_inbox_view import wait_for
    view = InboxView(vault)
    delivery = submit(vault)
    check(view)
    state = wait_for(view, {"finished", "failed"})
    assert state["status"] == "finished", state["message"]
    assert state["result"]["filed_count"] == 1
    assert state["result"]["commit"]
    assert Store(vault).status(delivery)["status"] == "filed"
    check(view)
    assert view.state()["run_id"] == state["run_id"]


@pytest.mark.parametrize("change", ["extra", "missing", "replaced"])
def test_automatic_selection_is_bound_through_worker_snapshot(vault, executable, monkeypatch, change):
    from reader_mcp.store import digest, json_bytes
    request_id = submit(vault)
    folder = vault / ".reader/inbox" / request_id
    original = inbox_runner.inventory

    def change_before_inventory(*args, **kwargs):
        receipt = folder / "receipt.json"
        if change == "extra":
            (folder / "late.txt").write_text("outside the delivery")
        elif change == "missing":
            receipt.unlink()
        else:
            data = json.loads(receipt.read_bytes())
            data["provenance"]["project"] = "Replacement"
            data["fingerprint"] = digest(json_bytes({key: data[key] for key in
                                                     ("title", "document", "provenance", "files")}))
            receipt.write_bytes(json_bytes(data))
        return original(*args, **kwargs)

    monkeypatch.setattr(inbox_runner, "inventory", change_before_inventory)
    code = inbox_runner.run(vault, str(executable()), only={request_id}, automatic=True)
    assert code != 0
    assert folder.exists()
    assert not (vault / ".reader/arguments.json").exists()
    assert not (vault / ".reader/inbox-runner/queue.json").exists()


def test_bad_document_field_cannot_block_other_deliveries(vault):
    from reader_mcp.autofile import select
    malformed, good = submit(vault), submit(vault)
    path = vault / ".reader/inbox" / malformed / "receipt.json"
    path.write_text(json.dumps(json.loads(path.read_bytes()) | {"document": []}))
    assert select(InboxView(vault)) == [good]


def test_shutdown_during_selection_aborts_start(vault, monkeypatch):
    import threading
    from reader_mcp import autofile
    own = submit(vault)
    stop = threading.Event()
    view = InboxView(vault)
    starts = []

    def finish_selection(view):
        stop.set()
        return [own]

    monkeypatch.setattr(autofile, "select", finish_selection)
    monkeypatch.setattr(view, "start", lambda **kwargs: starts.append(kwargs))
    monkeypatch.setattr(autofile, "INTERVAL", 0)
    autofile._watch(view, stop)
    assert not starts


def test_publish_follows_an_automatic_run_for_its_own_delivery(vault):
    from reader_mcp.inbox_view import RunConflict
    own, other = submit(vault), submit(vault)
    view = InboxView(vault)
    state = dict(status="running", run_id=str(uuid4()), message="Busy", automatic_arrivals=[own])
    (view.runtime / "state.json").write_text(json.dumps(state))
    assert view.start(arrivals=[own])["run_id"] == state["run_id"]
    with pytest.raises(RunConflict):
        view.start(arrivals=[other])


def test_manual_deferral_stays_deferred_on_automatic_restart(vault, executable):
    from reader_mcp.autofile import select
    delivery = submit(vault)
    fake = executable(output=json.dumps({"choice": "defer", "reason": "No usable text"}))
    assert inbox_runner.run(vault, str(fake), only={delivery}) == 0
    assert Store(vault).status(delivery)["status"] == "awaiting_filing"
    assert select(InboxView(vault)) == []
    assert inbox_runner.run(vault, str(fake), only={delivery}) == 0


def test_auto_check_and_filing_leave_a_later_legacy_drop_in_place(vault, executable):
    from reader_mcp import autofile, intake
    delivery = submit(vault)
    arrival_choices.choose(vault, delivery, "hold")
    path = vault / "inbox/tracked.md"
    path.write_text("Separate manual arrival")
    intake.run_git(vault, "add", "-f", "inbox/tracked.md")
    intake.run_git(vault, "commit", "-qm", "Track a legacy drop")
    autofile.check(InboxView(vault))
    assert path.exists()
    arrival_choices.choose(vault, delivery, None)
    assert inbox_runner.run(vault, str(executable()), only={delivery}, automatic=True) == 0
    assert path.exists()


def test_cancel_while_status_is_loading_prevents_auto_spawn(vault, monkeypatch):
    import threading
    from reader_mcp import autofile
    submit(vault)
    view = InboxView(vault, spawn=lambda *a, **kw: pytest.fail("Started after shutdown"))
    stop = threading.Event()
    original = view.status

    def cancel_during_admission():
        if view.lock.locked():
            stop.set()
        return original()

    monkeypatch.setattr(view, "status", cancel_during_admission)
    autofile.check(view, stop)
    assert stop.is_set()


def test_encryption_and_filing_exclude_each_other(vault, executable):
    import fcntl
    view = InboxView(vault)
    delivery = submit(vault)
    with view.encryption_guard():
        assert inbox_runner.run(vault, str(executable()), only={delivery}, automatic=True) == 2
    with (view.runtime / "run.lock").open("a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        with pytest.raises(ValueError, match="filing run"), view.encryption_guard():
            pytest.fail("Entered encryption during filing")


def test_upload_only_token_cannot_trigger_automatic_model_usage(vault):
    from reader_mcp.autofile import select
    request_id = str(uuid4())
    Store(vault).ingest(Submission(request_id=request_id, title="Token", filename="test.md",
                                   markdown="Token delivery"), uploaded_by="token: fixture")
    assert select(InboxView(vault)) == []


@pytest.mark.parametrize("status", ["finished", "failed", "stopped"])
def test_delayed_publish_reuses_its_last_automatic_attempt(vault, status):
    delivery = submit(vault)
    view = InboxView(vault, spawn=lambda *a, **kw: pytest.fail("Retried after automatic processing"))
    state = dict(status=status, run_id=str(uuid4()), message="Done", automatic_arrivals=[delivery])
    (view.runtime / "state.json").write_text(json.dumps(state))
    assert view.start(arrivals=[delivery])["run_id"] == state["run_id"]


def test_reformatted_receipt_cannot_stall_a_valid_neighbor(vault):
    from reader_mcp.autofile import select
    changed, good = submit(vault), submit(vault)
    path = vault / ".reader/inbox" / changed / "receipt.json"
    path.write_text(json.dumps(json.loads(path.read_bytes())))
    assert select(InboxView(vault)) == [good]


def test_receipt_move_excludes_a_concurrent_status_scan(vault, monkeypatch):
    import fcntl
    from pathlib import Path
    from reader_mcp import intake
    from test_intake import plan_for
    delivery = submit(vault)
    plan = plan_for(vault, "inbox/" + delivery)
    original = Path.rename
    moves = []

    def observe(path, dest):
        if path.name == delivery:
            with (vault / ".reader/ingest.lock").open("a") as reader:
                with pytest.raises(BlockingIOError):
                    fcntl.flock(reader, fcntl.LOCK_EX | fcntl.LOCK_NB)
            moves.append(path)
        return original(path, dest)

    monkeypatch.setattr(Path, "rename", observe)
    intake.apply_plan(vault, vault / ".reader/inbox-runner", plan)
    assert len(moves) == 1
    assert Store(vault).status(delivery)["integrity"] == "intact"


@pytest.mark.parametrize("neighbor", [False, True])
def test_hold_during_inventory_excludes_receipt_from_automatic_run(vault, executable, monkeypatch, neighbor):
    own, held = submit(vault), submit(vault)
    original = inbox_runner.inventory

    def hold_during_inventory(root, *, strict=True):
        if strict:
            arrival_choices.choose(root, held, "hold")
        return original(root, strict=strict)

    monkeypatch.setattr(inbox_runner, "inventory", hold_during_inventory)
    requested = {own, held} if neighbor else {held}
    assert inbox_runner.run(vault, str(executable()), only=requested, automatic=True) == 0
    arrival_choices.choose(vault, held, None)
    view = InboxView(vault)
    state = view.state()
    assert state["automatic_arrivals"] == ([own] if neighbor else [])
    assert Store(vault).status(held)["status"] == "awaiting_filing"
    from test_inbox_view import wait_for
    assert view.start(arrivals=[held])["run_id"] != state["run_id"]
    assert wait_for(view, {"finished", "failed"})["status"] == "finished"
    assert Store(vault).status(held)["status"] == "filed"


def test_tracked_deferral_survives_another_batch_and_status_sweep(vault, executable):
    from reader_mcp import autofile, intake
    first, later = submit(vault), submit(vault)
    tracked = vault / "inbox" / first
    (vault / ".reader/inbox" / first).rename(tracked)
    intake.run_git(vault, "add", "-f", f"inbox/{first}")
    intake.run_git(vault, "commit", "-qm", "Track a receipt in the legacy inbox")
    view = InboxView(vault)
    view.status()
    fake = executable(output=json.dumps({"choice": "defer", "reason": "No usable text"}))
    assert inbox_runner.run(vault, str(fake), only={first}, automatic=True) == 0
    assert tracked.is_dir()
    assert autofile.select(view) == [later]
    assert inbox_runner.run(vault, str(executable()), only={later}, automatic=True) == 0
    view.status()
    assert (vault / ".reader/inbox" / first).is_dir()
    assert autofile.select(InboxView(vault)) == []
    assert inbox_runner.run(vault, str(fake), only={first}) == 0


def test_symlink_drop_box_does_not_disable_pruning(vault):
    from reader_mcp import autofile
    view = InboxView(vault)
    old, new = str(uuid4()), str(uuid4())
    autofile.remember(view, [old])
    (vault / "inbox").rename(vault / "detached")
    (vault / "inbox").symlink_to(vault / "detached", target_is_directory=True)
    (vault / "detached" / old).mkdir()
    autofile.remember(view, [new])
    assert autofile._attempts(view) == {new}
