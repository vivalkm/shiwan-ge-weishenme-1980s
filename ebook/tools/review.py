#!/usr/bin/env python3
"""PDF inventory and durable evidence for resumable scan verification.

inventory: create missing page inventories, never overwrite existing decisions.
check/status: validate evidence and summarize effective (hash-aware) review state.
draft --article VOL:NNN: create an unverified transcription-review template.
render --vol VOL --pages 15,16: render original pages into ignored image cache.
"""
import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import baseline as B
from import_source import read_json, validate
from repo_paths import logical, physical

APP = Path(__file__).resolve().parents[1]
SCHEMA = B.ROOT / 'docs/migration/review-record.schema.json'
CHECKS = ('title_author', 'body', 'formulas_tables', 'figures_captions',
          'omissions_duplicates', 'article_boundaries')


def safe(root, relative):
    path = (root / physical(relative)).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError(f'Path escapes review root: {relative}')
    return path


def review_image_path(app, record, image):
    reference = image['path']
    if reference.startswith('review/evidence/'):
        return safe(app / 'review/evidence', reference.removeprefix('review/evidence/'))
    if (record['kind'] == 'article_transcription'
            and reference.startswith('assets/restored/')
            and reference.endswith('.png')
            and len(image['pdf_pages']) == 1
            and not any(part in ('', '.', '..') for part in reference.split('/'))
            and not any(char in reference for char in ('\\', ':'))):
        return safe(app / 'assets/restored', reference.removeprefix('assets/restored/'))
    raise ValueError(f"{record['id']}: unsupported review evidence image path or page scope")


def pdf_module(app=APP):
    sys.path.insert(0, str(app / '.work/pdf-vendor'))
    try:
        import pymupdf
    except ImportError as exc:
        raise ValueError('Install requirements-review.txt into .work/pdf-vendor for PDF inventory/rendering') from exc
    return pymupdf


def save_new(path, value, app=APP):
    path = Path(physical(path))
    path.parent.mkdir(parents=True, exist_ok=True)
    stage = app / '.work/review-staging' / (B.digest_json(str(path)) + '.json')
    stage.parent.mkdir(parents=True, exist_ok=True)
    stage.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    try:
        path.hardlink_to(stage)
    finally:
        stage.unlink(missing_ok=True)


def articles(app=APP):
    return {a['id']: a for path in sorted((app / 'source/articles').rglob('*.json'))
            for a in [read_json(path)]}


def extent_hash(items):
    return B.digest_json({aid: {
        'source': {k: v for k, v in a['source'].items() if k != 'mapping_status'},
        'pdf_pages': page_candidates(a),
    } for aid, a in sorted(items.items())})


def content_hash(article, figures):
    """Exclude workflow status and derived pinyin; include all reviewable content."""
    return B.digest_json({
        'id': article['id'], 'title': article['title'], 'author': article['author'],
        'blocks': article['blocks'], 'figures': figures,
        'source': {k: v for k, v in article['source'].items() if k != 'mapping_status'},
    })


def valid_inferred_mapping(page, by_page):
    """One unreadable or contradictory folio bracketed by two visible body folios."""
    proof = page.get('inference')
    if (not isinstance(proof, dict) or set(proof) != {'printed_page', 'anchors', 'note'}
            or not isinstance(proof['note'], str) or not proof['note'].strip()
            or page['inclusion'] != 'included' or page['classification'] != 'body'):
        return False
    n, printed = page['pdf_page'], proof['printed_page']
    observed = page['observed_printed_page']
    if observed is None:
        if page['mapping_record_ids']:
            return False
    elif (type(observed) is not int or observed <= 0 or observed == printed
          or not page['mapping_record_ids']):
        return False
    if (type(printed) is not int or printed < 2 or printed != page['candidate_printed_page']
            or proof['anchors'] != [n - 1, n + 1]):
        return False
    return all(
        a and a['mapping_status'] == 'verified' and a['inclusion'] == 'included'
        and a['classification'] == 'body' and a['observed_printed_page'] == printed + delta
        and a['candidate_printed_page'] == printed + delta and a['mapping_record_ids']
        for delta in (-1, 1) for a in (by_page.get(n + delta),)
    )


