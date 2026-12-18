'''Explicit reader-only editorial companion; never opens archive article bodies.'''
import json
from html import escape
from verified_reader_scope import PREFIX, require, sha
from verified_knowledge_pilot import no_duplicate_keys, safe_text, shape

REGISTRY = PREFIX + 'knowledge/editorial-excerpts.json'
PROFILES = {
    '天文_1:056': ('editorial-sunspots.html','黑子｜编辑节选',[129,130,131],[115,116,117],
        'article-C6-B145-天文_1-056-opening-followup.json',[129,130],
        'https://science.nasa.gov/sun/sunspots/'),
    '天文_1:062': ('editorial-eclipses.html','日食和月食｜编辑节选',[146,147,148],[132,133,134],
        'article-C6-B146-天文_1-062-followup.json',[147],
        'https://science.nasa.gov/helio-and-you-studying-eclipses-near-and-far/'),
}
SAFETY = 'https://eclipse.aas.org/eye-safety'
ANCHOR = b'<button class="tool" id="btn-print"'

def read_excerpt(frozen, db):
    raw = frozen.read(REGISTRY)
    require(len(raw) <= 28000, 'Editorial excerpt exceeds pilot size')
    data = json.loads(raw.decode('utf-8'), object_pairs_hook=no_duplicate_keys)
    shape(data, 'schemaVersion entries', 'editorial excerpt registry')
    require(type(data['schemaVersion']) is int and data['schemaVersion'] == 1
            and isinstance(data['entries'], list) and len(data['entries']) == len(PROFILES),
            'Editorial excerpt pilot permits only the reviewed articles')
    pages = {}
    reports = []
    for entry in data['entries']:
        page,report = validate_entry(frozen,db,entry)
        require(page not in pages,'Duplicate editorial excerpt')
        pages[page] = render(entry)
        reports.append(report)
    return pages, {'articles':reports,'scope':'editorial excerpts only',
                   'registry_sha256':sha(raw),'archive_bodies_included':0}

def validate_entry(frozen,db,entry):
    shape(entry, 'articleId title author pdfPages printedPages pdfSha256 warning modernNote blocks sources', 'editorial excerpt')
    aid = entry['articleId']
    require(isinstance(aid,str) and aid in PROFILES,'Unknown editorial excerpt identity')
    path,_,expected_pdf,expected_print,record_path,expected_omissions,science = PROFILES[aid]
    require(entry['pdfPages'] == expected_pdf and entry['printedPages'] == expected_print,
            'Unexpected editorial excerpt pages')
    require(tuple(db.execute('SELECT eligible FROM identity WHERE id=?',(aid,)).fetchone() or ()) == (0,),
            'Editorial preview must not override the verified article gate')
    record = frozen.json(PREFIX + 'review/records/' + record_path)
    require(record['article_id'] == aid and record['checks']['title_author']
            and record['checks']['article_boundaries'] and record['pdf_sha256'] == entry['pdfSha256'],
            'Editorial excerpt evidence is stale')
    pdf_hash = db.execute("SELECT pdf_sha256 FROM volume WHERE id='天文_1'").fetchone()
    require(tuple(pdf_hash or ()) == (entry['pdfSha256'],), 'Editorial excerpt PDF has changed')
    folios = db.execute("SELECT pdf_page,observed_printed FROM scan_folio WHERE volume_id='天文_1' AND pdf_page BETWEEN ? AND ? ORDER BY pdf_page",
                        (expected_pdf[0],expected_pdf[-1])).fetchall()
    require([tuple(row) for row in folios] == list(zip(entry['pdfPages'],entry['printedPages'])), 'Edited excerpt folios are no longer pinned')
    for key,limit in [('title',100),('author',40),('warning',400),('modernNote',500)]:
        safe_text(entry[key],key,limit)
    require(isinstance(entry['blocks'],list) and 3 <= len(entry['blocks']) <= 24,'Invalid excerpt block count')
    last = 0
    omissions = []
    for block in entry['blocks']:
        shape(block,'pdfPage kind text','excerpt block')
        page = block['pdfPage']
        require(type(page) is int and page in entry['pdfPages'] and page >= last
                and block['kind'] in ('original','omission'), 'Invalid excerpt block provenance')
        last = page
        if block['kind'] == 'omission':
            omissions.append(page)
        safe_text(block['text'],'excerpt block',700)
    require(omissions == expected_omissions,'Original omissions must be visible in the pilot')
    citations = {SAFETY,science}
    require(isinstance(entry['sources'],list) and len(entry['sources']) == len(citations),'Missing excerpt references')
    for source in entry['sources']:
        shape(source,'label url','excerpt reference')
        safe_text(source['label'],'reference label',140)
    require({s['url'] for s in entry['sources']} == citations,'Unapproved excerpt references')
    return path, {'article_id':aid,'output':path}

