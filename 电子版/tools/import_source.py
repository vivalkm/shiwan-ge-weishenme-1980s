#!/usr/bin/env python3
"""One-time published-text migration. No OCR, corrections or build is invoked.

python tools/import_source.py import   # safely create/resume; never overwrite
python tools/import_source.py check    # validate the completed initial import
After proofreading begins, this baseline-equality checker is historical only.
"""
import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import baseline as B

ROOT, APP = B.ROOT, B.APP
SOURCE = APP / 'source'
SCHEMA = ROOT / 'docs/migration/article.schema.json'
REPORT = ROOT / 'docs/migration/import-report.json'
PUBLICATION = {'cids', 'core', 'links', 'notes', 'progress'}
MAPPED = {'n', 'title', 'author', 'paras', 'page', 'last', 'end'}


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def validate(value, schema, root=None, location='$'):
    """Validate the JSON Schema keyword subset used by article.schema.json.

    Fail closed on unsupported keywords; this is not a general JSON Schema engine.
    """
    root = root or schema
    supported = {'$schema', 'title', '$defs', '$ref', 'type', 'required',
                 'additionalProperties', 'properties', 'items', 'minItems',
                 'uniqueItems', 'minLength', 'minimum', 'pattern', 'const',
                 'enum', 'oneOf'}
    if set(schema) - supported:
        raise ValueError(f'{location}: unsupported schema keywords')
    if '$ref' in schema:
        target = root
        for part in schema['$ref'].removeprefix('#/').split('/'):
            target = target[part]
        validate(value, target, root, location)
    if 'oneOf' in schema:
        matches = 0
        for branch in schema['oneOf']:
            try:
                validate(value, branch, root, location)
                matches += 1
            except ValueError:
                pass
        if matches != 1:
            raise ValueError(f'{location}: expected exactly one matching schema')
    types = {'object': dict, 'array': list, 'string': str, 'boolean': bool,
             'integer': int, 'null': type(None)}
    if 'type' in schema and type(value) is not types[schema['type']]:
        raise ValueError(f'{location}: expected {schema["type"]}')
    if 'const' in schema and (value != schema['const'] or type(value) is not type(schema['const'])):
        raise ValueError(f'{location}: wrong constant')
    if 'enum' in schema and value not in schema['enum']:
        raise ValueError(f'{location}: unexpected enum value')
    if 'minimum' in schema and value < schema['minimum']:
        raise ValueError(f'{location}: below minimum')
    if 'minLength' in schema and len(value) < schema['minLength']:
        raise ValueError(f'{location}: string too short')
    if 'pattern' in schema and re.search(schema['pattern'], value) is None:
        raise ValueError(f'{location}: pattern mismatch')
    if isinstance(value, dict):
        if set(schema.get('required', [])) - value.keys():
            raise ValueError(f'{location}: missing required keys')
        properties = schema.get('properties', {})
        if schema.get('additionalProperties') is False and value.keys() - properties.keys():
            raise ValueError(f'{location}: unexpected keys')
        for key, child in properties.items():
            if key in value:
                validate(value[key], child, root, f'{location}.{key}')
    if isinstance(value, list):
        if len(value) < schema.get('minItems', 0):
            raise ValueError(f'{location}: too few items')
        if schema.get('uniqueItems') and len({B.digest_json(x) for x in value}) != len(value):
            raise ValueError(f'{location}: duplicate items')
        for i, child in enumerate(value):
            if 'items' in schema:
                validate(child, schema['items'], root, f'{location}[{i}]')


def check_baseline(saved):
    """All frozen inputs must match. New tools are allowed, changed tools are not."""
    expected = {r['path']: r for r in saved['files']}
    for rel, record in expected.items():
        path = ROOT / rel
        if not path.is_file() or path.stat().st_size != record['bytes'] or B.digest_file(path) != record['sha256']:
            raise ValueError(f'Frozen input changed or missing: {rel}')
    tools = (APP / 'tools').relative_to(ROOT).as_posix() + '/'
    for path in B.inputs():
        rel = path.relative_to(ROOT).as_posix()
        if rel not in expected and not rel.startswith(tools):
            raise ValueError(f'Unexpected new published input: {rel}')