def complete_page(page, decision, states, open_finding=False):
    """Require a scan-first inventory as well as verified associated articles."""
    ids = page['candidate_article_ids']
    return bool(not open_finding and decision and ids
                and page['inclusion'] == 'included' and page['mapping_status'] == 'verified'
                and set(ids) == set(decision['observed_article_ids'])
                and all(states.get(aid) == 'verified' for aid in ids))


def page_candidates(article):
    explicit = [p for b in article['blocks'] for p in (b['pdf_pages'] or [])]
    src = article['source']
    # Partial block references cannot shrink the legacy full-article range.
    legacy = range(src['printed_start'] + src['pdf_offset'],
                   src['printed_last'] + src['pdf_offset'] + 1)
    return sorted(set(explicit) | set(legacy))


def reconcile_coverage(old, new):
    """Refresh associations after source-boundary edits without losing observations."""
    if old['pdf_sha256'] != new['pdf_sha256'] or old['pdf_page_count'] != new['pdf_page_count']:
        raise ValueError('PDF identity/count changed; coverage needs a new reviewed baseline')
    expected_pages = list(range(1, new['pdf_page_count'] + 1))
    if [p['pdf_page'] for p in old['pages']] != expected_pages or [p['pdf_page'] for p in new['pages']] != expected_pages:
        raise ValueError('Cannot refresh malformed/incomplete page inventories')
    merged = json.loads(json.dumps(new))
    for before, after in zip(old['pages'], merged['pages']):
        if before['mapping_status'] == 'inferred':
            for key in ('classification', 'inclusion', 'inclusion_basis',
                        'observed_printed_page', 'mapping_record_ids'):
                after[key] = before[key]
            if before['inference']['printed_page'] == after['candidate_printed_page']:
                after['mapping_status'] = 'inferred'
                after['inference'] = before['inference']
            else:
                after['mapping_status'] = 'needs_review'
        elif before['mapping_record_ids']:
            for key in ('classification', 'inclusion', 'inclusion_basis', 'observed_printed_page', 'mapping_status', 'mapping_record_ids'):
                after[key] = before[key]
            if after['observed_printed_page'] != after['candidate_printed_page']:
                after['mapping_status'] = 'needs_review'
    merged['exceptions'] = [{
        'pdf_page': p['pdf_page'], 'candidate_printed_page': p['candidate_printed_page'],
        'observed_printed_page': p['observed_printed_page'], 'record_ids': p['mapping_record_ids'],
    } for p in merged['pages'] if p['mapping_status'] == 'needs_review']
    merged['offset_status'] = 'needs_review' if merged['exceptions'] else (
        'sample_checked' if any(p['mapping_record_ids'] for p in merged['pages']) else 'unverified')
    return merged


