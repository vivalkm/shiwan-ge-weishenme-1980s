"""C5 bookkeeping helpers. Call only AFTER the named pages were visually reviewed.

These helpers save explicit reviewer decisions; they do not perform OCR or decide
whether a transcription is correct. Immutable records include reviewed hashes.
"""
import json
from datetime import datetime, timezone

import baseline as B
import review as R

APP = R.APP


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    stage = path.with_suffix(path.suffix + '.tmp')
    stage.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    stage.replace(path)


def article_path(aid):
    vid, number = aid.rsplit(':', 1)
    return R.safe(APP / 'source/articles', f'{vid}/{int(number):03d}.json')


def mappings(vid, observed, batch):
    """Persist the explicitly observed number pairs, not inferred offset claims."""
    coverage_path = R.safe(APP / 'review/coverage',vid + '.json')
    c = R.read_json(coverage_path)
    F = R.pdf_module()
    doc = F.open(R.safe(APP.parent, c['pdf_path']))
    sheet = F.open()
    page = sheet.new_page(width=400 * len(observed), height=220)
    for j, (pdf_page, printed) in enumerate(sorted(observed.items())):
        p = doc[pdf_page - 1]
        clip = F.Rect(0, p.rect.height * .86, p.rect.width, p.rect.height)
        page.insert_text((j * 400 + 8, 20), f'PDF {pdf_page} / printed {printed}', fontsize=13)
        page.insert_image(F.Rect(j * 400 + 5, 30, (j + 1) * 400 - 5, 215), stream=p.get_pixmap(dpi=220, clip=clip).tobytes('png'))
    image = APP / 'review/evidence/pilot' / (batch + '-footers.png')
    image.parent.mkdir(parents=True, exist_ok=True)
    if not image.exists():
        page.get_pixmap().save(image)
    rid = 'mapping-' + batch
    record = {
        'schema_version': 1, 'id': rid, 'kind': 'page_mapping', 'volume_id': vid,
        'pdf_sha256': c['pdf_sha256'], 'reviewer': 'Codex',
        'reviewed_at': datetime.now(timezone.utc).isoformat(),
        'method': 'Printed page numbers read from the full scanned pages during pilot comparison; footer contact sheet retained.',
        'observations': [{'pdf_page': n, 'printed_page': p, 'classification': 'body', 'inclusion': 'included', 'note': 'Body page and visible printed number checked during full-page pilot review.'} for n, p in sorted(observed.items())],
        'images': [{'path': image.relative_to(APP).as_posix(), 'sha256': B.digest_file(image), 'pdf_pages': sorted(observed)}],
    }
    path = R.safe(APP / 'review/records',rid + '.json')
    if not path.exists():
        R.save_new(path, record)
    else:
        previous = R.read_json(path)
        if previous['observations'] != record['observations']:
            raise ValueError('Existing immutable mapping evidence differs')
    for n, printed in observed.items():
        p = c['pages'][n - 1]
        p.update(classification='body', inclusion='included', inclusion_basis='visual_mapping_observation',
                 observed_printed_page=printed, mapping_status='verified' if printed == p['candidate_printed_page'] else 'needs_review')
        if rid not in p['mapping_record_ids']:
            p['mapping_record_ids'].append(rid)
    c['offset_status'] = 'sample_checked'
    write(coverage_path, c)
    return rid


def seal(aid, batch, note, changes=None, *, checks, page_notes):
    """Save a caller-confirmed complete transcription review with all six checks."""
    path = article_path(aid)
    article = R.read_json(path)
    if set(checks) != set(R.CHECKS) or any(not isinstance(v, str) or not v.strip() for v in checks.values()):
        raise ValueError('Provide a review decision with a reason for each of the six checks')
    if set(page_notes) != set(R.page_candidates(article)) or any(not v.strip() for v in page_notes.values()):
        raise ValueError('Provide an observation for each reviewed scan page')
    ill = R.read_json(APP / 'source/context/illus.json')
    figs = ill.get('《十万个为什么》' + article['volume_id'], {}).get(str(article['legacy_n']), [])
    sha = R.content_hash(article, figs)
    rid = 'article-' + batch + '-' + aid.replace(':', '-') + '-' + sha[:10]
    if changes is None:
        raise ValueError('Supply explicit changes, or an empty list for a no-change review')
    record = {
        'schema_version': 1, 'id': rid, 'kind': 'article_transcription', 'article_id': aid,
        'volume_id': article['volume_id'], 'pdf_sha256': article['source']['pdf_sha256'],
        'content_sha256': sha, 'result': 'verified', 'reviewer': 'Codex',
        'reviewed_at': datetime.now(timezone.utc).isoformat(),
        'method': note + '\n' + '\n'.join(f'{k}: {checks[k]}' for k in R.CHECKS),
        'pdf_pages': R.page_candidates(article), 'checks': dict.fromkeys(checks, True),
        'changes': changes, 'unresolved': [],
        'evidence': [{'pdf_page': n, 'view': 'full_page', 'note': page_notes[n]} for n in R.page_candidates(article)],
        'images': [],
    }
    index = R.load_index()
    target = R.safe(APP / 'review/records',rid + '.json')
    index['records'][rid] = R.read_json(target) if target.exists() else record
    article['verification'] = {'status': 'verified', 'record_ids': [rid]}
    state = R.effective_state(article, figs, index)
    if state['status'] != 'verified':
        raise ValueError('; '.join(state['issues']))
    if not target.exists():
        R.save_new(target, record)
    write(path, article)
    return rid
