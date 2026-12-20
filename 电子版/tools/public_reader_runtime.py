"""Serialize explicitly admitted public reader data in memory; never load source files.

Input articles are the rich, already-vetted projection. This bridge checks the
public shape, not source clearance, and does not package assets or publish.
"""

from datetime import date
import hashlib
import json
import re
import unicodedata
from urllib.parse import urlsplit


SOURCE_MODE = 'public-verified-reader-v1'
MODERN_NOTES_VERSION = 'public-modern-notes-v1'
STEM_PREFIX = '《十万个为什么》'
_VOLUME = re.compile(r'[\w-]+_[12]')
_CJK = re.compile(r'[\u4e00-\u9fff]')
_BLOCK_ID = re.compile(r'[A-Za-z0-9_-]{1,80}')
_NOTE_ID = re.compile(r'[a-z0-9]+(?:-[a-z0-9]+)*')
_MODERN_URL = re.compile(r'https://((?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,24})'
                         r'(/(?:[A-Za-z0-9._~-]+/)*[A-Za-z0-9._~-]*)?')
_NON_PUBLIC = {'localhost', 'local', 'localdomain', 'internal', 'onion', 'test', 'invalid',
               'example', 'lan', 'home'}
_DIGEST = re.compile(r'[0-9a-f]{64}')
_KINDS = {'paragraph', 'heading', 'caption', 'equation', 'table', 'illustration'}
_ARTICLE = {'id', 'volume_id', 'legacy_n', 'historical_ordinal', 'printed_start',
            'printed_last', 'title', 'author', 'blocks', 'paras', 'py'}
_BLOCK = {'id', 'kind', 'format', 'text'}
# Current printed folios and historical ordinals are far below this bound.
# Arrays are reader-compatible and do not contain identities for omitted rows.
_ROUTE_LIMIT = 10_000


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _shape(value, required, extra=()):
    return isinstance(value, dict) and required <= value.keys() <= required | set(extra)


def _position(value):
    return type(value) is int and 0 < value <= _ROUTE_LIMIT


def _nonblank(value):
    return isinstance(value, str) and bool(value.strip())


def _pinyin(text, py):
    return isinstance(py, str) and len(py.split()) == len(_CJK.findall(text))


def _asset_path(path):
    return (isinstance(path, str) and len(path) <= 400
            and path.startswith(('assets/illus/', 'assets/restored/'))
            and path.rsplit('.', 1)[-1].lower() in {'png', 'jpg', 'jpeg', 'webp'}
            and all(re.fullmatch(r'[\w-][\w.-]*', part) and not part.endswith('.')
                    for part in path.split('/')))


def _sources(sources):
    _require(isinstance(sources, (list, tuple)) and 1 <= len(sources) <= 6,
             'Annotation needs a bounded approved source list')
    result, seen = [], set()
    for source in sources:
        _require(_shape(source, {'label', 'url'}) and _nonblank(source['label'])
                 and len(source['label']) <= 180, 'Unexpected public source fields')
        url = source['url']
        _require(isinstance(url, str) and url.startswith('https://') and len(url) <= 2048
                 and not any(ch.isspace() or ch in '\\<>' or ord(ch) < 32 for ch in url),
                 'Public annotation source must be a plain HTTPS URL')
        parts = urlsplit(url)
        _require(parts.hostname and not parts.username and not parts.password
                 and parts.port in (None, 443) and url not in seen,
                 'Invalid or duplicate public annotation source')
        seen.add(url)
        result.append({'label': source['label'], 'url': url})
    return result


