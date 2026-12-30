"""Exclusive Browse and Catalog locks with a deadline for freshness checks."""

import fcntl
import time
from typing import TextIO

CHECK_LOCK_TIMEOUT_SECONDS = 0.5
RETRY_SECONDS = 0.025


class IndexBusy(BlockingIOError):
    """A check could not acquire its index lock in time to take a measurement."""


def acquire_index_lock(stream: TextIO, index: str, *, check: bool) -> None:
    """Lock until the caller closes the stream. Only checks can raise IndexBusy."""
    if not check:
        fcntl.flock(stream, fcntl.LOCK_EX)
        return

    deadline = time.monotonic() + CHECK_LOCK_TIMEOUT_SECONDS
    while True:
        try:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return
        except BlockingIOError as exc:
            remaining = deadline - time.monotonic()
            if remaining > 0:
                time.sleep(min(RETRY_SECONDS, remaining))
            if time.monotonic() >= deadline:
                raise IndexBusy(
                    f"{index} is busy. Retry the check after the other operation finishes."
                ) from exc
