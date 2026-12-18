#!/usr/bin/env python3
"""Build a private, offline text preview of exactly the validated C7 subset."""
import argparse
import csv
from html import escape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

from source_build import APP, generate

STYLE = """html{color-scheme:light dark}body{max-width:46rem;margin:2rem auto;padding:0 1rem;
font:1.1rem/1.85 system-ui,"Microsoft YaHei",sans-serif}a{color:LinkText}
h1,h2{line-height:1.35}p{margin:1em 0}pre{overflow:auto}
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
        self.links, self.blocks = [], []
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
        if tag in ('img', 'iframe', 'object', 'embed') or 'src' in attrs:
            raise ValueError('A local text preview must not load assets')

    def handle_data(self, data):
        if self.capture:
            if self.skip_intro:
                data = data.removeprefix('\n')
                self.skip_intro = False
            self.blocks[-1] += data

    def handle_endtag(self, tag):
        if tag in ('p', 'h2', 'pre'):
            self.capture = False


def build(out):
    outputs = generate()
    manifest = outputs['manifest.js'][1]
    volumes = [v for k, (_, v) in outputs.items() if k.startswith('vols/')]
    with (APP.parent / 'docs/migration/c7-unresolved-articles.csv').open(
        encoding='utf-8-sig', newline=''
    ) as fh:
        excluded = {row['stable_article_id'] for row in csv.DictReader(fh)}
    article_ids = {a['sourceId'] for v in volumes for a in v['articles']}
    verified = {a['sourceId'] for v in volumes for a in v['articles']
                if a['verification']['status'] == 'verified'}
    if (len(volumes), len(article_ids), len(verified), len(excluded)) != (14, 1902, 1617, 285):
        raise ValueError('The source no longer matches the reviewed C7 totals')
    if article_ids - verified != excluded:
        raise ValueError('Effective review states do not match the C7 exception list')

    pages, expected = {}, {}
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
                if block['kind'] == 'illustration':
                    continue
                tag = {'equation':'pre','table':'pre','heading':'h2'}.get(block['kind'], 'p')
                blocks.append((tag, block['text']))
            expected[filename] = [value.replace('\r\n', '\n').replace('\r', '\n')
                                  for _, value in blocks]
            body = '<nav aria-label="文章导航">' + ' '.join(nav) + '</nav>'
            body += f'<main><article><h1>{e(title)}</h1>'
            body += f'<p class="note">{e(author)} · 原书第 {a["page"]} 页</p>'
            for tag, value in blocks:
                value = value.replace('\r\n', '\n').replace('\r', '\n')
                # HTML drops the first newline immediately after a pre start tag.
                pad = '\n' if tag == 'pre' else ''
                body += f'<{tag} data-source-block>{pad}{e(value)}</{tag}>'
            pages[filename] = document(title, body + '</article></main>')
        counts.append((i, name, len(articles), ''.join(rows)))
    jump = ' '.join(link(f'#v{i:02d}', name) for i, name, _, _ in counts)
    index = (f'<main><h1>十万个为什么 · 本地预览</h1>'
             f'<p class="note">逐篇校对：{len(verified):,} 篇。未校定的 {len(excluded)} 篇及扫描图像不在此预览中。原文是历史资料，不作当代操作或医疗建议。</p>'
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
    out.mkdir(parents=True, exist_ok=False)
    for filename, page in pages.items():
        (out / filename).write_text(page, encoding='utf-8', newline='\n')
    print(f'{len(verified)} verified, {len(excluded)} excluded, {len(volumes)} volumes')
    print(f'Source fingerprint: {manifest["sourceFingerprint"]}')
    print(out / 'index.html')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True, help='A new, local directory')
    args = parser.parse_args()
    build(args.output.resolve())


if __name__ == '__main__':
    main()
