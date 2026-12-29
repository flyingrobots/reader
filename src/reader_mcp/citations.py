"""Local evidence of exact quote existence, independent of attribution or truth."""

import hashlib
import json
import re
from pathlib import Path
from uuid import UUID

from .annotations import Annotations
from .portable_links import atomic


def verify(root: Path, source_path: str, source_sha256: str | None, quote: str) -> str:
    """Check one literal Markdown revision without locating or relocating a passage."""
    if not isinstance(quote, str) or len(quote) > 16000:
        raise ValueError("Expected a quote of at most 16000 code points")
    if source_sha256 is not None and (
        not isinstance(source_sha256, str)
        or not re.fullmatch("[0-9a-f]{64}", source_sha256)
    ):
        raise ValueError("Expected a lowercase SHA-256 digest or None")
    data, text, _ = Annotations(root).document(source_path)
    if source_sha256 is None:
        return "missing_digest"
    if hashlib.sha256(data).hexdigest() != source_sha256:
        return "source_changed"
    return "verified" if quote and quote in text else "quote_missing"


def save(
    root: Path,
    message_id: UUID,
    source_path: str,
    source_sha256: str | None,
    quote: str,
) -> Path:
    """Verify and atomically save a sidecar for a caller-authorized message UUID."""
    identity = str(UUID(str(message_id)))
    root = root.resolve(strict=True)
    record = {
        "schema_version": 1,
        "message_id": identity,
        "source_path": source_path,
        "source_sha256": source_sha256,
        "quote": quote,
        "status": verify(root, source_path, source_sha256, quote),
    }
    content = json.dumps(record, sort_keys=True, ensure_ascii=False).encode()
    path = (
        root / "citations" / identity / (hashlib.sha256(content).hexdigest() + ".json")
    )
    atomic(path, record)
    return path
