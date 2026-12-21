# 11. Extension-based `readable_text` format capability

Date: 2026-12-20

## Status

Accepted

## Context

Reader lists library works whose formats it cannot currently display as text (for example, `.epub` and `.docx`). Previously, `/api/document` returned `text: null` and the document view rendered a generic *"This attachment is available as a file."* message without distinguishing an unsupported format from a decoding failure. We added a `readable_text` boolean to both `WebLibrary.bootstrap()` work entries and `WebLibrary.document()` responses (#469).

## Decision

1. **`readable_text` denotes format capability, not per-file content validity.** Both `bootstrap()` and `document()` compute `readable_text` identically from the file extension: `suffix in (*TEXT_FORMATS, '.pdf', *HTML_FORMATS)` (`.md`, `.markdown`, `.txt`, `.pdf`, `.html`, `.htm`).
2. **Avoid full-file reads in `bootstrap()`.** Computing `readable_text` from the suffix keeps library listing cheap and consistent with `document()` without reading every file's bytes during bootstrap.
3. **Separate format support from decoding failures in the UI.** When `document()` returns `text: null` (and is not a PDF, HTML preview, or image):
   - If `readable_text === false`, the document view names the format and explains that Reader cannot show or search its text yet.
   - If `readable_text === true` (for example, a `.txt` or `.md` file with invalid UTF-8 or a NUL byte), the document view explains that the text could not be decoded as UTF-8.
   - Both cases preserve the download link to the original file.
4. **Relationship to search.** Search extraction follows its own `search.content_types` setting in `indexes/settings.json`; `readable_text` governs the web document view's format-capability signal and does not imply full-text indexing succeeded for a specific file.