def _blocks(article):
    blocks, paras, py = article['blocks'], article['paras'], article['py']
    _require(isinstance(blocks, (list, tuple)) and isinstance(paras, (list, tuple))
             and isinstance(py, (list, tuple)) and 0 < len(blocks) == len(paras) == len(py),
             'Public blocks, paragraphs and pronunciations disagree')
    runtime, searchable, ids = [], [], set()
    for block, text, gloss in zip(blocks, paras, py):
        _require(_shape(block, _BLOCK, ('asset', 'asset_sha256', 'notice'))
                 and isinstance(block['id'], str) and _BLOCK_ID.fullmatch(block['id'])
                 and block['id'] not in ids and isinstance(block['kind'], str)
                 and block['kind'] in _KINDS and block['format'] == 'plain'
                 and isinstance(text, str) and block['text'] == text and _pinyin(text, gloss),
                 'Invalid or inconsistent approved public block')
        ids.add(block['id'])
        out = {k: block[k] for k in ('id', 'kind', 'format', 'text')}
        if block['kind'] == 'illustration' or {'asset', 'asset_sha256'} & block.keys():
            digest = block.get('asset_sha256')
            _require(block['kind'] in {'illustration', 'equation', 'table'}
                     and _asset_path(block.get('asset'))
                     and isinstance(digest, str) and _DIGEST.fullmatch(digest),
                     'Invalid approved block asset')
            out['asset'] = block['asset']
        if 'notice' in block:
            notice = block['notice']
            _require(_shape(notice, {'text', 'py', 'sources', 'excludeFromSearch'})
                     and _nonblank(notice['text']) and len(notice['text']) <= 600
                     and _pinyin(notice['text'], notice['py'])
                     and type(notice['excludeFromSearch']) is bool,
                     'Invalid typed public notice')
            # The reader renders notice prose and pinyin adjacent to this block.
            # Never let search snippets detach notice-bound originals from that setting.
            out.update(notice=notice['text'], noticePy=notice['py'], noticeSources=_sources(notice['sources']))
        elif text:
            searchable.append(text)
        runtime.append(out)
    _require(any(b['kind'] != 'illustration' and b['text'].strip() for b in runtime),
             'Admitted public article has no readable source prose')
    return runtime, searchable


def _author_fields(author, searchable):
    fields = {'author': author} if _nonblank(author) else {}
    ends, offset = [], 0
    for fragment in searchable[:-1]:
        # JS snippet offsets count UTF-16 units, including our single separator.
        offset += len(fragment.encode('utf-16-le')) // 2 + 1
        ends.append(offset)
    if ends:
        fields['bodyEnds'] = ends
    return fields


def _note_text(value, limit, *, multiline=False):
    return (_nonblank(value) and value == value.strip() and len(value) <= limit
            and not any(c in '<>' or (unicodedata.category(c).startswith('C')
                                      and not (multiline and c == '\n')) for c in value))


def _editorial_provenance(article):
    fields = {'edition', 'editorialModernNote'}
    present = fields & article.keys()
    if not present:
        return 'verified', None
    _require(present == fields, 'Both public editorial provenance fields are required')
    edition, note = article['edition'], article['editorialModernNote']
    if edition == 'verified':
        _require(note is None, 'Verified originals must not carry an editorial-edition note')
        return edition, None
    _require(edition == 'editorial_excerpt' and _shape(note, {'placement', 'text', 'sources'})
             and note['placement'] in ('progress', 'inline') and _note_text(note['text'], 1600, multiline=True)
             and isinstance(note['sources'], (list, tuple))
             and all(_shape(ref, {'label', 'url', 'role'}) and ref['role'] in ('science', 'safety')
                     for ref in note['sources']),
             'Invalid reviewed editorial-edition provenance')
    refs = _sources([{k: ref[k] for k in ('label', 'url')} for ref in note['sources']])
    return edition, {'placement': note['placement'], 'text': note['text'],
                     'sources': [{**ref, 'role': raw['role']} for ref, raw in zip(refs, note['sources'])]}


