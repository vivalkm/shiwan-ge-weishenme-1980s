"""Measure C5 published-text repairs; this is deliberately not an OCR CER test."""
import difflib
import re
from datetime import datetime, timezone

import baseline as B
import pilot_ops as P
import review as R


def compact(text):
    return re.sub(r'\s+', '', text)


def measure(before, after):
    changes = []
    for tag, i, j, x, y in difflib.SequenceMatcher(None, before, after, autojunk=False).get_opcodes():
        if tag != 'equal':
            changes.append({'operation': tag, 'before': before[i:j], 'after': after[x:y]})
    return {'before_characters': len(before), 'reference_characters': len(after),
            'changed_spans': len(changes),
            'removed_characters': sum(len(c['before']) for c in changes),
            'added_characters': sum(len(c['after']) for c in changes), 'changes': changes}


def main():
    plan = R.read_json(R.APP / 'review/pilot/plan.json')
    batches = [R.read_json(R.APP / 'review/batches' / (b + '.json')) for b in plan['batch_ids']]
    assert all(b['status'] == 'done' for b in batches)
    refs = {a['id']: a for p in (R.APP / 'review/pilot/reference').rglob('*.json') if (a := R.read_json(p))}
    baseline = {a['id']: a for p in (R.APP / 'review/pilot/baseline').rglob('*.json') if (a := R.read_json(p))}
    groups = []
    for aid, old in sorted(baseline.items()):
        ids = [aid, '化学_1:136'] if aid == '化学_1:001' else [aid]
        current = [refs[i] for i in ids]
        row = {'baseline_article_id': aid, 'reference_article_ids': ids}
        for field in ('title', 'author', 'body'):
            before = ''.join(b['text'] for b in old['blocks']) if field == 'body' else old[field]
            after = ''.join(b['text'] for a in current for b in a['blocks']) if field == 'body' else ''.join(a[field] for a in current)
            row[field] = measure(compact(before), compact(after))
        groups.append(row)
    omitted = refs['物理_1:121']
    preserved = [f for f in R.read_json(B.OUTPUT)['files'] if f['path'].endswith('.pdf') or
                 '/corrections/' in f['path'] or '/assets/illus/' in f['path']]
    for f in preserved:
        assert B.digest_file(B.ROOT / f['path']) == f['sha256'], f['path']
    figures = R.read_json(R.APP / 'source/context/illus.json')
    index = R.load_index()
    assert all(R.effective_state(R.read_json(P.article_path(aid)), a['figures'], index)['status'] == 'verified' for aid, a in refs.items())
    elapsed = []
    for b in batches:
        start, end = b.get('started_at'), b.get('finished_at')
        elapsed.append({'batch_id': b['id'], 'started_at': start, 'finished_at': end,
                        'elapsed_minutes': round((datetime.fromisoformat(end)-datetime.fromisoformat(start)).total_seconds()/60, 2) if start and end else None})
    report = {
        'schema_version': 1, 'id': 'C5-pilot-report', 'created_at': datetime.now(timezone.utc).isoformat(),
        'method': 'Visual comparison and same-reviewer recheck against original scanned PDFs. References are manually corrected published text, not independent double-keyed transcriptions.',
        'metric_definition': 'SequenceMatcher aligned changed spans in whitespace-stripped published text versus reference; not minimum edit distance, OCR engine CER, precision, recall, or residual error rate. Chemistry split recombined for comparison.',
        'unique_viewed_pdf_pages': len({(b['volume_id'], n) for b in batches for n in b['pdf_pages']}),
        'verified_articles': len(refs), 'existing_baseline_groups': len(groups),
        'restored_missing_article': {'id': omitted['id'], 'body_characters': sum(len(b['text']) for b in omitted['blocks']), 'classification': 'Pipeline omission, reported separately from recognition repairs.'},
        'totals': {field: {key: sum(g[field][key] for g in groups) for key in ('before_characters', 'reference_characters', 'changed_spans', 'removed_characters', 'added_characters')} for field in ('title', 'author', 'body')},
        'groups': groups, 'batch_elapsed': elapsed,
        'time_limitations': 'Elapsed wall-clock includes rendering, layout restoration, tooling, interruptions and bookkeeping. It is not timed continuous proofreading or an estimate for the full collection.',
        'rejected_suspicions': [{'batch_id': b['id'], **item} for b in batches for item in b.get('rejected_suspicions', [])],
        'second_pass_discoveries': [{'batch_id': b['id'], **item} for b in batches for item in b.get('second_pass_findings', [])],
        'limitations': ['Pilot is deliberately enriched with opening/boundary/formula defects, not a random quality sample.', 'No independent reviewer or independent reference, so remaining errors are not quantified.', 'Five viewed pages include adjacent unreviewed article fragments; only 35 pages have complete derived article coverage.', 'Original scientific claims and historical spellings were preserved. Exact handwritten/stroke/formula layout is retained in scan assets where Unicode is approximate.'],
        'preserved_original_files': len(preserved), 'source_articles': len(R.articles()),
        'restored_assets': len(list((R.APP / 'assets/restored').rglob('*.png'))),
        'next_action': 'C6-B001: animals articles 004-008, candidate PDF 23-34. Confirm true boundaries from scans, refresh inventory if changed, and seal only complete reviewed articles.'
    }
    P.write(B.ROOT / 'docs/migration/pilot-report.json', report)
    print({k: report[k] for k in ('unique_viewed_pdf_pages', 'verified_articles', 'totals', 'preserved_original_files', 'restored_assets')})


if __name__ == '__main__':
    main()
