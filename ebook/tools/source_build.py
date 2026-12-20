#!/usr/bin/env python3
"""Publish editable sources without OCR reconstruction or legacy correction patches.

python tools/source_build.py build     # reader/search data
python tools/source_build.py check     # source and generated-data consistency
"""
import argparse
import copy
import hashlib
import json
import re
import sys
from collections import Counter
from functools import lru_cache
from pathlib import Path

import baseline as B
from import_source import read_json, validate
import review as R
import pinyin_glosses as PG
from repo_paths import logical, physical

APP = Path(__file__).resolve().parents[1]
SCHEMA = B.ROOT / 'docs/migration/article.schema.json'
CJK = re.compile(r'[\u4e00-\u9fff]')


def enabled(app=APP):
    return (app / 'source' / 'volumes').is_dir()


def local_path(root, relative):
    path = (root / physical(relative)).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError(f'Path escapes source root: {relative}')
    return path


def syllables(text, article_id=None):
    sys.path.insert(0, str(APP / '.work/vendor'))
    try:
        from pypinyin import pinyin, Style
    except ImportError as exc:
        raise ValueError('Edited text requires pypinyin; run tools/swhy.py setup') from exc
    return PG.syllables(text, pinyin, Style.TONE, article_id)


@lru_cache(maxsize=1)
def common_chars():
    result = set()
    for first in range(0xB0, 0xD8):
        for second in range(0xA1, 0xFF):
            try:
                result.add(bytes((first, second)).decode('gb2312'))
            except UnicodeDecodeError:
                pass
    return result


def fingerprint(app=APP):
    paths = list((app / 'source').rglob('*.json'))
    paths += [Path(__file__), SCHEMA, app / 'requirements-publish.txt', app / 'tools/pipeline.json',
              app / 'tools/import_source.py', app / 'tools/export_html.py']
    paths += [Path(R.__file__), R.SCHEMA]
    paths += [app / 'tools/body_blocks.py', Path(PG.__file__)]
    paths += list((app / 'review').rglob('*.json'))
    h = hashlib.sha256()
    for path in sorted(paths, key=str):
        label = path.relative_to(app).as_posix() if path.is_relative_to(app) else path.name
        h.update(label.encode('utf-8'))
        h.update(path.read_bytes())
    return h.hexdigest()