def _modern_notes(notes, admitted):
    if notes is None:
        return []
    _require(isinstance(notes, (list, tuple)) and len(notes) <= 384,
             'Approved modern notes must be a bounded list or tuple')
    result, note_ids, targets = [], set(), set()
    for note in notes:
        _require(_shape(note, {'articleId', 'id', 'title', 'text', 'asOf', 'sources'})
                 and isinstance(note['articleId'], str) and note['articleId'] in admitted
                 and note['articleId'] not in targets and isinstance(note['id'], str)
                 and len(note['id']) <= 64 and _NOTE_ID.fullmatch(note['id'])
                 and note['id'] not in note_ids and _note_text(note['title'], 400)
                 and _note_text(note['text'], 1600, multiline=True)
                 and isinstance(note['asOf'], str)
                 and date.fromisoformat(note['asOf']).isoformat() == note['asOf'],
                 'Invalid or duplicate public-only modern note or target')
        sources = _sources(note['sources'])
        for source in sources:
            url = source['url']
            match = _MODERN_URL.fullmatch(url)
            _require(match and len(url) <= 500 and _note_text(source['label'], 180)
                     and not any(s.startswith('xn--') for s in match[1].split('.'))
                     and match[1].rsplit('.', 1)[-1] not in _NON_PUBLIC
                     and not any(s in {'.', '..'} for s in (match[2] or '').split('/')),
                     'Unsupported public modern-note citation')
        note_ids.add(note['id'])
        targets.add(note['articleId'])
        result.append({**{k: note[k] for k in ('articleId', 'id', 'title', 'text', 'asOf')},
                       'sources': sources})
    return result


def _js(name, payload):
    value = json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
    # Emit JS text safely while preserving the exact canonical Unicode once parsed.
    value = value.replace('<', r'\u003c').replace('\u2028', r'\u2028').replace('\u2029', r'\u2029')
    return f'window.{name}={value};\n'


