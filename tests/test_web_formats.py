"""Tests for readable_text format reporting in WebLibrary (#469)."""
from reader_mcp.web import WebLibrary


def test_supported_and_unsupported_formats_report_readable_text(tmp_path):
    lib = tmp_path / "library"
    (lib / "notes").mkdir(parents=True)
    (lib / "books").mkdir(parents=True)

    md_path = lib / "notes" / "essay.md"
    md_path.write_text("# Essay\n\nReadable text.\n", encoding="utf-8")

    # Synthetic binary EPUB payload (cannot be displayed as UTF-8 text).
    epub_path = lib / "books" / "book.epub"
    epub_path.write_bytes(b"PK\x03\x04\x00\x00\x00\x00synthetic-epub")

    # Supported format (.txt) with invalid UTF-8 bytes still reports format support consistently.
    bad_txt = lib / "notes" / "bad.txt"
    bad_txt.write_bytes(b"hello\x00world")

    app = WebLibrary(tmp_path)

    md_doc = app.document("library/notes/essay.md")
    assert md_doc["readable_text"] is True
    assert md_doc["text"] is not None

    bad_txt_doc = app.document("library/notes/bad.txt")
    assert bad_txt_doc["readable_text"] is True
    assert bad_txt_doc["text"] is None

    epub_doc = app.document("library/books/book.epub")
    assert epub_doc["readable_text"] is False
    assert epub_doc["text"] is None
    assert epub_doc["kind"] == ".epub"
    assert epub_doc["file_url"]

    boot = app.bootstrap("You")
    by_path = {w["primary"]: w for w in boot["works"]}
    assert by_path["library/notes/essay.md"]["readable_text"] is True
    assert by_path["library/notes/bad.txt"]["readable_text"] is True
    assert by_path["library/books/book.epub"]["readable_text"] is False
