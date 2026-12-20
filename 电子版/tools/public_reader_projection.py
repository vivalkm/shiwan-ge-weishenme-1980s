"""Text-only projection of a separately approved, metadata-admitted reader subset.

The caller must pass independently approved article IDs and a reviewed inventory
of warning-sensitive IDs. This helper does not approve release, carry necessary
warnings, or render its strings.
"""
from __future__ import annotations

from contextlib import closing
from datetime import date
from pathlib import Path, PurePosixPath
import hashlib
import json
import re
import sqlite3
from types import MappingProxyType
from urllib.parse import urlsplit

from verified_reader_scope import Frozen, article_path, dataset, project, trusted_tools


PUBLIC_PAYLOAD_SCHEMA_VERSION = 1
FULL_OBJECT_ID = re.compile(r'(?:[0-9a-f]{40}|[0-9a-f]{64})')
STABLE_ID = re.compile(r'[\w]+:[0-9]{3}')
CJK = re.compile(r'[\u4e00-\u9fff]')
TEXT_KINDS = frozenset({'paragraph', 'heading', 'caption', 'equation', 'table'})
ARTICLE_FIELDS = ('id', 'volume_id', 'legacy_n', 'historical_ordinal',
                  'printed_start', 'printed_last', 'title', 'author')
SEARCH_FIELDS = ('id', 'volume_id', 'legacy_n', 'historical_ordinal',
                 'printed_start', 'title')


def _ids(values, label, *, empty=False):
    if not isinstance(values, (list, tuple)) or (not empty and not values):
        raise ValueError(f'{label} must be a {"list or tuple" if empty else "nonempty list or tuple"}')
    if any(not isinstance(aid, str) or not STABLE_ID.fullmatch(aid) for aid in values):
        raise ValueError(f'{label} must contain exact stable IDs')
    ids = set(values)
    if len(ids) != len(values):
        raise ValueError(f'{label} contains duplicate IDs')
    return ids


def _assert_same_ids(actual, expected, label):
    if set(actual) == expected and len(actual) == len(expected):
        return
    missing = ', '.join(sorted(expected - set(actual))) or 'none'
    extra = ', '.join(sorted((aid for aid in set(actual) - expected
                             if isinstance(aid, str) and STABLE_ID.fullmatch(aid)))) or 'none'
    raise ValueError(f'{label} does not match approved IDs (missing: {missing}; extra: {extra})')


def _check_pinyin(text, py, aid):
    if not isinstance(py, str) or len(py.split()) != len(CJK.findall(text)):
        raise ValueError(f'Misaligned pinyin for {aid}')


def _check_identity(aid, volume_id, legacy_n, historical_ordinal):
    if (type(legacy_n) is not int or legacy_n < 1 or not isinstance(volume_id, str)
            or aid != f'{volume_id}:{legacy_n:03d}'
            or type(historical_ordinal) is not int or historical_ordinal < 1):
        raise ValueError(f'Invalid stable identity for {aid}')


def _check_display(aid, start, last, title, author):
    if (type(start) is not int or start < 1 or type(last) is not int or last < start
            or not isinstance(title, str) or not title.strip()
            or (author is not None and not isinstance(author, str))):
        raise ValueError(f'Invalid public article fields for {aid}')



def _selection(public_article_ids, warning_sensitive_article_ids, pinyins):
    approved = _ids(public_article_ids, 'Public article IDs')
    sensitive = _ids(warning_sensitive_article_ids, 'Warning-sensitive article IDs', empty=True)
    if approved & sensitive:
        raise ValueError('Text-only public projection cannot carry required warnings: '
                         + ', '.join(sorted(approved & sensitive)))
    if not callable(pinyins):
        raise ValueError('An explicit pinyin callback is required')
    return approved, sensitive


