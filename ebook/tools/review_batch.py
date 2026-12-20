"""Create, resume and inspect OCR review batches with the original scans."""
import argparse
import html
import re
from datetime import datetime, timezone

import baseline as B
import pilot_ops as P
import review as R


def now():
    return datetime.now(timezone.utc).isoformat()


def batch_path(batch_id):
    if not re.fullmatch(r'C6-B[0-9]{3,}', batch_id):
        raise ValueError('Expected a batch ID such as C6-B001')
    return R.APP / 'review/batches' / (batch_id + '.json')


def article_hashes(ids):
    return {i: B.digest_file(P.article_path(i)) for i in ids}


def verify_batch(batch, index, articles, figures):
    vid = batch['volume_id']
    coverage = index['coverage'][vid]
    ids = batch['article_ids']
    pages = batch['pdf_pages']
    if (coverage['pdf_sha256'] != batch['input_pdf_sha256'] or not ids or len(set(ids)) != len(ids)
            or not pages or len(set(pages)) != len(pages)
            or any(articles[i]['volume_id'] != vid for i in ids)
            or any(type(n) is not int or not 1 <= n <= coverage['pdf_page_count'] for n in pages)):
        raise ValueError('Batch scope or PDF identity is invalid')
    hashes = batch.get('checkpoint_article_sha256', batch['input_article_sha256'])
    if hashes != article_hashes(ids):
        raise ValueError('Source differs from checkpoint. Inspect edits and checkpoint them explicitly.')
    for aid, rid in batch.get('sealed_articles', {}).items():
        if aid not in ids or rid not in effective(articles[aid], figures, index)['record_ids']:
            raise ValueError(f'{aid}: checkpoint names stale review evidence')


def effective(article, figures, index):
    figs = figures.get('《十万个为什么》' + article['volume_id'], {}).get(str(article['legacy_n']), [])
    return R.effective_state(article, figs, index)


