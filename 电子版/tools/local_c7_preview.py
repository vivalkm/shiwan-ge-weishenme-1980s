#!/usr/bin/env python3
"""Build a private, offline text preview of exactly the validated C7 subset."""
import argparse
import csv
import hashlib
import json
import re
import shutil
from xml.etree import ElementTree
from html import escape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

from source_build import APP, generate

STYLE = """html{color-scheme:light dark}body{max-width:46rem;margin:2rem auto;padding:0 1rem;
font:1.1rem/1.85 system-ui,"Microsoft YaHei",sans-serif}a{color:LinkText}
h1,h2{line-height:1.35}p{margin:1em 0}pre{overflow:auto}
figure{margin:1.3rem 0}figure img{display:block;max-width:100%;height:auto}
figcaption,aside{font-size:.93rem}aside{border-left:.18rem solid;padding:.35rem .9rem;margin-top:1.3rem}
input{box-sizing:border-box;width:100%;padding:.65rem;font:inherit}
nav{display:flex;gap:1rem;flex-wrap:wrap}.note{font-size:.9rem;opacity:.75}"""
FILTER = """const field=document.querySelector('#q');
const rows=[...document.querySelectorAll('li[data-entry]')];
field.addEventListener('input',()=>{const query=field.value.trim().toLocaleLowerCase();
let count=0;for(const row of rows){row.hidden=!row.textContent.toLocaleLowerCase().includes(query);
if(!row.hidden)count++}document.querySelector('#count').textContent=count+' 篇';});"""


def e(value):
    return escape(str(value), quote=True)


def link(path, label):
    return f'<a href="{e(path)}">{e(label)}</a>'


def document(title, content):
    return (f'<!doctype html><html lang="zh-Hans"><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<meta name="robots" content="noindex,nofollow"><title>{e(title)}</title>'
            f'<style>{STYLE}</style><body>{content}</body></html>')


