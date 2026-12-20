"""Immutable verified-only preflight and reader identity projection."""
from __future__ import annotations
import collections, csv, hashlib, io, json, re, sqlite3, subprocess, sys, unicodedata
from datetime import datetime
from xml.etree import ElementTree
from pathlib import Path, PurePosixPath
from repo_paths import APP, logical

SCHEMA_FILE = Path(__file__).with_name('verified_reader_schema.sql')
PREFIX = '电子版/'
CHEM = {'动物_2:106','化学_2:028','医学_1:087','物理_1:115','物理_1:116','物理_2:123','物理_2:124'}
ASTRO = '动物_2:128'

def require(ok, message):
    if not ok:
        raise ValueError(message)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def jdump(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'))

def safe_path(path):
    p=PurePosixPath(path)
    require(bool(path) and not p.is_absolute() and not {'..','.'}&set(p.parts) and '\\' not in path
            and ':' not in path and p.as_posix()==path,f'Invalid relative pointer: {path!r}')
    return path

def article_path(aid):
    m=re.fullmatch(r'([^:/]+):([0-9]{3})',aid)
    require(m is not None,f'Invalid stable ID: {aid!r}')
    return f'{PREFIX}source/articles/{m[1]}/{m[2]}.json'

class Frozen:
    def __init__(self, root, revision):
        self.root = root
        self.revision = revision
        self._permitted_bodies = frozenset()
        self.body_reads = set()

    def __enter__(self):
        args=['git','-C',str(self.root)]
        self.commit=subprocess.check_output(args+['rev-parse','--verify','--end-of-options',self.revision+'^{commit}']).decode('ascii').strip()
        require(re.fullmatch(r'[0-9a-f]{40,64}',self.commit),'Git did not resolve an immutable commit')
        self.tree=subprocess.check_output(args+['rev-parse',self.commit+'^{tree}']).decode('ascii').strip()
        entries=subprocess.check_output(args+['ls-tree','-rz','--full-tree',self.commit]).split(b'\0')
        self.objects={}
        for entry in filter(None,entries):
            header,path=entry.split(b'\t',1)
            mode,kind,oid=header.decode('ascii').split()
            if kind=='blob' and mode in ('100644','100755'):
                self.objects[logical(path.decode('utf-8'))]=oid
        self.child=subprocess.Popen(args+['cat-file','--batch'],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
        return self
    def __exit__(self,*exc):
        self.child.stdin.close()
        self.child.stdout.close()
        self.child.wait()
    def admit_bodies(self, ids):
        require(not self.body_reads and not self._permitted_bodies,'Cannot revise the body gate after it is initialized')
        self._permitted_bodies=frozenset(article_path(aid) for aid in ids)

    def read(self,path):
        if path.startswith(PREFIX+'source/articles/'):
            require(path in self._permitted_bodies,'Attempt to read a body outside the verified metadata gate')
            self.body_reads.add(path)
        oid=self.objects[safe_path(path)]
        self.child.stdin.write(oid.encode('ascii')+b'\n')
        self.child.stdin.flush()
        line=self.child.stdout.readline().decode('ascii').rstrip().split()
        require(len(line)==3 and line[0]==oid and line[1]=='blob',f'Invalid Git response for {path}')
        size=int(line[2])
        buf=self.child.stdout.read(size)
        require(len(buf)==size and self.child.stdout.read(1)==b'\n',f'Truncated Git blob {path}')
        return buf
    def json(self,path):
        return json.loads(self.read(path))
    def names(self,prefix):
        return sorted(p for p in self.objects if p.startswith(prefix) and p.endswith('.json'))

def trusted_tools(root):
    # Run the checkout tools trusted by the operator, never Python read from
    # an arbitrary selected revision. That revision supplies immutable data.
    tools = str(root / APP / 'tools')
    if tools not in sys.path:
        sys.path.insert(0, tools)
    import review
    import import_source
    return review, import_source

def same_title(a,b):
    # Never fuzzy match, fold punctuation, or translate names.
    return isinstance(a,str) and unicodedata.normalize('NFC',a)==unicodedata.normalize('NFC',b)

def classify(source,target,printed,title,starts,pages,visible,stems):
    vol=stems.get(target)
    here=tuple(starts.get((vol,printed),())) if vol else ()
    def pin(ids):return tuple((x,'historical editorial scope') for x in ids if x in visible)
    if source in CHEM and vol=='化学_1' and printed==2:
        return ('pending_editorial',None,'Historical merged Chemistry I entry; reassess both destinations and whether either is useful',
                pin(('化学_1:001','化学_1:136')))
    if source==ASTRO and vol=='天文_1' and printed==245:
        return ('pending_editorial',None,'Original link named the earlier combined Astronomy title; both current IDs require editorial review',
                pin(('天文_1:110','天文_1:137')))
    if vol is None:return ('missing_volume',None,'Original volume key is absent from the frozen manifests',())
    if not here:
        if pages.get((vol,printed)):
            return ('outside_scope',None,'A folio is known, but no verified article begins on the supplied page',())
        return ('missing_page',None,'No exact verified start or scan-catalogue entry for the legacy page',())
    candidates=tuple((x,'exact printed start in manifest order') for x in here)
    matches=[x for x in here if same_title(title,visible[x])]
    if len(matches)==1:return ('unique_title',matches[0],'Unique exact title at the original printed start; not editorial endorsement',candidates)
    if len(here)>1:return ('ambiguous',None,'The shared start is not uniquely resolved by exact title',candidates)
    return ('title_mismatch',None,'Unique page alone cannot resolve the original title or intended topic',candidates)

def resolve(db,*,id=None,volume=None,n=None,p=None):
    """Exact stable ID > legacy display ordinal > page/folio; never guess a held ID."""
    if id is not None:
        row=db.execute('SELECT id,eligible FROM identity WHERE id=?',(id,)).fetchone()
        return ('missing_id',None) if row is None else (('id',row['id']) if row['eligible'] else ('outside_scope',None))
    if volume is None:return ('missing_volume',None)
    v=db.execute('SELECT id FROM volume WHERE id=? OR stem=?',(volume,volume)).fetchone()
    if v is None:return ('missing_volume',None)
    v=v['id']
    if n is not None:
        if type(n) is not int or n<1:return ('missing_ordinal',None)
        row=db.execute('SELECT id,eligible FROM identity WHERE volume_id=? AND ordinal=?',(v,n)).fetchone()
        return ('missing_ordinal',None) if row is None else (('ordinal',row['id']) if row['eligible'] else ('outside_scope',None))
    if type(p) is not int or p<1:return ('missing_page',None)
    folio=db.execute('''SELECT sf.pdf_page, si.article_id, i.eligible
        FROM scan_folio sf LEFT JOIN scan_identity si ON sf.volume_id=si.volume_id AND sf.pdf_page=si.pdf_page
        LEFT JOIN identity i ON si.article_id=i.id WHERE sf.volume_id=? AND sf.candidate_printed=?''',(v,p)).fetchall()
    exact=db.execute('''SELECT a.id FROM article a JOIN identity i ON i.id=a.id WHERE i.volume_id=? AND a.start_page=?
        ORDER BY i.ordinal LIMIT 1''',(v,p)).fetchone()
    if exact is not None and not any(row['eligible']==0 for row in folio):
        return ('page',exact['id'])
    if any(row['eligible']==0 for row in folio):
        return ('scan_only',None)
    found=db.execute('''SELECT a.id FROM article a JOIN identity i ON i.id=a.id WHERE i.volume_id=?
        AND a.start_page<=? AND a.last_page>=? ORDER BY a.start_page DESC,i.ordinal DESC LIMIT 1''',(v,p,p)).fetchone()
    if found is not None:return ('page',found['id'])
    return ('scan_only',None) if folio else ('missing_page',None)

def complete_record(record, checks):
    if (record.get('kind') != 'article_transcription' or record.get('result') != 'verified'
            or record.get('unresolved') != [] or set(record.get('checks') or {}) != set(checks)
            or not all(v is True for v in record.get('checks',{}).values())
            or not str(record.get('reviewer') or '').strip() or not str(record.get('method') or '').strip()):
        return False
    when = datetime.fromisoformat(record.get('reviewed_at') or '') if record.get('reviewed_at') else None
    return bool(when and when.tzinfo and record.get('pdf_pages') and record.get('evidence'))


def dataset(g, checks, *, public_article_ids=None):
    """Admit metadata-qualified bodies; an optional explicit public list narrows only this gate."""
    requested=None
    if public_article_ids is not None:
        require(isinstance(public_article_ids,(list,tuple)) and bool(public_article_ids),
                'Public article IDs must be a nonempty list or tuple')
        require(all(isinstance(aid,str) and re.fullmatch(r'[\w]+:[0-9]{3}',aid) for aid in public_article_ids),
                'Public article IDs must be exact stable ID strings')
        counts=collections.Counter(public_article_ids)
        repeated=sorted(aid for aid,n in counts.items() if n>1)
        require(not repeated,'Duplicate public article IDs: '+', '.join(repeated))
        requested=set(counts)
    conf=g.json(PREFIX+'tools/pipeline.json')['volumes']
    volumes=[g.json(f'{PREFIX}source/volumes/{vid}.json') for vid in conf]
    require(bool(volumes) and [v['id'] for v in volumes]==conf
            and len(set(conf))==len(conf),'Invalid volume order or identities')
    ids=[aid for v in volumes for aid in v['article_ids']]
    require(bool(ids) and len(ids)==len(set(ids)) and all(a.split(':',1)[0]==v['id'] for v in volumes for a in v['article_ids']),
            'Unknown or repeated manifest identity')
    idset=set(ids)
    csv_data=g.read('docs/migration/c7-unresolved-articles.csv').decode('utf-8-sig')
    rows=csv.DictReader(io.StringIO(csv_data))
    require({'stable_article_id','status'} <= set(rows.fieldnames or []),'Missing historical disposition metadata')
    prior={row['stable_article_id'] for row in rows if row['status']=='earlier batch exception'}
    require(prior<=idset,'Unknown earlier-batch exception identity')
    open_findings={}
    blocked=set()
    for p in g.names(PREFIX+'review/findings/'):
        item=g.json(p)
        require(item['id']==PurePosixPath(p).stem and item['status'] in ('open','resolved'),'Invalid finding metadata')
        if item['status']!='open':continue
        require(set(item['related_article_ids'])<=idset,'Unknown held identity')
        blocked.update(item['related_article_ids'])
        open_findings[item['id']]={k:item[k] for k in ('id','status','related_article_ids')}
    positive=collections.defaultdict(set)
    for p in g.names(PREFIX+'review/records/'):
        record=g.json(p) # Review metadata only; this does not read article bodies.
        if complete_record(record,checks):
            aid=record['article_id']
            require(record['id']==PurePosixPath(p).stem and aid in idset and aid.split(':',1)[0]==record['volume_id'],
                    'Unknown or mismatched positive article evidence')
            positive[aid].add(record['id'])
    # Original partial archive IDs stay blocked unless a later committed batch
    # explicitly seals the article with positive evidence and removes it from
    # its remaining list. Active findings win over every positive record.
    cleared=set()
    if prior:
        for p in g.names(PREFIX+'review/batches/'):
            b=g.json(p)
            for aid,rid in b.get('sealed_articles',{}).items():
                if (aid in prior and aid in b.get('article_ids',[]) and aid not in b.get('remaining',[])
                        and rid in positive.get(aid, ())):
                    cleared.add(aid)
    allowed=set(positive) - blocked - (prior-cleared)
    if requested is not None:
        unknown=requested-idset
        held=requested&blocked
        incomplete=(requested-allowed)-unknown-held
        missing={aid for aid in requested&allowed if article_path(aid) not in g.objects}
        errors=[label+': '+', '.join(sorted(group)) for label,group in (
            ('unknown IDs',unknown),('held IDs',held),('IDs without complete review',incomplete),
            ('IDs with missing body blobs',missing)) if group]
        require(not errors,'Public article gate refused: '+'; '.join(errors))
        allowed &= requested

    require(bool(allowed),'No eligible verified text in selected revision')
    g.admit_bodies(allowed)
    return volumes,allowed,open_findings,idset-allowed,positive


def validate_figure(path,raw):
    ext=PurePosixPath(path).suffix.lower()
    if ext=='.png':
        require(raw.startswith(b'\x89PNG\r\n\x1a\n'),f'Invalid PNG figure: {path}')
    elif ext in ('.jpg','.jpeg'):
        require(raw.startswith(b'\xff\xd8\xff'),f'Invalid JPEG figure: {path}')
    elif ext=='.svg':
        require(not any(marker in raw.lower() for marker in (b'<!doctype',b'<!entity',b'<?xml-stylesheet')),
                f'SVG has external or executable content: {path}')
        ns='{http://www.w3.org/2000/svg}'
        fields={
            ns+'svg':{'width','height','viewBox'},
            ns+'image':{'width','height','{http://www.w3.org/1999/xlink}href'},
            ns+'rect':{'width','height','fill'},
        }
        root=ElementTree.fromstring(raw)
        require(root.tag==ns+'svg',f'Unexpected SVG root: {path}')
        for node in root.iter():
            require(node.tag in fields and set(node.attrib)<=fields[node.tag]
                    and not (node.text or '').strip() and not (node.tail or '').strip(), f'Invalid SVG node: {path}')
            for key,value in node.attrib.items():
                pattern=(r'data:image/jpeg;base64,[A-Za-z0-9+/=]+' if key.endswith('href')
                         else r'[a-zA-Z]+|#[a-fA-F0-9]{3,8}' if key=='fill'
                         else r'[-.0-9 ,]+')
                require(re.fullmatch(pattern,value),f'Invalid SVG field: {path}')
    else:
        raise ValueError(f'Unapproved reader figure type: {path}')


def project(g,db,metadata,*,include_reader_links=True):
    volumes,allowed,open_findings,excluded,positive=metadata
    R,I=trusted_tools(g.root)
    app_schema=g.json('docs/migration/article.schema.json')
    rec_schema=g.json('docs/migration/review-record.schema.json')
    contextual=g.json(PREFIX+'source/context/illus.json')
    cov={}
    for v in volumes:
        audit=g.json(f'{PREFIX}review/coverage/{v["id"]}.json')
        require(audit['volume_id']==v['id'] and audit['pdf_sha256']==v['pdf_sha256']
                and audit['pdf_path']==v['pdf_path'] and [p['pdf_page'] for p in audit['pages']]==list(range(1,audit['pdf_page_count']+1)),
                f'Frozen coverage inconsistent: {v["id"]}')
        cov[v['id']]=audit
    db.executescript(SCHEMA_FILE.read_text(encoding='utf-8-sig'))
    roots={}
    for ordinal,v in enumerate(volumes,1):
        legacy=v['legacy_volume']; meta=legacy['meta']
        roots[meta['id']]=v['id']
        db.execute('INSERT INTO volume VALUES(?,?,?,?,?,?,?,?)',
                   (v['id'],ordinal,meta['id'],meta['name'],v['pdf_path'],v['pdf_sha256'],legacy['offset'],len(v['article_ids'])))
        db.executemany('INSERT INTO identity VALUES(?,?,?,?,?)',
                       ((aid,v['id'],n,int(aid.split(':')[1]),int(aid in allowed)) for n,aid in enumerate(v['article_ids'],1)))
    lookup_pages=collections.defaultdict(list)
    for v in volumes:
        for page in cov[v['id']]['pages']:
            pp=page['candidate_printed_page']
            db.execute('INSERT INTO scan_folio VALUES(?,?,?,?,?,?)',
                       (v['id'],page['pdf_page'],pp,page['observed_printed_page'],page['mapping_status'],page['inclusion']))
            for aid in page['candidate_article_ids']:
                require(aid in v['article_ids'],f'Coverage ID differs from manifest: {aid}')
                db.execute('INSERT INTO scan_identity VALUES(?,?,?)',(v['id'],page['pdf_page'],aid))
                if pp is not None:lookup_pages[v['id'],pp].append(aid)
    starts=collections.defaultdict(list)
    titles={}
    originals=[]
    corpus=hashlib.sha256()
    asset_cache={}
    seals={}
    def asset(article_id,path,expected):
        path=safe_path(path)
        require(path.startswith('assets/'),f'Figure pointer outside asset tree: {article_id}')
        if path not in asset_cache:
            raw=g.read(PREFIX+path)
            validate_figure(path,raw)
            dig=sha(raw)
            asset_cache[path]=dig
            db.execute('INSERT INTO asset VALUES(?,?,?,?)',(path,g.objects[PREFIX+path],dig,len(raw)))
        if expected is not None:require(asset_cache[path]==expected,f'Stale asset SHA in {article_id}')
    for v in volumes:
        stem=v['legacy_volume']['meta']['id']
        for aid in v['article_ids']:
            if aid not in allowed:continue # Never open held/unverified JSON bodies.
            p=article_path(aid)
            raw=g.read(p)
            a=json.loads(raw)
            I.validate(a,app_schema)
            require((a['id'],a['volume_id'],a['legacy_n'])==(aid,v['id'],int(aid.split(':')[1])),
                    f'Article identity inconsistency: {aid}')
            source=a['source']
            require(source['pdf_path']==v['pdf_path'] and source['pdf_sha256']==v['pdf_sha256'],
                    f'Article PDF identity inconsistency: {aid}')
            figures=contextual.get(stem,{}).get(str(a['legacy_n']),[])
            records={}
            for rid in a['verification']['record_ids']:
                require(rid in positive[aid],f'The body is not linked only to eligible record metadata: {aid}')
                require(rid in positive[aid],f'Current body lacks a positive approved record: {aid}')
                p2=f'{PREFIX}review/records/{rid}.json'
                data=g.read(p2)
                record=json.loads(data)
                I.validate(record,rec_schema)
                require(record['id']==rid and record['article_id']==aid and record['result']=='verified',f'Ineligible review record: {aid}')
                for item in record['images']:
                    image_path=safe_path(item['path'])
                    require(image_path.startswith('review/evidence/') and sha(g.read(PREFIX+image_path))==item['sha256'],
                            f'Durable evidence image mismatch: {rid}')
                records[rid]=record
                seals[rid]=(g.objects[p2],sha(data))
            state=R.effective_state(a,figures,{'coverage':cov,'records':records,'findings':open_findings})
            require(state['status']=='verified' and state['record_ids'] and not state['issues'],f'No complete current review: {aid}')
            print_start,print_last=source['printed_start'],source['printed_last']
            require(print_start<=print_last and source['pdf_offset']==v['legacy_volume']['offset'],f'Reversed extent or changed offset: {aid}')
            title=a['title']; titles[aid]=title; starts[v['id'],print_start].append(aid)
            corpus.update((aid+'\0'+sha(raw)+'\n').encode('utf-8'))
            db.execute('INSERT INTO article VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
                       (aid,1,title,a['author'],print_start,print_last,source['legacy_end_exclusive'],
                        jdump(R.page_candidates(a)),jdump(state.get('inferred_folios',[])),
                        g.objects[p],sha(raw),R.content_hash(a,figures)))
            for i,rid in enumerate(state['record_ids'],1):
                record=records[rid]
                db.execute('INSERT INTO article_evidence VALUES(?,?,?,?,?,?)',
                           (aid,i,rid,*seals[rid],jdump(record['pdf_pages'])))
            i=0
            for ord_block,b in enumerate(a['blocks'],1):
                db.execute('INSERT INTO block VALUES(?,?,?,?,?,?,?)',
                           (aid,b['id'],ord_block,b['kind'],b.get('format','plain'),b['text'],jdump(b.get('pdf_pages'))))
                if b.get('asset'):
                    asset(aid,b['asset'],b['asset_sha256'])
                    i+=1
                    db.execute('INSERT INTO figure VALUES(?,?,?,?,?,?,?,?,?)',
                        (aid,i,'block',b['id'],b['asset'],b['text'] if b['kind']=='illustration' else None,None,jdump(b.get('pdf_pages')),ord_block))
            for j,fig in enumerate(figures,1):
                asset(aid,fig['src'],fig.get('sha256'))
                i+=1
                db.execute('INSERT INTO figure VALUES(?,?,?,?,?,?,?,?,?)',
                    (aid,i,'context',None,fig['src'],fig.get('caption'),fig.get('page'),jdump(None),j))
            if include_reader_links:
                # Preserve imported suggestions from eligible articles only.
                originals.append((aid,a['publication'].get('links',[])))
    counters=collections.Counter()
    editorial=set()
    if include_reader_links:
        visible_editorial={}
        for aid,links in originals:
            for i,link in enumerate(links,1):
                state,dest,why,candidates=classify(aid,link['v'],link['p'],link['t'],starts,lookup_pages,titles,roots)
                safe_title=link['t'] if candidates else None # no names imported from excluded targets
                db.execute('INSERT INTO link_suggestion VALUES(?,?,?,?,?,?,?,?)',
                           (aid,i,link['v'],link['p'],safe_title,state,dest,why))
                db.executemany('INSERT INTO link_candidate VALUES(?,?,?,?,?)',
                               ((aid,i,n,s,reason) for n,(s,reason) in enumerate(candidates,1)))
                counters[state]+=1
                if state=='pending_editorial':
                    require(aid not in visible_editorial,f'Duplicated pending case: {aid}')
                    visible_editorial[aid]=i
        editorial=CHEM|{ASTRO}
        require(set(visible_editorial)==editorial&allowed,'Known visible editorial exception set changed')
        for sid in sorted(editorial):
            vid, printed, candidates = ('天文_1',245,('天文_1:110','天文_1:137')) if sid==ASTRO else (
                '化学_1',2,('化学_1:001','化学_1:136'))
            eligible=sid in allowed
            stem=next(stem for stem,vol in roots.items() if vol==vid)
            db.execute('INSERT INTO editorial_case VALUES(?,?,?,?,?,?)',
                (sid,int(eligible),stem,printed,visible_editorial.get(sid),'pending_editorial' if eligible else 'excluded_source'))
            db.executemany('INSERT INTO editorial_case_candidate VALUES(?,?,?)',
                ((sid,j,tid) for j,tid in enumerate(candidates,1)))
    meta={
        'commit':g.commit,'tree':g.tree,'eligible_source_digest':corpus.hexdigest(),
        'scope':'Local-only verified reader; no publication or editable source changes',
        'qualification':'Positive committed review metadata; exclude findings and unresolved earlier-batch exceptions before opening candidate body blobs; then require complete current effective review',
        'link_policy':('Known historical splits pending; otherwise exact NFC title among same-page current verified starts; no fuzzy/nearest or editorial approval'
                       if include_reader_links else 'Text-only projection; reader link records omitted'),
        'volume_count':len(volumes),'manifest_id_count':len(allowed)+len(excluded),
        'verified_article_count':len(titles),'excluded_id_count':len(excluded),
        'link_dispositions':dict(counters),'editorial_cases':len(editorial),
    }
    db.executemany('INSERT INTO build_meta VALUES(?,?)',((k,jdump(v)) for k,v in sorted(meta.items())))
    require(db.execute('PRAGMA foreign_key_check').fetchall()==[],'Foreign-key verification failed')
    require(db.execute('PRAGMA integrity_check').fetchall()==[('ok',)],'SQLite integrity verification failed')
    require(db.execute('SELECT COUNT(*) FROM article').fetchone()[0]==len(allowed),'Unexpected verified row count')
    db.commit()
    return meta
