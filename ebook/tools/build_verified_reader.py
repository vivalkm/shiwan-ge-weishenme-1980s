"""Build a private, verified-only copy of the original ebook reader."""
from __future__ import annotations
import argparse, collections, hashlib, json, os, re, sqlite3, subprocess, sys
from contextlib import closing
from pathlib import Path
import pinyin_glosses as PG
from repo_paths import APP, logical, physical

from verified_reader_scope import (
    PREFIX, SCHEMA_FILE, Frozen, article_path, dataset, project,
    require, resolve, sha, safe_path, trusted_tools,
)

CJK=re.compile(r'[\u4e00-\u9fff]')
APPDATA='verified-reader-v1'
SHELL_FILES=('index.html','assets/app.css','assets/app.js','assets/reader-routes.js')
SEARCH_HELPER='assets/reader-search.js'
KNOWLEDGE_HELPER='assets/reader-knowledge.js'
BOOKMARKS_HELPER='assets/reader-bookmarks.js'
MODERN_NOTES_HELPER='assets/reader-modern-notes.js'
PINYIN_HELPER='assets/reader-pinyin.js'
SHELF_COVERS=tuple(f'assets/covers/{name}.jpg' for name in (
    'animals_1','animals_2','astronomy_1','chemistry_1','chemistry_2','earth-science_1',
    'mathematics_1','medicine_1','medicine_2','meteorology_1','physics_1','physics_2','plants_1','plants_2',
))
SEARCH_FIELDS_VERSION=1


def shell_names(index):
    # Older selected revisions remain buildable without the optional search UI.
    helpers=tuple(name for name in (SEARCH_HELPER,KNOWLEDGE_HELPER,BOOKMARKS_HELPER,MODERN_NOTES_HELPER,PINYIN_HELPER) if name.encode('ascii') in index)
    covers=SHELF_COVERS if b'id="bookshelf"' in index else ()
    return SHELL_FILES+helpers+covers


def resolve_repo(repo):
    root=Path(repo).resolve(strict=True)
    stated=subprocess.check_output(['git','-C',str(root),'rev-parse','--show-toplevel'],encoding='utf-8').strip()
    require(Path(stated).resolve(strict=True)==root,'--repo must resolve to the repository root')
    return root


def reject_links(root,target):
    require(target.is_relative_to(root),f'Path must remain within the repository: {target}')
    p=root
    for part in target.relative_to(root).parts:
        p=p/part
        require(not p.is_symlink() and not getattr(p,'is_junction',lambda:False)(),
                f'Symbolic link or junction not allowed: {p}')
    require(target.resolve().is_relative_to(root),f'Path escapes repository: {target}')


def under_work(root,raw):
    p=Path(raw)
    require('..' not in p.parts,'Use a direct path, not parent traversal')
    target=p if p.is_absolute() else root/p
    base=root/APP/'.work'
    require(target!=base and target.is_relative_to(base),f'Use a dedicated location under {base}')
    reject_links(root,target)
    return target


def shell_blobs(root,g,shell):
    blobs={}
    ext=under_work(root,shell) if shell is not None else None
    if ext is not None:
        require(ext.is_dir(),'--shell must be an existing verified-original reader shell directory')
    names = list(SHELL_FILES)
    for name in names:
        if ext is None:
            key=logical(f'{APP}/{name}')
            require(key in g.objects, f'Selected revision is missing reader asset {name}')
            raw=g.read(key)
        else:
            p=ext/name
            reject_links(root,p)
            require(p.is_file(),f'Staged shell missing {name}')
            raw=p.read_bytes()
        blobs[name]=raw
        if name=='index.html':
            names.extend(name for name in shell_names(raw) if name not in SHELL_FILES)
    require(b'assets/reader-routes.js' in blobs['index.html'] and
            b'scanFilesIncluded' in blobs['assets/app.js'],
            'Original reader shell lacks the verified-route/scan guards')
    return blobs


def pack_json(a):
    return json.dumps(a,ensure_ascii=False,separators=(',',':'))