class Check(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links, self.blocks, self.images = [], [], []
        self.capture = False
        self.skip_intro = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'a':
            self.links.append(attrs['href'])
        if 'data-source-block' in attrs:
            self.blocks.append('')
            self.capture = True
            self.skip_intro = tag == 'pre'
        if tag == 'img':
            if not re.fullmatch(r'figures/[a-f0-9]{64}\.(?:png|jpg|svg)', attrs.get('src', '')):
                raise ValueError('Non-local or unexpected image reference')
            self.images.append(attrs['src'])
        elif tag in ('iframe', 'object', 'embed') or 'src' in attrs:
            raise ValueError('Offline reader must not load other assets')

    def handle_data(self, data):
        if self.capture:
            if self.skip_intro:
                data = data.removeprefix('\n')
                self.skip_intro = False
            self.blocks[-1] += data

    def handle_endtag(self, tag):
        if tag in ('p', 'h2', 'pre'):
            self.capture = False


def checked_asset(reference, assets):
    app_assets = (APP / 'assets').resolve()
    source = (APP / reference).resolve()
    if not source.is_relative_to(app_assets) or not source.is_file():
        raise ValueError(f'Not a local reader asset: {reference}')
    ext = source.suffix.lower()
    raw = source.read_bytes()
    if ext == '.svg':
        if b'<!DOCTYPE' in raw.upper() or b'<!ENTITY' in raw.upper() or b'<?xml-stylesheet' in raw.lower():
            raise ValueError(f'Unexpected SVG declaration: {reference}')
        allowed = {
            'svg': {'width', 'height', 'viewBox'},
            'image': {'width', 'height', '{http://www.w3.org/1999/xlink}href'},
            'rect': {'width', 'height', 'fill'},
        }
        root = ElementTree.fromstring(raw)
        if root.tag != '{http://www.w3.org/2000/svg}svg':
            raise ValueError(f'Unexpected SVG root: {reference}')
        for node in root.iter():
            tag = node.tag.removeprefix('{http://www.w3.org/2000/svg}')
            if tag not in allowed or not set(node.attrib) <= allowed[tag]:
                raise ValueError(f'Unexpected SVG content: {reference}')
            for key, val in node.attrib.items():
                if node.text and node.text.strip() or node.tail and node.tail.strip():
                    raise ValueError(f'Unexpected SVG text: {reference}')
                if key.endswith('href'):
                    if not re.fullmatch(r'data:image/jpeg;base64,[A-Za-z0-9+/=]+', val):
                        raise ValueError(f'SVG image is not embedded JPEG: {reference}')
                elif key == 'fill':
                    if not re.fullmatch(r'[a-zA-Z]+|#[a-fA-F0-9]{3,8}', val):
                        raise ValueError(f'Unexpected SVG fill: {reference}')
                elif not re.fullmatch(r'[-.0-9 ,]+', val):
                    raise ValueError(f'Unexpected SVG size: {reference}')
    elif not (ext == '.png' and raw.startswith(b'\x89PNG\r\n\x1a\n') or
              ext == '.jpg' and raw.startswith(b'\xff\xd8\xff')):
        raise ValueError(f'Not a supported native image: {reference}')
    path = f'figures/{hashlib.sha256(raw).hexdigest()}{ext}'
    assets[path] = source
    return path


def image_figure(reference, caption, assets):
    src = checked_asset(reference, assets)
    return (f'<figure><img src="{e(src)}" alt="{e(caption or "原书插图")}" loading="lazy">'
            + (f'<figcaption>{e(caption)}</figcaption>' if caption else '') + '</figure>')


def build(out, illustrated=False):
    outputs = generate()
    manifest = outputs['manifest.js'][1]
    volumes = [v for k, (_, v) in outputs.items() if k.startswith('vols/')]
    with (APP.parent / 'docs/migration/c7-unresolved-articles.csv').open(
        encoding='utf-8-sig', newline=''
    ) as fh:
        historical_exceptions = {row['stable_article_id'] for row in csv.DictReader(fh)}
    article_ids = {a['sourceId'] for v in volumes for a in v['articles']}
    verified = {a['sourceId'] for v in volumes for a in v['articles']
                if a['verification']['status'] == 'verified'}
    excluded = article_ids - verified
    if (len(volumes), len(article_ids), len(historical_exceptions)) != (14, 1902, 285):
        raise ValueError('The source no longer matches the C7 catalog baseline')
    active_editorial_holds = set()
    for finding_path in (APP / 'review/findings').glob('*.json'):
        finding = json.loads(finding_path.read_text(encoding='utf-8-sig'))
        if finding['status'] == 'open' and finding['kind'] == 'editorial_hold':
            active_editorial_holds.update(finding['related_article_ids'])
    if (not historical_exceptions <= article_ids
            or not excluded <= historical_exceptions | active_editorial_holds
            or not active_editorial_holds <= excluded):
        raise ValueError('Unexpected change in effective verified status or editorial exclusions')

    pages, expected, assets = {}, {}, {}
    context = outputs["illus.js"][1]
    counts = []
    for i, volume in enumerate(volumes, 1):
        name = volume['meta']['name']
        articles = [a for a in volume['articles'] if a['sourceId'] in verified]
        filenames = [f'v{i:02d}-{int(a["sourceId"].rsplit(":",1)[1]):03d}.html'
                     for a in articles]
        rows = []
        for j, (a, filename) in enumerate(zip(articles, filenames)):
            title, author = a['title'], a['author'] or ''
            rows.append(f'<li data-entry>{link(filename, title)} <small>{e(author)}</small></li>')
            nav = [link('index.html', '总目录'), link(f'index.html#v{i:02d}', name)]
            if j:
                nav.append(link(filenames[j-1], '上一篇'))
            if j + 1 < len(articles):
                nav.append(link(filenames[j+1], '下一篇'))
            blocks = []
            for block in a['blocks']:
                kind = block['kind']
                if kind == 'illustration' and not illustrated:
                    continue
                tag = {'equation':'pre','table':'pre','heading':'h2','illustration':None}.get(kind, 'p')
                blocks.append((tag, block['text'], block.get('asset') if illustrated else None))
            expected[filename] = [value.replace('\r\n', '\n').replace('\r', '\n')
                                  for tag, value, _ in blocks if tag]
            body = '<nav aria-label="文章导航">' + ' '.join(nav) + '</nav>'
            body += f'<main><article><h1>{e(title)}</h1>'
            inferred = a['verification'].get('inferred_folios', [])
            body += f'<p class="note">{e(author)} · 原书第 {a["page"]} 页</p>'
            if inferred:
                labels = '、'.join(str(p['printed_page']) for p in inferred)
                body += f'<p class="note">第 {e(labels)} 页的页码根据相邻页推定。</p>'
                for folio in inferred:
                    if 'conflicting_observed_folio' in folio:
                        observed = e(folio['conflicting_observed_folio'])
                        logical = e(folio['printed_page'])
                        body += f'<p class="note">扫描页角可见 {observed}，本版按前后页顺序记为 {logical}。</p>'
            for note in a.get('notes', []):
                if (note.get('status') == 'approved' and note.get('kind') == 'source_note'
                        and note.get('position') == 'before'):
                    body += f'<aside><strong>{e(note["title"])}</strong><p>{e(note["text"])}</p></aside>'
            for tag, value, asset in blocks:
                value = value.replace('\r\n', '\n').replace('\r', '\n')
                if tag:
                    # HTML drops the first newline immediately after a pre start tag.
                    pad = '\n' if tag == 'pre' else ''
                    body += f'<{tag} data-source-block>{pad}{e(value)}</{tag}>'
                if asset:
                    body += image_figure(asset, value if not tag else '原书图版', assets)
            if illustrated:
                explicit = {b.get('asset') for b in a['blocks']}
                for fig in context.get(volume['meta']['id'], {}).get(str(a['n']), []):
                    if fig['src'] not in explicit:
                        body += image_figure(fig['src'], fig.get('caption') or '', assets)
            for note in a.get('notes', []):
                if (note.get('status') == 'approved' and note.get('kind') == 'source_note'
                        and note.get('position') != 'before'):
                    body += f'<aside><strong>{e(note["title"])}</strong><p>{e(note["text"])}</p></aside>'
            pages[filename] = document(title, body + '</article></main>')
        counts.append((i, name, len(articles), ''.join(rows)))
    jump = ' '.join(link(f'#v{i:02d}', name) for i, name, _, _ in counts)
    scope = '含已核对的文章插图。' if illustrated else '不含插图。'
    index = (f'<main><h1>十万个为什么 · 本地阅读版</h1>'
             f'<p class="note">逐篇校对：{len(verified):,} 篇。未校定的 {len(excluded)} 篇未收录。{scope}原文是历史资料，不作当代操作或医疗建议。</p>'
             f'<nav aria-label="分册">{jump}</nav>'
             f'<p><label for="q">按标题或作者筛选</label><input id="q" type="search"></p>'
             f'<p id="count" aria-live="polite">{len(verified):,} 篇</p>')
    for i, name, count, rows in counts:
        index += f'<section id="v{i:02d}"><h2>{e(name)} · {count} 篇</h2><ol>{rows}</ol></section>'
    pages['index.html'] = document('十万个为什么 · 本地预览', index + f'</main><script>{FILTER}</script>')
    for filename, page in pages.items():
        parsed = Check()
        parsed.feed(page)
        if parsed.blocks != expected.get(filename, []):
            raise ValueError(f'HTML/source mismatch: {filename}')
        if any(urlsplit(url).scheme or urlsplit(url).netloc
               or (urlsplit(url).path or filename) not in pages for url in parsed.links):
            raise ValueError(f'Non-local or broken link: {filename}')
        if any(src not in assets for src in parsed.images):
            raise ValueError(f'Missing local image: {filename}')
    out.mkdir(parents=True, exist_ok=False)
    if assets:
        (out / 'figures').mkdir()
        for relative, src in assets.items():
            shutil.copyfile(src, out / relative)
    for filename, page in pages.items():
        (out / filename).write_text(page, encoding='utf-8', newline='\n')
    print(f'{len(verified)} verified, {len(excluded)} excluded, {len(volumes)} volumes')
    print(f'{len(assets)} unique local illustrations and scan crops')
    print(f'Source fingerprint: {manifest["sourceFingerprint"]}')
    print(out / 'index.html')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True, help='A new, local directory')
    parser.add_argument('--illustrated', action='store_true', help='Include original verified figures')
    args = parser.parse_args()
    build(args.output.resolve(), illustrated=args.illustrated)


if __name__ == '__main__':
    main()