def generate(app=APP):
    source = app / 'source'
    schema = read_json(SCHEMA)
    frozen = read_json(B.OUTPUT)
    baseline_articles = {a['id']: a for v in frozen['volumes'] for a in v['articles']}
    contexts = {name: read_json(source / 'context' / f'{name}.json')
                for name in ('catalog', 'concepts', 'illus', 'manifest')}
    catalog = copy.deepcopy(contexts['catalog'])
    conf = read_json(app / 'tools/pipeline.json')
    review_index = R.load_index(app)
    volumes, all_ids, source_files, display_maps = {}, set(), set(), {}
    verified = 0
    for vid in conf['volumes']:
        volume = read_json(local_path(source / 'volumes', vid + '.json'))
        if volume['id'] != vid or volume['schema_version'] != 1:
            raise ValueError(f'{vid}: invalid volume identity/version')
        pdf = local_path(app.parent, volume['pdf_path'])
        if B.digest_file(pdf) != volume['pdf_sha256']:
            raise ValueError(f'{vid}: original PDF hash changed')
        v = copy.deepcopy(volume['legacy_volume'])
        stem = v['meta']['id']
        if volume['pdf_path'] != v['meta']['pdf']:
            raise ValueError(f'{vid}: inconsistent PDF reference')
        articles, legacy_to_display = [], {}
        if not volume['article_ids'] or len(set(volume['article_ids'])) != len(volume['article_ids']):
            raise ValueError(f'{vid}: empty or duplicate article list')
        for display_n, aid in enumerate(volume['article_ids'], 1):
            avol, number = aid.rsplit(':', 1)
            if avol != vid or not number.isdecimal() or aid in all_ids:
                raise ValueError(f'Invalid/duplicate article ID: {aid}')
            path = local_path(source / 'articles', f'{vid}/{int(number):03d}.json')
            source_files.add(path)
            a = read_json(path)
            validate(a, schema)
            if (a['provenance']['published_path'] is None or a['provenance']['published_article_sha256'] is None) and a['provenance'].get('origin') != 'scan_transcription':
                raise ValueError(f'{aid}: absent published provenance requires an explicit scan_transcription origin')
            if a['id'] != aid or a['volume_id'] != vid or a['legacy_n'] != int(number):
                raise ValueError(f'{aid}: inconsistent identity')
            all_ids.add(aid)
            if a['source']['pdf_path'] != volume['pdf_path'] or a['source']['pdf_sha256'] != volume['pdf_sha256']:
                raise ValueError(f'{aid}: inconsistent PDF identity')
            if a['source']['printed_last'] < a['source']['printed_start']:
                raise ValueError(f'{aid}: reversed printed-page range')
            if a['source']['pdf_offset'] != v['offset']:
                raise ValueError(f'{aid}: offset differs from volume; resolve mapping first')
            blocks = a['blocks']
            if not blocks or len({b['id'] for b in blocks}) != len(blocks):
                raise ValueError(f'{aid}: empty/duplicate blocks')
            for block in blocks:
                if block.get('format', 'plain') != 'plain':
                    raise ValueError(f'{aid}: unsupported block format; use plain text or an evidence-backed scan asset')
                if block['kind'] == 'illustration' and not block.get('asset'):
                    raise ValueError(f'{aid}: illustration block needs an asset')
                if block.get('asset'):
                    if block['kind'] not in ('illustration', 'equation', 'table') or not block.get('asset_sha256'):
                        raise ValueError(f'{aid}: asset needs an explicit structured kind and hash')
                    if B.digest_file(local_path(app, block['asset'])) != block['asset_sha256']:
                        raise ValueError(f'{aid}: structured asset changed')
            figures = contexts['illus'].get(stem, {}).get(str(a['legacy_n']), [])
            effective_review = R.effective_state(a, figures, review_index)
            verified += effective_review['status'] == 'verified'
            paras = [b['text'] for b in blocks]
            old = baseline_articles.get(aid, {})
            unchanged = B.digest_json(paras) == old.get('paragraphs_sha256')
            out = copy.deepcopy(a['legacy_generated'])
            out.update(copy.deepcopy(a['publication']))
            out.update(n=display_n, sourceId=aid, title=a['title'], author=a['author'],
                       page=a['source']['printed_start'], last=a['source']['printed_last'],
                       end=a['source']['legacy_end_exclusive'], paras=paras,
                       chars=sum(map(len, paras)))
            out['blocks'] = copy.deepcopy(blocks)
            out['verification'] = effective_review
            if not unchanged or len(out.get('py', [])) != len(paras):
                out['py'] = [syllables(b['text'], aid if b['kind'] == 'paragraph' else None)
                             for b in blocks]
            if not unchanged or a['title'] != old.get('title'):
                sentence = re.split(r'[。！？]', ''.join(paras), maxsplit=1)[0]
                out['summary'] = sentence[:76] + ('…' if len(sentence) > 76 else '。')
                chars = CJK.findall(''.join(paras)[:1500])
                rare = Counter(ch for ch in chars if ch not in common_chars())
                ratio = sum(rare.values()) / max(1, len(chars))
                out['rare'] = [ch for ch, _ in rare.most_common(8)]
                out['ratio'] = round(ratio, 4)
                out['easy'] = ratio <= 0.03
            if len(out['py']) != len(paras) or any(len(CJK.findall(p)) != len(py.split()) for p, py in zip(paras, out['py'])):
                raise ValueError(f'{aid}: pinyin alignment mismatch')
            for required in ('summary', 'core', 'easy', 'links', 'notes', 'progress'):
                if required not in out:
                    raise ValueError(f'{aid}: missing publication field {required}')
            legacy_to_display[a['legacy_n'] - 1] = display_n - 1
            articles.append(out)
        v['articles'] = articles
        v['toc'] = [[a['n'], a['title'], a['page']] for a in articles]
        # Source ranges are authoritative: a restored article may occupy pages
        # that had no legacy page-map entry. Prefer the latest start, keeping
        # the first article when more than one starts on the requested page.
        v['maxPage'] = max(v['maxPage'], max(a['last'] for a in articles))
        v['pageMap'] = [-1] * (v['maxPage'] + 1)
        for article in articles:
            for printed in range(article['page'], article['last'] + 1):
                existing = v['pageMap'][printed]
                if printed == article['page'] and existing >= 0 and articles[existing]['page'] == printed:
                    continue
                v['pageMap'][printed] = article['n'] - 1
        catalog[stem]['entries'] = [[a['title'], a['page']] for a in articles]
        catalog[stem]['offset'] = v['offset']
        volumes[vid] = v
        display_maps[stem] = legacy_to_display
    actual_articles = {p.resolve() for p in (source / 'articles').rglob('*.json')}
    if source_files != actual_articles:
        raise ValueError('Article files and selected volume manifests differ; refusing to omit source text')
    actual_volumes = {logical(p.stem) for p in (source / 'volumes').glob('*.json')}
    if actual_volumes != set(conf['volumes']):
        raise ValueError('Source volumes differ from publication configuration')
    titles = {}
    for stem, c in catalog.items():
        for title, page in c['entries']:
            titles.setdefault((stem, page), title)
    for v in volumes.values():
        for a in v['articles']:
            for link in a['links']:
                if (link['v'], link['p']) not in titles:
                    raise ValueError(f'Unresolved cross-reference: {link}')
                link['t'] = titles[link['v'], link['p']]
    illustrations = {}
    for stem, entries in contexts['illus'].items():
        illustrations[stem] = {}
        for n, figures in entries.items():
            if not any(v['meta']['id'] == stem and 1 <= int(n) <= len(v['articles']) for v in volumes.values()):
                raise ValueError(f'Unknown illustration article {stem}/{n}')
            for figure in figures:
                if not local_path(app, figure['src']).is_file():
                    raise ValueError(f'Missing illustration {figure["src"]}')
                if figure.get('sha256') and B.digest_file(local_path(app, figure['src'])) != figure['sha256']:
                    raise ValueError(f'Changed restored illustration {figure["src"]}')
            display_n = display_maps[stem][int(n) - 1] + 1
            illustrations[stem][str(display_n)] = figures
    manifest = copy.deepcopy(contexts['manifest'])
    source_fingerprint = fingerprint(app)
    manifest['stamp'] = source_fingerprint[:12]
    manifest['sourceMode'] = 'editable-v1'
    manifest['sourceFingerprint'] = source_fingerprint
    manifest['builtIds'] = [v['meta']['id'] for v in volumes.values()]
    manifest['built'] = [v['meta']['name'] for v in volumes.values()]
    manifest['stats'].update(builtVolumes=len(volumes),
                             catalogTitles=sum(len(c['entries']) for c in catalog.values()),
                             digitizedArticles=len(all_ids),
                             digitizedPages=sum(len(v['pageMap']) - 1 for v in volumes.values()))
    coverage_pages = [p for c in review_index['coverage'].values() for p in c['pages']]
    manifest['verification'] = {'verifiedArticles': verified, 'totalArticles': len(all_ids),
                                'mappingVerifiedPages': sum(p['mapping_status'] == 'verified' for p in coverage_pages),
                                'mappingInferredPages': sum(p['mapping_status'] == 'inferred' for p in coverage_pages),
                                'inventoriedPdfPages': len(coverage_pages),
                                'unknownInclusionPages': sum(p['inclusion'] == 'unknown' for p in coverage_pages),
                                'openFindings': sum(f['status'] == 'open' for f in review_index['findings'].values()),
                                'note': 'Build validation is not scan verification'}
    outputs = {'manifest.js': ('SWHY_MANIFEST', manifest),
               'catalog.js': ('SWHY_CATALOG', catalog),
               'concepts.js': ('SWHY_CONCEPTS', contexts['concepts']),
               'illus.js': ('SWHY_ILLUS', illustrations),
               'search.js': ('SWHY_SEARCH', [[v['meta']['id'], a['page'], a['title'], ''.join(a['paras']), a['n']]
                            for v in volumes.values() for a in v['articles']])}
    outputs.update({f'vols/{vid}.js': ('SWHY_VOL[' + json.dumps(v['meta']['id'], ensure_ascii=False) + ']', v)
                    for vid, v in volumes.items()})
    return outputs


