"""Project only explicitly pinned, reviewed source-printed math errata."""
from __future__ import annotations

import json
import re
import unicodedata

from verified_reader_scope import PREFIX, article_path, require, sha

REGISTRY = PREFIX + 'knowledge/source-errata.json'
VERSION = 1
LIMIT = 16 * 1024
MAX_PROFILES = 16
ARTICLE_ID = re.compile(r'数学_1:(?!000)[0-9]{3}')
BLOCK_ID = re.compile(r'[a-zA-Z0-9][a-zA-Z0-9_-]{0,95}')
HEX = re.compile(r'[0-9a-f]{64}')
URLISH = re.compile(r'[a-z][a-z0-9+.-]*://|www[.]|(?:javascript|data|file|mailto):', re.I)
PROFILE_KEYS = {'articleId', 'blockId', 'contentSha256', 'noteSha256', 'printedPage', 'pdfPage'}
NOTE_KEYS = {'title', 'text', 'kind', 'status', 'sources'}


def unique_keys(pairs):
    out = {}
    for key, value in pairs:
        require(key not in out, 'Duplicate key in source errata profile')
        out[key] = value
    return out


def profiles(raw):
    require(1 <= len(raw) <= LIMIT, 'Source errata profile exceeds byte bound')
    try:
        payload = json.loads(raw.decode('utf-8'), object_pairs_hook=unique_keys)
    except (RecursionError, UnicodeError) as exc:
        raise ValueError('Malformed source errata profile') from exc
    require(isinstance(payload, dict) and set(payload) == {'schemaVersion', 'profiles'}
            and type(payload['schemaVersion']) is int and payload['schemaVersion'] == VERSION,
            'Invalid source errata profile format')
    rows = payload['profiles']
    require(isinstance(rows, list) and 1 <= len(rows) <= MAX_PROFILES,
            'Invalid source errata profile count')
    seen = set()
    for row in rows:
        require(isinstance(row, dict) and set(row) == PROFILE_KEYS,
                'Invalid source errata profile fields')
        aid = row['articleId']
        require(isinstance(aid, str) and ARTICLE_ID.fullmatch(aid) and aid not in seen,
                'Duplicate or invalid Math I source errata ID')
        require(isinstance(row['blockId'], str) and BLOCK_ID.fullmatch(row['blockId'])
                and all(isinstance(row[k], str) and HEX.fullmatch(row[k])
                        for k in ('contentSha256', 'noteSha256'))
                and all(type(row[k]) is int and row[k] > 0
                        for k in ('printedPage', 'pdfPage')),
                'Invalid source errata block, hash or folio')
        seen.add(aid)
    return rows


def plain(value, maximum):
    return (isinstance(value, str) and 1 <= len(value) <= maximum
            and value == value.strip() and not URLISH.search(value)
            and not any(ch in '<>' or unicodedata.category(ch).startswith('C') for ch in value))


def note_digest(note):
    return sha(json.dumps(note, ensure_ascii=False, sort_keys=True,
                          separators=(',', ':')).encode('utf-8'))


def matching_note(article, profile):
    publication = article.get('publication')
    notes = publication.get('notes') if isinstance(publication, dict) else None
    require(isinstance(notes, list), 'Profiled source erratum has no publication notes')
    label = f"原书第 {profile['printedPage']} 页（PDF 第 {profile['pdfPage']} 页）"
    matches = [
        note for note in notes
        if isinstance(note, dict) and set(note) == NOTE_KEYS
        and note['kind'] == 'source_note' and note['status'] == 'approved'
        and note['sources'] == [label]
        and plain(note['title'], 160) and plain(note['text'], 480)
        and note_digest(note) == profile['noteSha256']
    ]
    require(len(matches) == 1, 'Source erratum approval, text or folio is missing, stale or duplicated')
    return matches[0]


def read_source_errata(frozen, db, sourced_notes=None):
    """Check the optional selected-commit registry against approved original rows."""
    if REGISTRY not in frozen.objects:
        return {}, None
    data = frozen.read(REGISTRY)
    sourced_ids = {note['articleId'] for note in sourced_notes['notes']} if sourced_notes else set()
    out = {}
    for profile in profiles(data):
        aid, block = profile['articleId'], profile['blockId']
        pdf, printed = profile['pdfPage'], profile['printedPage']
        approved = db.execute('''SELECT a.source_sha256,a.reviewed_content_sha256,a.start_page,a.last_page,
                                        i.volume_id,v.pdf_offset
                                 FROM article a JOIN identity i ON a.id=i.id
                                 JOIN volume v ON i.volume_id=v.id
                                 WHERE a.id=? AND a.eligible=1 AND i.eligible=1''', (aid,)).fetchone()
        require(approved is not None and approved[1] == profile['contentSha256'],
                'Source erratum article is held, absent or stale')
        require(aid not in sourced_ids, 'Source erratum would duplicate a sourced modern-note article')
        require(approved[2] <= printed <= approved[3] and pdf == printed + approved[5],
                'Source erratum folio is outside the original span')
        anchor = db.execute('SELECT kind,pdf_pages_json FROM block WHERE article_id=? AND id=?',
                            (aid, block)).fetchone()
        require(anchor is not None and anchor[0] in ('paragraph', 'equation', 'table')
                and pdf in (json.loads(anchor[1]) or []), 'Source erratum missing exact block/page anchor')
        observed = db.execute('''SELECT candidate_printed,observed_printed,mapping_status,inclusion
                                 FROM scan_folio WHERE volume_id=? AND pdf_page=?''',
                              (approved[4], pdf)).fetchone()
        require(observed is not None and tuple(observed) == (printed, printed, 'verified', 'included'),
                'Source erratum folio lacks direct verified scan mapping')
        evidence = db.execute('SELECT pdf_pages_json FROM article_evidence WHERE article_id=?', (aid,))
        require(any(pdf in json.loads(row[0]) for row in evidence),
                'Source erratum folio lacks current scan-review evidence')
        raw = frozen.read(article_path(aid))
        require(sha(raw) == approved[0], 'Source erratum article blob changed after approval')
        article = json.loads(raw)
        require(article.get('id') == aid, 'Source erratum article identity changed')
        note = matching_note(article, profile)
        out[aid] = [{'title': note['title'], 'text': note['text'], 'printedPage': printed, 'pdfPage': pdf}]
    return out, {'schema_version': VERSION, 'registry_sha256': sha(data), 'notes': len(out)}