def write_js(root,file,name,a):
    p=root/'data'/physical(file)
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text('window.'+name+'='+pack_json(a)+';\n',encoding='utf-8',newline='\n')

def focused_fields(article, approved_gallery):
    """Project original, proven text; no OCR, notes, tags, or normalization."""
    by_kind = {'caption':'caption', 'illustration':'caption',
               'equation':'formula', 'table':'table'}
    out = {}
    author = article['author']
    if author and author.strip():
        out['author'] = author
    values = {'caption': [], 'formula': [], 'table': []}
    for block in article['blocks']:
        field = by_kind.get(block['kind'])
        if field and block['text'].strip():
            values[field].append(block['text'])
    values['caption'].extend(f['caption'] for f in approved_gallery if f['caption'].strip())
    for field, fragments in values.items():
        if fragments:
            out[field] = list(dict.fromkeys(fragments))
    # Offsets use JavaScript UTF-16 code units, not Python Unicode scalars.
    ends=[]
    end=0
    for block in article['blocks']:
        if block['text']:
            end += len(block['text'].encode('utf-16-le')) // 2
            ends.append(end)
    if len(ends)>1:
        out['bodyEnds']=ends[:-1]
    return out


def pinyins(text, article_id=None):
    return PG.syllables(text, pinyin, Style.TONE, article_id)

def warning_pinyins(text):
    syllables=pinyins(text)
    require(len(CJK.findall(text))==len(syllables.split()),'Warning pinyin alignment failed')
    return syllables


def common_characters():
    result=set()
    for x in range(0xB0,0xD8):
        for y in range(0xA1,0xFF):
            try:result.add(bytes((x,y)).decode('gb2312'))
            except UnicodeDecodeError:pass
    return result

def historical_maps(d,vid,volume_rows,full_set):
    byord=[None]+[r['id'] for r in full_set]
    require({r['id'] for r in volume_rows} <= {r['id'] for r in full_set} and
            {r['id'] for r in full_set if r['eligible']} <= {r['id'] for r in volume_rows},'Incomplete readable rows')
    dense={r['id']:i for i,r in enumerate(volume_rows,1)}
    approved={r['id']:r for r in volume_rows}
    byid={}
    for r in full_set:
        aid=r['id']
        byid[aid]={'n':dense.get(aid),'page':approved[aid]['start_page'] if aid in approved else None,
                   'historicalOrdinal':r['ordinal'],'scanAllowed':False}
    # Complete coverage keeps identity/page fallbacks separate from any body inclusion.
    withheld=collections.defaultdict(set)
    for p,aid in d.execute('''SELECT sf.candidate_printed,si.article_id
        FROM scan_folio sf JOIN scan_identity si USING(volume_id,pdf_page)
        JOIN identity i ON i.id=si.article_id
        WHERE sf.volume_id=? AND i.eligible=0 AND sf.candidate_printed>0''',(vid,)):
        withheld[p].add(aid)
    return dense,byid,byord,withheld