def article_source(article, volume, frozen, pdf_hash, volume_id):
    n = article['n']
    return {
        'schema_version': 1, 'id': f'{volume_id}:{n:03d}',
        'volume_id': volume_id, 'legacy_n': n,
        'title': article['title'], 'author': article.get('author', ''),
        'blocks': [{'id': f'p{i:03d}', 'kind': 'paragraph', 'text': text,
                    'pdf_pages': None} for i, text in enumerate(article['paras'], 1)],
        'source': {
            'pdf_path': volume['meta']['pdf'], 'pdf_sha256': pdf_hash,
            'printed_start': article['page'],
            'printed_last': article.get('last', article['page']),
            'legacy_end_exclusive': article.get('end', article.get('last', article['page']) + 1),
            'pdf_offset': volume['offset'], 'mapping_status': 'unverified',
        },
        'provenance': {
            'baseline_path': B.OUTPUT.relative_to(ROOT).as_posix(),
            'published_path': frozen['published_path'],
            'published_article_sha256': B.digest_json(article),
            'original_keys': list(article),
        },
        'verification': {'status': 'unverified', 'record_ids': []},
        'publication': {k: v for k, v in article.items() if k in PUBLICATION},
        'legacy_generated': {k: v for k, v in article.items() if k not in MAPPED | PUBLICATION},
    }


def reconstruct(article):
    values = dict(article['legacy_generated']) | article['publication'] | {
        'n': article['legacy_n'], 'title': article['title'], 'author': article['author'],
        'paras': [b['text'] for b in article['blocks']],
        'page': article['source']['printed_start'],
        'last': article['source']['printed_last'],
        'end': article['source']['legacy_end_exclusive'],
    }
    return {key: values[key] for key in article['provenance']['original_keys']}


def expected_sources(saved):
    hashes = {r['path']: r['sha256'] for r in saved['files']}
    schema = read_json(SCHEMA)
    result, article_count, chars, figures = {}, 0, 0, 0
    for frozen in saved['volumes']:
        vol = B.load_js(ROOT / frozen['published_path'])
        vid = frozen['id']
        if len(vol['articles']) != len(frozen['articles']):
            raise ValueError(f'{vid}: article count differs')
        ids = []
        for article, checkpoint in zip(vol['articles'], frozen['articles']):
            source = article_source(article, vol, frozen, hashes[vol['meta']['pdf']], vid)
            validate(source, schema)
            if source['id'] != checkpoint['id'] or B.digest_json(reconstruct(source)) != checkpoint['published_article_sha256']:
                raise ValueError(f'{vid}: full article reconstruction mismatch')
            if B.digest_json([b['text'] for b in source['blocks']]) != checkpoint['paragraphs_sha256']:
                raise ValueError(f'{source["id"]}: paragraph mismatch')
            if source['source']['printed_last'] < source['source']['printed_start']:
                raise ValueError(f'{source["id"]}: reversed legacy page range')
            ids.append(source['id'])
            result[f'articles/{vid}/{article["n"]:03d}.json'] = source
            article_count += 1
            chars += sum(len(b['text']) for b in source['blocks'])
        if len(set(ids)) != len(ids):
            raise ValueError(f'{vid}: duplicate article IDs')
        result[f'volumes/{vid}.json'] = {
            'schema_version': 1, 'id': vid, 'article_ids': ids,
            'pdf_path': vol['meta']['pdf'], 'pdf_sha256': hashes[vol['meta']['pdf']],
            'mapping_status': 'unverified',
            'legacy_volume': {k: v for k, v in vol.items() if k != 'articles'},
        }
    for name in ('catalog', 'concepts', 'illus', 'manifest', 'search'):
        result[f'context/{name}.json'] = B.load_js(APP / 'data' / f'{name}.js')
    for stem, by_article in result['context/illus.json'].items():
        vid = stem.split('》')[-1]
        for number, items in by_article.items():
            if f'articles/{vid}/{int(number):03d}.json' not in result:
                raise ValueError(f'Unknown illustration article: {stem}/{number}')
            for item in items:
                asset = (APP / item['src']).resolve()
                if not asset.is_relative_to(APP.resolve()) or not asset.is_file():
                    raise ValueError(f'Missing/invalid illustration asset: {item["src"]}')
                figures += 1
    totals = {'volumes': len(saved['volumes']), 'articles': article_count,
              'paragraph_characters': chars, 'illustrations': figures,
              'source_files': len(result), 'scan_verified_articles': 0}
    for key in ('volumes', 'articles', 'paragraph_characters'):
        if totals[key] != saved['totals'][key]:
            raise ValueError(f'Total mismatch: {key}')
    return result, totals