def project_articles(db, public_article_ids, *, pinyins, warning_sensitive_article_ids):
    """Return minimal records in volume and historical order from the admitted DB.

    Only plain source text is emitted. Illustration blocks are omitted; a
    structured text block backed by artwork is unsupported here. No asset,
    scan, review, routing, or annotation fields are selected for emission.
    """
    approved, _ = _selection(public_article_ids, warning_sensitive_article_ids, pinyins)

    # Finish the identity preflight before requesting title, byline or block text.
    identities = list(db.execute(
        """SELECT i.id,i.volume_id,i.legacy_n,i.ordinal
           FROM identity i JOIN volume v ON v.id=i.volume_id
           WHERE i.eligible=1 ORDER BY v.ordinal,i.ordinal"""
    ))
    _assert_same_ids([row[0] for row in identities], approved, 'Eligible identity set')
    _assert_same_ids([aid for (aid,) in db.execute('SELECT id FROM article')], approved,
                     'Admitted article set')

    articles = []
    for aid, volume_id, legacy_n, historical_ordinal in identities:
        _check_identity(aid, volume_id, legacy_n, historical_ordinal)
        pages = db.execute(
            'SELECT start_page,last_page,title,author FROM article WHERE id=? AND eligible=1',
            (aid,),
        ).fetchone()
        if pages is None:
            raise ValueError(f'Missing admitted article {aid}')
        start, last, title, author = pages
        _check_display(aid, start, last, title, author)

        blocks = []
        py = []
        for expected, (ordinal, kind, fmt, asset_backed, block_text) in enumerate(db.execute(
            """SELECT b.ordinal,b.kind,b.format,
                      EXISTS(SELECT 1 FROM figure f WHERE f.article_id=b.article_id
                             AND f.block_id=b.id AND f.kind='block'),
                      CASE WHEN b.kind<>'illustration' THEN b.text END
               FROM block b WHERE b.article_id=? ORDER BY b.ordinal""",
            (aid,),
        ), 1):
            if ordinal != expected or fmt != 'plain':
                raise ValueError(f'Unsupported block order or format for {aid}')
            if kind == 'illustration':
                continue
            if kind not in TEXT_KINDS or asset_backed or not isinstance(block_text, str):
                raise ValueError(f'Unsupported text block for {aid}')
            gloss = pinyins(block_text, aid if kind == 'paragraph' else None)
            _check_pinyin(block_text, gloss, aid)
            blocks.append({'kind': kind, 'text': block_text})
            py.append(gloss)
        paras = [b['text'] for b in blocks]
        if not any(t.strip() for t in paras):
            raise ValueError(f'No permitted text for {aid}')
        articles.append(dict(zip(ARTICLE_FIELDS,
                                 (aid, volume_id, legacy_n, historical_ordinal,
                                  start, last, title, author)),
                             blocks=blocks, paras=paras, py=py))
    return articles


def derive_search_documents(articles):
    """Derive search only from the same ordered canonical text that will render."""
    if not isinstance(articles, (list, tuple)) or not articles:
        raise ValueError('Canonical articles are required')
    documents = []
    ids = set()
    for article in articles:
        if not isinstance(article, dict) or set(article) != set(ARTICLE_FIELDS) | {'blocks', 'paras', 'py'}:
            raise ValueError('Unexpected canonical article fields')
        aid = article['id']
        if not isinstance(aid, str) or not STABLE_ID.fullmatch(aid) or aid in ids:
            raise ValueError('Invalid or duplicate canonical article ID')
        ids.add(aid)
        _check_identity(aid, article['volume_id'], article['legacy_n'], article['historical_ordinal'])
        _check_display(aid, article['printed_start'], article['printed_last'],
                       article['title'], article['author'])
        blocks = article['blocks']
        if (not isinstance(blocks, list) or not blocks
                or any(not isinstance(b, dict) or set(b) != {'kind', 'text'}
                       or not isinstance(b['kind'], str) or b['kind'] not in TEXT_KINDS
                       or not isinstance(b['text'], str) for b in blocks)):
            raise ValueError(f'Unexpected canonical blocks for {aid}')
        parts = [b['text'] for b in blocks]
        py = article['py']
        if (article['paras'] != parts or not any(t.strip() for t in parts)
                or not isinstance(py, list) or len(py) != len(parts)):
            raise ValueError(f'Canonical paragraph or pinyin drift for {aid}')
        for text, gloss in zip(parts, py):
            _check_pinyin(text, gloss, aid)
        documents.append({**{key: article[key] for key in SEARCH_FIELDS}, 'text': ''.join(parts)})
    return documents


