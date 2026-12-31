"""Optional web-service consumer for complete Reader deliveries.

A delivery only publishes bytes. This consumer owns no filing privileges beyond
the usual inbox supervisor and never automatically retries retained work.
"""
from contextlib import contextmanager
import json
import logging
import threading
from uuid import UUID

from .inbox_paths import inbox_dir
from .portable_links import atomic
from .store import digest, json_bytes

LOG = logging.getLogger(__name__)
INTERVAL = 10
LIMIT = 512 * 1024


def _canonical(value):
    try:
        return isinstance(value, str) and str(UUID(value)) == value
    except ValueError:
        return False


def _attempts(view):
    from .inbox_view import read_bounded
    data = read_bounded(view.safe_runtime() / "auto-attempts.json", LIMIT)
    if data is None:
        return set()
    raw, truncated = data
    ids = json.loads(raw)
    if truncated or not isinstance(ids, list) or not all(map(_canonical, ids)):
        raise ValueError("Invalid automatic filing attempts")
    return set(ids)


def _complete(view, row):
    folder = inbox_dir(view.root) / row["id"]
    receipt, error = view.receipt(folder)
    if error or not receipt or receipt.get("id") != row["id"]:
        return False
    # Legacy and hand-assembled deliveries remain available for manual review.
    if (folder / "receipt.json").stat().st_size > 128 * 1024:
        return False
    files = receipt["files"]
    if not files or len(files) + 1 != row["files"]:
        return False
    paths = {item["path"] for item in files}
    if "receipt.json" in paths or len(paths) != len(files) or receipt.get("document") not in paths:
        return False
    identity = {k: receipt.get(k) for k in ("title", "document", "provenance", "files")}
    return receipt.get("fingerprint") == digest(json_bytes(identity))


def select(view, requested=None):
    """Recheck eligibility under the supervisor lock before starting a new batch."""
    status = view.status()
    if status["blocked"] or status["pending"]:
        return []
    if (status["runner"] or {}).get("status") not in (None, "finished", "empty"):
        return []
    attempted = _attempts(view)
    return [row["id"] for row in status["arrivals"]
            if (requested is None or row["id"] in requested)
            and row["id"] not in attempted and _canonical(row["id"])
            and row["request_id"] == row["id"] and row["integrity"] == "intact"
            and row["eligibility"]["state"] == "eligible" and _complete(view, row)][:64]


def remember(view, selected):
    """Bound the retry guard to arrivals still present. Explicit starts ignore it."""
    folder = inbox_dir(view.root)
    ids = {key for key in _attempts(view) if (folder / key).exists()}
    atomic(view.safe_runtime() / "auto-attempts.json", sorted(ids | set(selected)), limit=LIMIT)


def check(view):
    folder = inbox_dir(view.root)
    if not folder.is_dir() or folder.is_symlink():
        return
    if not any(_canonical(item.name) for item in folder.iterdir()):
        return
    chosen = select(view)
    if chosen:
        view.start(arrivals=chosen, automatic=True)


def _watch(view, stop):
    while not stop.wait(INTERVAL):
        try:
            check(view)
        except Exception as exc:
            # No source data or credential-bearing exception text in the service log.
            LOG.warning("Automatic filing check failed (%s). Inspect Reader Inbox.", type(exc).__name__)


@contextmanager
def watch(view):
    if view.environ.get("READER_AUTOFILE") != "1":
        yield
        return
    stop = threading.Event()
    worker = threading.Thread(target=_watch, args=(view, stop), name="reader-autofile", daemon=True)
    worker.start()
    try:
        yield
    finally:
        stop.set()
        worker.join(timeout=5)
