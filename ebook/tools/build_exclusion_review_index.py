'''Local review index for the 289 entries excluded at the December 18 checkpoint.'''
import argparse, collections, json, re, subprocess
from html import escape
from pathlib import Path, PurePosixPath
from repo_paths import APP, physical
from urllib.parse import urlencode
from verified_reader_scope import Frozen, PREFIX, dataset, require, sha, trusted_tools

BASE = 'f6f4e1007ae100353f8c8816759f192bfb05e40c'
DIGEST = 'd584a521bb2a347410e3a1d95c43f0aef4539d0bebdced971818fbecaa975d87'
# Complete native split coverage is confirmed; do not keep assigning the legacy ID.
COMPLETE_LEGACY_SPLITS = {'医学_1:029','数学_1:067','植物_1:092','植物_1:097','植物_1:100','植物_2:042','气象_1:091','医学_2:120'}
# Owner's decision documented in docs/ocr-verification-status.md: keep only
# the published upper-volume version of the same-title article.
OWNER_ARCHIVE_ALTERNATIVES = {'医学_2:070': ('医学_1:105', '阅读上册版')}


def reader_volume(reader, vid):
    raw=(reader/'data/vols'/physical(f'{vid}.js')).read_text(encoding='utf8')
    return json.loads(raw.split('=',1)[1].strip().removesuffix(';'))


def owner_archive_link(aid, verified, load_volume):
    choice=OWNER_ARCHIVE_ALTERNATIVES.get(aid)
    if choice is None:
        return None
    target, label=choice
    require(target in verified,'Owner-selected reading alternative is not fully verified')
    data=load_volume(target.split(':',1)[0])
    n=data['historicalRoutes']['byId'][target]['n']
    require(type(n) is int and 0<n<=len(data['articles'])
            and data['articles'][n-1]['sourceId']==target
            and data['articles'][n-1]['verification']['status']=='verified',
            'Missing normal route for owner-selected reading alternative')
    url='index.html#'+urlencode({'v':data['meta']['id'],'id':target})
    return f'<a href="{escape(url,quote=True)}">{escape(label)}</a>'

def is_heading_crop(image, page):
    """Review-record v1 names the evidence scope in the PNG path."""
    path = PurePosixPath(image.get('path', ''))
    parts = set(re.split(r'[-_]', path.stem.casefold()))
    return (path.parts[:2] == ('review','evidence') and '..' not in path.parts
            and image.get('pdf_pages') == [page] and path.suffix.casefold() == '.png'
            and bool(re.search(r'(?:^|[-_])(?:title|heading)$', path.stem.casefold()))
            and not parts.intersection({'next','following','previous','prev','prior','adjacent','other','opening','body','caption','byline','toc'}))


def archive_titles(frozen, originals):
    """Project exact, unambiguous heading corrections without source body reads."""
    candidates = collections.defaultdict(set)
    for path in frozen.names(PREFIX + 'review/records/'):
        record = frozen.json(path)
        aid = record.get('article_id')
        if (aid not in originals or record.get('kind') != 'article_transcription'
                or record.get('id') != PurePosixPath(path).stem
                or record.get('volume_id') != aid.split(':',1)[0]):
            continue
        changes = [c for c in record.get('changes', ()) if c.get('target') == 'title']
        pages = record.get('pdf_pages')
        if len(changes) != 1 or changes[0].get('before') != originals[aid] or not pages:
            continue
        title = changes[0].get('after')
        if (not isinstance(title,str) or not title or title != title.strip()
                or len(title.splitlines()) != 1 or title == originals[aid]):
            continue
        images = [i for i in record.get('images', ()) if is_heading_crop(i,min(pages))]
        if len(images) != 1 or (image_path := PREFIX + images[0]['path']) not in frozen.objects:
            continue
        raw = frozen.read(image_path)
        if (len(raw) >= 24 and raw[:16] == b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR'
                and int.from_bytes(raw[16:20],'big') >= 3*int.from_bytes(raw[20:24],'big') > 0
                and images[0].get('sha256') == sha(raw)):
            candidates[aid].add(title)
    return {aid:next(iter(values)) for aid,values in candidates.items() if len(values) == 1}

