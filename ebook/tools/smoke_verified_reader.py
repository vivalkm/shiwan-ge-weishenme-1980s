"""Smoke-test an isolated verified reader build on native Edge, without altering it."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import html
import json
import mimetypes
import os
from pathlib import Path
from repo_paths import APP, logical, physical
import re
import subprocess
import tempfile
from threading import Thread
from urllib.parse import unquote, urlencode, urlsplit

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--reader-dir', type=Path, required=True, help='New, isolated verified build directory')
parser.add_argument('--mobile', action='store_true', help='Test with a narrow viewport')
args = parser.parse_args()
ROOT = Path(subprocess.check_output(['git','rev-parse','--show-toplevel'],encoding='utf-8').strip()).resolve()
PACK = args.reader_dir.resolve(strict=True)
if not PACK.is_dir() or PACK == ROOT or PACK == ROOT / APP:
    parser.error('Pass a distinct output directory, not the working checkout')

def need(x, msg):
    if not x:
        raise ValueError(msg)
def git(rel):
    return subprocess.check_output(['git','show',f'{REV}:{APP}/{physical(rel)}'],cwd=ROOT)
def js(x):
    return json.dumps(x, ensure_ascii=False, separators=(',',':'))
def read_js(rel):
    raw=(PACK/rel).read_text(encoding='utf8')
    return json.loads(raw.partition('=')[2].strip().removesuffix(';'))

manifest=read_js('data/manifest.js')
REV=manifest['commit']
need(re.fullmatch('[a-f0-9]{40}',REV),'unexpected data revision')
expected_commit=subprocess.check_output(['git','rev-parse',f'{REV}^{{commit}}'],cwd=ROOT,encoding='utf-8').strip()
need(REV==expected_commit,'unknown source revision')
need(manifest['private'] is True and 'verified' in manifest['sourceMode'],'unexpected distribution classification')
volumes={logical(f.stem):read_js('data/vols/'+f.name) for f in (PACK/'data/vols').glob('*.js')}
all_active={a['sourceId']:a for d in volumes.values() for a in d['articles']}
need(all_active,'verified reader has no article bodies')
need(sum(len(x['articles']) for x in volumes.values())==len(all_active),'duplicate active identities')
historic={aid:m for d in volumes.values() for aid,m in d['historicalRoutes']['byId'].items()}
blocked={aid:m for aid,m in historic.items() if m['n'] is None}
need(not (set(blocked)&set(all_active)) and not any(m['scanAllowed'] for m in historic.values()),
     'withheld identity/body/public scan leak')
search_rows=read_js('data/search.js')
verification=manifest['verification']
statuses={aid:a['verification']['status'] for aid,a in all_active.items()}
need(set(statuses.values()) <= {'verified','editorial_excerpt'},'Unexpected reader verification state')
need(verification['verifiedArticles']==sum(s=='verified' for s in statuses.values())
     and verification.get('renderedArticles',len(all_active))==len(all_active)
     and verification['totalArticles']==len(historic)
     and verification['identityOnly']==len(blocked)
     and verification['scanFilesIncluded'] is False,
     'manifest and filtered content disagree')
need(set(historic)==set(all_active)|set(blocked),'historical map disagrees with verified content')
need(len(search_rows)==len(all_active) and {r[5] for r in search_rows}==set(all_active),'search includes non-approved article')
need(not any(p.is_symlink() or p.suffix.lower() in {'.pdf','.zip','.sqlite3'} for p in PACK.rglob('*')),'verified build includes a symlink or archive payload')
need(not any((PACK/p).exists() for p in ('export','source','review','corrections','docs')), 'unexpected unfiltered working tree content')
need(all(all_active[aid]['pendingLinks'] for aid in ('动物_2:106','动物_2:128')), 'ambiguous links unexpectedly missing or promoted')
targets=['物理_1:121','化学_1:001','化学_1:136','天文_1:110','天文_1:137',
         '动物_1:080','动物_1:143','动物_2:106','数学_1:001','数学_1:116']
if manifest.get('knowledgePilotVersion') == 1:
    targets+=['天文_1:129','气象_1:045','数学_1:005']
if manifest.get('modernNotesVersion') == 1:
    targets += ['天文_1:047','天文_1:082','天文_1:114']
pinyin_helper='assets/reader-pinyin.js' in (PACK/'index.html').read_text(encoding='utf8')
if pinyin_helper:
    targets += ['动物_1:007','动物_1:012','植物_1:001','天文_1:004','数学_1:056']
vol=lambda sid:'《十万个为什么》'+sid.split(':')[0]
def slim(aid):
    a=all_active[aid]
    return dict(id=aid,v=vol(aid),title=a['title'],p=a['page'],n=a['historicalOrdinal'],dense=a['n'])
expect={i:slim(i) for i in targets}
for aid in targets:
    # This reads only the verified representative sources named above.
    v,num=aid.split(':')
    src=json.loads(git(f'source/articles/{v}/{num}.json').decode('utf8'))
    a=all_active[aid]
    recovered=[b['text'] for b in src['blocks']]
    need([b['text'] for b in a['blocks']]==recovered and a['paras']==recovered
          and a['title']==src['title'] and a['author']==src['author'], 'committed original block mismatch: '+aid)
    expect[aid]['paras']=recovered
    expect[aid]['author']=src['author']

held_id=next(aid for aid in volumes['动物_1']['historicalRoutes']['byOrdinal'][1:] if aid in blocked)
held=blocked[held_id]
held_page=next(p for p,key in enumerate(volumes['动物_1']['historicalRoutes']['byPage'])
               if key in blocked and volumes['动物_1']['historicalRoutes']['pageMode'][p]=='scan_only')
figure_hashes={}
for row in all_active.values():
    for b in row['blocks']:
        if b.get('asset'):
            figure_hashes[physical(b['asset'])]=b.get('asset_sha256')
contexts=read_js('data/illus.js')
known_images={physical(x['src']) for opts in contexts.values() for fs in opts.values() for x in fs} | set(figure_hashes)
art=all_active['动物_2:106']
ill=[physical(b['asset']) for b in art['blocks'] if b['kind']=='illustration']
math_asset=next(physical(b['asset']) for b in all_active['数学_1:001']['blocks'] if b['kind']=='equation' and b.get('asset'))
math_text=next(b['text'] for b in all_active['数学_1:116']['blocks'] if b['kind']=='equation' and not b.get('asset'))
stable=next((x,link) for x in all_active.values() for link in x['stableLinkCandidates']
            if all(l['t']!=link['t'] for l in x['links']))
stable_request=dict(source=slim(stable[0]['sourceId']), target=slim(stable[1]['sourceId']), title=stable[1]['t'])
proof=dict(mobile=args.mobile,pinyinHelper=pinyin_helper,searchFieldsVersion=manifest.get('searchFieldsVersion'),knowledgePilotVersion=manifest.get('knowledgePilotVersion'),modernNotesVersion=manifest.get('modernNotesVersion'),E=expect, withheld=dict(id=held_id,n=held['historicalOrdinal'],p=held_page,v=vol(held_id)),
           ill=ill,mathAsset=math_asset,mathText=math_text,stable=stable_request,
           pending=all_active['动物_2:106']['pendingLinks'][0]['v'] if all_active['动物_2:106']['pendingLinks'] and
              'v' in all_active['动物_2:106']['pendingLinks'][0] else None)

index=(PACK/'index.html').read_text(encoding='utf8')
need(index.count('</body>') == 1 and 'assets/reader-routes.js' in index, 'untracked or malformed reader shell')
index=index.replace('</body>','<script src="probe.js"></script>\n</body>',1)
probe='window.PROBE='+js(proof)+';\n'+r'''
(function () {
  const {E,withheld,ill,mathAsset,mathText,stable,mobile,searchFieldsVersion,knowledgePilotVersion,modernNotesVersion,pinyinHelper}=window.PROBE;
  const id=s=>'id='+encodeURIComponent(s);
  const make=(v,field)=>'#v='+encodeURIComponent(v)+'&'+field;
  const title=()=>document.getElementById('article-title').textContent;
  const content=document.getElementById('content');
  const log=document.createElement('pre');log.id='route-proof-result';log.dataset.status='running';document.body.appendChild(log);
  const checks=[];
  const hashHas=r=>location.hash.includes(id(r.id));
  const href=()=>document.getElementById('page-foot').querySelector('a')?.getAttribute('href')||'';
  function original(r) {
    if(title()!==r.title || !hashHas(r))return false;
    const blocks=Array.from(content.children).filter(e=>/^(P|PRE|H3)$/.test(e.tagName));
    const text=blocks.map(node=>{const copy=node.cloneNode(true);copy.querySelectorAll('rt,wbr').forEach(e=>e.remove());return copy.textContent;});
    const author=r.author ? content.querySelector('.author')?.textContent==='（'+r.author+'）' : !content.querySelector('.author');
    return author && JSON.stringify(text)===JSON.stringify(r.paras);
  }
  function select(r, extra='') {location.hash=make(r.v,id(r.id)+extra);}
  async function wait(predicate) {for(let i=0;i<125;i++){if(predicate())return;await new Promise(r=>setTimeout(r,24));}throw new Error('unmet check at '+location.hash);}
  async function run(name, fn, predicate) {fn();await wait(predicate);checks.push(name);}
  function blocked() {const n=document.getElementById('route-unavailable');return n && n.textContent.includes('未收录') && !n.querySelector('a');}
  function loaded(src) {return Array.from(content.querySelectorAll('img')).some(e=>e.getAttribute('src')===src&&e.complete&&e.naturalWidth>0);}
  (async function(){
    const [phy,c1,c2,a1,a2,s1,s2,fig,m1,m2]=Object.values(E);
    await run('restored Physics opening ID, ordinal, footer and exact committed text',()=>{},
      ()=>original(phy)&&document.getElementById('page-no').value==='1'&&!href());
    await run('private build exposes neither whole-book export nor original PDFs',()=>{},
      ()=>!Array.from(document.querySelectorAll('a[href]')).some(a=>!a.closest('[hidden]')&&a.getClientRects().length&&/\\.pdf(?:[#?]|$)|^export\//i.test(a.getAttribute('href'))));
    if(mobile){
      await run('mobile TOC control toggles the narrow layout',()=>{
        const t=document.getElementById('btn-toc'), l=document.getElementById('layout');
        if(l.classList.contains('no-toc'))t.click();
      },()=>matchMedia('(max-width:899px)').matches && !document.getElementById('layout').classList.contains('no-toc'));
      document.getElementById('btn-toc').click();
    }
    await run('Chemistry split first ID and exact source text beat contradictory page',()=>select(c1,'&p=2&n=2'),()=>original(c1));
    await run('Chemistry split second distinct ID, original page fallback and exact text',()=>{location.hash=make(c2.v,'p=2');},()=>original(c2));
    await run('Astronomy Altair/Vega exact original text and stable ID on printed 244',()=>select(a1,'&p=245'),()=>original(a1));
    await run('Astronomy nebula original legacy page and separate ID on printed 245',()=>{location.hash=make(a2.v,'p=245');},()=>original(a2));
    await run('cold shared printed page opens first original Animals I identity',()=>{location.hash=make(s1.v,'p=140');},()=>original(s1));
    await run('independent shared-page entry remains reachable by exact stable ID',()=>select(s2,'&n='+s1.n),()=>original(s2));
    await run('historical ordinal differs from dense position without shifting bookmarked target',()=>{location.hash=make(s2.v,'n='+s2.n);},
      ()=>original(s2)&&Number(document.getElementById('page-no').value)===s2.dense&&new URLSearchParams(location.hash.slice(1)).get('n')===String(s2.n));
    await run('old excluded ordinal shows unavailable notice and retains historical identity',()=>{location.hash=make(withheld.v,'n='+withheld.n);},
      ()=>blocked()&&location.hash.includes(id(withheld.id)));
    await run('old scan-only held folio shows no direct held-page link or replacement body',()=>{location.hash=make(withheld.v,'p='+withheld.p);},
      ()=>blocked()&&new URLSearchParams(location.hash.slice(1)).get('p')===String(withheld.p));
    await run('restored original figure assets and full approved Animal II article render',()=>select(fig),()=>original(fig)&&ill.every(loaded));
    await run('original formula scan asset and approved exact equation text load',()=>select(m1),()=>original(m1)&&loaded(mathAsset));
    await run('inline math equations and tables retain exact searchable text',()=>select(m2),
      ()=>original(m2)&&Array.from(content.querySelectorAll('pre')).some(e=>e.textContent===mathText));
    const search=document.getElementById('search');
    if(searchFieldsVersion===1){
      checks.push('search fields are absent before the first query');
      if(window.SWHY_SEARCH_FIELDS || performance.getEntriesByType('resource')
           .some(x=>new URL(x.name).pathname.endsWith('/data/search-fields.js'))) throw Error('focused fields loaded eagerly');
    }
    await run('plain input without Enter returns the restored Astronomy ID',()=>{
      search.value=a2.title;
      search.dispatchEvent(new InputEvent('input',{bubbles:true,inputType:'insertText',data:a2.title}));
    },()=>Array.from(document.querySelectorAll('a.global-item')).some(
      e=>e.firstChild?.textContent.trim()===a2.title&&e.getAttribute('href').includes(id(a2.id))));
    await run('real result click restores Astronomy exact stable ID and approved text',()=>{
      Array.from(document.querySelectorAll('.global-item')).find(e=>e.firstChild?.textContent.trim()===a2.title).click();
    },()=>original(a2));
    await run('sidebar keeps all-volume results after opening a match',()=>{},
      ()=>search.value===a2.title&&Array.from(document.querySelectorAll('a.global-item'))
        .some(e=>e.getAttribute('href').includes(id(a2.id)))&&!document.querySelector('#toc-list .toc-item'));
    await run('pinyin redraw preserves the all-volume result list and keyword',()=>document.getElementById('btn-pinyin').click(),
      ()=>search.value===a2.title&&Array.from(document.querySelectorAll('a.global-item'))
        .some(e=>e.getAttribute('href').includes(id(a2.id))));
    document.getElementById('btn-pinyin').click();
    await run('clearing search restores the current volume contents',()=>{
      search.value='';search.dispatchEvent(new Event('input',{bubbles:true}));
    },()=>!document.querySelector('#toc-list .global-item')&&!!document.querySelector('#toc-list .toc-item'));
    search.dispatchEvent(new CompositionEvent('compositionstart',{bubbles:true}));
    search.value=a2.title;
    search.dispatchEvent(new InputEvent('input',{bubbles:true,inputType:'insertCompositionText',data:a2.title,isComposing:true}));
    // An IME Enter can arrive without KeyboardEvent.isComposing; the field must still wait for commit.
    search.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true,cancelable:true}));
    await new Promise(r=>setTimeout(r,260));
    if(document.querySelector('#toc-list .global-head, #toc-list .global-item') || !document.querySelector('#toc-list .toc-item'))
      throw Error('sidebar search changed before the IME committed');
    checks.push('provisional IME text and Enter do not run global search');
    await run('compositionend alone runs global search with the committed text',()=>{
      search.dispatchEvent(new CompositionEvent('compositionend',{bubbles:true,data:a2.title}));
    },()=>Array.from(document.querySelectorAll('a.global-item')).some(
      e=>e.firstChild?.textContent.trim()===a2.title&&e.getAttribute('href').includes(id(a2.id))));
    await run('clearing the committed query restores the volume contents',()=>{
      search.value='';search.dispatchEvent(new Event('input',{bubbles:true}));
    },()=>!document.querySelector('#toc-list .global-item')&&!!document.querySelector('#toc-list .toc-item'));
    await run('reviewed stable-only exact-title suggestion renders without adding an unresolved editorial edge',()=>select(stable.source),
      ()=>hashHas(stable.source)&&Array.from(document.querySelectorAll('a.link-row .lt')).some(
        e=>e.textContent===stable.title&&e.parentElement.getAttribute('href').includes(id(stable.target.id))));
    await run('reviewed stable-only link jumps to exact approved target',()=>{
      Array.from(document.querySelectorAll('.link-row .lt')).find(e=>e.textContent===stable.title).parentElement.click();
    },()=>hashHas(stable.target)&&title()===stable.target.title);
    if(searchFieldsVersion===1){
      if(!window.SWHY_SEARCH_FIELDS) throw Error('focused search fields were not loaded');
      const query=q=>{search.value=q;search.dispatchEvent(new Event('input',{bubbles:true}));};
      const hits=()=>Array.from(document.querySelectorAll('a.global-item[href]'));
      const has=(e,sid)=>e.getAttribute('href').includes(id(sid));
      const top=(sid)=>hits()[0]&&has(hits()[0],sid);
      await run('matches across all volumes are ranked before the eighteen-result limit',()=>query('森林'),
        ()=>hits().slice(0,3).every(e=>e.firstChild?.textContent.includes('森林')) &&
        ['植物_2:135','植物_2:136','气象_1:043'].every(sid=>hits().slice(0,3).some(e=>has(e,sid))));
      await run('an original byline returns a stable verified article',()=>query('张曼丽'),
        ()=>hits().some(e=>has(e,fig.id)&&e.dataset.match==='author'&&e.querySelector('.match-kind')?.textContent.includes('作者')));
      await run('an original figure caption returns its exact stable article',()=>query('地衣的诞生'),
        ()=>top('植物_1:147')&&hits()[0].dataset.match==='caption'&&hits()[0].querySelector('.snip em')?.textContent==='地衣的诞生');
      await run('literal mixed scientific symbols find the original scanned formula',()=>query('0.8125（十进）=0.1101（二进）'),
        ()=>top(m2.id)&&hits()[0].dataset.match==='formula');
      await run('space-separated terms prioritize a title containing both terms',()=>query('分子 原子'),
        ()=>top(c1.id));
      await run('split title and original body terms match without pretending to be a quote',()=>query('二进位制 10111'),
        ()=>hits().slice(0,5).some(e=>has(e,m2.id)&&e.dataset.match==='context'));
      await run('a no-match text search neither returns a stale result nor a body',()=>query('量子香蕉测试'),
        ()=>hits().length===0&&document.getElementById('toc-list').textContent.includes('没有找到'));
      await run('real title or body match returns before checking a false boundary phrase',()=>query('森林'),
        ()=>hits().some(e=>has(e,'植物_2:135')));
      await run('search does not invent a phrase across original paragraphs',()=>query('物门”。自然界动'),
        ()=>hits().length===0&&document.getElementById('toc-list').textContent.includes('没有找到'));
      await run('changing the input before debounce shows only the latest query',()=>{
        query('森林');query(a2.title);
      },()=>top(a2.id)&&!hits().some(e=>has(e,'植物_2:135')));
      await run('clicking a ranked hit still renders the exact original article',()=>hits()[0].click(),()=>original(a2));
    }
    await run('verified reader never advertises an unbuilt export or scan',()=>{},
      ()=>document.getElementById('export-index')?.hidden && !document.getElementById('export-index')?.hasAttribute('href') && !href());
    const pilotButton=document.getElementById('pilot-toggle');
    const pilotShell=document.getElementById('pilot-shell');
    const pilotData=()=>performance.getEntriesByType('resource').filter(x=>new URL(x.name).pathname.endsWith('/data/knowledge-pilot.js')).length;
    if(knowledgePilotVersion===1){
      const astronomy=E['天文_1:129'], weather=E['气象_1:045'];
      const topicHits=()=>Array.from(document.querySelectorAll('a.pilot-topic-link[href]'));
      const contains=(a,sid)=>a.getAttribute('href').includes(id(sid));
      const input=q=>{const box=document.getElementById('pilot-query');box.value=q;box.dispatchEvent(new Event('input',{bubbles:true}));};
      if(mobile && document.getElementById('layout').classList.contains('no-toc'))document.getElementById('btn-toc').click();
      await run('eligible reader waits for explicit opt-in before loading editorial content',()=>{},
        ()=>pilotButton&&!pilotShell.hidden&&!pilotData()&&!window.SWHY_KNOWLEDGE_PILOT&&pilotButton.getAttribute('aria-expanded')==='false');
      await run('optional topic panel opens on user action',()=>pilotButton.click(),
        ()=>pilotData()===1&&pilotButton.getAttribute('aria-expanded')==='true'&&topicHits().length>=7);
      await run('an exact alias returns both solar-term articles by stable ID',()=>input('廿四个节气'),
        ()=>topicHits().length===2&&topicHits().some(a=>contains(a,astronomy.id))&&topicHits().some(a=>contains(a,weather.id)));
      await run('an unknown alias does not conflate unrelated expressions',()=>input('太阳日'),()=>topicHits().length===0);
      await run('restoring the alias restores the same two links',()=>input('廿四个节气'),
        ()=>topicHits().length===2&&topicHits().some(a=>contains(a,astronomy.id)));
      await run('topic link loads exact original article blocks',()=>topicHits().find(a=>contains(a,astronomy.id)).click(),()=>original(astronomy));
      await run('suggested links are in a separate editorial area',()=>{},()=>{
        const a=document.getElementById('pilot-related');
        return a&&!a.hidden&&!content.contains(a)&&a.textContent.includes('非原书内容')
          &&Array.from(a.querySelectorAll('a.pilot-related-link[href]')).some(link=>contains(link,weather.id));
      });
      await run('editorial suggestion links to the exact verified article',()=>{
        Array.from(document.querySelectorAll('#pilot-related a.pilot-related-link[href]')).find(a=>contains(a,weather.id)).click();
      },()=>original(weather));
    }else{
      await run('default verified reader neither exposes nor requests the topic pilot',()=>{},
        ()=>(!pilotShell||pilotShell.hidden)&&!pilotData()&&!window.SWHY_KNOWLEDGE_PILOT);
    }
    const save=document.getElementById('bookmark-save'), bookmarkPanel=document.getElementById('bookmark-panel');
    if(save && !save.closest('[hidden]')){
      const toggle=document.getElementById('bookmark-toggle');
      const c2=E['化学_1:136'], c1=E['化学_1:001'];
      const link=()=>document.querySelector('#bookmark-list a.bookmark-link[href]');
      const loadedBookmarkFile=()=>performance.getEntriesByType('resource')
        .filter(r=>new URL(r.name).pathname.endsWith('/assets/reader-bookmarks.js')).length;
      await run('explicit exact article is bookmarkable without eager helper or storage UI',()=>select(c2),
        ()=>original(c2)&&!save.disabled&&!loadedBookmarkFile()&&bookmarkPanel.hidden);
      await run('explicit save bookmarks only the exact split article',()=>save.click(),
        ()=>save.getAttribute('aria-pressed')==='true'&&loadedBookmarkFile()===1);
      await run('bookmark list contains the exact native link rather than its old page or sibling',()=>{
        if(bookmarkPanel.hidden)toggle.click();
      },()=>link()&&link().getAttribute('href').includes(id(c2.id))&&
          !Array.from(document.querySelectorAll('#bookmark-list a.bookmark-link[href]')).some(a=>a.getAttribute('href').includes(id(c1.id))));
      await run('held navigation cannot save a visible fallback article',()=>{location.hash=make(withheld.v,'n='+withheld.n);},
        ()=>blocked()&&save.disabled&&link()&&link().getAttribute('href').includes(id(c2.id)));
      await run('unknown stable ID cannot save another article',()=>{location.hash=make(withheld.v,id('动物_1:999'));},
        ()=>save.disabled&&link()&&link().getAttribute('href').includes(id(c2.id)));
      await run('explicit next verified route is no longer treated as a fallback',()=>select(c1),
        ()=>original(c1)&&!save.disabled&&save.getAttribute('aria-pressed')!=='true');
      await run('native bookmark navigation returns the correct original body',()=>link().click(),
        ()=>original(c2)&&!save.disabled&&save.getAttribute('aria-pressed')==='true');
      await run('reopened bookmark panel refreshes the verified list before removal',()=>{
        if(bookmarkPanel.hidden)toggle.click();
      },()=>!bookmarkPanel.hidden&&!save.disabled&&document.querySelector('#bookmark-list .bookmark-remove:not([disabled])'));
      await run('explicit remove clears the saved article without changing original display',()=>{
        document.querySelector('#bookmark-list .bookmark-remove').click();
      },()=>original(c2)&&!link()&&save.getAttribute('aria-pressed')!=='true');
    }
    const modernToggle=document.getElementById('modern-notes-toggle');
    const modernSection=document.getElementById('modern-notes');
    const showModern=()=>modernSection&&!modernSection.hidden&&modernSection.getClientRects().length>0;
    const modernData=()=>performance.getEntriesByType('resource')
      .filter(x=>new URL(x.name).pathname.endsWith('/data/modern-notes.js')).length;
    if(modernNotesVersion===1){
      const moon=E['天文_1:047'], pluto=E['天文_1:082'], black=E['天文_1:114'];
      const evidence=(year,host)=>showModern()&&!content.contains(modernSection)&&
        modernSection.textContent.includes('非原书内容')&&modernSection.textContent.includes(year)&&
        !!modernSection.querySelector('time[datetime="2026-12-17"]')&&
        Array.from(modernSection.querySelectorAll('a.modern-note-source[href]')).some(a=>{
          const u = new URL(a.getAttribute('href'));
          return u.protocol==='https:'&&u.hostname===host&&a.target==='_blank'&&a.relList.contains('noreferrer');
        });
      if(modernToggle){
        await run('older reader loads notes on explicit opt-in',()=>select(moon),
          ()=>original(moon)&&!showModern()&&!modernData()&&!window.SWHY_MODERN_NOTES);
        await run('opted-in note has a separate dated source',()=>modernToggle.click(),
          ()=>original(moon)&&evidence('2020','www.nasa.gov'));
      }else{
        await run('modern notes display automatically apart from the original',()=>select(moon),
          ()=>original(moon)&&evidence('2020','www.nasa.gov'));
      }
      let printCalls=0;
      const nativePrint=window.print; window.print=()=>{printCalls++;};
      try{
        await run('print path still contains only the original article, not modern notes',()=>document.getElementById('btn-print').click(),
          ()=>printCalls===1&&document.getElementById('print-area').textContent.includes(moon.title)&&
          !document.getElementById('print-area').textContent.includes('月面向阳处的水分子')&&
          !document.getElementById('print-area').querySelector('.modern-note-source'));
      }finally{window.print=nativePrint;}
      await run('classification note follows Pluto exact stable ID',()=>select(pluto),
        ()=>original(pluto)&&evidence('2006','www.iau.org')&&!modernSection.textContent.includes('克拉维乌斯'));
      await run('black-hole imaging note has the research collaboration citation',()=>select(black),
        ()=>original(black)&&evidence('2019','eventhorizontelescope.org'));
      await run('an unannotated verified article never inherits an annotation',()=>select(c1),
        ()=>original(c1)&&!showModern()&&!modernSection.querySelector('a'));
      await run('a withheld fallback does not show modern editorial content',()=>{location.hash=make(withheld.v,'n='+withheld.n);},
        ()=>blocked()&&!showModern());
      await run('returning to an annotated article restores its note',()=>select(moon),()=>original(moon)&&evidence('2020','www.nasa.gov'));
      if(modernToggle) await run('hiding annotations returns to the unaltered original text',()=>modernToggle.click(),
        ()=>original(moon)&&!showModern()&&modernToggle.getAttribute('aria-pressed')==='false');
    }else{
      await run('ordinary reader neither exposes nor requests modern annotations',()=>{},
        ()=>(!modernToggle||modernToggle.hidden||modernToggle.closest('[hidden]'))&&!showModern()&&!modernData()&&!window.SWHY_MODERN_NOTES);
    }
    if(pinyinHelper){
      const toggle=document.getElementById('btn-pinyin');
      const agate=E['动物_1:007'], slug=E['动物_1:012'], wilt=E['植物_1:001'], mixed=E['天文_1:004'], ambiguous=E['数学_1:056'];
      const blocks=()=>Array.from(content.children).filter(e=>/^(P|PRE|H3)$/.test(e.tagName));
      const base=()=>blocks().map(el=>{const copy=el.cloneNode(true);copy.querySelectorAll('rt,wbr').forEach(x=>x.remove());return copy.textContent;});
      const text=()=>base().join('\n');
      const rubies=()=>Array.from(content.querySelectorAll('ruby')).map(r=>[r.firstChild?.textContent,r.querySelector('rt')?.textContent]);
      const rubyPair=(a,x,b,y)=>{const rr=rubies();return rr.some((v,i)=>v[0]===a&&v[1]===x&&rr[i+1]?.[0]===b&&rr[i+1]?.[1]===y);};
      const sourceExact=(r,printed,word)=>r.paras.some(p=>p.includes(printed))&&hashHas(r)&&title()===r.title&&
        JSON.stringify(base())===JSON.stringify(r.paras.map(x=>x.replace(printed,word)));
      await run('joined scanned gloss becomes one exact syllable per character, not duplicate inline text',()=>{
        select(agate,'&py=1&kids=0');
      },()=>sourceExact(agate,'玛瑙〔mǎnǎo〕','玛瑙')&&rubyPair('玛','mǎ','瑙','nǎo'));
      await run('pinyin off hides the recognized gloss in the reader without deleting its characters',()=>toggle.click(),
        ()=>sourceExact(agate,'玛瑙〔mǎnǎo〕','玛瑙')&&rubies().length===0);
      let printCalls=0;
      const nativePrint=window.print; window.print=()=>{printCalls++;};
      try{
        await run('pinyin display does not remove the original printed gloss from print',()=>document.getElementById('btn-print').click(),
          ()=>printCalls===1&&document.getElementById('print-area').textContent.includes('玛瑙〔mǎnǎo〕'));
      }finally{window.print=nativePrint;}
      await run('toggle on restores the literal joined readings without a duplicate',()=>toggle.click(),
        ()=>sourceExact(agate,'玛瑙〔mǎnǎo〕','玛瑙')&&rubyPair('玛','mǎ','瑙','nǎo'));
      await run('a second joined gloss preserves the two adjacent Han positions',()=>select(slug,'&py=1'),
        ()=>sourceExact(slug,'蛞蝓〔kuòyú〕','蛞蝓')&&rubyPair('蛞','kuò','蝓','yú'));
      await run('the printed tone takes precedence over the generated tone',()=>select(wilt,'&py=1'),
        ()=>sourceExact(wilt,'萎蔫〔wěi niān〕','萎蔫')&&rubyPair('萎','wěi','蔫','niān'));
      await run('mixed explanation and tone-marked gloss are not silently removed',()=>select(mixed,'&py=0'),
        ()=>original(mixed)&&text().includes('〔zhū rú身材矮小的人〕'));
      await run('an uncertain parenthesized reading remains literal',()=>select(ambiguous,'&py=1'),
        ()=>original(ambiguous)&&text().includes('朒（róu）'));
      const exactLink=()=>Array.from(document.querySelectorAll('a.global-item[href]')).find(a=>a.getAttribute('href').includes(id(agate.id)));
      await run('raw scan gloss remains searchable by exact stable ID after the display fix',()=>{
        search.value='玛瑙〔mǎnǎo〕';search.dispatchEvent(new Event('input',{bubbles:true}));
      },()=>!!exactLink());
      await run('search opens the correct original article after the display fix',()=>exactLink().click(),
        ()=>sourceExact(agate,'玛瑙〔mǎnǎo〕','玛瑙')&&rubyPair('玛','mǎ','瑙','nǎo'));
    }
    log.dataset.status='pass';log.textContent=JSON.stringify(checks);
  })().catch(e=>{log.dataset.status='failure';log.textContent=JSON.stringify({checks,error:String(e)});});
})();
''';
static = {'index.html':index.encode('utf8'),'probe.js':probe.encode('utf8')}
shell = {'assets/app.css','assets/reader-routes.js','assets/app.js','assets/reader-search.js','assets/reader-knowledge.js','assets/reader-bookmarks.js','assets/reader-modern-notes.js','assets/reader-pinyin.js'}
data_files = {'data/'+f.relative_to(PACK/'data').as_posix() for f in (PACK/'data').rglob('*.js')}
requests=[]
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        rel=unquote(urlsplit(self.path).path).lstrip('/') or 'index.html'
        requests.append(rel)
        if rel in static:
            out=static[rel]
        elif rel in shell or rel in data_files or rel in known_images:
            path=(PACK/rel).resolve()
            if not path.is_relative_to(PACK.resolve()) or path.suffix.lower()=='.pdf' or not path.is_file():
                self.send_error(404);return
            out=path.read_bytes()
        else:
            if rel.lower().endswith('.pdf'):
                self.send_error(404,'Original scan files are not part of the approved reader preview')
            else:
                self.send_error(404)
            return
        self.send_response(200)
        self.send_header('Content-Type', mimetypes.guess_type(rel)[0] or 'application/octet-stream')
        self.send_header('Content-Length',str(len(out)))
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Security-Policy',"default-src 'self' data:; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'none'")
        self.end_headers();self.wfile.write(out)
    def log_message(self, fmt, *args): pass
edge=Path(os.environ['ProgramFiles(x86)'])/'Microsoft/Edge/Application/msedge.exe'
need(edge.is_file(),'Native Edge unavailable')
server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
thread=Thread(target=server.serve_forever,daemon=True);thread.start()
try:
    url=f'http://127.0.0.1:{server.server_port}/index.html#'+urlencode(dict(v=vol('物理_1:121'),id='物理_1:121'))
    with tempfile.TemporaryDirectory(prefix='verified-reader-edge-') as directory:
        profile=Path(directory).resolve()
        need(profile.is_relative_to(Path(tempfile.gettempdir()).resolve()),'unexpected browser profile path')
        run=subprocess.run([str(edge),'--headless=new','--disable-gpu','--disable-background-networking',
            '--disable-default-apps','--disable-sync','--disable-component-update','--disable-extensions','--disable-breakpad',
            '--disable-logging','--no-first-run','--no-default-browser-check','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1','--no-proxy-server',
            '--user-data-dir='+str(profile),'--window-size='+('390,844' if args.mobile else '1440,900'),'--virtual-time-budget=22000','--dump-dom',url],
            capture_output=True,encoding='utf8',errors='replace',timeout=85)
finally:
    server.shutdown();server.server_close();thread.join(timeout=5)
need(run.returncode==0,'Edge startup or command failed: '+str(run.returncode))
m=re.search(r'<pre id="route-proof-result" data-status="([^"]+)">(.*?)</pre>',run.stdout,re.S)
if m is None:
    heading=re.search(r'<title>([^<>]{1,120})</title>',run.stdout)
    raise ValueError('no browser result marker; paths='+repr(requests[:25])+' heading='+str(heading[1] if heading else None))
result=json.loads(html.unescape(m[2]))
if manifest.get('searchFieldsVersion') == 1:
    need(requests.count('data/search-fields.js') == 1,'focused index was not lazily fetched exactly once')
if manifest.get('knowledgePilotVersion') == 1:
    need(requests.count('data/knowledge-pilot.js') == 1,'opt-in metadata should load exactly once')
else:
    need(not any(s in requests for s in ('assets/reader-knowledge.js','data/knowledge-pilot.js')),'default reader requested optional pilot')
if manifest.get('modernNotesVersion') == 1:
    need(requests.count('data/modern-notes.js') == 1 and requests.count('assets/reader-modern-notes.js') == 1,
         'modern notes should load exactly once')
else:
    need(not any(s in requests for s in ('assets/reader-modern-notes.js','data/modern-notes.js')),
         'default reader requested modern notes')
need(not any(s.lower().endswith('.pdf') or s.startswith(('export/','source/','review/','corrections/')) for s in requests),'unexpected archive request')
output={'status':m[1],'checks':result,'tested_committed_articles':targets,
        'withheld_fixture':{'id':held_id,'ordinal':held['historicalOrdinal'],'folio':held_page},
        'approved_assets_observed':sorted(set(ill+[math_asset])&set(requests)),'original_pdf_requests':0,
        'hash':REV,'viewport':'mobile' if args.mobile else 'desktop','active_bodies':len(all_active),'withheld_identities':len(blocked)}
print(json.dumps(output,ensure_ascii=False,indent=2))
if m[1]!='pass': raise SystemExit(1)
need(len(output['approved_assets_observed'])==len(ill)+1,'missing approved image requests')
