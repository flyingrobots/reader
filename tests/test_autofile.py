"""Exercise the receipt boundary with synthetic vaults and the real supervisor."""
import json
from uuid import uuid4

import pytest

from reader_mcp import arrival_choices, inbox_runner
from reader_mcp.inbox_view import InboxView
from reader_mcp.store import Store, Submission
from test_inbox_runner import executable
from test_intake import vault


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