def _check_source_revision(source_revision):
    if not isinstance(source_revision, str) or not FULL_OBJECT_ID.fullmatch(source_revision):
        raise ValueError('Public payload requires a full immutable source revision')


def _canonical_digest(value):
    # Hash the public data only, as compact canonical UTF-8 JSON with no newline.
    data = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'),
                      allow_nan=False).encode('utf-8')
    return hashlib.sha256(data).hexdigest()


def describe_public_payload(source_revision, public_article_ids, articles, search):
    """Bind matching public article/search arrays to a resolved Git commit and schema."""
    _check_source_revision(source_revision)
    approved = _ids(public_article_ids, 'Public article IDs')
    canonical_search = derive_search_documents(articles)
    ordered_ids = [article['id'] for article in articles]
    _assert_same_ids(ordered_ids, approved, 'Canonical public article set')
    if not isinstance(search, (list, tuple)) or list(search) != canonical_search:
        raise ValueError('Public search documents do not match canonical articles')
    descriptor = {
        'schemaVersion': PUBLIC_PAYLOAD_SCHEMA_VERSION,
        'sourceRevision': source_revision,
        'articleIds': ordered_ids,
        'articleCount': len(articles),
        'searchCount': len(search),
        'articlesSha256': _canonical_digest(articles),
        'searchSha256': _canonical_digest(search),
    }
    descriptor['releaseSha256'] = _canonical_digest(descriptor)
    return descriptor



def build_public_payload(root, revision, public_article_ids, *, pinyins, warning_sensitive_article_ids):
    """Build a text-only payload in memory from an immutable, explicitly approved subset."""
    approved, sensitive = _selection(public_article_ids, warning_sensitive_article_ids, pinyins)
    expected_reads = {article_path(aid) for aid in approved}
    root = Path(root)
    with Frozen(root, revision) as frozen, closing(sqlite3.connect(':memory:')) as db:
        _check_source_revision(frozen.commit)
        db.execute('PRAGMA temp_store=MEMORY')
        review, _ = trusted_tools(root)
        metadata = dataset(frozen, review.CHECKS, public_article_ids=sorted(approved))
        if metadata[1] != approved or frozen.body_reads:
            raise ValueError('Public admission does not match approved IDs before projection')
        project(frozen, db, metadata, include_reader_links=False)
        if frozen.body_reads != expected_reads:
            raise ValueError('Public projection body-read audit does not match approved IDs')
        articles = project_articles(db, sorted(approved), pinyins=pinyins,
                                    warning_sensitive_article_ids=sorted(sensitive))
        search = derive_search_documents(articles)
        descriptor = describe_public_payload(frozen.commit, sorted(approved), articles, search)
        return {'descriptor': descriptor, 'articles': articles, 'search': search}


RICH_TEXT_KINDS = TEXT_KINDS | {'illustration'}
RICH_BLOCK_ID = re.compile(r'[A-Za-z0-9_-]{1,80}')
ASSET_SHA256 = re.compile(r'[0-9a-f]{64}')
NOTE_ID = re.compile(r'[a-z0-9]+(?:-[a-z0-9]+)*')
ASSET_ROOTS = ('assets/illus/', 'assets/restored/')
ASSET_SUFFIXES = frozenset({'.png', '.jpg', '.jpeg', '.webp'})
RESERVED_ASSET_SEGMENT = re.compile(r'(?:con|prn|aux|nul|com[1-9¹²³]|lpt[1-9¹²³])', re.IGNORECASE)


def _shape(record, required, optional=()):
    return (isinstance(record, dict) and set(required) <= record.keys()
            and record.keys() <= set(required) | set(optional))


def _short_text(text, limit):
    return isinstance(text, str) and bool(text.strip()) and len(text) <= limit