def link_excerpt(index):
    links = ''.join(f'<a class="tool" href="{path}">{label}</a>\n      '
                    for path,label,*_ in PROFILES.values()).encode('utf-8')
    require(index.count(ANCHOR) == 1 and links not in index,'Cannot attach editorial excerpts to reader shell')
    return index.replace(ANCHOR,links+ANCHOR,1)

def render(e):
    body = []
    pages = dict(zip(e['pdfPages'],e['printedPages']))
    prev = None
    for block in e['blocks']:
        page = block['pdfPage']
        if page != prev:
            body.append(f'<h3>原书第 {pages[page]} 页</h3>')
            prev = page
        text = escape(block['text'])
        if block['kind'] == 'omission':
            body.append(f'<p class="omission">【编辑省略】{text}</p>')
        else:
            body.append(f'<p>{text}</p>')
    safety,science = (f'<a href="{escape(s["url"],quote=True)}">{escape(s["label"])}</a>'
                      for s in e['sources'])
    first,last = e['printedPages'][0],e['printedPages'][-1]
    pdf1,pdf2 = e['pdfPages'][0],e['pdfPages'][-1]
    return f'''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(e['title'])}｜编辑节选</title>
<link rel="stylesheet" href="assets/app.css">
<style>
body {{ margin:0; overflow:auto; }}
.excerpt {{ max-width:46rem;margin:0 auto;padding:1.5rem;line-height:1.85; }}
.excerpt h1 {{ line-height:1.3; }}
.excerpt section,.excerpt aside {{ margin:1.25rem 0; }}
.excerpt .warning {{ background:#fff4d6;color:#352100;border:1px solid #9a5200;
  border-inline-start:.4rem solid #9a5200;border-radius:.4rem;padding:1rem 1.15rem; }}
.excerpt .warning h2 {{ margin:0;color:inherit;font-size:1.12rem;line-height:1.45; }}
.excerpt .warning p {{ margin:.55rem 0 0; }}
.excerpt .warning a {{ color:#563000;text-decoration:underline;text-underline-offset:.14em; }}
@media print {{
  .excerpt .warning {{ background:white;color:black;border-color:black; }}
}}
.excerpt .omission {{ border-inline-start:3px solid currentColor;padding-inline-start:.75rem; }}
</style></head>
<body><main class="excerpt">
<nav><a href="index.html">返回阅读器</a></nav>
<header><p>天文第一册 · 编辑节选（非全文）</p><h1>{escape(e['title'])}</h1>
<p>{escape(e['author'])} · 原书第{first}–{last}页（PDF第{pdf1}–{pdf2}页）。原图未随本节选呈现。</p></header>
<aside class="warning" role="note" aria-labelledby="warning"><h2 id="warning">安全提示 · 非原书内容</h2>
<p>{escape(e['warning'])}</p><p>{safety}</p></aside>
<section aria-labelledby="original"><h2 id="original">原书节选</h2>{''.join(body)}</section>
<aside aria-labelledby="modern"><h2 id="modern">现代补注 · 非原书内容</h2>
<p>{escape(e['modernNote'])}</p><p>{science}</p></aside>
</main></body></html>'''.encode('utf-8')
