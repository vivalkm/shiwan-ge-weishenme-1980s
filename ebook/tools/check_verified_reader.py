"""Validate exact approved reader bundle, original JavaScript data ABI, and scope."""
from pathlib import Path
from contextlib import closing
from repo_paths import physical
import argparse,json,sqlite3,subprocess
from verified_reader_scope import Frozen, article_path, dataset, project, require, resolve, safe_path, sha, trusted_tools
from build_verified_reader import shell_names, resolve_repo, under_work

OUT=None

def loadjs(file,key):
    s=(OUT/'data'/physical(file)).read_text(encoding='utf-8')
    head='window.'+key+'='
    require(s.startswith(head) and s.rstrip().endswith(';'),'Wrong JS ABI: '+file)
    return json.loads(s[len(head):].rstrip().removesuffix(';'))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo',default='.')
    parser.add_argument('--revision',default='HEAD')
    parser.add_argument('--pack',required=True)
    parser.add_argument('--repeat',help='Second verified pack to compare byte-for-byte')
    parser.add_argument('--report',required=True,help='New validator JSON path within an existing ignored directory')
    args=parser.parse_args()
    global OUT
    root=resolve_repo(args.repo); OUT=under_work(root,args.pack)
    report_path=under_work(root,args.report)
    require(not report_path.exists(),'Choose a new validator report path')
    report=json.loads((OUT/'pack-report.json').read_text(encoding='utf-8'))
    tools,_=trusted_tools(root)
    with Frozen(root,args.revision) as g, closing(sqlite3.connect(':memory:')) as d:
        vol_meta,allowed,findings,rejected_meta,positive=dataset(g,tools.CHECKS)
        if rejected_meta:
            try:g.read(article_path(sorted(rejected_meta)[0]))
            except ValueError as error:require('outside the verified metadata gate' in str(error),'Wrong rejection')
            else:raise AssertionError('Excluded body probe unexpectedly succeeded')
        meta=project(g,d,(vol_meta,allowed,findings,rejected_meta,positive))
        COMMIT=g.commit
        d.row_factory=sqlite3.Row
        require(report['commit']==COMMIT and report['tree']==g.tree and report['eligible_source_digest']==meta['eligible_source_digest'],'Approved projection provenance mismatch')
        require(report['excluded_body_blobs_opened']==0 and report['approved_unique_body_blobs_opened']==len(allowed),'Body-read audit mismatch')
        require(d.execute('PRAGMA integrity_check').fetchone()[0]=='ok' and not d.execute('PRAGMA foreign_key_check').fetchall(),'In-memory projection integrity')
        require(report['approved_notes_included']==report['scan_files_included']==0,'Report claims notes/scan inclusion')
        manifest=loadjs('manifest.js','SWHY_MANIFEST')
        catalog=loadjs('catalog.js','SWHY_CATALOG')
        pilot_version=manifest.get('knowledgePilotVersion')
        require(('knowledgePilotVersion' not in manifest or type(pilot_version) is int and pilot_version==1)
                and (pilot_version is not None)==('knowledge_pilot' in report),'Knowledge pilot marker/provenance mismatch')
        if pilot_version is not None:
            from verified_knowledge_pilot import read_pilot
            pilot,pilot_report=read_pilot(g,d)
            require(loadjs('knowledge-pilot.js','SWHY_KNOWLEDGE_PILOT')==pilot and report['knowledge_pilot']==pilot_report,
                    'Knowledge pilot bytes or provenance do not match the approved frozen registry')
        notes_version=manifest.get('modernNotesVersion')
        require(('modernNotesVersion' not in manifest or type(notes_version) is int and notes_version==1)
                and (notes_version is not None)==('modern_notes' in report),'Modern-notes marker/provenance mismatch')
        if notes_version is not None:
            from verified_modern_notes import read_modern_notes
            notes,notes_report=read_modern_notes(g,d)
            require(loadjs('modern-notes.js','SWHY_MODERN_NOTES')==notes and report['modern_notes']==notes_report,
                    'Modern notes bytes or provenance do not match the approved frozen registry')
        cons=loadjs('concepts.js','SWHY_CONCEPTS')
        gallery=loadjs('illus.js','SWHY_ILLUS')
        editorial=loadjs('identity.js','SWHY_EDITORIAL_CASES')
        search=loadjs('search.js','SWHY_SEARCH')
        version=manifest.get('searchFieldsVersion')
        require(version in (None,1),'Unexpected focused-search schema version')
        focused=loadjs('search-fields.js','SWHY_SEARCH_FIELDS') if version is not None else None
        require(cons=={'concepts':[],'subjects':{}},'Unexpected note data')
        vols=d.execute('SELECT * FROM volume ORDER BY ordinal').fetchall()
        stems=[v['stem'] for v in vols]
        require(manifest['commit']==COMMIT and manifest['private'] and manifest['builtIds']==stems==list(catalog)==list(gallery),'Manifest ABI/order')
        require(len(stems)==len(vol_meta) and len(search)==len(allowed) and len(editorial)==meta['editorial_cases'],'Unexpected visibly approved counts')
        require(manifest['verification']=={'verifiedArticles':len(allowed),'totalArticles':len(allowed)+len(rejected_meta),'identityOnly':len(rejected_meta),'notesIncluded':False,'scanFilesIncluded':False},'Incorrect manifest safety flags')
        reject={r[0] for r in d.execute('SELECT id FROM identity WHERE eligible=0')}
        require(reject==rejected_meta and all(c['pdf'] is None and not c['scanFilesIncluded'] for c in catalog.values()),'Missing withheld identity-only metadata or unintended scan URL')
        all_a={};voldata={}; placements=0; bodyblocks=0; pyblocks=0; page_modes=0
        for v in vols:
            vid,stem=v['id'],v['stem']
            vk='SWHY_VOL['+json.dumps(stem,ensure_ascii=False)+']'
            p=loadjs('vols/'+vid+'.js',vk)
            voldata[vid]=p
            ids=d.execute('SELECT id,eligible,ordinal FROM identity WHERE volume_id=? ORDER BY ordinal',(vid,)).fetchall()
            clean=[r[0] for r in ids if r['eligible']]
            h=p['historicalRoutes']
            require(h['byOrdinal']==[None,*[r['id'] for r in ids]] and len(h['byId'])==len(ids),'Lost ordinal identities: '+vid)
            require([a['sourceId'] for a in p['articles']]==clean,'Additional/omitted/falsely compacted article in '+vid)
            require(p['meta']['id']==stem and catalog[stem]['entries']==[[a['title'],a['page']] for a in p['articles']],'Catalogue mismatch')
            require(p['toc']==[[a['n'],a['title'],a['page']] for a in p['articles']],'Dense toc mismatch')
            dense={a['sourceId']:n for n,a in enumerate(p['articles'],1)}
            byhistorical={r['id']:r['ordinal'] for r in ids}
            for i,r in enumerate(ids,1):
                a=r['id']; meta=h['byId'][a]
                expect={'n':dense.get(a),'page':p['articles'][dense[a]-1]['page'] if a in dense else None,
                        'historicalOrdinal':i,'scanAllowed':False}
                require(meta==expect,'Historical route leaked or ordinal changed: '+a)
            for pg in range(1,len(h['byPage'])):
                state,aid=resolve(d,volume=vid,p=pg)
                mode='verified' if state=='page' else ('scan_only' if state=='scan_only' else 'missing')
                require(h['pageMode'][pg]==mode,'Printed page scopes disagree for '+vid+str(pg))
                original=h['byPage'][pg]
                expected_dense=dense[aid]-1 if mode=='verified' else -1
                require(p['pageMap'][pg]==expected_dense,'Legacy pageMap is not dense or exposes excluded content')
                require((original==aid if mode=='verified' else (original is None or (original in reject and mode=='scan_only'))),
                        'Historical page resolves to an unproven destination')
                page_modes+=1
            for i,a in enumerate(p['articles'],1):
                aid=a['sourceId']
                require(aid not in reject and a['n']==i and a['historicalOrdinal']==byhistorical[aid],
                        'Withheld or misrouted dense body')
                require(a['notes']==a['progress']==a['core']==a['cids']==[] and a['verification']['status']=='verified',
                        'Unexpected annotation material')
                approved=g.json(article_path(aid))
                require(a['blocks']==approved['blocks'] and a['author']==approved['author'] and a['title']==approved['title'],
                        'Verified exact title/text/block or credit changed: '+aid)
                require(a['paras']==[b['text'] for b in approved['blocks']], 'Legacy paras mismatch')
                require(len(a['paras'])==len(a['py']), 'Pinyin length misaligned')
                from re import findall
                require(all(len(findall(r'[\u4e00-\u9fff]',x))==len(y.split()) for x,y in zip(a['paras'],a['py'])),
                        'Pinyin not aligned one-to-one in original range')
                bodyblocks+=len(a['blocks']);pyblocks+=len(a['py'])
                expect_context=[{'src':r[0],'caption':r[1] or '','page':r[2] or a['page']} for r in d.execute(
                    "SELECT asset_path,caption,printed_page FROM reader_figure WHERE article_id=? AND kind='context' ORDER BY ordinal",(aid,))]
                require(gallery[stem].get(str(i),[])==expect_context,'Displayed gallery pointer, page or caption changed')
                inline={b['asset'] for b in a['blocks'] if b.get('asset')}
                require(not inline&{x['src'] for x in expect_context},'Duplicate illustrated output path')
                placements+=sum(1 for b in a['blocks'] if b.get('asset'))+len(expect_context)
                all_a[aid]=(stem,a)
        require(set(all_a)==allowed and not reject&set(all_a),'Approved body scope mismatch')
        expected_search=[[s,a['page'],a['title'],''.join(a['paras']),a['n'],aid,a['historicalOrdinal']] for aid,(s,a) in all_a.items()]
        require(search==expected_search,'Search subjects, stable IDs, or dense/historical slots are not compatible')
        if focused is not None:
            expected={}
            for aid,(stem,article) in all_a.items():
                row={}
                byline=d.execute('SELECT author FROM article WHERE id=?',(aid,)).fetchone()[0]
                if byline and byline.strip():row['author']=byline
                for field,kinds in (('caption',('caption','illustration')),('formula',('equation',)),('table',('table',))):
                    texts=[v[0] for v in d.execute(
                        'SELECT text FROM block WHERE article_id=? AND kind IN ('+','.join('?' for _ in kinds)+') ORDER BY ordinal',
                        (aid,*kinds))]
                    if field=='caption':
                        texts.extend(v[0] for v in d.execute(
                            "SELECT caption FROM reader_figure WHERE article_id=? AND kind='context' ORDER BY ordinal",(aid,)))
                    exact=list(dict.fromkeys(t for t in texts if t and t.strip()))
                    if exact:row[field]=exact
                ends=[]
                offset=0
                for (part,) in d.execute('SELECT text FROM block WHERE article_id=? ORDER BY ordinal',(aid,)):
                    if part:
                        offset+=sum(1+(ord(char)>0xffff) for char in part)
                        ends.append(offset)
                if len(ends)>1:row['bodyEnds']=ends[:-1]
                expected[aid]=row
            require(focused==expected and not set(focused)&reject,'Focused search is not exact verified byline/caption/equation/table text')
            counts={kind:sum(kind in row for row in focused.values()) for kind in ('author','caption','formula','table','bodyEnds')}
            require(report['focused_search']=={'version':version,'indexedArticles':len(focused),
                     'fieldsByArticle':counts,'bytes':(OUT/'data/search-fields.js').stat().st_size},
                     'Focused-search build report disagrees with independently compared source')
        pending=0;active=0;stable=0
        for aid,(stem,a) in all_a.items():
            for l in a['links']+a['stableLinkCandidates']:
                target=l['sourceId'];require(target in all_a,'Related link to an excluded/nonexistent body')
                vol,ar=all_a[target]
                require((vol,ar['n'],ar['historicalOrdinal'],ar['title'],ar['page'])==
                        (l['v'],l['n'],l['historicalOrdinal'],l['t'],l['p']),'Resolved link fields inconsistent')
                if l in a['links']:
                    dst=voldata[ar['sourceId'].split(':')[0]]
                    require(l['built'] and dst['pageMap'][l['p']]==l['n']-1,'Original app could open unrelated page')
                    active+=1
                else:
                    require(not l['built'],'Stable-only related candidate unexpectedly executable')
                    stable+=1
            for l in a['pendingLinks']:
                require(l['sourceId'] is None and not l['built'] and l['status']=='pending_editorial' and set(l['candidateIds'])<=all_a.keys(),
                        'Historical merged link got pinned')
                pending+=1
        require(pending==d.execute("SELECT count(*) FROM editorial_case WHERE status='pending_editorial'").fetchone()[0],'Editorial pending count')
        for case in d.execute('SELECT source_id,status FROM editorial_case'):
            require(editorial[case['source_id']]['status']==case['status'],'Editorial split scope')
        require(all(z['sourceId'] is None and z['built'] is False for z in editorial.values()),'Pinned editorial rows')
        assetfiles=set()
        for path,digest,count in d.execute('SELECT path,sha256,byte_count FROM asset'):
            q=OUT/physical(safe_path(path))
            require(q.is_file() and q.stat().st_size==count and sha(q.read_bytes())==digest,'Original art output mismatch '+path)
            assetfiles.add(physical(path))
        abi_js={'data/'+n+'.js' for n in ('manifest','catalog','concepts','illus','search','identity')}
        if focused is not None:abi_js.add('data/search-fields.js')
        if pilot_version is not None:abi_js.add('data/knowledge-pilot.js')
        if notes_version is not None:abi_js.add('data/modern-notes.js')
        abi_js.update('data/vols/'+physical(v['id'])+'.js' for v in vols)
        shell_files=shell_names((OUT/'index.html').read_bytes())
        actual={p.relative_to(OUT).as_posix() for p in OUT.rglob('*') if p.is_file()}
        require(actual==assetfiles|abi_js|{'pack-report.json',*shell_files},'Unexpected files in pack (archive/scan/notes not allowed)')
        require(all(sha((OUT/name).read_bytes())==report['shell_sha256'][name] for name in shell_files),'Shell byte mismatch')
        require(b'scanFilesIncluded' in (OUT/'assets/app.js').read_bytes(),'Shell does not safeguard missing scans')
        route_examples={
          ('动物_1',140):'动物_1:080',('动物_1',145):'动物_1:144',('动物_1',111):'动物_1:142',
          ('化学_1',1):'化学_1:001',('化学_1',2):'化学_1:136',
          ('天文_1',244):'天文_1:110',('天文_1',245):'天文_1:137',('物理_1',1):'物理_1:121'}
        for (vid,p),aid in route_examples.items():
            require(voldata[vid]['historicalRoutes']['byPage'][p]==aid,'Shared or inserted original page choice changed')
        require(voldata['动物_1']['historicalRoutes']['byOrdinal'][82]=='动物_1:143','Shared start article unreachable by historical ordinal')
        require(len(voldata['物理_1']['articles'][0]['paras']) and voldata['物理_1']['articles'][0]['sourceId']=='物理_1:121','Restored opening not first')
    # Parse/run only locally generated JavaScript data declarations, not page or reader UI.
    expr="""const fs=require('fs'), path=require('path'), vm=require('vm');
const root=process.argv[1], w={SWHY_VOL:{}}, c=vm.createContext({window:w});
const demand=(x,m)=>{if(!x)throw Error(m)};
for (const n of ['manifest','catalog','concepts','illus','search','identity'])
 vm.runInContext(fs.readFileSync(path.join(root,'data',n+'.js'),'utf8'),c,{timeout:30000});
if(w.SWHY_MANIFEST.searchFieldsVersion===1){
 vm.runInContext(fs.readFileSync(path.join(root,'data','search-fields.js'),'utf8'),c,{timeout:30000});
 const approved=new Set(w.SWHY_SEARCH.map(r=>r[5]));
 const fields=Object.keys(w.SWHY_SEARCH_FIELDS);
 demand(fields.length===approved.size&&fields.every(id=>approved.has(id)),'Focused metadata must cover exactly the admitted stable IDs');
 const row=w.SWHY_SEARCH.find(r=>r[5]==='动物_1:001');
 const needle='物门”。自然界动';
 const at=row[3].indexOf(needle);
 const ends=w.SWHY_SEARCH_FIELDS[row[5]].bodyEnds;
 demand(at>=0&&ends.some(end=>at<end&&end<at+needle.length),'Known cross-block false match must be split');
}
if(w.SWHY_MANIFEST.knowledgePilotVersion===1){
 const approved=new Set(w.SWHY_SEARCH.map(r=>r[5]));
 vm.runInContext(fs.readFileSync(path.join(root,'data','knowledge-pilot.js'),'utf8'),c,{timeout:30000});
 const pilot=w.SWHY_KNOWLEDGE_PILOT;
 demand(pilot.schemaVersion===1&&pilot.articleTags.every(t=>approved.has(t.articleId))&&
        pilot.edges.every(e=>approved.has(e.sourceId)&&approved.has(e.targetId)),
        'Pilot must target only exact approved stable identities');
}
if(w.SWHY_MANIFEST.modernNotesVersion===1){
 const approved=new Map(w.SWHY_SEARCH.map(r=>[r[5],r[2]]));
 vm.runInContext(fs.readFileSync(path.join(root,'data','modern-notes.js'),'utf8'),c,{timeout:30000});
 const payload=w.SWHY_MODERN_NOTES;
 demand(payload.schemaVersion===1&&payload.notes.every(note=>approved.get(note.articleId)===note.articleTitle),
        'Modern notes must target only exact approved stable identities and original titles');
}
for (const file of fs.readdirSync(path.join(root,'data','vols')).filter(name=>name.endsWith('.js'))) {
 vm.runInContext(fs.readFileSync(path.join(root,'data','vols',file),'utf8'),c,{timeout:30000});
}
for (const id of w.SWHY_MANIFEST.builtIds){
 const v=w.SWHY_VOL[id];
 demand(v.articles.every((a,i)=>a.n===i+1&&v.toc[i][0]===i+1),'Original dense UI contract');
 demand(v.historicalRoutes.byOrdinal.length>=v.articles.length+1,'Historical ordinals');
}
demand(w.SWHY_SEARCH.length===w.SWHY_MANIFEST.verification.verifiedArticles,'Verified search row count');
demand(w.SWHY_SEARCH.every(r=>r.length===7&&w.SWHY_VOL[r[0]].articles[r[4]-1].sourceId===r[5]),'Stable ID search rows');
for (const v of Object.values(w.SWHY_VOL)) for(const a of v.articles) for(const l of a.links)
 demand(w.SWHY_VOL[l.v].articles[w.SWHY_VOL[l.v].pageMap[l.p]].sourceId===l.sourceId,'Original link click ABI');
process.stdout.write('Node verified all reader JavaScript data blocks and clickable contract');"""
    p=subprocess.run(['node','-e',expr,str(OUT)],encoding='utf-8',capture_output=True)
    require(p.returncode==0,p.stderr)
    repeat_files=0
    if args.repeat:
        second=under_work(root,args.repeat)
        files={p.relative_to(OUT).as_posix() for p in OUT.rglob('*') if p.is_file()}
        other={p.relative_to(second).as_posix() for p in second.rglob('*') if p.is_file()}
        require(files==other,'Repeat tree file inventory mismatch')
        require(all(sha((OUT/f).read_bytes())==sha((second/f).read_bytes()) for f in files),'Repeat tree byte mismatch')
        repeat_files=len(files)
    result={'commit':COMMIT,'approved_bodies':len(all_a),'withheld_metadata_only':len(reject),'exact_blocks':bodyblocks,
            'pinyin_aligned_blocks':pyblocks,'figure_placements':placements,'assets_sha256_verified':len(assetfiles),
            'printed_page_cases_checked':page_modes,'active_links':active,'stable_only_candidates':stable,
            'pending_unpinned':pending,'cases_including_withheld_source':len(editorial),
            'exact_search_rows':len(search),'focused_search':report.get('focused_search'),'javascript':p.stdout,'byte_identical_repeat_files':repeat_files,'excluded_blob_probe_refused':True,'tracked_or_live_changes':False,
            'not_run':'Actual browser UI integration handled separately with isolated original-app shell; no PDF scan files or exports in this pack.'}
    if pilot_version is not None:result['knowledge_pilot']=pilot_report
    if notes_version is not None:result['modern_notes']=notes_report
    report_path.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
