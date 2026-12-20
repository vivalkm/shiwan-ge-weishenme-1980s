#!/usr/bin/env python3
"""Capture/check the migration baseline using only Python's standard library.

Run from any directory: python tools/baseline.py capture|check
Capture refuses to overwrite an existing baseline. Neither command runs OCR/build.
"""
import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
ROOT = APP.parent
OUTPUT = ROOT / 'docs' / 'migration' / 'baseline.json'


def digest_file(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def digest_json(value):
    data = json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(',', ':')).encode('utf-8')
    return hashlib.sha256(data).hexdigest()


def load_js(path):
    text = path.read_text(encoding='utf-8')
    return json.loads(text.split('=', 1)[1].strip().removesuffix(';'))


def inputs():
    files = list(ROOT.glob('*.pdf'))
    files += [ROOT / 'index.html', APP / 'index.html']
    for directory in ('data', 'corrections', 'tools', 'assets', 'export'):
        files += [p for p in (APP / directory).rglob('*')
                  if p.is_file() and '__pycache__' not in p.parts
                  and p.suffix.lower() in ('.js', '.json', '.py', '.swift',
                                           '.css', '.html', '.jpg', '.jpeg', '.png')]
    return sorted(set(files), key=lambda p: p.relative_to(ROOT).as_posix())


def inventory():
    records = []
    for path in inputs():
        records.append({'path': path.relative_to(ROOT).as_posix(),
                        'bytes': path.stat().st_size, 'sha256': digest_file(path)})
    volumes = []
    for path in sorted((APP / 'data' / 'vols').glob('*.js')):
        vol = load_js(path)
        corrections = APP / 'corrections' / path.stem / 'proof.json'
        proof = json.loads(corrections.read_text(encoding='utf-8'))
        articles = []
        for a in vol['articles']:
            articles.append({
                'id': f'{path.stem}:{a["n"]:03d}', 'n': a['n'],
                'title': a['title'], 'printed_start': a['page'],
                'printed_last': a.get('last', a['page']),
                'paragraphs': len(a['paras']),
                'paragraph_characters': sum(map(len, a['paras'])),
                'paragraphs_sha256': digest_json(a['paras']),
                'published_article_sha256': digest_json(a),
            })
        numbers = [a['n'] for a in articles]
        if numbers != list(range(1, len(articles) + 1)):
            raise ValueError(f'Non-contiguous/duplicate article IDs: {path}')
        volumes.append({
            'id': path.stem, 'pdf': vol['meta']['pdf'],
            'published_path': path.relative_to(ROOT).as_posix(),
            'offset_unverified': vol['offset'],
            'reported_digitized_pages': len(vol['pageMap']) - 1,
            'proof_entries': sum(map(len, proof.values())),
            'articles': articles,
        })
    return {
        'format_version': 1,
        'scope': 'Original PDFs, published data/assets/HTML, corrections and pipeline code. Excludes docs, future editable sources and ignored OCR/cache files.',
        'hash_algorithm': 'sha256',
        'json_hash_encoding': 'UTF-8; ensure_ascii=False; sort_keys=True; separators=(comma,colon); no trailing newline',
        'raw_ocr_cache_present': (APP / '.work' / 'ocr').exists(),
        'totals': {
            'pdfs': len(list(ROOT.glob('*.pdf'))), 'volumes': len(volumes),
            'articles': sum(len(v['articles']) for v in volumes),
            'paragraph_characters': sum(a['paragraph_characters'] for v in volumes for a in v['articles']),
            'reported_digitized_pages': sum(v['reported_digitized_pages'] for v in volumes),
            'proof_entries': sum(v['proof_entries'] for v in volumes),
            'files': len(records),
        },
        'files': records, 'volumes': volumes,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('capture', 'check'))
    args = parser.parse_args()
    if args.action == 'capture' and OUTPUT.exists():
        parser.error('Baseline already exists; it must not be overwritten.')
    if not (APP / 'corrections').is_dir():
        parser.error('The frozen baseline uses the migration-era checkout; see docs/migration/publishing.md.')
    current = inventory()
    if args.action == 'capture':
        current['captured_at'] = datetime.now(timezone.utc).isoformat()
        OUTPUT.parent.mkdir(parents=True, exist_ok=True)
        with OUTPUT.open('x', encoding='utf-8', newline='\n') as f:
            json.dump(current, f, ensure_ascii=False, indent=2)
            f.write('\n')
        print('Baseline captured:', json.dumps(current['totals']))
        return
    saved = json.loads(OUTPUT.read_text(encoding='utf-8'))
    expected = {f['path']: f for f in saved['files']}
    actual = {f['path']: f for f in current['files']}
    changes = []
    for path in sorted(expected.keys() | actual.keys()):
        if path not in expected:
            changes.append('ADDED ' + path)
        elif path not in actual:
            changes.append('MISSING ' + path)
        elif expected[path] != actual[path]:
            changes.append('CHANGED ' + path)
    if saved['volumes'] != current['volumes'] or saved['totals'] != current['totals']:
        changes.append('Article inventory or totals differ')
    if changes:
        print('\n'.join(changes))
        raise SystemExit(1)
    print('Baseline matches:', json.dumps(current['totals']))


if __name__ == '__main__':
    main()
