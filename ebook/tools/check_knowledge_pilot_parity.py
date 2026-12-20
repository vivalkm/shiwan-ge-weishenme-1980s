from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path

def js(path, symbol):
    body=path.read_text(encoding='utf8').strip()
    prefix='window.'+symbol+'='
    assert body.startswith(prefix) and body.endswith(';'), path
    return json.loads(body[len(prefix):-1])

def file_hash(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def inventory(p):
    files={}
    for f in p.rglob('*'):
        assert not f.is_symlink() and f.suffix.lower() not in {'.pdf','.zip','.sqlite3'}, f
        if f.is_file():
            files[f.relative_to(p).as_posix()]=file_hash(f)
    assert all(f.split('/')[0] not in {'source','review','corrections','export','docs'} for f in files)
    return files

def main():
    p=argparse.ArgumentParser(description='Compare default and opted-in verified reader outputs.')
    p.add_argument('default',type=Path)
    p.add_argument('pilot',type=Path)
    args=p.parse_args()
    a,b=args.default.resolve(strict=True),args.pilot.resolve(strict=True)
    app=Path.cwd().resolve()/'ebook/.work'
    assert a.is_relative_to(app) and b.is_relative_to(app) and a!=b
    f,g=inventory(a),inventory(b)
    replacement={'data/manifest.js','pack-report.json'}
    assert f.keys()<=g.keys()
    assert g.keys()-f.keys()=={'data/knowledge-pilot.js'}
    changed={k for k in f if f[k]!=g[k]}
    assert changed<=replacement and 'data/manifest.js' in changed
    m,n=js(a/'data/manifest.js','SWHY_MANIFEST'),js(b/'data/manifest.js','SWHY_MANIFEST')
    assert m['commit']==n['commit'] and m['verification']==n['verification'] and m['private'] is n['private'] is True
    assert 'knowledgePilotVersion' not in m and n['knowledgePilotVersion']==1
    reports=[json.loads((z/'pack-report.json').read_text(encoding='utf8')) for z in (a,b)]
    assert reports[0]['eligible_source_digest']==reports[1]['eligible_source_digest']
    assert all(x['excluded_body_blobs_opened']==0 and x['scan_files_included']==0 for x in reports)
    print(json.dumps({'local_report_commit':n['commit'],'verified_original_articles':n['verification']['verifiedArticles'],
        'unchanged_files':len(f)-len(changed),'only_new_file':'data/knowledge-pilot.js',
        'pilot_has_no_scans_or_archived_bodies':True},indent=2))

if __name__ == '__main__':
    main()
