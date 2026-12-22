"""Validate committed editorial notes and project the existing reader formats."""
from __future__ import annotations

from datetime import date
import json
import re
import subprocess
import unicodedata
from urllib.parse import urlsplit

from verified_reader_scope import PREFIX, require, sha

REGISTRY=PREFIX+'knowledge/modern-notes.json'
VERSION=1
# Capacity for an article-specific note throughout all 14 volumes.
LIMIT=8*1024*1024
MAX_NOTES=4096
MAX_CONTEXT_NOTES=384  # Collection-scale bound; byte, identity and citation checks still apply.
PROVENANCE={'origin':'assistant','labelZh':'助手编写的现代补注，不是原书内容。'}
DNS=re.compile(r'(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,24}')
PATH=re.compile(r'/(?:[A-Za-z0-9._~-]+/)*[A-Za-z0-9._~-]*')
NON_PUBLIC={'localhost','local','localdomain','internal','onion','test','invalid','example','lan','home'}


def no_duplicate_keys(pairs):
    value={}
    for key,item in pairs:
        require(key not in value,'Duplicate JSON key in modern notes')
        value[key]=item
    return value


def shape(value, mandatory, optional=()):
    required=set(mandatory.split())
    require(isinstance(value,dict) and required<=set(value)<=required|set(optional),
            'Invalid modern notes schema fields')


def text(value, max_length, multiline=False):
    require(isinstance(value,str) and 1<=len(value)<=max_length and value.strip()==value
            and not any(c in '<>' or unicodedata.category(c).startswith('C')
                        and not (multiline and c=='\n') for c in value),
            'Invalid modern note text')
    return value


def bounded_items(value, maximum):
    require(isinstance(value,list) and 1<=len(value)<=maximum,'Invalid modern note item count')
    return value


def exact_hex(value,length):
    return isinstance(value,str) and re.fullmatch(r'[0-9a-f]{'+str(length)+r'}',value) is not None


def iso_start(value, partial=False):
    pattern=r'\d{4}(?:-\d{2}(?:-\d{2})?)?' if partial else r'\d{4}-\d{2}-\d{2}'
    require(isinstance(value,str) and value.isascii() and re.fullmatch(pattern,value),
            'Invalid modern note date')
    try:
        return date.fromisoformat(value+'-01-01' if len(value)==4 else value+'-01' if len(value)==7 else value)
    except ValueError as exc:
        raise ValueError('Invalid modern note calendar date') from exc


def safe_citation_url(url):
    # Pilot citations are static public HTTPS pages; no redirects in query
    # strings, encoded components, credentials, fragments, ports, or IP literals.
    require(isinstance(url,str) and 1<=len(url)<=500 and url.isascii()
            and re.fullmatch(r'https://[a-z0-9.-]+(?:/[A-Za-z0-9._~/\-]*)?',url),
            'Invalid modern-note citation URL')
    p=urlsplit(url)
    host=p.netloc
    require(DNS.fullmatch(host) and host.split('.')[-1] not in NON_PUBLIC
            and not any(label.startswith('xn--') for label in host.split('.'))
            and (not p.path or PATH.fullmatch(p.path))
            and not ({'.','..'}&set(p.path.split('/'))),
            'Modern note citation URL is outside safe HTTPS shape')
    return url


def validate_note_content(note, *, text_limit, source_title_limit, as_of=None):
    text(note['text'], text_limit, multiline=as_of is not None)
    urls=set()
    for source in bounded_items(note['sources'],6):
        shape(source,'title url',('published',) if as_of is not None else ())
        text(source['title'],source_title_limit)
        url=safe_citation_url(source['url'])
        require(url not in urls,'Duplicate modern note citation URL')
        urls.add(url)
        if 'published' in source:
            require(iso_start(source['published'],partial=True)<=as_of,
                    'Modern note citation publication date is after review date')
    return urls


def validated_payload(raw,verified,is_ancestor):
    require(1<=len(raw)<=LIMIT,'Modern notes registry exceeds size bound')
    try:
        payload=json.loads(raw.decode('utf-8'),object_pairs_hook=no_duplicate_keys)
    except (RecursionError,UnicodeError) as exc:
        raise ValueError('Malformed modern notes registry') from exc
    shape(payload,'schemaVersion sourceRevision provenance notes')
    require(type(payload['schemaVersion']) is int and payload['schemaVersion']==VERSION,
            'Unsupported modern notes schema version')
    baseline=payload['sourceRevision']
    require((exact_hex(baseline,40) or exact_hex(baseline,64)) and is_ancestor(baseline),
            'Modern notes baseline is not an immutable ancestor of selected commit')
    require(payload['provenance']==PROVENANCE,'Missing or incorrect modern notes provenance')
    note_ids=set()
    article_ids=set()
    for note in bounded_items(payload['notes'],MAX_NOTES):
        shape(note,'id articleId articleTitle title contentSha256 asOf text sources')
        nid,aid=note['id'],note['articleId']
        require(isinstance(nid,str) and len(nid)<=64 and re.fullmatch(r'[a-z][a-z0-9]*(?:-[a-z0-9]+)*',nid)
                and nid not in note_ids,'Invalid or duplicate modern note ID')
        require(isinstance(aid,str) and aid in verified and aid not in article_ids,
                'Modern note article is not an exact eligible verified ID or is duplicated')
        title, review_hash=verified[aid]
        require(text(note['articleTitle'],400)==title and exact_hex(note['contentSha256'],64)
                and note['contentSha256']==review_hash,'Modern note article title or reviewed fingerprint is stale')
        text(note['title'],200)
        note_ids.add(nid)
        article_ids.add(aid)
        as_of=iso_start(note['asOf'])
        validate_note_content(note,text_limit=1600,source_title_limit=400,as_of=as_of)
    return payload


