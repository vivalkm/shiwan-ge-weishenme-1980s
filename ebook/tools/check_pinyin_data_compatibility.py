"""Compare two same-revision verified-reader packs after a rendering-only change."""
from pathlib import Path
import argparse
import hashlib
import json
import re

HELPER='assets/reader-pinyin.js'
DEFAULT_SOURCE_DATA={'data/catalog.js','data/concepts.js','data/identity.js','data/illus.js',
                     'data/search.js','data/search-fields.js'}


def check(ok, issue):
    if not ok:raise ValueError(issue)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_js(path, name):
    raw=path.read_text(encoding='utf8').strip()
    header='window.'+name+'='
    check(raw.startswith(header) and raw.endswith(';'),'Unexpected data assignment: '+path.name)
    return json.loads(raw[len(header):-1])


def data_files(path):
    return {f.relative_to(path).as_posix():digest(f) for f in (path/'data').rglob('*.js')
            if f.name!='manifest.js'}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('baseline',type=Path)
    ap.add_argument('with_renderer',type=Path)
    ns=ap.parse_args()
    a,b=ns.baseline,ns.with_renderer
    ma=parse_js(a/'data/manifest.js','SWHY_MANIFEST')
    mb=parse_js(b/'data/manifest.js','SWHY_MANIFEST')
    ra,rb=(json.loads((p/'pack-report.json').read_text(encoding='utf8')) for p in (a,b))
    check(ma['commit']==mb['commit']==ra['commit']==rb['commit'],'Both packs must use one exact committed source')
    check({k:v for k,v in ma.items() if k not in ('stamp','sourceFingerprint')} ==
          {k:v for k,v in mb.items() if k not in ('stamp','sourceFingerprint')},
          'Reader manifest semantics changed')
    check(ra['eligible_source_digest']==rb['eligible_source_digest'],'Verified source evidence changed')
    for key in ('counts','pinyin_version','focused_search','knowledge_pilot','modern_notes',
                'pending_editorial_links','historical_page_modes'):
        check(ra.get(key)==rb.get(key),'Reader data/provenance report changed: '+key)
    check(not ra['excluded_body_blobs_opened'] and not rb['excluded_body_blobs_opened'],
          'Excluded reader body was opened')
    before,after=data_files(a),data_files(b)
    check(before==after,'Printed source, generated pinyin, search or optional data bytes changed')
    check(DEFAULT_SOURCE_DATA<=set(before),'Missing basic reader data')
    check({'data/knowledge-pilot.js','data/modern-notes.js'}<=set(before),
          'Enable both existing opt-ins to check independent byte preservation')
    idx=(b/'index.html').read_text(encoding='utf8')
    check(HELPER not in (a/'index.html').read_text(encoding='utf8') and not (a/HELPER).exists(),
          'Old index unexpectedly requests the optional pinyin helper')
    check(HELPER in idx and idx.index(HELPER)<idx.index('assets/app.js') and
          rb['shell_sha256'][HELPER]==digest(b/HELPER),
          'Pinyin helper missing from boot order, allow-list or final bytes')
    volume_names=[k for k in after if k.startswith('data/vols/')]
    check(len(volume_names)==ma['stats']['volumes'],'Wrong number of rendered volumes')
    result={'commit':ma['commit'],'unchanged_data_files':len(after),'volumes':len(volume_names),
            'source_digest':rb['eligible_source_digest'],'verified_articles':rb['counts']['verified'],
            'pinyin_slots_not_regenerated_by_patch':True,
            'legacy_search_sha256':after['data/search.js'],'focused_search_sha256':after['data/search-fields.js'],
            'knowledge_pilot_sha256':after['data/knowledge-pilot.js'],
            'modern_notes_sha256':after['data/modern-notes.js'],
            'approved_helper_sha256':rb['shell_sha256'][HELPER],'excluded_body_blobs_opened':0}
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
