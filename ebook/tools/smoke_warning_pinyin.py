"""Check warning pinyin through the offline reader entry point in isolated Edge profiles."""
import argparse
import functools
import html
import json
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import re
import subprocess
import tempfile
from threading import Thread
from urllib.parse import quote, urlsplit

PROBE = r'''
(async function () {
 const $=id=>document.getElementById(id);
 const log=document.createElement('pre'); log.id='warning-probe'; document.body.append(log);
 const tests=[];
 const eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
 function check(name,result) {
    tests.push({name,ok:!!result});
    if(!result)throw new Error(name);
 }
 function base(node) {
    const d=node.cloneNode(true);
    d.querySelectorAll('rt,wbr').forEach(n=>n.remove());
    return d.textContent;
 }
 function rubyOK(node) {
    const han=base(node).match(/[\u4e00-\u9fff]/g)||[];
    const ruby=[...node.querySelectorAll('ruby')];
    return han.length>0 && ruby.length===han.length &&
      ruby.every((r,i)=>r.firstChild.nodeValue===han[i] && r.querySelector('rt')?.textContent.trim());
 }
 function until(fn) {
    const immediate=fn();
    if(immediate)return Promise.resolve(immediate);
    // Readiness changes are DOM-driven. Edge's virtual time can run a polling
    // budget out before the local HTTP server finishes serving the volume.
    return new Promise((resolve,reject)=>{
      const observer=new MutationObserver(()=>{
        try { const value=fn(); if(value) { stop(); resolve(value); } }
        catch(error) { stop(); reject(error); }
      });
      const timeout=setTimeout(()=>{
        stop();
        reject(new Error('Article did not load: '+location.hash+'; current title='+$('article-title').textContent));
      },25000);
      function stop() { observer.disconnect(); clearTimeout(timeout); }
      observer.observe($('paper'),{childList:true,subtree:true,characterData:true,attributes:true});
    });
 }
 function warningSurfaces(a) {
    const top=$('content').querySelector('.article-safety-lead');
    const inline=[...$('content').querySelectorAll('.historical-context .modern-note-safety')];
    return {top,inline,warns:top?[top,...inline]:inline,blocks:a.blocks.filter(b=>b.notice)};
 }
 function noteCard(a) {
    return [...$('modern-notes').querySelectorAll('.modern-note')].find(card=>
      card.querySelector('.modern-note-text')?.textContent===a.editorialModernNote.text);
 }
 function hrefs(a) {
    return [...noteCard(a).querySelectorAll('.modern-note-source')].map(x=>[x.href,x.getAttribute('rel'),x.getAttribute('target')]);
 }
 async function test(aid,status,moved=false) {
    const vol='《十万个为什么》'+aid.split(':')[0];
    location.hash='v='+encodeURIComponent(vol)+'&id='+encodeURIComponent(aid)+'&py=1'+(moved?'&notes=0':'&notes=1');
    const a=await until(()=>{
      const row=window.SWHY_VOL?.[vol]?.articles.find(v=>v.sourceId===aid);
      if(!row || $('article-title').textContent!==row.title || !row.editorialModernNote)return null;
      return !$('modern-notes').hidden && noteCard(row) ? row : null;
    });
    check(aid+' registry',a.verification.status===status);
    let s=warningSurfaces(a);
    const lead=!moved && a.editorialModernNote.warning && !s.blocks.some(b=>b.notice===a.editorialModernNote.warning);
    const warningTexts=[...(lead?[a.editorialModernNote.warning]:[]),...s.blocks.map(b=>b.notice)];
    const warnPys=[...(lead?[a.editorialModernNote.warningPy]:[]),...s.blocks.map(b=>b.noticePy)];
    const reminder='此处也适用前面的安全提示。';
    const repeated=s.blocks.map((b,i)=>status==='verified' && b.notice===a.editorialModernNote.warning &&
      s.blocks.slice(0,i).some(prior=>prior.notice===b.notice));
    const visibleInline=s.blocks.map((b,i)=>repeated[i]?reminder:b.notice);
    const visibleWarnings=[...(lead?[a.editorialModernNote.warning]:[]),...visibleInline];
    const links=hrefs(a), footer=$('modern-notes');
    check(aid+' warning surfaces rendered',s.inline.length>0 && s.warns.length===warningTexts.length && links.length>0);
    check(aid+' modern explanation shown once in unified bottom section',
      footer.querySelectorAll('h2').length===1 && footer.querySelector('h2').textContent==='现代补注 · 非原书内容' &&
      !$('notes').querySelector('.progress-card') &&
      !!($('content').compareDocumentPosition(footer)&Node.DOCUMENT_POSITION_FOLLOWING) &&
      [...footer.querySelectorAll('.modern-note-text')].filter(p=>p.textContent===a.editorialModernNote.text).length===1);
    if(moved) {
      check(aid+' editorial placement and no second warning after notes disabled',
        a.editorialModernNote.placement==='progress' && !s.top &&
        !noteCard(a).textContent.includes(a.editorialModernNote.warning));
    }
    const expectedSources=moved ?
      ['https://science.nasa.gov/sun/sunspots/','https://eclipse.aas.org/eye-safety','https://eclipse.aas.org/eye-safety/projection'] :
      a.editorialModernNote.sources.map(x=>x.url);
    check(aid+' science and safety sources remain accessible',
      eq(links.map(x=>x[0]),expectedSources) &&
      links.every(x=>x[1]==='noopener noreferrer' && x[2]==='_blank'));
    check(aid+' warning pinyin aligned in data',warnPys.every((py,i)=>py.split(' ').length===warningTexts[i].match(/[\u4e00-\u9fff]/g).length));
    check(aid+' warning and heading ruby on',s.warns.every((w,i)=>rubyOK(w.querySelector('p')) &&
      (visibleWarnings[i]===reminder?!!w.querySelector('[data-safety-reference]'):rubyOK(w.querySelector('h3,strong'))) &&
      base(w.querySelector('p'))===visibleWarnings[i]));
    const jump=$('content').querySelector('[data-safety-reference]');
    if(jump) {
      const hash=location.hash;
      jump.click();
      check(aid+' safety reminder keeps the article route and focuses the warning',
        location.hash===hash && document.activeElement.id==='article-safety-note');
    }
    check(aid+' existing accessibility and yellow emphasis',
      (lead ? s.top?.getAttribute('aria-label')==='安全提示' : !s.top) &&
      s.warns.every(w=>w.getAttribute('role')==='note' && getComputedStyle(w).backgroundColor==='rgb(255, 244, 214)'));
    check(aid+' original adjacent quotes intact',s.blocks.every((b,i)=>{
      const next=s.inline[i].nextElementSibling;
      return b.asset?next.tagName==='IMG' && next.getAttribute('alt')===b.text:next.tagName==='BLOCKQUOTE' && base(next)===b.text;
    }));
    if ($('btn-print')) $('btn-print').click();
    else window.dispatchEvent(new Event('beforeprint'));
    const printArea=$('print-area');
    const printed=[...printArea.querySelectorAll('.modern-note-safety')];
    const printLead=printArea.querySelector('.article-safety-lead');
    check(aid+' printed warnings plain and unchanged with toggle on',printed.length===visibleWarnings.length &&
      printed.every((w,i)=>!w.querySelector('ruby,rt') && w.querySelector('p').textContent===visibleWarnings[i]));
    check(aid+' printed lead appears once before the original only when needed',lead ?
      printArea.querySelectorAll('.article-safety-lead').length===1 && printed[0]===printLead &&
      printLead.previousElementSibling?.textContent==='正文' && printLead.getAttribute('role')==='note' &&
      printLead.getAttribute('aria-label')==='安全提示' &&
      printLead.querySelector('strong')?.textContent==='安全提示 · 非原书内容' : !printLead);
    $('btn-pinyin').click();
    s=warningSurfaces(a);
    check(aid+' heading and body plain when off',s.warns.every((w,i)=>!w.querySelector('ruby,rt') &&
      w.querySelector('p').textContent===visibleWarnings[i] && (visibleWarnings[i]===reminder ||
        w.querySelector('h3,strong')?.textContent==='安全提示 · 非原书内容')));
    check(aid+' source links unchanged when off',eq(links,hrefs(a)));
    $('btn-pinyin').click();
    s=warningSurfaces(a);
    check(aid+' ruby restored when toggled back on',s.warns.every(w=>rubyOK(w.querySelector('p'))));
  }
  async function testMergedMath() {
    const aid='数学_1:031', vol='《十万个为什么》数学_1';
    location.hash='v='+encodeURIComponent(vol)+'&id='+encodeURIComponent(aid)+'&py=1&notes=1';
    const section=$('modern-notes'), notes=$('notes');
    const card=await until(()=>{
      const article=window.SWHY_VOL?.[vol]?.articles.find(v=>v.sourceId===aid);
      if(!article || $('article-title').textContent!==article.title || section.hidden) return null;
      return [...section.querySelectorAll('.modern-note')].find(n=>n.textContent.includes('126＋126＝252'));
    });
    check(aid+' one visible modern note heading and no empty legacy footer or badge',
      document.querySelectorAll('.paper .modern-notes:not([hidden]) h2').length===1 &&
      section.querySelector('h2').textContent==='现代补注 · 非原书内容' &&
      notes.querySelector('.note-card') && !notes.querySelector('.progress-card,.badge,.editorial-progress-note') &&
      !notes.textContent.includes('低频友好') &&
      !notes.textContent.includes('低频提示'));
    check(aid+' original sourced correction and provenance retained',
      card.textContent.includes('原书插图照录') &&
      card.querySelector('.modern-note-meta')?.textContent==='助手编写' &&
      card.querySelector('a.modern-note-source')?.href==='https://openstax.org/books/college-algebra-2e/pages/9-6-binomial-theorem');
    $('btn-notes').click();
    check(aid+' guide toggle does not hide modern notes',
      !notes.querySelector('.note-card') && !section.hidden && section.textContent.includes('126＋126＝252'));
  }
  try {
    await test('地学_1:061','verified');
    await test('天文_1:062','editorial_excerpt');
    await test('天文_1:056','editorial_excerpt',true);
    if(window.SWHY_MANIFEST?.contextNoteArticleIds?.includes('地学_1:035')) {
      await test('地学_1:035','verified');
    }
    await testMergedMath();
    log.dataset.result='pass';
  } catch(e) {
    log.dataset.result='fail';
    tests.push({error:String(e)});
  }
  log.textContent=JSON.stringify(tests);
})();
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reader-dir', required=True, type=Path,
                        help='Fresh standalone reader built with contextual safety and excerpts')
    parser.add_argument('--edge', type=Path,
                        help='Microsoft Edge executable if not installed in the usual Windows locations')
    args = parser.parse_args()
    pack = args.reader_dir.resolve(strict=True)
    if not (pack / 'pack-report.json').is_file():
        parser.error('Pass an isolated verified-reader build')
    index = (pack / 'index.html').read_text(encoding='utf8')
    if index.count('</body>') != 1:
        parser.error('Unrecognized reader entry point')
    page = index.replace('</body>', '<script>' + PROBE + '</script>\n</body>').encode('utf8')

    class Handler(SimpleHTTPRequestHandler):
        def do_GET(self):
            if urlsplit(self.path).path in ('/', '/index.html'):
                self.send_response(200)
                self.send_header('Content-Type', 'text/html; charset=utf-8')
                self.send_header('Content-Length', str(len(page)))
                self.end_headers()
                self.wfile.write(page)
                return
            super().do_GET()

        def translate_path(self, path):
            candidate = Path(super().translate_path(path)).resolve()
            return str(candidate if candidate.is_relative_to(pack) else pack / '.not-served')

        def log_message(self, _format, *_args):
            pass

    windows_candidates = (
        Path(r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'),
        Path(r'C:\Program Files\Microsoft\Edge\Application\msedge.exe'),
    )
    edge = args.edge or next((p for p in windows_candidates if p.is_file()), None)
    if edge is None or not edge.is_file():
        parser.error('Microsoft Edge not found; supply --edge')
    results = {}
    with ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Handler, directory=str(pack))) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = (f'http://127.0.0.1:{server.server_address[1]}/index.html#v=' +
                   quote('《十万个为什么》地学_1') + '&id=' + quote('地学_1:061') + '&py=1')
            for label, size in [('desktop', '1280,900'), ('narrow', '390,844')]:
                with tempfile.TemporaryDirectory(prefix='swhy-warning-edge-') as profile:
                    run = subprocess.run([
                        str(edge), '--headless=new', '--disable-gpu', '--disable-background-networking',
                        '--no-first-run', '--no-default-browser-check', '--disable-extensions',
                        '--user-data-dir=' + profile, '--window-size=' + size,
                        '--virtual-time-budget=60000', '--dump-dom', url,
                    ], capture_output=True, timeout=90)
                dom = run.stdout.decode('utf8', errors='replace')
                match = re.search(r'<pre id="warning-probe" data-result="([^"]+)">([\s\S]*?)</pre>', dom)
                if not match:
                    raise SystemExit(f'{label}: no completed warning probe (Edge exit {run.returncode})')
                checks = json.loads(html.unescape(match[2]))
                results[label] = len(checks)
                if match[1] != 'pass':
                    raise SystemExit(f'{label}: {json.dumps(checks, ensure_ascii=False)}')
        finally:
            server.shutdown()
            thread.join()
    print(json.dumps({'status': 'pass', 'checks': results}, ensure_ascii=False))


if __name__ == '__main__':
    main()