def inventory(app=APP, refresh=False):
    F = pdf_module(app)
    all_articles = articles(app)
    totals = {'volumes': 0, 'pdf_pages': 0, 'included_candidates': 0, 'unknown_inclusion': 0}
    for path in sorted((app / 'source/volumes').glob('*.json')):
        vol = read_json(path)
        vid = vol['id']
        pdf = safe(app.parent, vol['pdf_path'])
        sha = B.digest_file(pdf)
        if sha != vol['pdf_sha256']:
            raise ValueError(f'{vid}: PDF hash differs from source identity')
        selected = {aid: all_articles[aid] for aid in vol['article_ids']}
        by_page = {}
        for aid, article in selected.items():
            for n in page_candidates(article):
                by_page.setdefault(n, []).append(aid)
        with F.open(pdf) as doc:
            pages = []
            for i, page in enumerate(doc, 1):
                candidate_ids = by_page.get(i, [])
                candidate_printed = i - vol['legacy_volume']['offset']
                pages.append({
                    'pdf_page': i, 'size_pt': [round(page.rect.width, 3), round(page.rect.height, 3)],
                    'rotation': page.rotation, 'embedded_text_characters': len(page.get_text()),
                    'candidate_printed_page': candidate_printed if candidate_printed > 0 else None,
                    'candidate_article_ids': candidate_ids,
                    'classification': 'body_candidate' if candidate_ids else 'unknown',
                    'inclusion': 'included' if candidate_ids else 'unknown',
                    'inclusion_basis': 'legacy_article_extent' if candidate_ids else 'not_yet_classified',
                    'observed_printed_page': None, 'mapping_status': 'unverified',
                    'mapping_record_ids': [], 'transcription_status': 'unreviewed',
                })
            if set(by_page) - set(range(1, len(doc) + 1)):
                raise ValueError(f'{vid}: article range outside actual PDF bounds')
        expected = {
            'schema_version': 1, 'volume_id': vid, 'pdf_path': vol['pdf_path'],
            'pdf_sha256': sha, 'pdf_page_count': len(pages),
            'source_extent_sha256': extent_hash(selected),
            'legacy_offset': vol['legacy_volume']['offset'],
            'offset_status': 'unverified', 'exceptions': [], 'pages': pages,
        }
        out = safe(app / 'review/coverage', f'{vid}.json')
        if out.exists():
            existing = read_json(out)
            for key in ('pdf_sha256', 'pdf_page_count'):
                if existing[key] != expected[key]:
                    raise ValueError(f'{vid}: inventory input changed; preserve decisions and investigate {key}')
            if existing['source_extent_sha256'] != expected['source_extent_sha256']:
                if not refresh:
                    raise ValueError(f'{vid}: article extents changed; use inventory --refresh to reconcile associations and retain observed evidence')
                merged = reconcile_coverage(existing, expected)
                history = app / 'review/history/coverage' / (vid + '-' + B.digest_json(existing) + '.json')
                if not history.exists():
                    save_new(history, existing, app)
                stage = out.with_suffix('.json.tmp')
                stage.write_text(json.dumps(merged, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
                stage.replace(out)
                existing = merged
        else:
            save_new(out, expected, app)
            existing = expected
        totals['volumes'] += 1
        totals['pdf_pages'] += len(pages)
        totals['included_candidates'] += sum(bool(p['candidate_article_ids']) for p in pages)
        totals['unknown_inclusion'] += sum(p['inclusion'] == 'unknown' for p in existing['pages'])
    print(json.dumps(totals))
    return totals


def load_index(app=APP):
    """No PDF runtime required for publishing: validate durable inventory/evidence."""
    root = app / 'review'
    index = {'coverage': {}, 'records': {}, 'findings': {}, 'issues': [], 'whole_pages': {}}
    if not root.exists():
        return index
    schema = read_json(SCHEMA)
    current_articles = articles(app)
    for path in sorted((root / 'coverage').glob('*.json')):
        c = read_json(path)
        vid = c['volume_id']
        count = c['pdf_page_count']
        if c.get('schema_version') != 1 or type(count) is not int or count < 1:
            raise ValueError(f'{vid}: invalid inventory version/count')
        if [p['pdf_page'] for p in c['pages']] != list(range(1, count + 1)):
            raise ValueError(f'{vid}: inventory has missing/duplicate/out-of-order PDF pages')
        volume = read_json(safe(app / 'source/volumes', vid + '.json'))
        if c['pdf_path'] != volume['pdf_path'] or c['pdf_sha256'] != volume['pdf_sha256'] or B.digest_file(safe(app.parent, c['pdf_path'])) != c['pdf_sha256']:
            raise ValueError(f'{vid}: missing/changed original PDF or inventory identity')
        selected = {aid: current_articles[aid] for aid in volume['article_ids']}
        if c['source_extent_sha256'] != extent_hash(selected):
            raise ValueError(f'{vid}: article page extents changed; reconcile coverage without discarding decisions')
        for p in c['pages']:
            if p['inclusion'] not in ('included', 'excluded', 'unknown') or p['mapping_status'] not in ('unverified', 'verified', 'needs_review', 'inferred'):
                raise ValueError(f'{vid}: invalid page state')
            if p['classification'] not in ('body_candidate', 'body', 'front_matter', 'blank', 'back_matter', 'unknown'):
                raise ValueError(f'{vid}: invalid classification')
            if p['inclusion'] == 'excluded' and not p.get('mapping_record_ids'):
                raise ValueError(f'{vid}: excluded page lacks documented decision')
            if p['transcription_status'] != 'unreviewed':
                raise ValueError('Page transcription state is derived from article records, not manually asserted')
        expected = {}
        for aid, article in sorted(selected.items()):
            for n in page_candidates(article):
                expected.setdefault(n, []).append(aid)
        for p in c['pages']:
            if sorted(p['candidate_article_ids']) != expected.get(p['pdf_page'], []):
                raise ValueError(f'{vid}/{p["pdf_page"]}: stale page associations; refresh inventory')
        if vid in index['coverage']:
            raise ValueError(f'Duplicate inventory for {vid}')
        index['coverage'][vid] = c
    if set(index['coverage']) != {logical(p.stem) for p in (app / 'source/volumes').glob('*.json')}:
        raise ValueError('PDF coverage inventories do not cover every source volume')
    for path in sorted((root / 'records').glob('*.json')):
        record = read_json(path)
        validate(record, schema)
        rid = record['id']
        if logical(path.stem) != rid or rid in index['records']:
            raise ValueError(f'Duplicate/misnamed review record: {path}')
        try:
            c = index['coverage'][record['volume_id']]
        except KeyError as exc:
            raise ValueError(f'{rid}: missing volume inventory') from exc
        if record['pdf_sha256'] != c['pdf_sha256']:
            index['issues'].append(f'{rid}: historical PDF hash differs; evidence is stale')
        if record['kind'] == 'page_mapping' or record.get('result') == 'verified':
            if not record['reviewer'].strip() or not record['method'].strip():
                raise ValueError(f'{rid}: reviewer and method must be provided')
            try:
                timestamp = datetime.fromisoformat(record['reviewed_at'])
                if timestamp.tzinfo is None:
                    raise ValueError('timezone required')
            except ValueError as exc:
                raise ValueError(f'{rid}: reviewed_at needs an ISO timestamp with timezone') from exc
        seen_pages = record['pdf_pages'] if record['kind'] == 'article_transcription' else [p['pdf_page'] for p in record['observations']]
        if len(set(seen_pages)) != len(seen_pages) or any(not 1 <= n <= c['pdf_page_count'] for n in seen_pages):
            raise ValueError(f'{rid}: invalid/duplicate PDF pages')
        if record['kind'] == 'article_transcription' and any(e['pdf_page'] not in seen_pages for e in record['evidence']):
            raise ValueError(f'{rid}: evidence page outside declared review scope')
        for image in record['images']:
            image_path = review_image_path(app, record, image)
            if not image_path.is_file() or B.digest_file(image_path) != image['sha256']:
                raise ValueError(f'{rid}: missing/changed durable evidence image')
            if image['path'].startswith('assets/restored/'):
                with image_path.open('rb') as art:
                    if art.read(8) != b'\x89PNG\r\n\x1a\n':
                        raise ValueError(f'{rid}: restored evidence image is not a PNG')
            if not set(image['pdf_pages']) <= set(seen_pages):
                raise ValueError(f'{rid}: image pages outside review scope')
        if record['kind'] == 'page_mapping' and not record['images']:
            raise ValueError(f'{rid}: mapping observations require a durable evidence image')
        index['records'][rid] = record
    for vid, c in index['coverage'].items():
        by_page = {p['pdf_page']: p for p in c['pages']}
        for page in c['pages']:
            if page['mapping_status'] == 'inferred':
                if not valid_inferred_mapping(page, by_page):
                    raise ValueError(f'{vid}/{page["pdf_page"]}: invalid inferred folio evidence')
            elif 'inference' in page:
                raise ValueError(f'{vid}/{page["pdf_page"]}: inference attached to wrong mapping state')
            if page['mapping_status'] == 'verified' and not page['mapping_record_ids']:
                raise ValueError(f'{vid}/{page["pdf_page"]}: verified mapping lacks evidence')
            for rid in page['mapping_record_ids']:
                record = index['records'].get(rid)
                if not record or record['kind'] != 'page_mapping' or record['volume_id'] != vid or record['pdf_sha256'] != c['pdf_sha256']:
                    raise ValueError(f'{vid}: invalid mapping evidence {rid}')
                matches = [o for o in record['observations'] if o['pdf_page'] == page['pdf_page']]
                if len(matches) != 1:
                    raise ValueError(f'{vid}: mapping record does not cover page')
                observation = matches[0]
                if observation['printed_page'] != page['observed_printed_page'] or observation['inclusion'] != page['inclusion'] or observation['classification'] != page['classification']:
                    raise ValueError(f'{vid}: inventory contradicts observed page')
                if page['mapping_status'] == 'verified' and observation['printed_page'] != page['candidate_printed_page']:
                    raise ValueError(f'{vid}: offset exception must be marked needs_review')
    for path in sorted((root / 'findings').glob('*.json')):
        finding = read_json(path)
        if finding['id'] != logical(path.stem) or finding['status'] not in ('open', 'resolved'):
            raise ValueError(f'Invalid finding: {path}')
        c = index['coverage'][finding['volume_id']]
        if finding['pdf_sha256'] != c['pdf_sha256'] or any(not 1 <= n <= c['pdf_page_count'] for n in finding['pdf_pages']):
            raise ValueError(f'Finding has stale/invalid PDF identity: {path}')
        if not finding.get('summary') or not finding.get('next_action'):
            raise ValueError(f'Finding lacks explanation/resume action: {path}')
        for rid in finding['evidence_record_ids']:
            if rid not in index['records']:
                raise ValueError(f'Finding references missing evidence: {path}')
        if finding['status'] == 'resolved' and not finding.get('resolution'):
            raise ValueError(f'Resolved finding lacks resolution evidence: {path}')
        index['findings'][finding['id']] = finding
    for path in sorted((root / 'whole-pages').glob('*.json')):
        d = read_json(path)
        vid, n = d['volume_id'], d['pdf_page']
        c = index['coverage'][vid]
        ids = d['observed_article_ids']
        if (logical(path.stem) != f'{vid}-{n:04d}' or type(n) is not int or not 1 <= n <= c['pdf_page_count']
                or not ids or len(set(ids)) != len(ids)
                or any(i.rsplit(':', 1)[0] != vid for i in ids)
                or not d['note'].strip() or not d['reviewer'].strip()
                or not datetime.fromisoformat(d['reviewed_at']).tzinfo):
            raise ValueError(f'Invalid whole-page decision: {path}')
        if d['pdf_sha256'] == c['pdf_sha256']:
            index['whole_pages'][vid, n] = d
        else:
            index['issues'].append(f'{path.stem}: historical whole-page decision is stale')
    return index


def effective_state(article, figures, index):
    requested = article['verification']['status']
    if requested != 'verified':
        return {'status': requested, 'record_ids': article['verification']['record_ids'], 'issues': []}
    issues = []
    for finding in index.get('findings', {}).values():
        if finding['status'] == 'open' and article['id'] in finding['related_article_ids']:
            issues.append('Open finding: ' + finding['id'])
    c = index['coverage'].get(article['volume_id'])
    inferred = []
    required_pages = set(page_candidates(article))
    if not c or c['pdf_sha256'] != article['source']['pdf_sha256']:
        issues.append('Missing or stale PDF inventory')
    else:
        page_index = {p['pdf_page']: p for p in c['pages']}
        for n in required_pages:
            page = page_index.get(n)
            if not page or page['inclusion'] != 'included':
                issues.append(f'PDF page {n} lacks confirmed mapping/inclusion')
            elif page['mapping_status'] == 'inferred' and valid_inferred_mapping(page, page_index):
                folio = {'pdf_page': n, 'printed_page': page['inference']['printed_page']}
                if page['observed_printed_page'] is not None:
                    folio['conflicting_observed_folio'] = page['observed_printed_page']
                inferred.append(folio)
            elif page['mapping_status'] != 'verified':
                issues.append(f'PDF page {n} lacks confirmed mapping/inclusion')
    good = []
    for rid in article['verification']['record_ids']:
        record = index['records'].get(rid)
        if not record or record['kind'] != 'article_transcription':
            issues.append(f'{rid}: missing transcription record')
            continue
        valid = (record['article_id'] == article['id'] and record['volume_id'] == article['volume_id']
                 and record['pdf_sha256'] == article['source']['pdf_sha256']
                 and record['content_sha256'] == content_hash(article, figures)
                 and record['result'] == 'verified' and not record['unresolved']
                 and all(record['checks'].get(k) is True for k in CHECKS)
                 and record['reviewer'].strip() and record['method'].strip()
                 and record['reviewed_at'].strip()
                 and required_pages <= set(record['pdf_pages'])
                 and required_pages <= {e['pdf_page'] for e in record['evidence']})
        if valid:
            good.append(rid)
        else:
            issues.append(f'{rid}: stale/incomplete transcription evidence')
    if not good:
        issues.append('No complete current transcription review')
    state = {'status': 'verified' if good and not issues else 'needs_review',
             'record_ids': good, 'issues': issues}
    if inferred:
        state['inferred_folios'] = sorted(inferred, key=lambda p: p['pdf_page'])
    return state


def draft(aid, app=APP):
    article = articles(app)[aid]
    figs = read_json(app / 'source/context/illus.json').get('《十万个为什么》' + article['volume_id'], {}).get(str(article['legacy_n']), [])
    pages = page_candidates(article)
    rid = 'article-' + aid.replace(':', '-') + '-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    record = {
        'schema_version': 1, 'id': rid, 'kind': 'article_transcription',
        'article_id': aid, 'volume_id': article['volume_id'],
        'pdf_sha256': article['source']['pdf_sha256'], 'content_sha256': content_hash(article, figs),
        'result': 'draft', 'reviewer': '', 'reviewed_at': '', 'method': '',
        'pdf_pages': pages, 'checks': {k: False for k in CHECKS},
        'changes': [], 'unresolved': [], 'evidence': [], 'images': [],
    }
    save_new(app / 'review/records' / (rid + '.json'), record, app)
    print('Created unverified draft:', rid)
    return record


def status(app=APP):
    index = load_index(app)
    figures = read_json(app / 'source/context/illus.json')
    counts = {'pdf_pages': 0, 'mapping_verified_pages': 0, 'mapping_inferred_pages': 0, 'included': 0, 'excluded': 0, 'unknown': 0,
              'verified_articles': 0, 'needs_review_articles': 0, 'transcription_verified_pages': 0,
              'known_article_covered_pages': 0}
    counts['open_findings'] = sum(f['status'] == 'open' for f in index['findings'].values())
    for vid, coverage in index['coverage'].items():
        for page in coverage['pages']:
            counts['pdf_pages'] += 1
            counts['mapping_verified_pages'] += page['mapping_status'] == 'verified'
            counts['mapping_inferred_pages'] += page['mapping_status'] == 'inferred'
            counts[page['inclusion']] += 1
    states = {}
    for aid, article in articles(app).items():
        figs = figures.get('《十万个为什么》' + article['volume_id'], {}).get(str(article['legacy_n']), [])
        effective = effective_state(article, figs, index)
        counts['verified_articles'] += effective['status'] == 'verified'
        counts['needs_review_articles'] += effective['status'] == 'needs_review'
        states[aid] = effective['status']
        for issue in effective['issues']:
            print(aid + ': ' + issue)
    open_pages = {(f['volume_id'], n) for f in index['findings'].values()
                  if f['status'] == 'open' for n in f['pdf_pages']}
    for vid, c in index['coverage'].items():
        for page in c['pages']:
            ids = page['candidate_article_ids']
            if page['inclusion'] == 'included' and ids and all(states.get(aid) == 'verified' for aid in ids):
                counts['known_article_covered_pages'] += 1
            key = vid, page['pdf_page']
            if complete_page(page, index['whole_pages'].get(key), states, key in open_pages):
                counts['transcription_verified_pages'] += 1
    print(json.dumps(counts, ensure_ascii=False))
    for issue in index['issues']:
        print('Historical evidence:', issue)
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('inventory', 'check', 'status', 'draft', 'render'))
    parser.add_argument('--article')
    parser.add_argument('--vol')
    parser.add_argument('--pages')
    parser.add_argument('--dpi', type=int, default=300)
    parser.add_argument('--refresh', action='store_true', help='Reconcile changed source page extents; archive old coverage and retain observations')
    args = parser.parse_args()
    try:
        if args.action == 'inventory':
            inventory(refresh=args.refresh)
        elif args.action in ('check', 'status'):
            status()
        elif args.action == 'draft':
            if not args.article:
                parser.error('--article is required')
            draft(args.article)
        else:
            if not args.vol or not args.pages or not 72 <= args.dpi <= 600:
                parser.error('--vol, --pages and DPI 72..600 required')
            vol = read_json(safe(APP / 'source/volumes', args.vol + '.json'))
            F = pdf_module()
            with F.open(safe(APP.parent, vol['pdf_path'])) as doc:
                for n in sorted(set(int(p) for p in args.pages.split(','))):
                    if not 1 <= n <= len(doc):
                        raise ValueError(f'PDF page outside range: {n}')
                    out = APP / '.work/review-pages' / physical(args.vol) / f'pdf-{n:04d}-{args.dpi}dpi.png'
                    out.parent.mkdir(parents=True, exist_ok=True)
                    doc[n - 1].get_pixmap(dpi=args.dpi).save(out)
                    print(out)
    except (ValueError, OSError, KeyError) as exc:
        parser.exit(1, f'{exc}\n')


if __name__ == '__main__':
    main()