def original_reasons(baseline, cohort, findings):
    # Classify the frozen review cohort by one primary *recorded* reason.
    # This is triage metadata; it neither clears a hold nor reads an article body.
    case_ids={int(r['id'][1:]): a for r in findings.values()
              for a in r['related_article_ids'] if a in cohort}
    source_groups={
        '署名不清': {115,136,146},
        '医疗或急救建议': (set(range(101,174)) - {115,136,146,114,119,120,154,155,160,162,163,172})
                          | {178,21,23,24,27,175,179,182,14,22},
        '生物、毒素或动物实验': {114,119,120,154,155,160,162,172,25,38,39,40,41,180,54,74,30,33},
        '武器、军事或暴力事件': {60,66,69,70,75,77,78,79,80,82,83,90,181,98,99,100},
        '食品、误食或辨识': {12,13,15,26,28,36,46,47,49,176},
        '太阳观测安全': {6},
        '家庭、电气、户外或天气安全': {8,16,18,19,35,57,67,68,72,73,81,84,86,87,88,89,91,92,93,94,95},
    }
    require(sum(map(len,source_groups.values()))==len(set.union(*source_groups.values())),
            'Overlapping frozen classifications')
    chemical='化学、实验、农业或环境操作'
    source_groups[chemical]=set(case_ids)-set.union(*source_groups.values())
    groups={k:{case_ids[i] for i in ids} for k,ids in source_groups.items()}
    for label,aid in {
        '医疗或急救建议':'地学_1:088','武器、军事或暴力事件':'地学_1:118',
        '太阳观测安全':'天文_1:061','家庭、电气、户外或天气安全':'地学_1:061',
    }.items():
        groups[label].add(aid)
    groups[chemical].update({'地学_1:113','天文_1:096'})
    from csv import DictReader
    from io import StringIO
    rows=DictReader(StringIO(baseline.read('docs/migration/c7-unresolved-articles.csv').decode('utf-8-sig')))
    groups['化学旧批次：待逐篇复核']={r['stable_article_id'] for r in rows
        if r['status']=='earlier batch exception' and r['stable_article_id'].startswith('化学_')
        and r['stable_article_id'] in cohort}
    by_id={aid:label for label,ids in groups.items() for aid in ids}
    require(sum(map(len,groups.values()))==len(by_id)==289 and set(by_id)==set(cohort),
            'Triage labels do not exactly partition the frozen cohort')
    return by_id