def _approved_sources(sources):
    if not isinstance(sources, (list, tuple)) or not 1 <= len(sources) <= 6:
        raise ValueError('Approved annotation needs a bounded source list')
    result = []
    urls = set()
    for source in sources:
        if not _shape(source, ('label', 'url')) or not _short_text(source['label'], 180):
            raise ValueError('Unexpected annotation source fields')
        url = source['url']
        if (not isinstance(url, str) or len(url) > 2048 or not url.startswith('https://')
                or any(c.isspace() or ord(c) < 32 or c in '\\<>' for c in url)):
            raise ValueError('Annotation source must be a plain HTTPS URL')
        parsed = urlsplit(url)
        if (not parsed.hostname or not re.fullmatch(r'[a-z0-9][a-z0-9.-]*\.[a-z0-9-]+', parsed.hostname)
                or parsed.username is not None or parsed.password is not None or parsed.port not in (None, 443)
                or url in urls):
            raise ValueError('Invalid or duplicate annotation source URL')
        urls.add(url)
        result.append({'label': source['label'], 'url': url})
    return result


def _approved_asset_map(assets):
    if not isinstance(assets, dict):
        raise ValueError('Approved asset paths and digests must be a mapping')
    folded = set()
    for path, digest in assets.items():
        if (not isinstance(path, str) or not path.startswith(ASSET_ROOTS)
                or len(path) > 400 or PurePosixPath(path).suffix.lower() not in ASSET_SUFFIXES
                or any(not re.fullmatch(r'[\w-][\w.-]*', s) or s.endswith('.')
                       or RESERVED_ASSET_SEGMENT.fullmatch(s.split('.', 1)[0]) for s in path.split('/'))
                or path.casefold() in folded
                or not isinstance(digest, str) or not ASSET_SHA256.fullmatch(digest)):
            raise ValueError('Invalid approved asset path or digest')
        folded.add(path.casefold())
    return dict(assets)


def _approved_warning_map(records, approved):
    if not isinstance(records, (list, tuple)):
        raise ValueError('Approved inline warnings must be a list or tuple')
    result = {}
    for row in records:
        if not _shape(row, ('articleId', 'blockId', 'blockTextSha256', 'notice',
                            'noticePy', 'sources', 'excludeFromSearch')):
            raise ValueError('Unexpected approved warning fields')
        aid, bid, digest = row['articleId'], row['blockId'], row['blockTextSha256']
        if (not isinstance(aid, str) or aid not in approved
                or not isinstance(bid, str) or not RICH_BLOCK_ID.fullmatch(bid)
                or (aid, bid) in result
                or not isinstance(digest, str) or not ASSET_SHA256.fullmatch(digest)
                or not _short_text(row['notice'], 600) or type(row['excludeFromSearch']) is not bool):
            raise ValueError('Invalid or duplicate approved inline warning')
        _check_pinyin(row['notice'], row['noticePy'], aid)
        result[aid, bid] = (digest, {'text': row['notice'], 'py': row['noticePy'],
                                    'sources': _approved_sources(row['sources']),
                                    'excludeFromSearch': row['excludeFromSearch']})
    return result


