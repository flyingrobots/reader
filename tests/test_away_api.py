"""Tests for read-only 'While you were away' API (/api/away, #462)."""
from datetime import datetime, timezone
import json
import os
from reader_mcp.annotations import Annotations
from reader_mcp.engagement import Engagement
from reader_mcp.web import WebLibrary


def _write_receipt(eng: Engagement, participant: str, items: dict):
    eng.folder.mkdir(parents=True, exist_ok=True)
    import hashlib
    digest = hashlib.sha256(participant.encode()).hexdigest()
    (eng.folder / f"{digest}.json").write_text(
        json.dumps({"schema_version": 1, "participant": participant, "items": items}, indent=2) + "\n",
        encoding="utf-8",
    )


def _seed_vault(tmp_path):
    lib = tmp_path / "library"
    (lib / "notes").mkdir(parents=True)
    unchanged = lib / "notes" / "unchanged.md"
    changed = lib / "notes" / "changed.md"
    reread = lib / "notes" / "reread.md"
    arrival = lib / "notes" / "arrival.md"

    unchanged.write_text("# Unchanged\n\nSame bytes.\n", encoding="utf-8")
    changed.write_text("# Changed\n\nOriginal bytes.\n", encoding="utf-8")
    reread.write_text("# Reread\n\nOriginal.\n", encoding="utf-8")

    eng = Engagement(tmp_path)
    old_ts = "2026-12-01T10:00:00+00:00"
    new_ts = "2026-12-10T10:00:00+00:00"

    unchanged_item = eng.document("library/notes/unchanged.md")
    changed_item = eng.document("library/notes/changed.md")

    # Now mutate changed.md and reread.md
    changed.write_text("# Changed\n\nUpdated bytes.\n", encoding="utf-8")
    reread.write_text("# Reread\n\nUpdated and read again.\n", encoding="utf-8")
    reread_item = eng.document("library/notes/reread.md")

    # Write arrival.md with a fixed timestamp strictly after old_ts/new_ts
    arrival.write_text("# Arrival\n\nBrand new document.\n", encoding="utf-8")
    after_cutoff = datetime(2026, 12, 11, 10, 0, tzinfo=timezone.utc).timestamp()
    os.utime(arrival, (after_cutoff, after_cutoff))

    # Create a thread with an unseen reply from Alice
    ann = Annotations(tmp_path)
    data, text, _ = ann.document("library/notes/unchanged.md")
    start = text.index("Same bytes.")
    thread = ann.create(
        "library/notes/unchanged.md", start, start + len("Same bytes."),
        "You", "initial note", None, "11111111-1111-4111-8111-111111111111",
    )
    thread = ann.reply(thread["id"], "Alice", "new reply from Alice", None, "22222222-2222-4222-8222-222222222222")

    # Save receipts for You (unchanged current, changed stale, reread current)
    _write_receipt(eng, "You", {
        unchanged_item["key"]: {"version": unchanged_item["version"], "at": old_ts},
        changed_item["key"]: {"version": changed_item["version"], "at": old_ts},
        reread_item["key"]: {"version": reread_item["version"], "at": new_ts},
    })
    return eng


def test_away_groups_changed_replies_and_arrivals_read_only(tmp_path):
    _seed_vault(tmp_path)
    app = WebLibrary(tmp_path)
    before = {
        p.relative_to(tmp_path).as_posix(): p.read_bytes()
        for p in tmp_path.rglob("*") if p.is_file()
    }
    res = app.away("You")
    after = {
        p.relative_to(tmp_path).as_posix(): p.read_bytes()
        for p in tmp_path.rglob("*") if p.is_file()
    }
    assert before == after

    assert res["totals"]["changed"] == 1
    assert res["changed"][0]["path"] == "library/notes/changed.md"
    assert res["changed"][0]["receipt_at"] == "2026-12-01T10:00:00+00:00"
    assert res["changed"][0]["changed_at"]

    assert res["totals"]["replies"] == 1
    assert res["replies"][0]["document_path"] == "library/notes/unchanged.md"
    assert res["replies"][0]["owner"] == "You"

    assert res["totals"]["arrivals"] == 1
    assert res["arrivals"][0]["path"] == "library/notes/arrival.md"

    # reread.md was read again after editing so it must NOT appear in changed or arrivals.
    assert "library/notes/reread.md" not in {i["path"] for i in res["changed"]}
    assert "library/notes/reread.md" not in {i["path"] for i in res["arrivals"]}
    assert res["snapshot"]