def build(root,revision,output,shell=None,knowledge_pilot=False,modern_notes=None,editorial_excerpt=None):
    root=resolve_repo(root)
    out=under_work(root,output)
    require(out.parent.is_dir(),'Create the dedicated ignored output parent first')
    ignored=subprocess.run(['git','-C',str(root),'check-ignore','--quiet','--',out.relative_to(root).as_posix()])
    require(ignored.returncode==0,'Verified reader output must be Git-ignored')
    work=out.with_name('.'+out.name+'.building')
    reject_links(root,work)
    require(not os.path.lexists(out) and not os.path.lexists(work),'Output or temporary output already exists; choose a new path')
    sys.path.insert(0,str(root/APP/'.work/vendor'))
    global Style,pinyin
    from pypinyin import Style,pinyin,__version__ as pinyin_version
    with Frozen(root,revision) as g, closing(sqlite3.connect(':memory:')) as d:
        shell_files=shell_blobs(root,g,shell)
        pin=g.read(PREFIX+'requirements-publish.txt').decode('utf-8-sig')
        require(re.search(r'(?m)^pypinyin=='+re.escape(pinyin_version)+r'\s*$',pin),
                'Install the selected revision’s pinned pypinyin dependency before building')
        tools,_=trusted_tools(root)
        volume_metadata=dataset(g,tools.CHECKS)
        volumes,allowed,_,excluded,_=volume_metadata
        meta=project(g,d,volume_metadata)
        COMMIT=g.commit
        d.row_factory=sqlite3.Row
        require(d.execute('PRAGMA integrity_check').fetchone()[0]=='ok','Invalid Stage 1 SQLite output')
        require(not d.execute('PRAGMA foreign_key_check').fetchall(),'Stage 1 has unexpected invalid foreign keys')
        verified={r[0] for r in d.execute('SELECT id FROM article')}
        rejected={r[0] for r in d.execute('SELECT id FROM identity WHERE eligible=0')}
        counts=(len(volumes),d.execute('SELECT count(*) FROM identity').fetchone()[0],len(verified),len(rejected))
        require(counts==(len(volumes),len(allowed)+len(excluded),len(allowed),len(excluded)) and verified==allowed and rejected==excluded,'Effective projection did not preserve the manifest partitions')
        require(not d.execute('''SELECT 1 FROM identity i LEFT JOIN article a ON a.id=i.id
            LEFT JOIN block b ON b.article_id=i.id LEFT JOIN figure f ON f.article_id=i.id
            LEFT JOIN article_evidence e ON e.article_id=i.id WHERE i.eligible=0
            AND (a.id IS NOT NULL OR b.article_id IS NOT NULL OR f.article_id IS NOT NULL OR e.article_id IS NOT NULL)''').fetchone(),
            'Excluded identity unexpectedly has content')
        pilot=None
        if knowledge_pilot:
            from verified_knowledge_pilot import read_pilot
            pilot,pilot_report=read_pilot(g,d)
        from verified_modern_notes import REGISTRY as NOTES_REGISTRY, read_note_registries
        require(modern_notes is not True or NOTES_REGISTRY in g.objects,'Selected revision has no committed modern notes registry')
        notes,notes_report,context_notes,context_report=read_note_registries(g,d,include_modern=modern_notes is not False)
        source_errata={}; source_errata_report=None
        if modern_notes is not False and PREFIX+'knowledge/source-errata.json' in g.objects:
            from verified_source_errata import read_source_errata
            source_errata,source_errata_report=read_source_errata(g,d,notes)
        excerpts={}; excerpt_report=None
        if editorial_excerpt is True or (editorial_excerpt is None and PREFIX+'knowledge/editorial-excerpts.json' in g.objects):
            from verified_editorial_excerpt import PROFILES as excerpt_profiles, read_excerpt
            excerpts,excerpt_report=read_excerpt(g,d)
        require(set(excerpts) <= excluded, 'Edited entries cannot replace a verified original')
        visible=allowed | set(excerpts)
        work.mkdir()
        vdata={}; catalog={}; locations={}; ordered=[]; by_id={}
        volumes_meta=[]
        for vol in volumes:
            vid=vol['id'];srcvol=vol['legacy_volume']; vmeta={k:srcvol['meta'][k] for k in ('id','name','subject','part')}; stem=vmeta['id']
            full_set=d.execute('SELECT id,ordinal,eligible FROM identity WHERE volume_id=? ORDER BY ordinal',(vid,)).fetchall()
            require([r['id'] for r in full_set]==vol['article_ids'],'Full historical manifest order lost: '+vid)
            volume_rows=d.execute('''SELECT a.*,i.ordinal FROM article a JOIN identity i ON i.id=a.id WHERE i.volume_id=?
                                     ORDER BY i.ordinal''',(vid,)).fetchall()
            edited_starts={}
            for r in full_set:
                aid=r['id']
                if aid not in excerpts:
                    continue
                e=excerpts[aid]
                start,last=e['printedPages'][0],e['printedPages'][-1]
                require(start not in edited_starts,'Edited article start conflict')
                edited_starts[start]=aid
                volume_rows.append(dict(id=aid,ordinal=r['ordinal'],start_page=start,last_page=last,
                    legacy_end_exclusive=last+1,title=e['title'],author=e['author']))
            volume_rows.sort(key=lambda r:r['ordinal'])
            dense, h_id, h_ord, withheld=historical_maps(d,vid,volume_rows,full_set)
            maximum=max(srcvol['maxPage'],max(v['last_page'] for v in volume_rows),max(withheld,default=0))
            page_map=[-1]; h_page=[None]; h_mode=[None]
            for page in range(1,maximum+1):
                state,aid=resolve(d,volume=vid,p=page)
                if page in edited_starts and state!='page':
                    state,aid='page',edited_starts[page]
                mode='verified' if state=='page' else ('scan_only' if state=='scan_only' else 'missing')
                n=(dense[aid]-1) if mode=='verified' else -1
                # Catalogue identity is exposed only when a single withheld candidate exists.
                page_map.append(n);h_mode.append(mode)
                h_page.append(aid if mode=='verified' else (next(iter(withheld[page])) if mode=='scan_only' and len(withheld[page])==1 else None))
            vdata[vid]={'meta':vmeta,'offset':srcvol['offset'],'maxPage':maximum,
                        'toc':[[dense[x['id']],x['title'],x['start_page']] for x in volume_rows],
                        'pageMap':page_map,
                        'historicalRoutes':{'byOrdinal':h_ord,'byId':h_id,'byPage':h_page,'pageMode':h_mode},
                        'articles':[]}
            catalog[stem]={'name':vmeta['name'],'subject':vmeta['subject'],'pdf':None,'offset':srcvol['offset'],
                           'entries':[[x['title'],x['start_page']] for x in volume_rows],'scanFilesIncluded':False}
            volumes_meta.append(vmeta)
            for row in volume_rows:
                aid=row['id']
                require(aid in visible,'Attempted read of excluded article')
                locations[aid]=(vid,stem,dense[aid],row['ordinal'],row['start_page'])
                ordered.append((aid,row))
        rare_set=common_characters()
        gallery={s:{} for s in catalog}
        search=[]
        search_fields={}
        original_asset_paths={r['path']:(r['object_id'],r['sha256'],r['byte_count']) for r in d.execute('SELECT * FROM asset')}
        emitted_assets={}
        def copy_asset(path):
            require(safe_path(path).startswith('assets/') and path in original_asset_paths,'Unapproved reader asset pointer')
            if path in emitted_assets:return
            oid,digest,size=original_asset_paths[path]
            require(g.objects[PREFIX+path]==oid,'Frozen art blob differs from Stage 1')
            raw=g.read(PREFIX+path)
            require(len(raw)==size and sha(raw)==digest,'Approved asset bytes differ')
            p=work/physical(path);p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw)
            emitted_assets[path]=digest
        editorial={}
        for r in d.execute('SELECT * FROM editorial_case ORDER BY source_id'):
            alts=[x[0] for x in d.execute('SELECT candidate_id FROM editorial_case_candidate WHERE source_id=? ORDER BY preference_order',(r['source_id'],))]
            editorial[r['source_id']]={'v':r['legacy_target_stem'],'p':r['legacy_target_printed'],'status':r['status'],
                                      'candidateIds':alts,'sourceId':None,'built':False}
        for aid,row in ordered:
            vid,stem,n,historical,p=locations[aid]
            if aid in excerpts:
                e=excerpts[aid]
                annotation=e['note']
                warning=annotation['safety']['warning']
                blocks=[]
                for i,b in enumerate(e['blocks'],1):
                    kind=b['kind']
                    item=dict(id='excerpt-'+str(i),kind=kind if kind!='original' else 'paragraph',
                              format='plain',text=b['text'],
                              pdf_pages=list(range(b['pdfPage'], b.get('pdfEndPage', b['pdfPage']) + 1)))
                    if 'notice' in b:
                        item['notice']=b['notice']
                        item['noticePy']=warning_pinyins(b['notice'])
                    if 'asset' in b:
                        item['asset']=b['asset']
                        dst=work/physical(b['asset'])
                        dst.parent.mkdir(parents=True,exist_ok=True)
                        dst.write_bytes(g.read(PREFIX+b['asset']))
                    blocks.append(item)
                parts=[b['text'] for b in blocks]
                # Quotes requiring warnings cannot be separated into a bare search snippet.
                original=''.join(b['text'] for b in e['blocks'] if b['kind']=='original')
                rowout={'n':n,'historicalOrdinal':historical,'legacyArticleN':int(aid.split(':',1)[1]),
                        'sourceId':aid,'page':p,'last':row['last_page'],'end':row['legacy_end_exclusive'],
                        'title':row['title'],'author':row['author'],'blocks':blocks,'paras':parts,
                        'py':[pinyins(t) for t in parts],'chars':sum(map(len,parts)),'summary':'',
                        'core':[],'cids':[],'progress':[],'notes':[],'easy':False,'rare':[],'ratio':0,
                        'links':[],'stableLinkCandidates':[],'pendingLinks':[],
                        'verification':{'status':'editorial_excerpt'},
                        'editorialModernNote':{'warning':warning,'warningPy':warning_pinyins(warning),
                                               'text':annotation['text'],'sources':[
                                                   {'label':s['title'],'url':s['url']} for s in annotation['sources']]}}
                if e.get('modernNotePlacement') == 'progress':
                    note = rowout['editorialModernNote']
                    science = excerpt_profiles[aid][-1]
                    note['placement'] = 'progress'
                    note['sources'] = [dict(s, role='science' if s['url'] == science else 'safety')
                                       for s in note['sources']]
                by_id[aid]=rowout
                vdata[vid]['articles'].append(rowout)
                search.append([stem,p,rowout['title'],original,n,aid,historical])
                # Use the same block-aware index, but keep editorial callouts and omissions out of it.
                search_fields[aid]=focused_fields({'author':row['author'],'blocks':[
                    b for b,source in zip(blocks,e['blocks']) if source['kind']=='original']},[])
                continue
            require(aid not in excluded,'Attempted open of a held article')
            raw=g.read(article_path(aid))
            require(sha(raw)==row['source_sha256'],'Frozen approved article differs from tested Stage 1 data')
            canon=json.loads(raw)
            blocks=canon['blocks']
            parts=[b['text'] for b in blocks]
            require([(b['id'],b['kind'],b['text']) for b in blocks]==[tuple(b) for b in d.execute(
                    'SELECT id,kind,text FROM block WHERE article_id=? ORDER BY ordinal',(aid,))],'Block identity/text mismatch')
            require(canon['title']==row['title'] and canon['author']==row['author'],'Title/byline mismatch')
            for b in blocks:
                if b.get('asset'):copy_asset(b['asset'])
            imgs=[]
            for f in d.execute("SELECT asset_path,caption,printed_page FROM reader_figure WHERE article_id=? AND kind='context' ORDER BY ordinal",(aid,)):
                copy_asset(f['asset_path'])
                imgs.append({'src':f['asset_path'],'caption':f['caption'] or '', 'page':f['printed_page'] or p})
            if imgs:gallery[stem][str(n)]=imgs
            correction=context_notes.get(aid)
            affected=set(correction.get('affectedBlocks',())) if correction else set()
            protected=set()
            if correction:
                protected.update(correction.get('protectedBlocks',()))
                if not correction.get('indexAffectedBlocks'):
                    protected.update(affected)
            searchable=[b for b in blocks if b['id'] not in protected]
            focused=focused_fields(dict(canon,blocks=searchable),imgs)
            search_fields[aid]=focused
            sy=[pinyins(b['text'], aid if b['kind'] == 'paragraph' else None) for b in blocks]
            require(all(len(CJK.findall(t))==len(z.split()) for t,z in zip(parts,sy)),'Original render pinyin alignment failed: '+aid)
            body=''.join(b['text'] for b in searchable if b['kind']!='illustration')
            first=re.split(r'[。！？]',body,maxsplit=1)[0]
            summary=first[:76]+('…' if len(first)>76 else '。') if first else ''
            uncommon=collections.Counter(ch for ch in CJK.findall(body[:1500]) if ch not in rare_set)
            ratio=sum(uncommon.values())/max(1,len(CJK.findall(body[:1500])))
            active=[]; stable_only=[]
            links_input=canon.get('publication',{}).get('links',[])
            for link in d.execute("SELECT * FROM link_suggestion WHERE source_id=? AND status='unique_title' ORDER BY ordinal",(aid,)):
                targ=link['destination_id']
                require(targ in locations,'Manifest cannot resolve a verified suggestion')
                tv,tstem,tn,th,tp=locations[targ]
                inp=links_input[link['ordinal']-1]
                # No retitled or held suggestions are promoted. Companion routes this exact ID, whereas
                # the unchanged classic UI receives only links that also work via the original page.
                target={'v':tstem,'p':tp,'t':by_id[targ]['title'] if targ in by_id else d.execute('SELECT title FROM article WHERE id=?',(targ,)).fetchone()[0],
                        'c':inp.get('c') or '', 'sourceId':targ,'historicalOrdinal':th,'n':tn,'status':'unique_title'}
                hp=vdata[tv]['historicalRoutes']['byPage']
                works=tp<len(hp) and hp[tp]==targ and vdata[tv]['historicalRoutes']['pageMode'][tp]=='verified'
                target['built']=works
                if works: active.append(target)
                else:stable_only.append(target)
            rowout={'n':n,'historicalOrdinal':historical,'legacyArticleN':int(aid.split(':',1)[1]),'sourceId':aid,
                  'page':p,'last':row['last_page'],'end':row['legacy_end_exclusive'],'title':row['title'],'author':row['author'],
                  'blocks':blocks,'paras':parts,'py':sy,'chars':sum(map(len,parts)),'summary':summary,
                  'core':[],'cids':[],'progress':[],'notes':[],'easy':ratio<=0.03,
                  'rare':[ch for ch,qty in uncommon.most_common(8)],'ratio':round(ratio,4),
                  'links':active,'stableLinkCandidates':stable_only,'pendingLinks':[editorial[aid]] if aid in editorial else [],
                  'verification':{'status':'verified','record_ids':[x[0] for x in d.execute(
                      'SELECT record_id FROM article_evidence WHERE article_id=? ORDER BY ordinal',(aid,))],
                      'inferred_folios':json.loads(row['inferred_folios_json']),'issues':[]}}
            if correction:
                note={k:correction[k] for k in ('text','sources')}
                if affected:
                    warning=correction['warning']
                    warning_py=warning_pinyins(warning)
                    note.update(warning=warning,warningPy=warning_py)
                    rowout['blocks']=[dict(b,notice=warning,noticePy=warning_py)
                                      if b['id'] in affected else b for b in blocks]
                rowout['editorialModernNote']=note
            if aid in source_errata:
                rowout['sourceErrata']=source_errata[aid]
            by_id[aid]=rowout
            vdata[vid]['articles'].append(rowout)
            search.append([stem,p,rowout['title'],''.join(b['text'] for b in searchable),n,aid,historical])
        require(set(emitted_assets)==set(original_asset_paths),'Approved figure inventory did not match emitted files')
        require(len(search)==len(by_id)==len(visible) and set(by_id)==visible,'Generated search and article identity drift')
        h=hashlib.sha256()
        h.update(APPDATA.encode())
        h.update(COMMIT.encode())
        h.update(sha(Path(__file__).read_bytes()).encode())
        h.update(sha(Path(PG.__file__).read_bytes()).encode())
        h.update(meta['eligible_source_digest'].encode())
        for vid in vdata:
            write_js(work,'vols/'+vid+'.js','SWHY_VOL['+json.dumps(vdata[vid]['meta']['id'],ensure_ascii=False)+']',vdata[vid])
        write_js(work,'catalog.js','SWHY_CATALOG',catalog)
        write_js(work,'concepts.js','SWHY_CONCEPTS',{'concepts':[],'subjects':{}})
        write_js(work,'illus.js','SWHY_ILLUS',gallery)
        write_js(work,'search.js','SWHY_SEARCH',search)
        require(set(search_fields)==set(by_id), 'Unapproved focused search metadata')
        write_js(work,'search-fields.js','SWHY_SEARCH_FIELDS',search_fields)
        fields_report={'version':SEARCH_FIELDS_VERSION,'indexedArticles':len(search_fields),
                       'fieldsByArticle':{kind:sum(kind in row for row in search_fields.values())
                                          for kind in ('author','caption','formula','table','bodyEnds')},
                       'bytes':(work/'data/search-fields.js').stat().st_size}
        write_js(work,'identity.js','SWHY_EDITORIAL_CASES',editorial)
        for name,raw in shell_files.items():
            hp=work/name
            hp.parent.mkdir(parents=True,exist_ok=True)
            hp.write_bytes(raw)
            h.update(name.encode('utf-8'))
            h.update(raw)
        for file in (Path(__file__),Path(__file__).with_name('verified_reader_scope.py'),SCHEMA_FILE):
            h.update(file.read_bytes())
        if excerpt_report is not None:
            h.update(bytes.fromhex(excerpt_report['registry_sha256']))
        if context_report is not None:
            h.update(bytes.fromhex(context_report['registry_sha256']))
        if source_errata_report is not None:
            h.update(b'source-errata-v1')
            h.update(bytes.fromhex(source_errata_report['registry_sha256']))
            h.update(Path(__file__).with_name('verified_source_errata.py').read_bytes())
        h.update(pinyin_version.encode('ascii'))
        manifest={'stamp':h.hexdigest()[:16],'sourceFingerprint':h.hexdigest(),'sourceMode':APPDATA,
                  'volumes':volumes_meta,'built':list(c['name'] for c in catalog.values()),'builtIds':list(catalog),
                  'stats':{'volumes':len(volumes),'builtVolumes':len(volumes),'catalogTitles':len(visible),'digitizedArticles':len(visible),
                           'digitizedPages':sum(len(v['pageMap'])-1 for v in vdata.values()),'concepts':0},
                  'verification':{'verifiedArticles':len(allowed),'totalArticles':len(allowed)+len(excluded),'identityOnly':len(excluded-set(excerpts)),'renderedArticles':len(visible),
                                  'notesIncluded':False,'scanFilesIncluded':False},
                  'commit':COMMIT,'private':True,'searchFieldsVersion':SEARCH_FIELDS_VERSION}
        if pilot is not None:
            manifest['knowledgePilotVersion']=pilot['schemaVersion']
            h.update(b'knowledge-pilot-v1')
            h.update(bytes.fromhex(pilot_report['registry_sha256']))
            h.update(Path(__file__).with_name('verified_knowledge_pilot.py').read_bytes())
            manifest.update(stamp=h.hexdigest()[:16],sourceFingerprint=h.hexdigest())
            write_js(work,'knowledge-pilot.js','SWHY_KNOWLEDGE_PILOT',pilot)
        if context_notes:
            manifest['contextNoteArticleIds']=sorted(aid for aid,note in context_notes.items() if 'warning' in note)
        if notes is not None:
            manifest['modernNotesVersion']=notes['schemaVersion']
            h.update(b'modern-notes-v1')
            h.update(bytes.fromhex(notes_report['registry_sha256']))
            h.update(Path(__file__).with_name('verified_modern_notes.py').read_bytes())
            manifest.update(stamp=h.hexdigest()[:16],sourceFingerprint=h.hexdigest())
            write_js(work,'modern-notes.js','SWHY_MODERN_NOTES',notes)
        write_js(work,'manifest.js','SWHY_MANIFEST',manifest)
        require(g.body_reads=={article_path(aid) for aid in allowed},'Read-body audit differs from verified metadata gate')
        report={'commit':COMMIT,'tree':g.tree,'eligible_source_digest':meta['eligible_source_digest'],'mode':APPDATA,'counts':dict(
                volumes=len(volumes),identity=len(allowed)+len(excluded),verified=len(allowed),excluded=len(excluded-set(excerpts)),editorial=len(excerpts),search=len(search),figures=len(emitted_assets)),
                'approved_unique_body_blobs_opened':len(g.body_reads),'excluded_body_blobs_opened':0,
                'pinyin_version':pinyin_version,'shell_source':'selected Git revision' if shell is None else 'explicit isolated original-reader shell',
                'shell_sha256':{path:sha(raw) for path,raw in shell_files.items()},
                'focused_search':fields_report,
                'approved_notes_included':0,'scan_files_included':0,
                'active_links':sum(len(a['links']) for a in by_id.values()),
                'stable_only_candidates':sum(len(a['stableLinkCandidates']) for a in by_id.values()),
                'pending_editorial_links':sum(len(a['pendingLinks']) for a in by_id.values()),'editorial_cases_metadata':len(editorial),
                'historical_page_modes':dict(collections.Counter(mode for v in vdata.values() for mode in v['historicalRoutes']['pageMode'][1:])),
                'guards':['approved immutable article and figure blobs only','no notes/modern annotation','no full PDF or archive/export files; only allow-listed original-reader shell'],
                'role':'Private standalone copy of the verified-only original reader'}
        if pilot is not None:
            report['knowledge_pilot']=pilot_report
        if notes is not None:
            report['modern_notes']=notes_report
            report['guards'][1]='no legacy annotations; modern notes use a separate file'
        if source_errata_report is not None:
            report['source_errata']=source_errata_report
            report['guards'][1]='legacy annotations excluded; approved modern notes and pinned original errata are separate'
        if context_report is not None:
            report['contextual_safety_notes']=context_report
        if excerpt_report is not None:
            report['editorial_excerpt']=excerpt_report
            report['guards'].append('edited readings on ordinary routes; no held source body or scan')
        (work/'pack-report.json').write_text(pack_json(report)+'\n',encoding='utf-8',newline='\n')
    require(not os.path.lexists(out),'Output became occupied during build')
    work.rename(out)
    print(json.dumps(report,ensure_ascii=False,indent=2))

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--repo',default='.',help='Repository root (default: current directory)')
    ap.add_argument('--revision',default='HEAD',help='Committed source revision (default: HEAD)')
    ap.add_argument('--output',required=True,help='New isolated path under ebook/.work')
    ap.add_argument('--shell',help='Optional existing isolated original-reader shell under ebook/.work')
    ap.add_argument('--knowledge-pilot',action='store_true',
                    help='Include vetted text-only topic metadata from the selected commit (off by default)')
    ap.add_argument('--modern-notes',dest='modern_notes',action='store_true',
                    help='Include separately labeled modern notes (included by default)')
    ap.add_argument('--no-modern-notes',dest='modern_notes',action='store_false',
                    help='Build without modern notes, e.g. for archive-only comparison')
    ap.set_defaults(modern_notes=None)
    ap.add_argument('--editorial-excerpt',action='store_true',default=None,
                    help='Include reviewed edited articles in their normal reading routes (default when registry exists)')
    args=ap.parse_args()
    try:
        build(args.repo,args.revision,args.output,args.shell,args.knowledge_pilot,args.modern_notes,args.editorial_excerpt)
    except (OSError,ValueError,KeyError,subprocess.CalledProcessError) as err:
        ap.exit(1,f'Build refused: {err}\n')


if __name__=='__main__':
    main()