def check_existing(source_dir, expected, require_all):
    """Preflight all existing files before writing any missing files."""
    actual = {p.relative_to(source_dir).as_posix(): p
              for p in source_dir.rglob('*') if p.is_file()}
    if actual.keys() - expected.keys():
        raise ValueError('Unexpected files in source: ' + ', '.join(sorted(actual.keys() - expected.keys())))
    for rel, path in actual.items():
        if read_json(path) != expected[rel]:
            raise ValueError(f'Existing source differs; refusing to overwrite: {rel}')
    if require_all and expected.keys() - actual.keys():
        raise ValueError(f'Incomplete import: {len(expected.keys() - actual.keys())} missing files')
    return actual


def save_exclusive(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    # Stage under ignored cache: interruption cannot leave truncated canonical JSON.
    stage = APP / '.work' / 'import-source' / (B.digest_json(str(path)) + '.json')
    stage.parent.mkdir(parents=True, exist_ok=True)
    with stage.open('w', encoding='utf-8', newline='\n') as f:
        json.dump(value, f, ensure_ascii=False, indent=2)
        f.write('\n')
    # Hard-link creation is atomic and refuses an existing destination, on Windows
    # and POSIX. Staging is on the same workspace volume as the canonical source.
    try:
        path.hardlink_to(stage)
    finally:
        stage.unlink(missing_ok=True)


def run(action):
    saved = read_json(B.OUTPUT)
    check_baseline(saved)
    expected, totals = expected_sources(saved)
    existing = check_existing(SOURCE, expected, require_all=action == 'check')
    created = 0
    if action == 'import':
        for rel, value in expected.items():
            if rel not in existing:
                save_exclusive(SOURCE / rel, value)
                created += 1
        check_existing(SOURCE, expected, require_all=True)
    check_baseline(saved)
    report = {
        'schema_version': 1, 'status': 'done',
        'baseline_sha256': B.digest_file(B.OUTPUT), 'totals': totals,
        'validation': ['All frozen files unchanged', 'All article schemas valid',
                       'Every article reconstructed with exact baseline hash',
                       'All context and volume metadata preserved',
                       'Illustration references resolve', 'All articles unverified'],
        'source_files': {rel: B.digest_json(value) for rel, value in sorted(expected.items())},
    }
    if not REPORT.exists():
        report['completed_at'] = datetime.now(timezone.utc).isoformat()
        save_exclusive(REPORT, report)
    else:
        previous = read_json(REPORT)
        previous.pop('completed_at', None)
        if previous != report:
            raise ValueError('Existing completion report differs; investigate before proceeding')
    print(json.dumps({'action': action, 'created': created,
                      'existing_validated': len(existing), **totals}, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('import', 'check'))
    args = parser.parse_args()
    try:
        run(args.action)
    except (ValueError, OSError, KeyError) as exc:
        parser.exit(1, f'{exc}\n')


if __name__ == '__main__':
    main()
