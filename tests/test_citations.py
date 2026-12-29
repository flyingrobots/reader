"""Source-bound citation evidence in synthetic vaults."""

import hashlib
import json
from pathlib import Path
from uuid import uuid4

import pytest

from reader_mcp import citations

SOURCE = "library/note.md"
BODY = "\ufeff🌱 **seed**\r\n“again” again".encode()
SHA = hashlib.sha256(BODY).hexdigest()


@pytest.fixture
def vault(tmp_path: Path) -> Path:
    (tmp_path / "library").mkdir()
    (tmp_path / SOURCE).write_bytes(BODY)
    return tmp_path


@pytest.mark.parametrize(
    ("quote", "digest", "status"),
    [
        ("🌱 **seed**\r\n", SHA, "verified"),
        ("again", SHA, "verified"),
        ("Absent", SHA, "quote_missing"),
        ("🌱 seed", SHA, "quote_missing"),
        ("**seed**\n", SHA, "quote_missing"),
        ("", SHA, "quote_missing"),
        ("seed", None, "missing_digest"),
        ("seed", "0" * 64, "source_changed"),
    ],
)
def test_persist_existence_without_speaker(
    vault: Path, quote: str, digest: str | None, status: str
) -> None:
    message_id = uuid4()
    message = vault / "chats" / f"{uuid4()}.json"
    message.parent.mkdir()
    original = json.dumps(
        {"messages": [{"id": str(message_id), "body": "Why?"}]}
    ).encode()
    message.write_bytes(original)
    path = citations.save(vault, message_id, SOURCE, digest, quote)
    assert path.parent == vault / "citations" / str(message_id)
    assert json.loads(path.read_bytes()) == {
        "schema_version": 1,
        "message_id": str(message_id),
        "source_path": SOURCE,
        "source_sha256": digest,
        "quote": quote,
        "status": status,
    }
    assert message.read_bytes() == original
    assert (vault / SOURCE).read_bytes() == BODY


def test_recheck_after_edit_retains_original_evidence(vault: Path) -> None:
    message_id = uuid4()
    first = citations.save(vault, message_id, SOURCE, SHA, "seed")
    (vault / SOURCE).write_bytes(BODY + b"!")
    second = citations.save(vault, message_id, SOURCE, SHA, "seed")
    assert json.loads(second.read_bytes())["status"] == "source_changed"
    assert json.loads(first.read_bytes())["status"] == "verified"


def test_refuse_symlinked_storage(vault: Path) -> None:
    (vault / "citations").symlink_to(vault / "library")
    with pytest.raises(ValueError, match="symlink"):
        citations.save(vault, uuid4(), SOURCE, SHA, "seed")
    assert list((vault / "library").iterdir()) == [vault / SOURCE]


@pytest.mark.parametrize(
    "source", ["library/../note.md", "library/file.pdf", "chats/chat.md"]
)
def test_refuse_invalid_sources(vault: Path, source: str) -> None:
    with pytest.raises(ValueError):
        citations.save(vault, uuid4(), source, SHA, "seed")
    assert not (vault / "citations").exists()


@pytest.mark.parametrize("quote", ["a" * 16001, "a" * 16002])
def test_quote_size_limit(vault: Path, quote: str) -> None:
    with pytest.raises(ValueError, match="quote"):
        citations.save(vault, uuid4(), SOURCE, SHA, quote)


def test_refuse_malformed_digest(vault: Path) -> None:
    with pytest.raises(ValueError, match="digest"):
        citations.save(vault, uuid4(), SOURCE, "xyz", "seed")
