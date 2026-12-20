"""Refresh one private offline reader path from a pinned Git commit."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import tempfile
from repo_paths import APP, logical, physical

CURRENT = 'verified-reader-current'
PREFIX = '.verified-reader-stage-'
MARK = '.verified-reader-managed.json'
LOCK = '.verified-reader-current.lock'
COMMIT_RE = re.compile(r'[0-9a-f]{40,64}\Z')
SITE_DATA = ('catalog.js', 'concepts.js', 'illus.js', 'knowledge-pilot.js',
             'modern-notes.js', 'search-fields.js', 'search.js')

def check(ok, why):
    if not ok:
        raise ValueError(why)

def readjson(path):
    return json.loads(path.read_text(encoding='utf-8'))

def exists(p):
    return os.path.lexists(p)

def regular_tree(root, p):
    """Check exact lexical target and reject all links/reparse paths before delete."""
    check(p.is_absolute() and p.is_relative_to(root) and p != root and
          p.resolve(strict=True) == p and p.is_dir() and
          not p.is_symlink() and not p.is_junction(), f'Unexpected directory: {p}')
    for base, dirs, files in os.walk(p, followlinks=False):
        for item in dirs + files:
            obj = Path(base) / item
            check(not obj.is_symlink() and not obj.is_junction() and
                  obj.resolve(strict=True).is_relative_to(p), f'Unsafe object: {obj}')

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def js(path, name):
    data = path.read_text(encoding='utf-8').strip()
    header = 'window.' + name + '='
    check(data.startswith(header) and data.endswith(';'), f'Invalid bundle: {path}')
    return json.loads(data[len(header):-1])

def git(root, *args):
    return subprocess.check_output(['git', '-C', str(root), *args], encoding='utf-8').strip()

def validate(root, pack, commit):
    from verified_reader_scope import Frozen, dataset, trusted_tools
    regular_tree(pack.parent, pack)
    report = readjson(pack/'pack-report.json')
    man = js(pack/'data/manifest.js','SWHY_MANIFEST')
    check(man.get('private') and report['commit'] == commit == man['commit'] and
          report['tree'] == git(root,'rev-parse',commit+'^{tree}') and
          report['shell_source'] == 'selected Git revision' and
          report['excluded_body_blobs_opened'] == 0 and not report['scan_files_included']
          and not man['verification']['scanFilesIncluded'], 'Pack source or private scope mismatch')
    tool, _ = trusted_tools(root)
    with Frozen(root,commit) as f:
        volumes, allowed, _, held, _ = dataset(f,tool.CHECKS)
        from verified_reader_scope import PREFIX
        key = PREFIX+'knowledge/editorial-excerpts.json'
        approved = {r['articleId'] for r in f.json(key)['entries']} if key in f.objects else set()
        check(approved <= held and not f.body_reads, 'Editorial identity scope mismatch')
        for rel, digest in report['shell_sha256'].items():
            p = PurePosixPath(rel)
            check(not p.is_absolute() and '..' not in p.parts and '\\' not in rel and
                  sha(pack/p) == digest and hashlib.sha256(f.read(logical(f'{APP}/{rel}'))).hexdigest() == digest,
                  f'Original reader shell differs: {rel}')

    cats = js(pack/'data/catalog.js','SWHY_CATALOG')
    expected, actual, routed = allowed|approved, set(), {}
    check(report['approved_unique_body_blobs_opened'] == len(allowed) and
          set(man['builtIds']) == set(cats) and len(cats) == len(volumes) and
          report['counts']['volumes'] == len(volumes), 'Volume count or source gate mismatch')
    for v in volumes:
        stem = v['legacy_volume']['meta']['id']
        data = js(pack/'data/vols'/physical(f"{v['id']}.js"),'SWHY_VOL['+json.dumps(stem,ensure_ascii=False)+']')
        rows = data['articles']
        ids = [a['sourceId'] for a in rows]
        check(ids == [k for k in v['article_ids'] if k in expected] and not (set(ids)&actual),
              f'Duplicate, unapproved or missing article in {stem}')
        actual.update(ids)
        check(cats[stem]['entries'] == [[a['title'],a['page']] for a in rows] and
              cats[stem]['pdf'] is None and not cats[stem]['scanFilesIncluded'], f'Catalogue drift: {stem}')
        routes = data['historicalRoutes']['byId']
        for i,a in enumerate(rows,1):
            aid = a['sourceId']
            check(a['n'] == i and routes[aid]['n'] == i and
                  a['verification']['status'] == ('verified' if aid in allowed else 'editorial_excerpt'),
                  f'Invalid reading route or status: {aid}')
            routed[aid] = (stem,i,a['page'],a['title'])
    check(actual == expected and all(man['verification'][k]==n for k,n in
          {'verifiedArticles':len(allowed),'renderedArticles':len(actual),
           'totalArticles':len(allowed)+len(held),'identityOnly':len(held-approved)}.items()),
          'Verified/editorial inventory mismatch')
    search = js(pack/'data/search.js','SWHY_SEARCH')
    fields = js(pack/'data/search-fields.js','SWHY_SEARCH_FIELDS')
    check(len(search)==len(actual)==report['counts']['search'] and
          {r[5] for r in search}==set(fields)==actual and
          all(len(r)==7 and (r[0],r[4],r[1],r[2])==routed[r[5]] for r in search),
          'Search or article route mismatch')
    check((pack/'review-index.html').stat().st_size>0 and (pack/'index.html').stat().st_size>0 and
          not any(p.is_file() and p.suffix.lower()=='.pdf' for p in pack.rglob('*')),
          'Missing local reader/index or unexpected PDF')
    return {'version':1,'commit':commit,'packReportSha256':sha(pack/'pack-report.json')}

@contextmanager
def lock(work):
    p = work/LOCK
    with p.open('x',encoding='ascii') as f:
        f.write(str(os.getpid())+'\n')
    try:
        yield
    finally:
        p.unlink()

def managed(work, current):
    if not exists(current):
        return
    regular_tree(work,current)
    p = current/MARK
    marker = readjson(p) if p.is_file() else {}
    check(set(marker)=={'version','commit','packReportSha256'} and marker['version']==1
          and COMMIT_RE.fullmatch(marker['commit']) and
          marker['commit']==readjson(current/'pack-report.json')['commit'] and
          marker['packReportSha256']==sha(current/'pack-report.json'),
          f'Refusing to replace existing unmanaged reader: {current}')

def promote(work, stage, current, rename=None):
    if rename is None:
        rename = Path.rename
    fresh, previous = stage/'new', stage/'previous'
    regular_tree(work,stage)
    check(stage.parent==work and stage.name.startswith(PREFIX) and current==work/CURRENT and
          (fresh/MARK).is_file() and not exists(previous), 'Unexpected promotion path')
    managed(work,current)
    try:
        if exists(current):
            rename(current,previous)
        check(not exists(current), f'Stable directory became occupied: {current}')
        rename(fresh,current)
    except BaseException as original:
        if exists(previous):
            try:
                check(not exists(current), f'Stable directory became occupied: {current}')
                rename(previous,current)
            except BaseException as recovery:
                raise RuntimeError(f'Promotion failed; preserved old pack for recovery: {previous}; {recovery}') from original
        raise

def cleanup(work,stage):
    check(stage.parent==work and stage.name.startswith(PREFIX), 'Refusing invalid scratch cleanup')
    regular_tree(work,stage)
    shutil.rmtree(stage)

def sync_site_data(root, pack, stage):
    """Refresh the normal reader from the validated build's runtime data only."""
    src = pack/'data'
    target = root/APP/'data'
    regular_tree(root, target)
    manifest = js(src/'manifest.js', 'SWHY_MANIFEST')
    check(manifest['sourceMode'] == 'verified-reader-v1', 'Expected verified reader data')
    files = [Path(name) for name in SITE_DATA]
    files.extend(Path('vols')/physical(stem.removeprefix('《十万个为什么》')+'.js')
                 for stem in manifest['builtIds'])
    expected_volumes = set((target/'vols').glob('*.js'))
    check(expected_volumes == {target/file for file in files if file.parent == Path('vols')},
          'Site volume files do not match the verified build')
    staged = stage/'site-data'
    for file in files:
        out = staged/file
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src/file, out)
    # The site needs the article data, not the offline review inventory or marker.
    manifest.pop('private', None)
    (staged/'manifest.js').write_text('window.SWHY_MANIFEST='+json.dumps(
        manifest, ensure_ascii=False, separators=(',', ':'))+';\n', encoding='utf-8', newline='\n')
    for file in [*files, Path('manifest.js')]:
        dest = target/file
        # Stage the replacement beside its destination so it inherits the site's
        # permissions, including on Windows when .work has a private ACL.
        with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as pending:
            path = Path(pending.name)
            try:
                with (staged/file).open('rb') as source:
                    shutil.copyfileobj(source, pending)
                pending.close()
                os.replace(path, dest)
            finally:
                pending.close()
                path.unlink(missing_ok=True)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--repo',default='.')
    ap.add_argument('--revision',default='HEAD')
    mode=ap.add_mutually_exclusive_group()
    mode.add_argument('--validate-only',action='store_true',help='Build and validate without changing current')
    mode.add_argument('--sync-site-data',action='store_true',help='Also refresh the tracked browser data from this same build')
    args=ap.parse_args()
    root=Path(args.repo).resolve(strict=True)
    sys.path.insert(0,str(root/APP/'tools'))
    from build_verified_reader import resolve_repo,reject_links,under_work
    root=resolve_repo(root)
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    os.environ['PYTHONIOENCODING'] = 'utf-8'
    raw=args.revision
    commit=git(root,'rev-parse','--verify','--end-of-options',raw+'^{commit}')
    check(COMMIT_RE.fullmatch(commit),'Revision did not resolve to an immutable commit')
    work=root/APP/'.work'
    current=under_work(root,work/CURRENT)
    reject_links(root,work)
    check(work.is_dir(),'Local ignored work directory is missing')
    for p in (current,work/LOCK):
        subprocess.run(['git','-C',str(root),'check-ignore','--quiet','--',p.relative_to(root).as_posix()],check=True)
    with lock(work):
        if not args.validate_only:
            managed(work,current)
        stage=Path(tempfile.mkdtemp(prefix=PREFIX,dir=work))
        pack=stage/'new'
        promoted=False
        try:
            tools=root/APP/'tools'
            subprocess.run([sys.executable,'-B',str(tools/'build_verified_reader.py'),
                            '--repo',str(root),'--revision',commit,'--knowledge-pilot',
                            '--output',str(pack)],cwd=root,check=True)
            subprocess.run([sys.executable,'-B',str(tools/'build_exclusion_review_index.py'),
                            '--reader-dir',str(pack)],cwd=root,check=True)
            marker=validate(root,pack,commit)
            if not args.validate_only:
                with (pack/MARK).open('x',encoding='utf-8') as f:
                    json.dump(marker,f,indent=2)
                promote(work,stage,current)
                promoted=True
                if args.sync_site_data:
                    sync_site_data(root,current,stage)
        except BaseException:
            # A remaining previous pack means rollback failed; never delete it.
            if not exists(stage/'previous'):
                cleanup(work,stage)
            raise
        else:
            try:
                cleanup(work,stage)
            except OSError as err:
                if promoted:
                    raise RuntimeError(f'New reader active at {current/"index.html"}; temporary cleanup failed at {stage}: {err}') from err
                raise
    print(f'Validated {commit}' if args.validate_only else str(current/'index.html'))

if __name__=='__main__':
    try:
        main()
    except (OSError,ValueError,KeyError,RuntimeError,subprocess.CalledProcessError) as err:
        sys.exit(f'Reader refresh refused: {err}')
