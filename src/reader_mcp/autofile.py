"""Optional web-service consumer for complete Reader deliveries.

A delivery only publishes bytes. This consumer owns no filing privileges beyond
the usual inbox supervisor and never automatically retries retained work.
"""
from contextlib import contextmanager
import json
import logging
import threading
from uuid import UUID

from .inbox_paths import LEGACY, inbox_dir, submissions_only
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


def _pin(view, row):
    from .inbox_view import read_bounded
    folder = inbox_dir(view.root) / row["id"]
    data = read_bounded(folder / "receipt.json", 128 * 1024)
    if not data or data[1]:
        return None
    raw = data[0]
    receipt = json.loads(raw)
    # Compare the actual bytes that the worker will hash. Other formats remain manual.
    if (not isinstance(receipt, dict) or receipt.get("reader_receipt") != 1
            or receipt.get("id") != row["id"] or not isinstance(receipt.get("files"), list)
            or raw != json_bytes(receipt)):
        return None
    provenance = receipt.get("provenance")
    if not isinstance(provenance, dict) or str(provenance.get("uploaded_by")).startswith("token: "):
        return None
    files = receipt["files"]
    if not files or len(files) + 1 != row["files"]:
        return None
    if not isinstance(receipt.get("document"), str) or not all(
        isinstance(item, dict) and isinstance(item.get("path"), str) for item in files
    ):
        return None
    paths = {item["path"] for item in files}
    if "receipt.json" in paths or len(paths) != len(files) or receipt.get("document") not in paths:
        return None
    identity = {k: receipt.get(k) for k in ("title", "document", "provenance", "files")}
    if receipt.get("fingerprint") != digest(json_bytes(identity)):
        return None
    return digest(raw)


@submissions_only()
def candidates(view, requested=None):
    """Bind each eligible delivery to the canonical receipt published by Store."""
    status = view.status()
    if status["blocked"] or status["pending"]:
        return {}
    if (status["runner"] or {}).get("status") not in (None, "finished", "empty"):
        return {}
    attempted = _attempts(view)
    pins = {}
    for row in status["arrivals"]:
        key = row["id"]
        if (not _canonical(key) or key in attempted or (requested is not None and key not in requested)
                or row["request_id"] != key or row["integrity"] != "intact"
                or row["eligibility"]["state"] != "eligible"):
            continue
        try:
            pin = _pin(view, row)
        except (OSError, ValueError):
            continue
        if pin:
            pins[key] = pin
            if len(pins) == 64:
                break
    return pins


def select(view, requested=None):
    return list(candidates(view, requested))


def verify(entry, pins):
    """snapshot already verified listed hashes. Reject extras and changed receipts."""
    receipt = entry.get("receipt")
    actual = {row["path"]: row["sha256"] for row in entry["files"]}
    pin = pins.get(entry["source"].removeprefix("inbox/"))
    if (not receipt or not pin or actual.pop("receipt.json", None) != pin
            or digest(json_bytes(receipt)) != pin
            or set(actual) != {row["path"] for row in receipt["files"]}):
        raise ValueError("Automatic delivery changed after selection")


def remember(view, selected):
    """Bound the retry guard to arrivals still present. Explicit starts ignore it."""
    selected = set(filter(_canonical, selected))
    if not selected:
        return
    folder = inbox_dir(view.root)
    # Intake restores tracked deferrals to the legacy drop box. Check it
    # first because an ordinary status read can sweep them into folder.
    legacy = view.root / LEGACY
    check_legacy = not legacy.is_symlink()
    ids = {key for key in _attempts(view)
           if (check_legacy and (legacy / key).exists()) or (folder / key).exists()}
    atomic(view.safe_runtime() / "auto-attempts.json", sorted(ids | selected), limit=LIMIT)


@submissions_only()
def check(view, stop=None):
    folder = inbox_dir(view.root)
    if not folder.is_dir() or folder.is_symlink():
        return
    if not any(_canonical(item.name) for item in folder.iterdir()):
        return
    chosen = select(view)
    if chosen and (stop is None or not stop.is_set()):
        view.start(arrivals=chosen, automatic=True, stop=stop)


def _watch(view, stop):
    while not stop.wait(INTERVAL):
        try:
            check(view, stop)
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