def serialize_public_reader(articles, volume_names, *, modern_notes=None, author_search=False):
    """Return root-relative JS filenames and strings for a public-only reader.

    volume_names is an ordered, exact short-volume-ID to safe display-name map.
    Explicit metadata supplies the stable ID, printed start and historical
    ordinal. A page alias exists only for a unique admitted printed start.
    Reviewed editorial provenance is optional on that same article schema.
    Opt in to exact canonical byline search and notice-safe body boundaries;
    this does not enable the separate caption, formula or table search fields.
    """
    _require(type(author_search) is bool, 'Author search opt-in must be a boolean')
    _require(isinstance(articles, (list, tuple)) and bool(articles)
             and isinstance(volume_names, dict) and bool(volume_names),
             'Explicit admitted articles and public volume names are required')
    _require(all(isinstance(v, str) and _VOLUME.fullmatch(v) and _nonblank(name)
                 and len(name) <= 120 for v, name in volume_names.items()),
             'Invalid public volume name mapping')
    groups = {v: [] for v in volume_names}
    seen, ordinals, verified = set(), set(), set()
    for article in articles:
        _require(_shape(article, _ARTICLE, ('edition', 'editorialModernNote')),
                 'Unexpected public-only article fields')
        vid, legacy, ordinal, aid = (article[k] for k in ('volume_id', 'legacy_n', 'historical_ordinal', 'id'))
        first, last = article['printed_start'], article['printed_last']
        _require(isinstance(vid, str) and vid in groups and _position(legacy) and _position(ordinal)
                 and aid == f'{vid}:{legacy:03d}' and aid not in seen and (vid, ordinal) not in ordinals
                 and _position(first) and _position(last) and first <= last
                 and _nonblank(article['title'])
                 and (article['author'] is None or isinstance(article['author'], str)),
                 'Invalid or duplicate admitted public article identity')
        seen.add(aid)
        ordinals.add((vid, ordinal))
        blocks, searchable = _blocks(article)
        edition, editorial = _editorial_provenance(article)
        if edition == 'verified':
            verified.add(aid)
        groups[vid].append((article, blocks, searchable, edition, editorial))
    _require(all(groups.values()), 'Volume names must describe exactly the admitted volumes')
    notes = _modern_notes(modern_notes, verified)

    files, catalog, meta_rows, search, search_fields = {}, {}, [], [], {}
    for vid, rows in groups.items():
        rows.sort(key=lambda item: item[0]['historical_ordinal'])
        stem = STEM_PREFIX + vid
        subject, part = vid.rsplit('_', 1)
        meta = {'id': stem, 'name': volume_names[vid], 'subject': subject, 'part': part}
        maximum = max(item[0]['printed_last'] for item in rows)
        by_ordinal = [None] * (rows[-1][0]['historical_ordinal'] + 1)
        by_id, by_page, page_mode, page_map = {}, [None] * (maximum + 1), ['missing'] * (maximum + 1), [-1] * (maximum + 1)
        starts, display, toc = {}, [], []
        for n, (article, blocks, searchable, edition, editorial) in enumerate(rows, 1):
            aid, ordinal = article['id'], article['historical_ordinal']
            first, last, title = article['printed_start'], article['printed_last'], article['title']
            by_ordinal[ordinal] = aid
            by_id[aid] = {'n': n, 'page': first, 'historicalOrdinal': ordinal, 'scanAllowed': False}
            starts.setdefault(first, []).append((aid, n))
            toc.append([n, title, first])
            display.append({
                'n': n, 'historicalOrdinal': ordinal, 'legacyArticleN': article['legacy_n'],
                'sourceId': aid, 'page': first, 'last': last, 'end': last + 1,
                'title': title, 'author': article['author'] or '',
                'blocks': blocks, 'paras': list(article['paras']), 'py': list(article['py']),
                'chars': sum(map(len, article['paras'])), 'summary': '', 'easy': False,
                'core': [], 'cids': [], 'progress': [], 'notes': [], 'rare': [], 'ratio': 0,
                'links': [], 'stableLinkCandidates': [], 'pendingLinks': [],
                'verification': {'status': edition}, 'editorialModernNote': editorial,
            })
            search.append([stem, first, title, '\n'.join(searchable), n, aid, ordinal])
            if author_search:
                search_fields[aid] = _author_fields(display[-1]['author'], searchable)
        for page, matches in starts.items():
            if len(matches) == 1:
                aid, n = matches[0]
                by_page[page], page_mode[page], page_map[page] = aid, 'verified', n - 1
        data = {'meta': meta, 'offset': 0, 'maxPage': maximum, 'toc': toc, 'pageMap': page_map,
                'historicalRoutes': {'byOrdinal': by_ordinal, 'byId': by_id,
                                     'byPage': by_page, 'pageMode': page_mode}, 'articles': display}
        files[f'data/vols/{vid}.js'] = _js(f'SWHY_VOL[{json.dumps(stem, ensure_ascii=False)}]', data)
        catalog[stem] = {'name': meta['name'], 'subject': subject, 'pdf': None, 'offset': 0,
                         'entries': [[t[1], t[2]] for t in toc], 'scanFilesIncluded': False}
        meta_rows.append(meta)

    count = len(seen)
    files['data/catalog.js'] = _js('SWHY_CATALOG', catalog)
    files['data/search.js'] = _js('SWHY_SEARCH', search)
    files['data/concepts.js'] = _js('SWHY_CONCEPTS', {'concepts': [], 'subjects': {}})
    files['data/illus.js'] = _js('SWHY_ILLUS', {})
    manifest = {'sourceMode': SOURCE_MODE, 'volumes': meta_rows, 'builtIds': list(catalog),
                'built': list(volume_names.values()),
                'stats': {'volumes': len(groups), 'builtVolumes': len(groups),
                          'catalogTitles': count, 'digitizedArticles': count, 'concepts': 0},
                'verification': {'scanFilesIncluded': False, 'verifiedArticles': len(verified),
                                 'renderedArticles': count, 'totalArticles': count}}
    if count > len(verified):
        manifest['verification']['editorialArticles'] = count - len(verified);
    if author_search:
        manifest['searchFieldsVersion'] = 1
        files['data/search-fields.js'] = _js('SWHY_SEARCH_FIELDS', search_fields)
    if notes:
        manifest['modernNotesVersion'] = MODERN_NOTES_VERSION
        files['data/modern-notes.js'] = _js('SWHY_MODERN_NOTES', {
            'schemaVersion': MODERN_NOTES_VERSION, 'notes': notes})
    digest = hashlib.sha256(_js('SWHY_MANIFEST', manifest).encode('utf-8'))
    for name in sorted(files):
        digest.update(name.encode('utf-8') + b'\0' + files[name].encode('utf-8') + b'\0')
    manifest['stamp'] = digest.hexdigest()[:16]
    files['data/manifest.js'] = _js('SWHY_MANIFEST', manifest)
    return files