def comparison(batch, index, articles, findings):
    vid = batch['volume_id']
    c = index['coverage'][vid]
    out = R.APP / '.work/comparison' / batch['id']
    out.mkdir(parents=True, exist_ok=True)
    F = R.pdf_module()
    esc = html.escape
    parts = []
    navigation = []
    with F.open(R.APP.parent / c['pdf_path']) as doc:
        for n in batch['pdf_pages']:
            page = c['pages'][n - 1]
            scan = out / f'{c["pdf_sha256"]}-{n:04d}.png'
            if not scan.exists():
                doc[n - 1].get_pixmap(dpi=220).save(scan)
            matching = [f for f in findings.values() if f['volume_id'] == vid and n in f['pdf_pages'] and f['status'] == 'open']
            navigation.append(f'<a href="#p{n}">{n}{" •" if matching else ""}</a>')
            body = [f'<p class="issue">{esc(f["id"])} {esc(f["summary"])}</p>' for f in matching]
            for aid in page['candidate_article_ids']:
                a = articles[aid]
                body.append(f'<h3>{esc(aid)} {esc(a["title"])}</h3><p>{esc(a["author"])}</p>')
                for b in a['blocks']:
                    if not b['pdf_pages'] or n in b['pdf_pages']:
                        body.append(f'<p><small>{esc(b["id"])}</small> {esc(b["text"])}</p>')
            parts.append(f'<section id="p{n}"><h2>PDF {n}</h2><div class="pair">'
                         f'<a href="{scan.name}"><img loading="lazy" src="{scan.name}" alt="PDF {n}"></a>'
                         f'<div>{"".join(body)}</div></div></section>')
    path = out / 'index.html'
    path.write_text('<!doctype html><html lang="zh"><meta charset="utf-8"><title>' + esc(batch['id'])
                    + '</title><style>body{font:16px system-ui;margin:auto;max-width:1400px;padding:1rem}'
                    'nav{position:sticky;top:0;background:white;padding:.7rem;display:flex;gap:1rem;flex-wrap:wrap}'
                    'section{scroll-margin-top:5rem;border-top:1px solid #bbb}.pair{display:grid;grid-template-columns:1fr 1fr;gap:1.5rem}'
                    'img{width:100%;height:auto}p{white-space:pre-wrap;overflow-wrap:anywhere}'
                    'small{color:#555}.issue{border-left:4px solid #a32a00;padding-left:.5rem}</style>'
                    '<h1>' + esc(batch['id']) + '</h1><p>Click a scan to zoom. A dot marks a page with an open finding.</p>'
                    '<nav>' + ''.join(navigation) + '</nav>' + ''.join(parts) + '</html>', encoding='utf-8')
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('create', 'resume', 'checkpoint', 'compare', 'account'))
    parser.add_argument('batch')
    parser.add_argument('--articles', nargs='+')
    parser.add_argument('--page', type=int)
    parser.add_argument('--note')
    parser.add_argument('--reviewer', default='Codex')
    args = parser.parse_args()
    try:
        path = batch_path(args.batch)
        index = R.load_index()
        articles = R.articles()
        figures = R.read_json(R.APP / 'source/context/illus.json')
        if args.action == 'create':
            ids = list(dict.fromkeys(args.articles or []))
            volumes = {articles[i]['volume_id'] for i in ids}
            pages = sorted({n for i in ids for n in R.page_candidates(articles[i])})
            if len(volumes) != 1 or len(ids) > 10 or len(pages) > 20:
                raise ValueError('Choose up to 10 articles and 20 PDF pages from one volume')
            vid = volumes.pop()
            batch = dict(schema_version=1, id=args.batch, status='pending', volume_id=vid, article_ids=ids,
                         pdf_pages=pages, input_pdf_sha256=index['coverage'][vid]['pdf_sha256'],
                         input_article_sha256=article_hashes(ids), created_at=now(), completed=[], remaining=ids,
                         findings=[], unresolved=[], changed_files=[], next_action=f'Compare {ids[0]} against its original scans.')
            verify_batch(batch, index, articles, figures)
            R.save_new(path, batch)
        else:
            batch = R.read_json(path)
        if args.action == 'checkpoint':
            if not args.note or not args.note.strip():
                raise ValueError('Record the exact next action with --note')
            hashes = article_hashes(batch['article_ids'])
            batch['checkpoint_article_sha256'] = hashes
            batch['sealed_articles'] = {}
            for aid in batch['article_ids']:
                state = effective(articles[aid], figures, index)
                if state['status'] == 'verified':
                    batch['sealed_articles'][aid] = state['record_ids'][0]
            batch['remaining'] = [i for i in batch['article_ids'] if i not in batch['sealed_articles']]
            batch['completed'] = list(batch['sealed_articles'])
            batch['next_action'] = args.note
            batch['updated_at'] = now()
            batch['status'] = 'in_progress'
            batch['changed_files'] = sorted(set(batch.get('changed_files', [])) | {
                P.article_path(i).relative_to(R.APP).as_posix()
                for i, h in hashes.items() if batch['input_article_sha256'][i] != h})
        verify_batch(batch, index, articles, figures)
        if args.action == 'checkpoint':
            P.write(path, batch)
        if args.action == 'compare':
            print(comparison(batch, index, articles, index['findings']))
        elif args.action == 'account':
            vid = batch['volume_id']
            n = args.page
            if n not in batch['pdf_pages'] or not args.note or not args.note.strip() or not args.reviewer.strip():
                raise ValueError('Supply a batch page, reviewer, and full-page observation')
            page = index['coverage'][vid]['pages'][n - 1]
            ids = args.articles or []
            if (not ids or len(set(ids)) != len(ids) or set(ids) != set(page['candidate_article_ids'])
                    or page['inclusion'] != 'included' or page['mapping_status'] != 'verified'):
                raise ValueError('Observed articles and confirmed mapping must match inventory. Resolve discrepancies first.')
            d = dict(volume_id=vid, pdf_page=n, pdf_sha256=batch['input_pdf_sha256'],
                     observed_article_ids=ids, reviewer=args.reviewer, reviewed_at=now(), note=args.note)
            decision = R.APP / 'review/whole-pages' / f'{vid}-{n:04d}.json'
            if decision.exists():
                prior = R.read_json(decision)
                archive = R.APP / 'review/history/whole-pages' / f'{decision.stem}-{B.digest_json(prior)}.json'
                if not archive.exists():
                    R.save_new(archive, prior)
            P.write(decision, d)
        else:
            print(batch['status'], batch['next_action'])
    except (ValueError, KeyError, OSError) as exc:
        parser.exit(1, f'{exc}\n')


if __name__ == '__main__':
    main()
