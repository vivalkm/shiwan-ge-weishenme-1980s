'''Explicit reader-visible edited transcriptions; never opens archive article bodies.'''
import json
from verified_reader_scope import PREFIX, require, sha
from verified_knowledge_pilot import no_duplicate_keys, safe_text, shape
from verified_modern_notes import validate_note_content

REGISTRY = PREFIX + 'knowledge/editorial-excerpts.json'
PROFILES = {
    '天文_1:056': ([129,130,131],[115,116,117],
        'article-C6-B145-天文_1-056-opening-followup.json',[129,130,130],
        'https://science.nasa.gov/sun/sunspots/'),
    '天文_1:062': ([146,147,148],[132,133,134],
        'article-C6-B146-天文_1-062-followup.json',[147],
        'https://science.nasa.gov/helio-and-you-studying-eclipses-near-and-far/'),
}
ASSETS = {'天文_1:056': {'assets/restored/天文_1/056-printed-sunspot-detail.png', 'assets/restored/天文_1/056-historical-observation-drawing.png', 'assets/restored/天文_1/056-sunspot-pair.png'}, '天文_1:062': {'assets/restored/天文_1/062-sun-sketch.png', 'assets/restored/天文_1/062-historical-observation-drawing.png', 'assets/restored/天文_1/062-prominence-panels.png'}}
SAFETY = 'https://eclipse.aas.org/eye-safety'

# Additional, explicitly scoped science excerpts. Seal exactly the reviewed
# public entry and the original-scan crops; never admit the archived body.
SCIENCE_EXCERPTS = {
    '物理_2:046': {
        'entry_sha256': 'c06fc4dcfebf55bead936c6fe3544dbf0ce781695f477cef02c8bd7a838f5f2a',
        'crops': {
            'science-046-heading.png': '6fe8a99c9e12344a9de6773c2faadc8b6275908e64e6d3113b85693d8659d1a5',
            'science-046-opening.png': 'e34952e64a58d4c1956be027838ada1d53d640daa4222f4ea02842174504b6a0',
            'science-046-basin.png': '56684f6b88b88c35ef83bb51d5fbf555db7a1d05d7cf3c0f482814ad6f3a9dc9',
            'science-046-refraction-start.png': 'e8f6d895242cd7e83bbc3069643700ad46672628c5b86486d9198b86e77b9bd2',
            'science-046-refraction-cont.png': '8e0c5d22ea44f9a0860b31c0d6b1f9219dd941154f6792ba4e76abefa44bdc5c',
            'science-046-refraction-end.png': '1623bdac51835911fa9447164cd467b9ad3a74f7a010fc319092c09f0fff35d3',
        },
    },
}

def read_excerpt(frozen, db):
    raw = frozen.read(REGISTRY)
    require(len(raw) <= 28000, 'Editorial excerpt exceeds pilot size')
    data = json.loads(raw.decode('utf-8'), object_pairs_hook=no_duplicate_keys)
    shape(data, 'schemaVersion entries', 'editorial excerpt registry')
    require(type(data['schemaVersion']) is int and data['schemaVersion'] in (1,2)
            and isinstance(data['entries'], list)
            and len(data['entries']) == len(PROFILES) + len(SCIENCE_EXCERPTS),
            'Editorial excerpt pilot permits only the reviewed articles')
    pages = {}
    reports = []
    for entry in data['entries']:
        if data['schemaVersion'] == 1:
            entry=upgrade_legacy_excerpt(entry)
        aid = (validate_science_excerpt(frozen, db, entry)
               if entry.get('articleId') in SCIENCE_EXCERPTS
               else validate_entry(frozen, db, entry))
        require(aid not in pages,'Duplicate editorial excerpt')
        pages[aid] = entry
        reports.append({'article_id':aid})
    return pages, {'articles':reports,'scope':'historical originals with in-context annotations; separate from full verification gate',
                   'registry_sha256':sha(raw),'archive_bodies_included':0}

def upgrade_legacy_excerpt(entry):
    shape(entry,'articleId title author pdfPages printedPages pdfSha256 warning modernNote blocks sources'
          + (' modernNotePlacement' if 'modernNotePlacement' in entry else ''),'legacy editorial excerpt')
    require(isinstance(entry['sources'],list),'Invalid legacy excerpt sources')
    for source in entry['sources']:
        shape(source,'label url','legacy excerpt reference')
    return {**{k:v for k,v in entry.items() if k not in {'warning','modernNote','sources'}},
            'note':{'text':entry['modernNote'],'safety':{'warning':entry['warning']},
                    'sources':[{'title':s['label'],'url':s['url']} for s in entry['sources']]}}