def build(root,reader):
    reader=reader.resolve(strict=True)
    require(reader.is_relative_to((root/APP/'.work').resolve(strict=True)) and (reader/'index.html').is_file(),
            'Select a local reader under .work')
    rev=json.loads((reader/'pack-report.json').read_bytes())['commit']
    require(subprocess.run(['git','merge-base','--is-ancestor',BASE,rev],cwd=root).returncode==0,'Unexpected reader revision')
    review,_=trusted_tools(root)
    with Frozen(root,BASE) as f:
        _,_,baseline_findings,excluded,_=dataset(f,review.CHECKS)
        edits={e['articleId'] for e in f.json(PREFIX+'knowledge/editorial-excerpts.json')['entries']}
        cohort=sorted(excluded-edits)
        require(len(cohort)==289 and sha(json.dumps(cohort,ensure_ascii=False,separators=(',',':')).encode())==DIGEST
                and not f.body_reads,'Unexpected exclusion cohort')
        reasons=original_reasons(f,cohort,baseline_findings)
    counts=collections.Counter()
    groups=[]
    with Frozen(root,rev) as f:
        volumes,verified,findings,blocked,_=dataset(f,review.CHECKS)
        holds={a for row in findings.values() for a in row['related_article_ids']}
        originals={f"{v['id']}:{n:03d}":title for v in volumes for n,title,*_ in v['legacy_volume']['toc']}
        corrections=archive_titles(f,{aid:originals[aid] for aid in blocked.intersection(cohort) if aid in originals})
        for v in volumes:
            vid=v['id']
            data=reader_volume(reader, vid)
            legacy={t[0]:t[1] for t in v['legacy_volume']['toc']}
            rows=[]
            for aid in cohort:
                if not aid.startswith(vid+':'): continue
                n=data['historicalRoutes']['byId'][aid]['n']
                require(aid not in OWNER_ARCHIVE_ALTERNATIVES or n is None,
                        'Owner-archived original unexpectedly has a normal route')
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
                    title=escape(corrections.get(aid,legacy.get(int(aid.split(':')[1]),'—')))
                    restored_splits={
                        '数学_1:067': ('数学_1:134','数学_1:135','数学_1:136'),
                        '植物_1:060': ('植物_1:148','植物_1:149'),
                        '植物_1:092': ('植物_1:152','植物_1:154'),
                        '植物_1:097': ('植物_1:151','植物_1:153'),
                        '植物_1:099': ('植物_1:155',),
                        '植物_2:061': ('植物_2:151',),
                        '植物_2:042': ('植物_2:152','植物_2:154'),
                        '植物_2:123': ('植物_2:153',),
                        '气象_1:091': ('气象_1:143','气象_1:144'),
                        '医学_2:034': ('医学_2:126',),
                        '医学_2:057': ('医学_2:123',),
                        '医学_2:120': ('医学_2:127','医学_2:128','医学_2:129'),
                        '物理_1:086': ('物理_1:129',),
                        '医学_1:029': ('医学_1:137','医学_1:138'),
                        '植物_1:100': ('植物_1:150','植物_1:156'),
                    }
                    if aid in restored_splits:
                        recovered=[]
                        for child in restored_splits[aid]:
                            if child not in verified:
                                continue
                            cn=data['historicalRoutes']['byId'][child]['n']
                            require(type(cn) is int and data['articles'][cn-1]['sourceId']==child,
                                    'Missing safe split reading route')
                            child_url='index.html#'+urlencode({'v':data['meta']['id'],'id':child})
                            recovered.append(f'<a href="{escape(child_url,quote=True)}">{escape(data["articles"][cn-1]["title"])}</a>')
                        if recovered:
                            title += '<br>已恢复独立原文：'+'、'.join(recovered)
                        if aid in COMPLETE_LEGACY_SPLITS and len(recovered)==len(restored_splits[aid]):
                            state='旧底稿：独立原文均已收录'
                    alternative=owner_archive_link(aid, verified, lambda volume_id: reader_volume(reader, volume_id))
                    if alternative:
                        title += '<br>'+alternative
                        state='按决定仅存档'
                counts[state]+=1
                rows.append(f'<tr><td>{escape(aid)}</td><td>{title}</td><td>{escape(reasons[aid])}</td><td>{state}</td></tr>')
            if rows:
                opened='open' if vid.startswith('医学') else ''
                groups.append(f'<details {opened}><summary>{escape(vid)} · {len(rows)}</summary><table><thead><tr><th>篇目编号</th><th>目录标题 / 阅读链接</th><th>最初搁置原因</th><th>当前状态</th></tr></thead><tbody>{"".join(rows)}</tbody></table></details>')
        require(sum(counts.values())==289 and not f.body_reads,'Incomplete index or unexpected original body read')
    status='；'.join(f'{k} {n}' for k,n in counts.items())
    doc=f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>待审篇目索引</title>
<style>body{{font:1rem/1.6 system-ui,sans-serif;margin:1.5rem auto;max-width:58rem;padding:0 1rem}}details{{margin:.75rem 0}}summary{{font-weight:600;cursor:pointer}}table{{border-collapse:collapse;width:100%}}td,th{{border-bottom:1px solid #8886;padding:.45rem;text-align:left;vertical-align:top}}td:first-child{{white-space:nowrap}}</style></head>
<body><nav><a href="index.html">返回阅读器</a></nav><main><h1>待审篇目索引</h1><p>原始名单 289 篇。{escape(status)}。</p>
<p>已恢复的篇目可点击标题阅读。旧底稿若已按原书篇界全部拆分，不再重复审校。待审标题通常来自旧目录；有原页篇名证据时可采用校正后的题名。只列目录资料，不附原文或扫描。原因是初次整理时的归类，后续复核可改变归类或状态。</p>{"".join(groups)}</main></body></html>'''
    out=reader/'review-index.html'
    with out.open('x',encoding='utf-8') as file:
        file.write(doc)
    print(counts, out)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--reader-dir',required=True,type=Path)
    build(Path.cwd(),p.parse_args().reader_dir)
