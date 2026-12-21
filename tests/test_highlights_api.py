"""Tests for read-only collected highlights API (#466)."""
import json
from reader_mcp.annotations import Annotations
from reader_mcp.web import WebLibrary


def _seed_vault(tmp_path):
    lib = tmp_path / "library"
    (lib / "proj-a").mkdir(parents=True)
    (lib / "proj-b").mkdir(parents=True)
    (lib / "proj-a" / "one.md").write_text(
        "---\ntitle: Doc One\nproject: proj-a\n---\n\n# Alpha\n\nFirst passage here.\n\n## Beta\n\nSecond passage here.\n",
        encoding="utf-8",
    )
    (lib / "proj-a" / "two.md").write_text(
        "---\ntitle: Doc Two\nproject: proj-a\n---\n\n# Gamma\n\nThird passage here.\n",
        encoding="utf-8",
    )
    (lib / "proj-b" / "three.md").write_text(
        "---\ntitle: Doc Three\nproject: proj-b\n---\n\n# Delta\n\nFourth passage here.\n",
        encoding="utf-8",
    )
    ann = Annotations(tmp_path)
    t1 = ann.create("library/proj-a/one.md", 0, 1, "You", "note one", None, "11111111-1111-4111-8111-111111111111")
    # Update quotes to exact passages so anchor status resolves cleanly.
    for rel, needle, owner, kind, comment, created in [
        ("library/proj-a/one.md", "First passage here.", "You", "highlight", "my comment 1", "2026-12-01T10:00:00+00:00"),
        ("library/proj-a/two.md", "Third passage here.", "You", "warning", "watch out", "2026-12-05T10:00:00+00:00"),
        ("library/proj-b/three.md", "Fourth passage here.", "You", "highlight", "my comment 3", "2026-12-10T10:00:00+00:00"),
        ("library/proj-a/one.md", "Second passage here.", "Alice", "highlight", "alice comment", "2026-12-12T10:00:00+00:00"),
    ]:
        data, text, _ = ann.document(rel)
        start = text.index(needle)
        end = start + len(needle)
        created_thread = ann.create(
            rel, start, end, owner, comment, None,
            f"00000000-0000-4000-8000-{abs(hash((rel, needle, owner))) % 10**12:012d}",
            kind=kind,
        )
        # Stamp deterministic created_at for date/order filter assertions.
        path = ann.folder / f"{created_thread['id']}.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        payload["created_at"] = created
        payload["updated_at"] = created
        path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    # Remove the throwaway initial thread.
    (ann.folder / f"{t1['id']}.json").unlink()
    return ann


def test_highlights_lists_participant_threads_and_writes_nothing(tmp_path):
    _seed_vault(tmp_path)
    app = WebLibrary(tmp_path)
    before = sorted(p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*") if p.is_file())
    res = app.highlights("You")
    after = sorted(p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*") if p.is_file())
    assert before == after
    assert res["total"] == 3
    assert {item["document_path"] for item in res["items"]} == {
        "library/proj-a/one.md",
        "library/proj-a/two.md",
        "library/proj-b/three.md",
    }
    assert all(item["owner"] == "You" for item in res["items"])
    by_doc = {item["document_path"]: item for item in res["items"]}
    assert by_doc["library/proj-a/one.md"]["heading"] == "Alpha"
    assert by_doc["library/proj-a/one.md"]["anchor_status"] == "exact"
    assert by_doc["library/proj-a/two.md"]["kind"] == "warning"
    assert res["snapshot"]


def test_highlights_filters_ordering_and_include_others(tmp_path):
    _seed_vault(tmp_path)
    app = WebLibrary(tmp_path)

    with_others = app.highlights("You", include_others=True)
    assert with_others["total"] == 4
    alice = next(i for i in with_others["items"] if i["owner"] == "Alice")
    assert alice["heading"] == "Beta"

    by_doc = app.highlights("You", path="library/proj-a/one.md")
    assert by_doc["total"] == 1
    assert by_doc["items"][0]["quote"] == "First passage here."

    by_project = app.highlights("You", project="proj-b")
    assert by_project["total"] == 1
    assert by_project["items"][0]["document_path"] == "library/proj-b/three.md"

    by_kind = app.highlights("You", kind="warning")
    assert by_kind["total"] == 1
    assert by_kind["items"][0]["kind"] == "warning"

    by_date = app.highlights("You", since="2026-12-04", until="2026-12-08")
    assert by_date["total"] == 1
    assert by_date["items"][0]["document_path"] == "library/proj-a/two.md"

    newest = [i["created_at"] for i in app.highlights("You", order="newest")["items"]]
    oldest = [i["created_at"] for i in app.highlights("You", order="oldest")["items"]]
    assert newest == sorted(newest, reverse=True)
    assert oldest == sorted(oldest)

    doc_order = [i["document_path"] for i in app.highlights("You", order="document")["items"]]
    assert doc_order == sorted(doc_order)


def test_highlights_orphaned_anchor_and_snapshot_check(tmp_path):
    _seed_vault(tmp_path)
    # Rewrite doc two so the highlight quote is orphaned.
    (tmp_path / "library" / "proj-a" / "two.md").write_text("# Gamma\n\nCompletely replaced.\n", encoding="utf-8")
    app = WebLibrary(tmp_path)
    res = app.highlights("You", path="library/proj-a/two.md")
    assert res["total"] == 1
    assert res["items"][0]["anchor_status"] == "orphaned"
    assert app.highlights("You", path="library/proj-a/two.md", expected_snapshot=res["snapshot"])["total"] == 1
    try:
        app.highlights("You", path="library/proj-a/two.md", expected_snapshot="deadbeef")
    except ValueError as exc:
        assert "snapshot" in str(exc).lower()
    else:
        raise AssertionError("Expected ValueError for mismatched snapshot")
