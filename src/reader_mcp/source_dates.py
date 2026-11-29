"""Project optional source dates into catalog sidecars without changing sources."""
from copy import deepcopy
from datetime import date, datetime
import re

from pydantic import JsonValue


def project_dates(original: dict[str, JsonValue]) -> dict[str, JsonValue]:
    """Retain raw metadata and diagnostics when a source date needs projection.

    Only extended ISO dates/timestamps are interpreted. Timestamp dates retain
    their written timezone; ambiguous or invalid optional dates become null.
    Call only when creating a new independent sidecar, never for catalog owners.
    """
    metadata = dict(original)
    diagnostics: list[JsonValue] = []
    for field in ('added', 'created', 'updated'):
        value = original.get(field)
        if value is None:
            continue
        normalized = None
        if isinstance(value, str):
            try:
                if re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', value):
                    date.fromisoformat(value)
                    continue
                if re.fullmatch(
                    r'[0-9]{4}-[0-9]{2}-[0-9]{2}[T ][0-9]{2}:[0-9]{2}'
                    r'(?::[0-9]{2}(?:\.[0-9]{1,6})?)?(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])?', value
                ):
                    normalized = datetime.fromisoformat(value).date().isoformat()
            except ValueError:
                pass  # Invalid optional source dates stay unknown in the catalog.
        reason = ('Used the calendar date as written, without timezone conversion.'
                  if normalized else 'Invalid or ambiguous source date; catalog date is unknown.')
        metadata[field] = normalized
        diagnostics.append({'field': field, 'original': deepcopy(value), 'normalized': normalized, 'reason': reason})
    if diagnostics:
        # A supplied property with this name is retained inside the raw snapshot.
        metadata['original_frontmatter'] = deepcopy(original)
        metadata['source_date_diagnostics'] = diagnostics
    return metadata


def date_notices(metadata: dict[str, JsonValue]) -> list[str]:
    """Render bounded, source-value-free notices for a sidecar's visible body."""
    notices = []
    diagnostics = metadata.get('source_date_diagnostics')
    if not isinstance(diagnostics, list):
        return notices
    for item in diagnostics:
        if not isinstance(item, dict) or item.get('field') not in ('added', 'created', 'updated'):
            continue
        value = item.get('normalized')
        target = value if isinstance(value, str) and re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', value) else 'unknown'
        notices.append(f"{item['field']}: catalog date is {target}; original value and reason are retained in source_date_diagnostics.")
    return notices
