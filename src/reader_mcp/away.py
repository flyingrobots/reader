"""Read-only 'While you were away' digest for one participant (#462)."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path, PurePosixPath


def _mtime_iso(file: Path):
    try:
        ts = file.stat().st_mtime
    except OSError:
        return None
    return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()


def _parse_ts(value):
    if not value or not isinstance(value, str):
        return None
    try:
        dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def build_away(library, participant, *, offset=0, limit=50, expected_snapshot=None):
    """Return changed documents, unseen thread replies, and new arrivals without writing any file."""
    participant = library.engagement.participant(participant)
    if type(offset) is not int or offset < 0 or type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError('Expected offset >= 0 and 1 <= limit <= 100')

    receipts = library.engagement.receipts()
    record = next((r['items'] for r in receipts if r['participant'] == participant), {})
    works, _ = library.works()
    work_meta = {w['primary']: w for w in works}

    # Latest receipt instant across all receipts for this participant.
    latest_receipt_dt = None
    latest_receipt_at = None
    for entry in record.values():
        at = entry.get('at')
        dt = _parse_ts(at)
        if dt is not None and (latest_receipt_dt is None or dt > latest_receipt_dt):
            latest_receipt_dt = dt
            latest_receipt_at = at

    changed = []
    for key, entry in sorted(record.items()):
        if not key.startswith('document:'):
            continue
        rel = key[len('document:'):]
        receipt_ver = entry.get('version')
        receipt_at = entry.get('at')
        meta = work_meta.get(rel) or {}
        title = meta.get('title') or PurePosixPath(rel).stem.replace('-', ' ')
        target = library.root / rel
        error = None
        try:
            current_ver = library.digest(rel)
            deleted = False
            changed_at = _mtime_iso(target)
        except FileNotFoundError:
            current_ver = None
            deleted = True
            changed_at = None
        except (ValueError, OSError) as exc:
            if not target.exists() and not target.is_symlink():
                current_ver = None
                deleted = True
                changed_at = None
            else:
                current_ver = None
                deleted = False
                changed_at = _mtime_iso(target)
                error = str(exc)
        if deleted or error is not None or current_ver != receipt_ver:
            row = {
                'path': rel,
                'title': title,
                'receipt_at': receipt_at,
                'changed_at': changed_at,
                'receipt_sha256': receipt_ver,
                'current_sha256': current_ver,
                'deleted': deleted,
            }
            if error is not None:
                row['error'] = error
            changed.append(row)

    changed.sort(key=lambda r: (r['changed_at'] or '', r['path']), reverse=True)

    replies = []
    for thread in library.engagement.inventory():
        unseen = []
        for item in library.engagement.thread_items(thread):
            if item['kind'] != 'comment':
                continue
            seen = record.get(item['key'], {}).get('version') == item['version']
            if not seen and item['author'] != participant:
                unseen.append({
                    'id': item['id'],
                    'author': item['author'],
                    'body': item['body'],
                    'created_at': item.get('created_at'),
                })
        if unseen:
            replies.append({
                'id': thread['id'],
                'document_path': thread['document_path'],
                'owner': thread['owner'],
                'quote': thread['anchor']['quote'][:220],
                'unseen_count': len(unseen),
                'latest_comment_at': max((c['created_at'] or '' for c in unseen), default=''),
                'comments': unseen,
            })

    replies.sort(key=lambda r: (r['latest_comment_at'], r['id']), reverse=True)

    arrivals = []
    for w in works:
        rel = w['primary']
        if ('document:' + rel) in record:
            continue
        arrival_at = w.get('arrival_time') or _mtime_iso(library.root / rel)
        arrival_dt = _parse_ts(arrival_at)
        if latest_receipt_dt is not None:
            if arrival_dt is None or arrival_dt <= latest_receipt_dt:
                continue
        arrivals.append({
            'path': rel,
            'title': w.get('title') or PurePosixPath(rel).stem.replace('-', ' '),
            'projects': list(w.get('projects') or []),
            'arrival_at': arrival_at,
        })

    arrivals.sort(key=lambda r: (r['arrival_at'] or '', r['path']), reverse=True)

    snapshot_payload = {
        'changed': [[r['path'], r['current_sha256'], r['deleted']] for r in changed],
        'replies': [[r['id'], r['unseen_count'], r['latest_comment_at']] for r in replies],
        'arrivals': [[r['path'], r['arrival_at']] for r in arrivals],
    }
    snapshot = hashlib.sha256(
        json.dumps(snapshot_payload, sort_keys=True, separators=(',', ':')).encode()
    ).hexdigest()
    if expected_snapshot is not None and expected_snapshot != snapshot:
        raise ValueError('Away snapshot changed; reload before paging')

    return {
        'participant': participant,
        'since': latest_receipt_at,
        'offset': offset,
        'limit': limit,
        'totals': {
            'changed': len(changed),
            'replies': len(replies),
            'arrivals': len(arrivals),
        },
        'snapshot': snapshot,
        'changed': changed[offset:offset + limit],
        'replies': replies[offset:offset + limit],
        'arrivals': arrivals[offset:offset + limit],
    }