def _approved_notes(records, order):
    if not isinstance(records, (list, tuple)):
        raise ValueError('Approved modern notes must be a list or tuple')
    result, seen = [], set()
    for row in records:
        if not _shape(row, ('articleId', 'id', 'title', 'text', 'asOf', 'sources')):
            raise ValueError('Unexpected approved modern-note fields')
        aid, nid, stamp = row['articleId'], row['id'], row['asOf']
        if (not isinstance(aid, str) or aid not in order or not _short_text(nid, 80)
                or not NOTE_ID.fullmatch(nid) or nid in seen or not _short_text(row['title'], 200)
                or not _short_text(row['text'], 1600)
                or not isinstance(stamp, str) or not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', stamp)):
            raise ValueError('Invalid or duplicate approved modern note')
        date.fromisoformat(stamp)
        seen.add(nid)
        result.append({**row, 'sources': _approved_sources(row['sources'])})
    return sorted(result, key=lambda row: (order[row['articleId']], row['id']))


EDITORIAL_EDITION = 'editorial_excerpt'
VERIFIED_EDITION = 'verified'


def _approved_excerpts(records, excerpt_ids):
    if not isinstance(records, (list, tuple)):
        raise ValueError('Approved editorial readings must be a list or tuple')
    result = {}
    for row in records:
        if not _shape(row, ('articleId', 'contentSha256', 'placement', 'text', 'sources')):
            raise ValueError('Unexpected approved editorial reading fields')
        aid, digest = row['articleId'], row['contentSha256']
        if (not isinstance(aid, str) or aid not in excerpt_ids or aid in result
                or not isinstance(digest, str) or not ASSET_SHA256.fullmatch(digest)
                or row['placement'] not in ('progress', 'inline')
                or not _short_text(row['text'], 1600)):
            raise ValueError('Invalid or duplicate approved editorial reading')
        sources = row['sources']
        if (not isinstance(sources, (list, tuple)) or not 1 <= len(sources) <= 6
                or any(not _shape(source, ('label', 'url', 'role'))
                       or source['role'] not in ('safety', 'science') for source in sources)):
            raise ValueError('Invalid editorial citation roles')
        roles = [source['role'] for source in sources]
        if row['placement'] == 'progress' and 'science' not in roles:
            raise ValueError('Edited reading lacks required contextual sources')
        cleaned = _approved_sources([{k: source[k] for k in ('label', 'url')} for source in sources])
        note = {k: row[k] for k in ('placement', 'text')}
        note['sources'] = [{**source, 'role': role} for source, role in zip(cleaned, roles)]
        result[aid] = (digest, note)
    _assert_same_ids(list(result), excerpt_ids, 'Editorial reading approvals')
    return result



def normalize_public_articles(articles, public_article_ids, *, approved_warnings,
                              approved_assets, approved_modern_notes,
                              approved_excerpt_ids=(), approved_excerpt_records=()):
    """Adapt a vetted, public-cleared rich article list without reading or writing files.

    Input must already be stripped of private metadata. The approvals declare
    exact positional notices and assets, not permission to clear content.
    This function verifies asset references and digests, not asset bytes.
    """
    approved = _ids(public_article_ids, 'Public article IDs')
    editorial_ids = _ids(approved_excerpt_ids, 'Approved editorial reading IDs', empty=True)
    if not editorial_ids <= approved:
        raise ValueError('Editorial reading IDs must be included in the approved public scope')
    editorial = _approved_excerpts(approved_excerpt_records, editorial_ids)
    if not isinstance(articles, (list, tuple)) or not articles:
        raise ValueError('Vetted rich articles are required')
    for article in articles:
        if (not _shape(article, ARTICLE_FIELDS + ('blocks', 'py'), ('paras', 'edition'))
                or not isinstance(article['id'], str) or not STABLE_ID.fullmatch(article['id'])):
            raise ValueError('Unexpected rich article fields or identity')
        is_editorial = article['id'] in editorial_ids
        if article.get('edition', VERIFIED_EDITION) != (EDITORIAL_EDITION if is_editorial else VERIFIED_EDITION):
            raise ValueError('Editorial reading classification does not match its explicit approval')
    ordered_ids = [article['id'] for article in articles]
    _assert_same_ids(ordered_ids, approved, 'Vetted rich article set')
    assets = _approved_asset_map(approved_assets)
    warnings = _approved_warning_map(approved_warnings, approved)
    notes = _approved_notes(approved_modern_notes, {aid: n for n, aid in enumerate(ordered_ids)
                                                  if aid not in editorial_ids})

    normalized, search, used_assets, seen_routes = [], [], {}, set()
    for article in articles:
        aid = article['id']
        is_editorial = aid in editorial_ids
        _check_identity(aid, article['volume_id'], article['legacy_n'], article['historical_ordinal'])
        _check_display(aid, article['printed_start'], article['printed_last'],
                       article['title'], article['author'])
        route = (article['volume_id'], article['historical_ordinal'])
        if route in seen_routes:
            raise ValueError(f'Duplicate historical ordinal for {aid}')
        seen_routes.add(route)
        blocks, py = article['blocks'], article['py']
        if (not isinstance(blocks, (list, tuple)) or not blocks
                or not isinstance(py, (list, tuple)) or len(py) != len(blocks)):
            raise ValueError(f'Missing rich blocks or misaligned pinyin for {aid}')
        output, parts, searchable, block_ids = [], [], [], set()
        for block, gloss in zip(blocks, py):
            if not _shape(block, ('id', 'kind', 'text'),
                          ('format', 'asset', 'asset_sha256', 'warningRequired')):
                raise ValueError(f'Unexpected rich block fields for {aid}')
            bid, kind, text = block['id'], block['kind'], block['text']
            required = block.get('warningRequired', False)
            if (not isinstance(bid, str) or not RICH_BLOCK_ID.fullmatch(bid) or bid in block_ids
                    or not isinstance(kind, str) or kind not in RICH_TEXT_KINDS or not isinstance(text, str)
                    or block.get('format', 'plain') != 'plain' or type(required) is not bool):
                raise ValueError(f'Invalid rich block for {aid}')
            block_ids.add(bid)
            _check_pinyin(text, gloss, aid)
            item = {'id': bid, 'kind': kind, 'format': 'plain', 'text': text}
            if kind == 'illustration' or {'asset', 'asset_sha256'} & block.keys():
                path, digest = block.get('asset'), block.get('asset_sha256')
                if (kind not in {'illustration', 'table', 'equation'} or not isinstance(path, str)
                        or path not in assets or assets[path] != digest):
                    raise ValueError(f'Unapproved inline asset for {aid}')
                item.update(asset=path, asset_sha256=digest)
                used_assets[path] = digest
            warning = warnings.pop((aid, bid), None)
            if required != (warning is not None):
                raise ValueError(f'Inline warning approval mismatch for {aid}')
            if warning:
                digest, notice = warning
                if hashlib.sha256(text.encode('utf-8')).hexdigest() != digest:
                    raise ValueError(f'Inline warning no longer matches block text for {aid}')
                item['notice'] = notice
            # Neither edition permits a snippet to detach original text from an adjacent notice.
            if warning is None:
                searchable.append(text)
            output.append(item)
            parts.append(text)
        if ('paras' in article and article['paras'] != parts
                or not any(b['kind'] != 'illustration' and b['text'].strip() for b in output)):
            raise ValueError(f'Canonical paragraphs missing or inconsistent for {aid}')
        note = None
        if is_editorial:
            approved_digest, note = editorial[aid]
            if _canonical_digest(article) != approved_digest:
                raise ValueError(f'Edited reading does not match its approved body for {aid}')
        result = {**{key: article[key] for key in ARTICLE_FIELDS},
                  'blocks': output, 'paras': parts, 'py': list(py),
                  'edition': EDITORIAL_EDITION if is_editorial else VERIFIED_EDITION,
                  'editorialModernNote': note}
        normalized.append(result)
        search.append({**{key: article[key] for key in SEARCH_FIELDS},
                       'text': '\n'.join(t for t in searchable if t)})
    if warnings:
        raise ValueError('Unmatched approved inline warning blocks')
    return {'articles': normalized, 'search': search, 'modernNotes': notes,
            'assets': dict(sorted(used_assets.items()))}



def _runtime_data(script, name):
    start = f'window.{name}='
    if not isinstance(script, str) or not script.startswith(start) or not script.endswith(';\n'):
        raise ValueError('Unexpected public runtime script envelope')

    def unique_object(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError('Duplicate key in public runtime script')
        return obj

    def unexpected_constant(_):
        raise ValueError('Non-JSON value in public runtime script')

    return json.loads(script[len(start):-2], object_pairs_hook=unique_object,
                      parse_constant=unexpected_constant)


def _runtime_block(block):
    out = {key: block[key] for key in ('id', 'kind', 'format', 'text')}
    if 'asset' in block:
        out['asset'] = block['asset']
    if 'notice' in block:
        note = block['notice']
        out.update(notice=note['text'], noticePy=note['py'], noticeSources=note['sources'])
    return out


def _image_signature(path, data):
    suffix = PurePosixPath(path).suffix.lower()
    if suffix == '.png':
        return data.startswith(b'\x89PNG\r\n\x1a\n')
    if suffix in {'.jpg', '.jpeg'}:
        return data.startswith(b'\xff\xd8\xff')
    return suffix == '.webp' and data[:4] == b'RIFF' and data[8:12] == b'WEBP'


def assemble_public_reader(articles, public_article_ids, volume_names, *, approved_warnings,
                           approved_assets, approved_modern_notes, image_bytes=None):
    """Assemble verified reader data and optional approved images; never access disk.

    Return a path-to-script/bytes mapping and a read-only scope report. An
    incomplete image inventory is useful for validation, not ready to publish.
    """
    from public_reader_runtime import (MODERN_NOTES_VERSION, SOURCE_MODE, STEM_PREFIX,
                                       _js, serialize_public_reader)

    public = normalize_public_articles(
        articles, public_article_ids, approved_warnings=approved_warnings,
        approved_assets=approved_assets, approved_modern_notes=approved_modern_notes,
    )
    files = serialize_public_reader(public['articles'], volume_names, modern_notes=public['modernNotes'])
    names = {'data/manifest.js': 'SWHY_MANIFEST', 'data/catalog.js': 'SWHY_CATALOG',
             'data/search.js': 'SWHY_SEARCH', 'data/concepts.js': 'SWHY_CONCEPTS',
             'data/illus.js': 'SWHY_ILLUS'}
    for volume in volume_names:
        stem = STEM_PREFIX + volume
        names[f'data/vols/{volume}.js'] = f'SWHY_VOL[{json.dumps(stem, ensure_ascii=False)}]'
    if public['modernNotes']:
        names['data/modern-notes.js'] = 'SWHY_MODERN_NOTES'
    if not isinstance(files, dict) or files.keys() != names.keys():
        raise ValueError('Public data script inventory does not match approved volumes/notes')
    parsed = {path: _runtime_data(files[path], name) for path, name in names.items()}

    manifest_path = 'data/manifest.js'
    manifest = parsed[manifest_path]
    stamp = manifest.get('stamp') if isinstance(manifest, dict) else None
    admitted_count = len(public['articles'])
    stems = [STEM_PREFIX + vol for vol in volume_names]
    expected_verification = {'scanFilesIncluded': False, 'verifiedArticles': admitted_count,
                             'renderedArticles': admitted_count, 'totalArticles': admitted_count}
    expected_stats = {'volumes': len(stems), 'builtVolumes': len(stems), 'concepts': 0,
                      'catalogTitles': admitted_count, 'digitizedArticles': admitted_count}
    expected_manifest_keys = {'sourceMode', 'volumes', 'builtIds', 'built', 'stats', 'verification', 'stamp'}
    if public['modernNotes']:
        expected_manifest_keys.add('modernNotesVersion')
    if (not _shape(manifest, expected_manifest_keys)
            or manifest['sourceMode'] != SOURCE_MODE or manifest['builtIds'] != stems
            or manifest['built'] != list(volume_names.values())
            or manifest['verification'] != expected_verification or manifest['stats'] != expected_stats
            or not isinstance(stamp, str) or not re.fullmatch(r'[0-9a-f]{16}', stamp)
            or ('modernNotesVersion' in manifest and manifest['modernNotesVersion'] != MODERN_NOTES_VERSION)
            or parsed['data/illus.js'] != {}
            or parsed['data/concepts.js'] != {'concepts': [], 'subjects': {}}):
        raise ValueError('Public runtime manifest or release version does not match the approved scope')

    digest = hashlib.sha256(_js('SWHY_MANIFEST', {k: v for k, v in manifest.items()
                                                 if k != 'stamp'}).encode('utf-8'))
    for path in sorted(set(names) - {manifest_path}):
        digest.update(path.encode('utf-8') + b'\0' + files[path].encode('utf-8') + b'\0')
    runtime_sha = digest.hexdigest()
    if runtime_sha[:16] != stamp:
        raise ValueError('Public runtime release stamp does not match its data scripts')

    catalog = parsed['data/catalog.js']
    if not isinstance(catalog, dict) or set(catalog) != set(stems):
        raise ValueError('Public catalogue volumes do not match the approved scope')
    canonical_search = {row['id']: row['text'] for row in public['search']}
    groups = {volume: [] for volume in volume_names}
    for row in public['articles']:
        groups[row['volume_id']].append(row)
    expected_search, expected_meta = [], []
    ids, referenced = [], set()
    figure_count = inline_asset_count = notice_count = 0
    for volume, source_rows in groups.items():
        source_rows.sort(key=lambda row: row['historical_ordinal'])
        stem = STEM_PREFIX + volume
        subject, part = volume.rsplit('_', 1)
        meta = {'id': stem, 'name': volume_names[volume], 'subject': subject, 'part': part}
        expected_meta.append(meta)
        data = parsed[f'data/vols/{volume}.js']
        if not isinstance(data, dict) or data.get('meta') != meta:
            raise ValueError('Public volume metadata does not match the approved scope')
        runtime_rows = data.get('articles')
        if not isinstance(runtime_rows, list) or len(runtime_rows) != len(source_rows):
            raise ValueError('Public volume article count does not match the approved scope')
        entries = []
        for n, (rendered, source) in enumerate(zip(runtime_rows, source_rows), 1):
            aid, page, title = source['id'], source['printed_start'], source['title']
            ordinal = source['historical_ordinal']
            expected_blocks = [_runtime_block(block) for block in source['blocks']]
            if (not isinstance(rendered, dict)
                    or (rendered.get('sourceId'), rendered.get('n'), rendered.get('historicalOrdinal'),
                        rendered.get('legacyArticleN'), rendered.get('page'), rendered.get('last'),
                        rendered.get('title'), rendered.get('author')) !=
                       (aid, n, ordinal, source['legacy_n'], page, source['printed_last'],
                        title, source['author'] or '')
                    or rendered.get('blocks') != expected_blocks
                    or rendered.get('paras') != source['paras'] or rendered.get('py') != source['py']):
                raise ValueError(f'Public rendered article, figure or notice differs for {aid}')
            blocks = rendered['blocks']
            figure_count += sum(block['kind'] == 'illustration' for block in blocks)
            inline_asset_count += sum('asset' in block for block in blocks)
            notice_count += sum('notice' in block for block in blocks)
            referenced.update(block['asset'] for block in blocks if 'asset' in block)
            ids.append(aid)
            entries.append([title, page])
            expected_search.append([stem, page, title, canonical_search[aid], n, aid, ordinal])
        if catalog[stem] != {'name': meta['name'], 'subject': subject, 'pdf': None, 'offset': 0,
                             'entries': entries, 'scanFilesIncluded': False}:
            raise ValueError('Public catalogue entries do not match rendered articles')
    if (manifest['volumes'] != expected_meta or referenced != set(public['assets'])
            or parsed['data/search.js'] != expected_search):
        raise ValueError('Public runtime search or asset references do not match canonical articles')
    if public['modernNotes'] and parsed['data/modern-notes.js'] != {
        'schemaVersion': MODERN_NOTES_VERSION, 'notes': public['modernNotes'],
    }:
        raise ValueError('Public modern notes do not match the approved scope')

    supplied = {} if image_bytes is None else image_bytes
    if not isinstance(supplied, dict) or not supplied.keys() <= referenced:
        raise ValueError('Only referenced, approved inline image bytes can be packaged')
    for path, data in supplied.items():
        if (not isinstance(data, bytes) or not _image_signature(path, data)
                or hashlib.sha256(data).hexdigest() != public['assets'][path]):
            raise ValueError('Inline image signature or digest does not match its approval')
    missing = tuple(sorted(referenced - supplied.keys()))
    release_sha = _canonical_digest({'runtimeSha256': runtime_sha, 'assets': public['assets']})
    report = MappingProxyType({
        'sourceMode': SOURCE_MODE, 'releaseStamp': stamp, 'releaseSha256': release_sha,
        'articleIds': tuple(ids), 'volumeCount': len(stems), 'articleCount': len(ids),
        'searchCount': len(expected_search), 'figureCount': figure_count,
        'inlineAssetCount': inline_asset_count, 'noticeCount': notice_count,
        'modernNoteCount': len(public['modernNotes']), 'dataScriptCount': len(names),
        'imageCount': len(supplied), 'missingImagePaths': missing, 'allImageBytesProvided': not missing,
    })
    return {**files, **supplied}, report