def project_registry(raw,verified,is_ancestor,block_ids):
    """Split the source registry into ordinary cards and pinned safety notes."""
    require(1<=len(raw)<=LIMIT+32768,'Combined notes registry exceeds size bound')
    doc=json.loads(raw.decode('utf-8'),object_pairs_hook=no_duplicate_keys)
    shape(doc,'schemaVersion sourceRevision provenance notes')
    if type(doc.get('schemaVersion')) is int and doc['schemaVersion']==1:
        return validated_payload(raw,verified,is_ancestor),{}
    require(type(doc['schemaVersion']) is int and doc['schemaVersion']==2,'Unsupported notes schema version')
    ordinary=[]
    contextual={}
    for row in bounded_items(doc['notes'],MAX_NOTES+MAX_CONTEXT_NOTES):
        shape(row,'articleId articleTitle contentSha256 note',('id',))
        aid=text(row['articleId'],64)
        require(verified.get(aid)==(text(row['articleTitle'],400),row['contentSha256']),
                'Annotation must bind to current verified original')
        note=row['note']
        if 'id' not in row:
            shape(note,'text sources',('safety','protectedBlocks'))
            require(aid not in contextual,'Duplicate context annotation')
            validate_note_content(note,text_limit=850,source_title_limit=180)
            item={'text':note['text'],'sources':[{'label':s['title'],'url':s['url']} for s in note['sources']]}
            available=block_ids(aid)
            if 'safety' in note:
                safety=note['safety']
                shape(safety,'warning affectedBlocks',('indexAffectedBlocks',))
                item.update(warning=text(safety['warning'],600),
                            affectedBlocks=validate_block_list(safety['affectedBlocks'],available))
                if 'indexAffectedBlocks' in safety:
                    require(type(safety['indexAffectedBlocks']) is bool,'Invalid context search setting')
                    item['indexAffectedBlocks']=safety['indexAffectedBlocks']
            if 'protectedBlocks' in note:
                item['protectedBlocks']=validate_block_list(note['protectedBlocks'],available)
            contextual[aid]=item
        else:
            shape(row,'id articleId articleTitle contentSha256 note')
            shape(note,'title asOf text sources')
            ordinary.append({**{k:v for k,v in row.items() if k!='note'},**note})
    require(len(contextual)<=MAX_CONTEXT_NOTES,'Too many context annotations')
    payload=dict(doc,schemaVersion=VERSION,notes=ordinary)
    return validated_payload(json.dumps(payload,ensure_ascii=False,separators=(',',':')).encode('utf-8'),
                             verified,is_ancestor),contextual


def validate_block_list(blocks,available):
    bounded_items(blocks,8)
    require(all(isinstance(b,str) and re.fullmatch(r'[A-Za-z0-9_-]{1,80}',b) for b in blocks)
            and len(set(blocks))==len(blocks) and set(blocks)<=available,
            'Invalid or missing context block IDs')
    return blocks


def read_note_registries(frozen,db,include_modern=True):
    from verified_context_notes import REGISTRY as LEGACY_CONTEXT, read_context_notes
    raw=frozen.read(REGISTRY) if REGISTRY in frozen.objects else None
    if raw is None or (not include_modern and LEGACY_CONTEXT in frozen.objects):
        context,context_report=read_context_notes(frozen,db)
        return None,None,context,context_report
    verified={r[0]:tuple(r[1:]) for r in db.execute('SELECT id,title,reviewed_content_sha256 FROM article')}
    def ancestor(revision):
        cmd=['git','-C',str(frozen.root)]
        result=subprocess.run([*cmd,'rev-parse','--verify',revision+'^{commit}'],capture_output=True,encoding='ascii')
        return (result.returncode==0 and result.stdout.strip()==revision and
                subprocess.run([*cmd,'merge-base','--is-ancestor',revision,frozen.commit],
                               stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0)
    def block_ids(aid):
        return {b[0] for b in db.execute('SELECT id FROM block WHERE article_id=?',(aid,))}
    payload,context=project_registry(raw,verified,ancestor,block_ids)
    digest=sha(raw)
    report={'schema_version':VERSION,'registry_sha256':digest,
                    'baseline_commit':payload['sourceRevision'],'notes':len(payload['notes']),
                    'citations':sum(len(note['sources']) for note in payload['notes'])}
    if LEGACY_CONTEXT in frozen.objects:
        require(not context,'Context annotations appear in both registries')
        context,context_report=read_context_notes(frozen,db)
    else:
        context_report={'articles':sorted(context),'registry_sha256':digest} if context else None
    return (payload,report,context,context_report) if include_modern else (None,None,context,context_report)


def read_modern_notes(frozen,db):
    require(REGISTRY in frozen.objects,'Selected revision has no committed modern notes registry')
    notes,report,_,_=read_note_registries(frozen,db)
    return notes,report