def write_outputs(outputs, output_app):
    # Publish the version manifest last; interrupted writes are detectable by check.
    for rel in sorted(outputs, key=lambda name: (name == 'manifest.js', name)):
        variable, data = outputs[rel]
        path = output_app / 'data' / physical(rel)
        path.parent.mkdir(parents=True, exist_ok=True)
        stage = path.with_suffix('.js.tmp')
        stage.write_text('window.' + variable + '=' + json.dumps(data, ensure_ascii=False, separators=(',', ':')) + ';\n', encoding='utf-8')
        stage.replace(path)


def check_outputs(outputs, output_app):
    for rel, (_, data) in outputs.items():
        path = output_app / 'data' / physical(rel)
        if not path.exists() or B.load_js(path) != data:
            raise ValueError(f'Generated data missing/stale: {path}; run tools/swhy.py build')


def run(action='build', app=APP, output_app=None):
    output_app = output_app or app
    manifest = output_app / 'data' / 'manifest.js'
    if manifest.is_file() and B.load_js(manifest).get('sourceMode') == 'verified-reader-v1':
        raise ValueError('This directory contains the verified reader. Use update_verified_reader.py '
                         '--sync-site-data to refresh it, or choose --output-app for compatibility data.')
    outputs = generate(app)  # validate everything before writing any output
    if action == 'build':
        write_outputs(outputs, output_app)
    else:
        check_outputs(outputs, output_app)
    stats = outputs['manifest.js'][1]['stats']
    print(f'{action}: {stats["builtVolumes"]} volumes, {stats["digitizedArticles"]} articles; source text preserved; scan review pending')
    return outputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('build', 'check'), nargs='?', default='build')
    parser.add_argument('--output-app', type=Path, help='Isolated output root for review/testing')
    args = parser.parse_args()
    try:
        run(args.action, output_app=args.output_app)
    except (ValueError, OSError, KeyError) as exc:
        parser.exit(1, f'{exc}\n')


if __name__ == '__main__':
    main()
