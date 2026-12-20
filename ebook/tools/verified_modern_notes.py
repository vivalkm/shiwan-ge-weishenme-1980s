"""Validate the exact committed, text-only modern-note registry."""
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
LIMIT=512*1024
MAX_NOTES=384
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
        text(note['text'],1600,multiline=True)
        citations=set()
        for citation in bounded_items(note['sources'],6):
            shape(citation,'title url',('published',))
            text(citation['title'],400)
            url=safe_citation_url(citation['url'])
            require(url not in citations,'Duplicate modern note citation URL')
            citations.add(url)
            if 'published' in citation:
                require(iso_start(citation['published'],partial=True)<=as_of,
                        'Modern note citation publication date is after review date')
    return payload


def read_modern_notes(frozen,db):
    require(REGISTRY in frozen.objects,'Selected revision has no committed modern notes registry')
    raw=frozen.read(REGISTRY)
    verified={r[0]:tuple(r[1:]) for r in db.execute('SELECT id,title,reviewed_content_sha256 FROM article')}
    def ancestor(revision):
        cmd=['git','-C',str(frozen.root)]
        result=subprocess.run([*cmd,'rev-parse','--verify',revision+'^{commit}'],capture_output=True,encoding='ascii')
        return (result.returncode==0 and result.stdout.strip()==revision and
                subprocess.run([*cmd,'merge-base','--is-ancestor',revision,frozen.commit],
                               stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0)
    payload=validated_payload(raw,verified,ancestor)
    return payload,{'schema_version':VERSION,'registry_sha256':sha(raw),
                    'baseline_commit':payload['sourceRevision'],'notes':len(payload['notes']),
                    'citations':sum(len(note['sources']) for note in payload['notes'])}
