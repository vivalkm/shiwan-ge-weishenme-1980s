'''Mandatory in-context corrections for fully verified historical articles.'''
import json
import re
from verified_reader_scope import PREFIX, require, sha
from verified_modern_notes import no_duplicate_keys, shape, text, safe_citation_url

REGISTRY=PREFIX+'knowledge/contextual-safety-notes.json'

def read_context_notes(frozen,db):
    if REGISTRY not in frozen.objects:
        return {},None
    raw=frozen.read(REGISTRY)
    require(len(raw)<=32768,'Context notes registry exceeds size limit')
    doc=json.loads(raw.decode('utf-8'),object_pairs_hook=no_duplicate_keys)
    shape(doc,'schemaVersion notes')
    require(type(doc['schemaVersion']) is int and doc['schemaVersion']==1 and
            isinstance(doc['notes'],list) and 1<=len(doc['notes'])<=16,'Invalid context notes registry')
    verified={}
    for item in doc['notes']:
        shape(item,'articleId articleTitle contentSha256 affectedBlocks warning text sources')
        aid=text(item['articleId'],64)
        require(aid not in verified,'Duplicate context annotation')
        row=db.execute('SELECT title,reviewed_content_sha256 FROM article WHERE id=?',(aid,)).fetchone()
        require(tuple(row or ())==(text(item['articleTitle'],400),item['contentSha256']),
                'Context annotation must bind to current verified original')
        blocks=item['affectedBlocks']
        require(isinstance(blocks,list) and 1<=len(blocks)<=8 and all(
                 isinstance(b,str) and re.fullmatch(r'[A-Za-z0-9_-]{1,80}',b) for b in blocks)
                 and len(set(blocks))==len(blocks),'Invalid context block IDs')
        found={b[0] for b in db.execute('SELECT id FROM block WHERE article_id=?',(aid,))}
        require(set(blocks)<=found,'Context annotation names a missing original block')
        text(item['warning'],600)
        text(item['text'],850)
        require(isinstance(item['sources'],list) and 1<=len(item['sources'])<=6,'Invalid context sources')
        urls=[]
        for source in item['sources']:
            shape(source,'label url')
            text(source['label'],180)
            urls.append(safe_citation_url(source['url']))
        require(len(set(urls))==len(urls),'Duplicate context citation')
        verified[aid]=item
    return verified,{'articles':sorted(verified),'registry_sha256':sha(raw)}