def validate_science_excerpt(frozen, db, entry):
    aid = entry['articleId']
    profile = SCIENCE_EXCERPTS[aid]
    canonical = json.dumps(entry, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')
    require(sha(canonical) == profile['entry_sha256'], 'Reviewed science excerpt changed')
    require(tuple(db.execute('SELECT eligible FROM identity WHERE id=?', (aid,)).fetchone() or ()) == (0,),
            'Science excerpt must not replace an eligible full article')
    vid = aid.split(':', 1)[0]
    require(tuple(db.execute('SELECT pdf_sha256 FROM volume WHERE id=?', (vid,)).fetchone() or ())
            == (entry['pdfSha256'],), 'Original science excerpt PDF changed')
    for pdf_page, printed_page in zip(entry['pdfPages'], entry['printedPages']):
        folio = db.execute(
            'SELECT f.candidate_printed, f.observed_printed FROM scan_folio f '
            'JOIN scan_identity s USING(volume_id,pdf_page) WHERE s.article_id=? AND f.pdf_page=?',
            (aid, pdf_page)).fetchone()
        require(folio is not None and folio[0] == printed_page and folio[1] in (None, printed_page),
                'Science excerpt page association changed')
    for filename, digest in profile['crops'].items():
        img = frozen.read(PREFIX + 'review/evidence/pilot/' + filename)
        require(img.startswith(b'\x89PNG\r\n\x1a\n') and sha(img) == digest,
                'Science excerpt scan crop missing or changed')
    for block in entry['blocks']:
        if 'asset' in block:
            asset = block['asset']
            require(asset.startswith('assets/restored/') and asset.endswith('.png')
                    and all(p not in ('', '.', '..') for p in asset.split('/')),
                    'Invalid science excerpt illustration path')
            img = frozen.read(PREFIX + asset)
            require(img.startswith(b'\x89PNG\r\n\x1a\n') and sha(img) == block['assetSha256'],
                    'Science excerpt illustration missing or changed')
    return aid


def validate_entry(frozen,db,entry):
    placement = 'modernNotePlacement' in entry
    shape(entry, 'articleId title author pdfPages printedPages pdfSha256 blocks note'
          + (' modernNotePlacement' if placement else ''), 'editorial excerpt')
    aid = entry['articleId']
    require(isinstance(aid,str) and aid in PROFILES,'Unknown editorial excerpt identity')
    if placement:
        require(aid == '天文_1:056' and entry['modernNotePlacement'] == 'progress',
                'Unsupported editorial note placement')
    expected_pdf,expected_print,record_path,expected_context,science = PROFILES[aid]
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
    for key,limit in [('title',100),('author',40)]:
        safe_text(entry[key],key,limit)
    note=entry['note']
    shape(note,'text sources safety','excerpt note')
    shape(note['safety'],'warning','excerpt safety')
    safe_text(note['safety']['warning'],'warning',400)
    require(isinstance(entry['blocks'],list) and 3 <= len(entry['blocks']) <= 24,'Invalid excerpt block count')
    last = 0
    context = []
    figures = set()
    for block in entry['blocks']:
        kind = block.get('kind')
        is_figure = kind in ('figure','historical_figure')
        is_historical = kind in ('historical','historical_figure')
        shape(block,'pdfPage kind text'+(' asset assetSha256' if is_figure else '')+
              (' notice' if is_historical else ''),'excerpt block')
        page = block['pdfPage']
        require(type(page) is int and page in entry['pdfPages'] and page >= last
                and kind in ('original','historical','figure','historical_figure'), 'Invalid excerpt block provenance')
        last = page
        if is_historical:
            context.append(page)
            safe_text(block['notice'],'adjacent safety note',400)
        if is_figure:
            filename=block['asset']
            require(isinstance(filename,str) and filename in ASSETS[aid]
                    and filename not in figures,'Unexpected contextual original illustration')
            image=frozen.read(PREFIX+filename)
            require(image.startswith(b'\x89PNG\r\n\x1a\n') and sha(image)==block['assetSha256'],
                    'Contextual original illustration hash mismatch')
            figures.add(filename)
        safe_text(block['text'],'excerpt block',700)
    require(context == expected_context and figures == ASSETS[aid], 'Historical passages or figures require adjacent context')
    citations = {SAFETY,science}
    if aid == "天文_1:056":
        citations.add("https://eclipse.aas.org/eye-safety/projection")
    require(validate_note_content(note,text_limit=500,source_title_limit=140)==citations,'Unapproved excerpt references')
    return aid
