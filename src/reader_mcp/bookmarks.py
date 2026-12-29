"""Automatic positions and named bookmarks, independent of discussion and receipts."""
import json
import math
import os
from pathlib import Path
import tempfile
import uuid

from .annotations import Annotations, now, sha


class Bookmarks:
    def __init__(self, root):
        self.annotations = Annotations(root)
        self.folder = self.annotations.root / 'bookmarks'

    def participant(self, value):
        return self.annotations.body(value, 'Participant', 100).strip()

    def read(self, participant):
        participant = self.participant(participant)
        if self.folder.is_symlink():
            raise ValueError('Bookmarks folder must not be a symlink')
        path = self.folder / (sha(participant.encode()) + '.json')
        if not path.exists():
            return {'schema_version': 1, 'participant': participant, 'items': {}}
        if path.is_symlink() or path.stat().st_size > 4 * 1024**2:
            raise ValueError('Unsafe or oversized bookmarks')
        data = json.loads(path.read_text())
        if data.get('schema_version') != 1 or data.get('participant') != participant or not isinstance(data.get('items'), dict):
            raise ValueError('Invalid bookmark identity/schema')
        return data

    def get(self, participant, path):
        return self.read(participant)['items'].get(path)

    def save(self, participant, path, source_sha256, progress, source_offset=None, block_fraction=0, layout='scroll', spread_count=None, pdf_page=None):
        participant = self.participant(participant)
        if not isinstance(path, str) or not path.startswith('library/') or any(p in ('', '.', '..') or p.startswith('.') for p in path.split('/')) or '\\' in path:
            raise ValueError('Expected a normalized library-relative document path')
        if not isinstance(source_sha256, str) or len(source_sha256) != 64 or any(c not in '0123456789abcdef' for c in source_sha256):
            raise ValueError('Expected a source SHA-256')
        for value in (progress, block_fraction):
            if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 1:
                raise ValueError('Reading positions must be finite fractions from 0 to 1')
        if source_offset is not None and (type(source_offset) is not int or not 0 <= source_offset <= 4 * 1024**2):
            raise ValueError('Invalid source offset')
        if layout not in ('scroll', 'spread') or spread_count is not None and (type(spread_count) is not int or not 1 <= spread_count <= 100000):
            raise ValueError('Invalid reading layout')
        if pdf_page is not None and (type(pdf_page) is not int or not 1 <= pdf_page <= 5000):
            raise ValueError('Invalid PDF page')
        item = {'source_sha256': source_sha256, 'progress': progress, 'source_offset': source_offset,
                'block_fraction': block_fraction, 'layout': layout, 'spread_count': spread_count, 'pdf_page': pdf_page, 'updated_at': now()}
        with self.annotations.locked():
            record = self.read(participant)
            self._write(participant, record, path, item)
        return item

    def _write(self, participant, record, key, item):
        if len(record['items']) >= 10000 and key not in record['items']:
            raise ValueError('At most 10,000 reading positions per participant')
        self.folder.mkdir(exist_ok=True)
        if len(list(self.folder.glob('*.json'))) >= 100 and not (self.folder / (sha(participant.encode()) + '.json')).exists():
            raise ValueError('At most 100 bookmark participants')
        if item is None:
            del record['items'][key]
        else:
            record['items'][key] = item
        data = (json.dumps(record, ensure_ascii=False, indent=2) + '\n').encode()
        if len(data) > 4 * 1024**2:
            raise ValueError('Bookmarks exceed 4 MiB')
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(dir=self.folder, prefix='.position-', delete=False) as stream:
                temporary = Path(stream.name)
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.folder / (sha(participant.encode()) + '.json'))
        finally:
            if temporary:
                temporary.unlink(missing_ok=True)


class NamedBookmarks(Bookmarks):
    """One independent file per participant. Only the label is editable."""

    def __init__(self, root):
        super().__init__(root)
        self.folder = self.annotations.root / 'named-bookmarks'

    def apply(self, request, digest, data):
        participant = self.participant(request.get('participant'))
        path = request['path']
        action = request.get('action')
        text = data.decode('utf-8') if data is not None else None
        if action != 'list':
            if request.get('source_sha256') != digest:
                raise ValueError('Source changed. Reopen the document.')
            label = request.get('label', '')
            if not isinstance(label, str) or len(label) > 200:
                raise ValueError('Expected a label up to 200 characters')
            with self.annotations.locked():
                record = self.read(participant)
                if action == 'add':
                    key = str(uuid.uuid4())
                    item = dict(id=key, path=path, source_sha256=digest, created_at=now(),
                                label=label.strip(), **self._position(request, digest, text))
                elif action in ('rename', 'delete'):
                    key = request.get('id')
                    if not isinstance(key, str) or record['items'].get(key, {}).get('path') != path:
                        raise ValueError('Unknown bookmark')
                    item = dict(record['items'][key], label=label.strip()) if action == 'rename' else None
                else:
                    raise ValueError('Unknown bookmark action')
                self._write(participant, record, key, item)
        else:
            record = self.read(participant)
        return dict(source_sha256=digest, items=[
            dict(item, location=self._location(item, digest, data, text))
            for item in record['items'].values() if item['path'] == path
        ])

    @staticmethod
    def _position(request, digest, text):
        page = request.get('pdf_page')
        start, end = request.get('start'), request.get('end')
        if 'whole' in request and type(request['whole']) is not bool:
            raise ValueError('Expected a boolean whole-document flag')
        if request.get('whole'):
            if any(key in request for key in ('start', 'end', 'pdf_page')):
                raise ValueError('A whole-document bookmark cannot include a position')
            return dict(anchor=None, pdf_page=None)
        if page is not None:
            if (type(page) is not int or not 1 <= page <= 5000 or
                    not request['path'].lower().endswith('.pdf') or start is not None or end is not None):
                raise ValueError('Expected a PDF page')
            return dict(anchor=None, pdf_page=page)
        if text is None or type(start) is not int or type(end) is not int or not 0 <= start < end <= len(text):
            raise ValueError('Expected a source block')
        anchor = dict(start=start, end=end, quote=text[start:end], source_sha256=digest,
                      prefix=text[max(0, start-64):start], suffix=text[end:end+64])
        return dict(anchor=anchor, pdf_page=None)

    def _location(self, item, digest, data, text):
        if item['pdf_page']:
            if digest != item['source_sha256']:
                return dict(status='orphaned')
            return dict(status='exact', page=item['pdf_page'])
        if item['anchor'] is None:
            return dict(status='document')
        if text is None:
            return dict(status='orphaned')
        anchor = item['anchor']
        # The route has already hashed the bytes. Avoid hashing a long document for each saved block.
        if digest == item['source_sha256'] and text[anchor['start']:anchor['end']] == anchor['quote']:
            return dict(status='exact', start=anchor['start'], end=anchor['end'])
        return self.annotations.anchor(item, data, text)
