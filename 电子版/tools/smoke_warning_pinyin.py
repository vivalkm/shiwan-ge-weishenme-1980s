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
 let prints=0;
 window.print=()=>{ prints++; };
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
 async function until(fn) {
    for(let k=0;k<100;k++){ const value=fn(); if(value)return value; await new Promise(r=>setTimeout(r,40)); }
    throw new Error('Article did not load');
 }
 function warningSurfaces(a) {
    const top=$('modern-notes').querySelector('.modern-note-safety');
    const inline=[...$('content').querySelectorAll('.modern-note-safety')];
    return {top,inline,warns:top?[top,...inline]:inline,blocks:a.blocks.filter(b=>b.notice)};
 }
 function hrefs(moved) {
    const area = moved ? $('notes').querySelector('.editorial-progress-note') : $('modern-notes');
    return [...area.querySelectorAll('.modern-note-source')].map(x=>[x.href,x.getAttribute('rel'),x.getAttribute('target')]);
 }
 async function test(aid,status,moved=false) {
    const vol='《十万个为什么》'+aid.split(':')[0];
    location.hash='v='+encodeURIComponent(vol)+'&id='+encodeURIComponent(aid)+'&py=1'+(moved?'&notes=0':'&notes=1');
    const a=await until(()=>{
      const row=window.SWHY_VOL?.[vol]?.articles.find(v=>v.sourceId===aid);
      if(!row || $('article-title').textContent!==row.title || !row.editorialModernNote)return null;
      if(moved ? !$('notes').querySelector('.editorial-progress-note') :
                   !$('modern-notes').querySelector('.modern-note-safety'))return null;
      return row;
    });
    check(aid+' registry',a.verification.status===status);
    let s=warningSurfaces(a);
    const warningTexts=[...(moved?[]:[a.editorialModernNote.warning]),...s.blocks.map(b=>b.notice)];
    const warnPys=[...(moved?[]:[a.editorialModernNote.warningPy]),...s.blocks.map(b=>b.noticePy)];
    const links=hrefs(moved);
    check(aid+' warning surfaces rendered',s.inline.length>0 && s.warns.length===warningTexts.length && links.length>0);
    if(moved) {
      const footer=$('notes').querySelector('.editorial-progress-note');
      check(aid+' modern explanation shown once at bottom with notes disabled',
        a.editorialModernNote.placement==='progress' && !s.top && $('modern-notes').hidden &&
        footer.closest('.progress-card').querySelector('.note-head').textContent.includes('当代科学进展 · 按主题补注') &&
        footer.querySelector('.modern-note-text').textContent===a.editorialModernNote.text &&
        !footer.textContent.includes(a.editorialModernNote.warning));
      check(aid+' NASA science and AAS safety sources remain accessible',
        eq(links.map(x=>x[0]),['https://science.nasa.gov/sun/sunspots/',
          'https://eclipse.aas.org/eye-safety','https://eclipse.aas.org/eye-safety/projection']) &&
        links.every(x=>x[1]==='noopener noreferrer' && x[2]==='_blank'));
    }
    check(aid+' warning pinyin aligned in data',warnPys.every((py,i)=>py.split(' ').length===warningTexts[i].match(/[\u4e00-\u9fff]/g).length));
    check(aid+' warning and heading ruby on',s.warns.every((w,i)=>rubyOK(w.querySelector('p')) &&
      rubyOK(w.querySelector('h3,strong')) && base(w.querySelector('p'))===warningTexts[i]));
    check(aid+' existing accessibility and yellow emphasis',
      (moved ? !s.top : s.top.getAttribute('aria-label')==='安全提示') &&
      s.warns.every(w=>w.getAttribute('role')==='note' && getComputedStyle(w).backgroundColor==='rgb(255, 244, 214)'));
    check(aid+' original adjacent quotes intact',s.blocks.every((b,i)=>{
      const next=s.inline[i].nextElementSibling;
      return b.asset?next.tagName==='IMG' && next.getAttribute('alt')===b.text:next.tagName==='BLOCKQUOTE' && base(next)===b.text;
    }));
    $('btn-print').click();
    const printed=[...$('print-area').querySelectorAll('.modern-note-safety')];
    check(aid+' printed warnings plain and unchanged with toggle on',printed.length===s.blocks.length &&
      printed.every((w,i)=>!w.querySelector('ruby,rt') && w.querySelector('p').textContent===s.blocks[i].notice));
    $('btn-pinyin').click();
    s=warningSurfaces(a);
    check(aid+' heading and body plain when off',s.warns.every((w,i)=>!w.querySelector('ruby,rt') &&
      w.querySelector('p').textContent===warningTexts[i] && w.querySelector('h3,strong').textContent===(!moved && i===0?'安全提示':'安全提示 · 非原书内容')));
    check(aid+' source links unchanged when off',eq(links,hrefs(moved)));
    $('btn-pinyin').click();
    s=warningSurfaces(a);
    check(aid+' ruby restored when toggled back on',s.warns.every(w=>rubyOK(w.querySelector('p'))));
  }
  try {
    await test('地学_1:061','verified');
    await test('天文_1:062','editorial_excerpt');
    await test('天文_1:056','editorial_excerpt',true);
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
                        '--virtual-time-budget=12000', '--dump-dom', url,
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
