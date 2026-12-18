'''Local review index for the 289 entries excluded at the December 18 checkpoint.'''
import argparse, collections, json, subprocess
from html import escape
from pathlib import Path
from urllib.parse import urlencode
from verified_reader_scope import Frozen, PREFIX, dataset, require, sha, trusted_tools

BASE = 'f6f4e1007ae100353f8c8816759f192bfb05e40c'
DIGEST = 'd584a521bb2a347410e3a1d95c43f0aef4539d0bebdced971818fbecaa975d87'

def build(root,reader):
    reader=reader.resolve(strict=True)
    require(reader.is_relative_to((root/PREFIX/'.work').resolve(strict=True)) and (reader/'index.html').is_file(),
            'Select a local reader under .work')
    rev=json.loads((reader/'pack-report.json').read_bytes())['commit']
    require(subprocess.run(['git','merge-base','--is-ancestor',BASE,rev],cwd=root).returncode==0,'Unexpected reader revision')
    review,_=trusted_tools(root)
    with Frozen(root,BASE) as f:
        _,_,_,excluded,_=dataset(f,review.CHECKS)
        edits={e['articleId'] for e in f.json(PREFIX+'knowledge/editorial-excerpts.json')['entries']}
        cohort=sorted(excluded-edits)
        require(len(cohort)==289 and sha(json.dumps(cohort,ensure_ascii=False,separators=(',',':')).encode())==DIGEST
                and not f.body_reads,'Unexpected exclusion cohort')
    counts=collections.Counter()
    groups=[]
    with Frozen(root,rev) as f:
        volumes,verified,findings,blocked,_=dataset(f,review.CHECKS)
        holds={a for row in findings.values() for a in row['related_article_ids']}
        for v in volumes:
            vid=v['id']
            raw=(reader/'data/vols'/f'{vid}.js').read_text(encoding='utf8')
            data=json.loads(raw.split('=',1)[1].strip().removesuffix(';'))
            legacy={t[0]:t[1] for t in v['legacy_volume']['toc']}
            rows=[]
            for aid in cohort:
                if not aid.startswith(vid+':'): continue
                n=data['historicalRoutes']['byId'][aid]['n']
                if n is not None:
                    require(type(n) is int and 0<n<=len(data['articles']),'Invalid route index')
                    a=data['articles'][n-1]
                    require(a['sourceId']==aid,'Stale reader route')
                    status=a['verification']['status']
                    require((status=='verified' and aid in verified) or
                            (status=='editorial_excerpt' and aid in blocked),'Unexpected reader article status')
                    state='全文已核对' if status=='verified' else '节选可读'
                    url='index.html#'+urlencode({'v':data['meta']['id'],'id':aid})
                    title=f'<a href="{escape(url,quote=True)}">{escape(a["title"])}</a>'
                else:
                    require(aid in blocked,'Missing normal route')
                    state='待审：编辑保留' if aid in holds else '待审：早期批次例外'
                    title='—' if aid in holds else escape(legacy.get(int(aid.split(':')[1]),'—'))
                counts[state]+=1
                rows.append(f'<tr><td>{escape(aid)}</td><td>{title}</td><td>{state}</td></tr>')
            if rows:
                opened='open' if vid.startswith('医学') else ''
                groups.append(f'<details {opened}><summary>{escape(vid)} · {len(rows)}</summary><table><thead><tr><th>篇目编号</th><th>目录标题 / 阅读链接</th><th>状态</th></tr></thead><tbody>{"".join(rows)}</tbody></table></details>')
        require(sum(counts.values())==289 and not f.body_reads,'Incomplete index or unexpected original body read')
    status='；'.join(f'{k} {n}' for k,n in counts.items())
    doc=f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>待审篇目索引</title>
<style>body{{font:1rem/1.6 system-ui,sans-serif;margin:1.5rem auto;max-width:58rem;padding:0 1rem}}details{{margin:.75rem 0}}summary{{font-weight:600;cursor:pointer}}table{{border-collapse:collapse;width:100%}}td,th{{border-bottom:1px solid #8886;padding:.45rem;text-align:left;vertical-align:top}}td:first-child{{white-space:nowrap}}</style></head>
<body><nav><a href="index.html">返回阅读器</a></nav><main><h1>待审篇目索引</h1><p>原始名单 289 篇。{escape(status)}。</p>
<p>已恢复的篇目可点击标题阅读。仍待审核的篇目只显示目录元数据，不附原文或扫描。</p>{"".join(groups)}</main></body></html>'''
    out=reader/'review-index.html'
    with out.open('x',encoding='utf-8') as file:
        file.write(doc)
    print(counts, out)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--reader-dir',required=True,type=Path)
    build(Path.cwd(),p.parse_args().reader_dir)