def test_away_pagination_snapshot_and_empty_receipts(tmp_path):
    _seed_vault(tmp_path)
    app = WebLibrary(tmp_path)

    full = app.away("You", offset=0, limit=1)
    assert full["totals"] == {"changed": 1, "replies": 1, "arrivals": 1}
    assert len(full["changed"]) == 1
    assert len(app.away("You", offset=1, limit=1)["changed"]) == 0

    assert app.away("You", expected_snapshot=full["snapshot"])["totals"] == full["totals"]
    try:
        app.away("You", expected_snapshot="deadbeef")
    except ValueError as exc:
        assert "snapshot" in str(exc).lower()
    else:
        raise AssertionError("Expected ValueError for mismatched snapshot")

    # Participant with no receipts at all works cleanly.
    newcomer = app.away("Newcomer")
    assert newcomer["totals"]["changed"] == 0
    assert newcomer["totals"]["arrivals"] >= 1


def test_away_handles_deleted_document_with_receipt(tmp_path):
    _seed_vault(tmp_path)
    (tmp_path / "library" / "notes" / "changed.md").unlink()
    app = WebLibrary(tmp_path)
    res = app.away("You")
    assert res["totals"]["changed"] == 1
    assert res["changed"][0]["path"] == "library/notes/changed.md"
    assert res["changed"][0]["deleted"] is True


def test_away_digest_error_is_not_reported_as_deleted(tmp_path):
    from unittest.mock import patch
    _seed_vault(tmp_path)
    app = WebLibrary(tmp_path)
    real_digest = app.digest

    def flaky_digest(rel):
        if rel == "library/notes/changed.md":
            raise ValueError("Document changed while reading; reopen it")
        return real_digest(rel)

    with patch.object(app, "digest", side_effect=flaky_digest):
        res = app.away("You")

    row = next(r for r in res["changed"] if r["path"] == "library/notes/changed.md")
    assert row["deleted"] is False
    assert "changed while reading" in row["error"]


def test_away_excludes_quiz_receipt_from_cutoff_and_redacts_errors(tmp_path):
    from unittest.mock import patch
    eng = _seed_vault(tmp_path)
    # Add a quiz receipt far after arrival.md's pinned mtime.
    receipt_file = next(eng.folder.glob("*.json"))
    data = json.loads(receipt_file.read_text(encoding="utf-8"))
    data["items"]["quiz:notes"] = {"version": "v1", "at": "2026-12-30T00:00:00+00:00"}
    receipt_file.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

    app = WebLibrary(tmp_path)
    res = app.away("You")
    assert res["totals"]["arrivals"] == 1
    assert res["arrivals"][0]["path"] == "library/notes/arrival.md"

    real_digest = app.digest

    def leaky_digest(rel):
        if rel == "library/notes/changed.md":
            raise PermissionError(f"Permission denied: {tmp_path / rel}")
        return real_digest(rel)

    with patch.object(app, "digest", side_effect=leaky_digest):
        err_res = app.away("You")
    row = next(r for r in err_res["changed"] if r["path"] == "library/notes/changed.md")
    assert row["deleted"] is False
    assert str(tmp_path) not in row["error"]
    assert "<vault>" in row["error"]


def test_away_handles_moved_documents(tmp_path):
    _seed_vault(tmp_path)
    old_path = tmp_path / "library" / "notes" / "changed.md"
    # Rename preserving pre-cutoff mtime: old path is deleted, new path is NOT a fresh arrival.
    preserved = tmp_path / "library" / "notes" / "moved-old-mtime.md"
    pre_cutoff = datetime(2026, 12, 5, 10, 0, tzinfo=timezone.utc).timestamp()
    old_path.rename(preserved)
    os.utime(preserved, (pre_cutoff, pre_cutoff))

    app = WebLibrary(tmp_path)
    res = app.away("You")
    changed_row = next(r for r in res["changed"] if r["path"] == "library/notes/changed.md")
    assert changed_row["deleted"] is True
    assert "library/notes/moved-old-mtime.md" not in {r["path"] for r in res["arrivals"]}

    # Now give the moved file a fresh mtime after the cutoff: eligible as arrival.
    fresh_path = tmp_path / "library" / "notes" / "moved-new-mtime.md"
    preserved.rename(fresh_path)
    after_cutoff = datetime(2026, 12, 12, 10, 0, tzinfo=timezone.utc).timestamp()
    os.utime(fresh_path, (after_cutoff, after_cutoff))

    res2 = app.away("You")
    changed_row2 = next(r for r in res2["changed"] if r["path"] == "library/notes/changed.md")
    assert changed_row2["deleted"] is True
    assert "library/notes/moved-new-mtime.md" in {r["path"] for r in res2["arrivals"]}
