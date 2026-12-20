'use strict';
const assert=require('node:assert/strict'), {test}=require('node:test'), vm=require('node:vm'), fs=require('node:fs');
const helper='../assets/reader-routes.js', app='../assets/app.js';
const R=require(helper), routeJS=fs.readFileSync(require.resolve(helper),'utf8');
const appJS=fs.readFileSync(require.resolve(app),'utf8');
const pinyinJS=fs.readFileSync(require.resolve('../assets/reader-pinyin.js'),'utf8');
const modernJS=fs.readFileSync(require.resolve('../assets/reader-modern-notes.js'),'utf8');
const bookmarkJS=fs.readFileSync(require.resolve('../assets/reader-bookmarks.js'),'utf8');
const {TextEncoder}=require('node:util');
const pilotJS=fs.readFileSync(require.resolve('../assets/reader-knowledge.js'),'utf8');
const searchJS=fs.readFileSync(require.resolve('../assets/reader-search.js'),'utf8');
const index=fs.readFileSync(require('node:path').join(__dirname,'../index.html'),'utf8');
const A='《十万个为什么》动物_1',P='《十万个为什么》物理_1',C='《十万个为什么》化学_1',U='《十万个为什么》目录_2';
const id=s=>'id='+encodeURIComponent(s), H=(v,q)=>'#v='+encodeURIComponent(v)+'&'+q;
const art=(n,sourceId,page,title,links=[])=>({n,sourceId,page,title,links,paras:['Synthetic harmless fixture.'],py:[''],author:'Fixture',notes:[],progress:[],summary:'Fixture',core:[],easy:true});
const vol=articles=>{const pageMap=[];for(const a of articles)if(!(a.page in pageMap))pageMap[a.page]=a.n-1;return {articles,pageMap,toc:articles.map(a=>[a.n,a.title,a.page])};};
const D={
 [P]:vol([art(1,'物理_1:121',1,'Physics opening',[
 {v:A,p:140,targetId:'动物_1:143',t:'exact sibling',c:'fixture',built:true},
 {v:A,p:140,t:'legacy page',c:'fixture',built:true}
 ]),art(2,'物理_1:001',4,'Physics second')]),
 [A]:vol([art(1,'动物_1:079',137,'Earlier',[{v:U,p:12,t:'scan',c:'fixture',built:false}]),
 art(2,'动物_1:080',140,'Shared first'),art(3,'动物_1:143',140,'Shared exact')]),
 [C]:vol([art(1,'化学_1:001',1,'Split first'),art(2,'化学_1:136',2,'Split second')])
};
const rows=[[A,140,'exact row','',2,'动物_1:143'],[A,140,'old positional row','',3],
 [A,140,'old page row',''],[A,140,'wrong volume row','',3,'化学_1:001'],[U,12,'scan-only row','']];
const idle=()=>new Promise(r=>setImmediate(r));
class El extends EventTarget{
 constructor(tag='div'){super();this.tagName=tag.toUpperCase();this.style={};this.options=[];this.children=[];
 this.classList={add(){},remove(){},toggle(){}};this.dataset={};this._html='';this.map=new Map();this.value='';this.scrollTop=0;this.clientHeight=800;}
 set innerHTML(s){this._html=String(s);this.map.clear();this.children=[];}
 get innerHTML(){return this._html;}
 insertAdjacentHTML(_,s){this.innerHTML=this._html+s;}
 appendChild(e){this.children.push(e);if(e.tagName==='OPTION')this.options.push(e);return e;}
 prepend(e){this.children.unshift(e);}
 setAttribute(key,value){this[key]=value;}
 getBoundingClientRect(){return {top:0,bottom:100,height:100};}
 blur(){}
 focus(){this.focused=true;}
 removeChild(e){this.children=this.children.filter(x=>x!==e);}
 click(){if(this.onclick)this.onclick(); if(this.download)this.downloaded=true;}
 querySelector(selector){
   if (selector!=='.global-head:last-child') return null;
   const html=this._html, at=html.lastIndexOf('<div class="global-head">');
   if(at<0 || html.indexOf('</div>',at)!==html.length-6)return null;
   return {set textContent(value){this.set(value);}, set:value=>{this.innerHTML=html.slice(0,at)+'<div class="global-head">'+value+'</div>';}};
 }
 querySelectorAll(s){
 if(this.map.has(s))return this.map.get(s);
 const cfg={'.link-row':[/class="link-row" data-i="(\d+)"/g,'i'],'.global-item':[/class="global-item" data-hit="(\d+)"/g,'hit'],
 '.bookmark-remove':[/class="bookmark-remove" data-id="([^"]+)"/g,'id'],
 '.toc-item':[/class="toc-item[^"]*" data-n="(\d+)"/g,'n']}[s];
 const list=cfg?Array.from(this._html.matchAll(cfg[0]),m=>{const e=new El();e.dataset[cfg[1]]=m[1];return e;}):[];
 this.map.set(s,list);return list;
 }
}
async function setup(hash,initialDelays=[], fixture={data:D,rows}){
 const elements=new Map(),handlers={},loads=[],scans=[],delays=new Set(initialDelays),queued=new Map(),timers=new Map();
 const files={[P]:'physics_1',[A]:'animals_1',[C]:'chemistry_1',[U]:'mathematics_1'};
 const all=[P,A,C,U],M={builtIds:[P,A,C],volumes:all.map(id=>({id,name:id})),stamp:'fixture'};
 if(fixture.verified){M.sourceMode='verified-reader-v1';M.verification={scanFilesIncluded:false};}
 if(fixture.fieldsVersion!=null)M.searchFieldsVersion=fixture.fieldsVersion;
 if(fixture.modernVersion!=null)M.modernNotesVersion=fixture.modernVersion;
 if(fixture.pilotVersion!=null)M.knowledgePilotVersion=fixture.pilotVersion;
 const window={SWHY_MANIFEST:M,SWHY_CATALOG:Object.fromEntries(all.map(v=>[v,{name:v,pdf:'swhy-'+files[v]+'.pdf',subject:'fixture',offset:14}])),
 SWHY_CONCEPTS:{concepts:[],subjects:{}},SWHY_VOL:{},SWHY_ILLUS:{},innerWidth:1200,addEventListener(e,cb){handlers[e]=cb;},open(u){scans.push(u);}};
 let storageReads=0;
 Object.defineProperty(window,'localStorage',{get(){storageReads++; if(fixture.blockStorage)throw new Error('denied'); return fixture.storage;}});
 const loc={hash};
 const el=k=>{
   if(!elements.has(k)){const e=new El();if(['export-index','pilot-shell','pilot-panel','pilot-related','modern-notes-toggle','modern-notes','bookmark-save','bookmark-toggle','bookmark-panel','bookmark-empty'].includes(k))e.hidden=true;elements.set(k,e);}
   return elements.get(k);
 };
 const document={body:new El('body'),createElement:t=>new El(t),activeElement:new El(),querySelectorAll:()=>[],addEventListener(){},getElementById:el,
 head:{appendChild(s){
   const src=s.src.split('?')[0];loads.push(src);
   const dispatch=()=>queueMicrotask(()=>{
     if(src==='data/search.js')window.SWHY_SEARCH=fixture.rows;
     else if(src==='data/search-fields.js'){
       if(fixture.fields===undefined){s.onerror();return;}
       window.SWHY_SEARCH_FIELDS=fixture.fields;
     }
     else if(src==='assets/reader-modern-notes.js'){
       if(fixture.noModernHelper){s.onerror();return;}
       vm.runInContext(modernJS,ctx,{filename:'reader-modern-notes.js'});
     }
     else if(src==='data/modern-notes.js'){
       if(fixture.modernData===undefined){s.onerror();return;}
       window.SWHY_MODERN_NOTES=fixture.modernData;
     }
     else if(src==='assets/reader-bookmarks.js'){
       if(fixture.noBookmarkHelper){s.onerror();return;}
       vm.runInContext(bookmarkJS,ctx,{filename:'reader-bookmarks.js'});
     }
     else if(src==='assets/reader-knowledge.js') {
       if(fixture.noPilotHelper){s.onerror();return;}
       vm.runInContext(pilotJS,ctx,{filename:'reader-knowledge.js'});
     }
     else if(src==='data/knowledge-pilot.js'){
       if(fixture.pilotData==null){s.onerror();return;}
       window.SWHY_KNOWLEDGE_PILOT=fixture.pilotData;
     }
     else if(src==='data/manifest.js')window.SWHY_MANIFEST=M;
     else {const k=Object.keys(fixture.data).find(v=>src.endsWith(files[v]+'.js'));if(!k){s.onerror();return;}window.SWHY_VOL[k]=fixture.data[k];}
     s.onload();
   });
   if(delays.has(src)){if(!queued.has(src))queued.set(src,[]);queued.get(src).push(dispatch);}else dispatch();
 }}};
 let next=0;
 const exportData=[];
 const ctx={window,document,TextEncoder,Blob:class {constructor(parts){this.parts=parts;}},
 URL:{createObjectURL(blob){exportData.push(blob.parts.join(''));return 'blob:fixture';},revokeObjectURL(){}},location:loc,navigator:{},history:{replaceState(_,__,h){loc.hash=h;},pushState(_,__,h){loc.hash=h;}},
 setTimeout(fn){timers.set(++next,fn);return next;},clearTimeout(n){timers.delete(n);},requestAnimationFrame:fn=>fn()};
 vm.createContext(ctx);vm.runInContext(routeJS,ctx,{filename:'routes.js'});
 vm.runInContext(searchJS,ctx,{filename:'reader-search.js'});
 if(!fixture.noPinyinHelper)vm.runInContext(pinyinJS,ctx,{filename:'reader-pinyin.js'});
 vm.runInContext(appJS,ctx,{filename:'app-preview.js'});await idle();
 return {
  async hash(h){loc.hash=h;handlers.hashchange();await idle();},
  async search(q){const field=el('search');field.value=q;field.oninput();
    const fn=[...timers.values()];timers.clear();fn.forEach(f=>f());await idle();
    el('toc-list').querySelectorAll('.global-item')[0].onclick();await idle();},
  async note(n,e){el('notes').querySelectorAll('.link-row')[n].onclick(e);await idle();},
  async locateResult(q){const field=el('search');field.value=q;field.oninput();
    const fn=[...timers.values()];timers.clear();fn.forEach(f=>f());await idle();return el('toc-list').innerHTML;},
  async clearSearch(){el('search').onkeydown({key:'Escape'});await idle();},
  async startComposing(q){const f=el('search');f.dispatchEvent(new Event('compositionstart'));f.value=q;
    f.oninput({isComposing:true});
    // The registered start event must guard even an input lacking the composition flag.
    f.oninput({isComposing:false});
    const fn=[...timers.values()];timers.clear();fn.forEach(cb=>cb());await idle();},
  async finishComposing(){el('search').dispatchEvent(new Event('compositionend'));const fn=[...timers.values()];
    timers.clear();fn.forEach(cb=>cb());await idle();},
  get searchHtml(){return el('toc-list').innerHTML;},
  get modern(){return {toggle:el('modern-notes-toggle'),section:el('modern-notes'),status:el('modern-notes-status').textContent};},
  get printHtml(){return el('print-area').innerHTML;},
  get bookmarks(){return {
    save:el('bookmark-save'), toggle:el('bookmark-toggle'), panel:el('bookmark-panel'),
    heading:el('bookmark-heading'), status:el('bookmark-status').textContent,
    list:el('bookmark-list').innerHTML, exportData, storageReads
  };},
  async importBookmark(json, size=50){
    const input=el('bookmark-import');input.files=[{size,text:async()=>json}];
    input.onchange();await idle();
  },
  clickNow(k){el(k).onclick();},
  get bookmarkControls(){return {export:el('bookmark-export'),import:el('bookmark-import')};},
  async removeBookmark(){el('bookmark-list').querySelectorAll('.bookmark-remove')[0].onclick();await idle();},
  get exportLink(){return el('export-index');},
  get original(){return el('content').innerHTML;},
  get pilot(){return {
    shell:el('pilot-shell'),panel:el('pilot-panel'),toggle:el('pilot-toggle'),
    status:el('pilot-status').textContent,topics:el('pilot-topics').innerHTML,
    provenance:el('pilot-provenance').textContent,related:el('pilot-related')
  };},
  filterPilot(q){const f=el('pilot-query');f.value=q;f.oninput();},
  async button(k){el(k).onclick();await idle();},
  release(k){delays.delete(k);(queued.get(k)||[]).forEach(fn=>fn());},
  get title(){return el('article-title').textContent;},get hashValue(){return loc.hash;},
  get printed(){return el('page-foot').innerHTML;},get inlineScan(){return el('page-foot').children.find(e=>e.id==='scan-fallback');},
  get blocked(){return el('content').children.find(e=>e.id==='route-unavailable');},get notes(){return el('notes').innerHTML;},scans,loads
 };
}
test('malformed percent escape is isolated',()=>{
 const p=R.parse(H(A,'id=%E0%A4%A&n=3&py=0&notes=1'),P,[P,A,C]);
 assert.deepEqual([p.v,p.id,p.n,p.prefs.py,p.prefs.notes],[A,null,3,0,1]);
});
test('ID shape and unsafe numeric range checked',()=>{
 const p=R.parse(H(P,'id=%3A2&p=999999999999999999&n=2'),C,[P,A,C]);
 assert.deepEqual([p.id,p.p,p.n],[null,null,2]);
});
test('shared start without pageMap retains first manifest article',()=>assert.equal(R.resolve({articles:D[A].articles},{p:140},1),2));
test('folio gaps use latest preceding source start',()=>assert.equal(R.resolve(D[A],{p:138}),1));
test('out-of-range legacy hit ordinal uses printed page',()=>assert.equal(R.resolve(D[A],{p:140,n:999,preferOrdinal:true}),2));
test('stable hash keeps old ordinal for older readers',()=>{
 const h=R.toHash({v:A,n:3,py:1,size:1,notes:1,kids:0},D[A].articles[2]);
 assert.ok(h.includes(id('动物_1:143')));assert.match(h,/&n=3&/);
});
test('ID-only boot infers unambiguous known volume stem',async()=>assert.equal((await setup('#'+id('化学_1:136'))).title,'Split second'));
test('exact ID wins over page and ordinal; footer stays correct',async()=>{
 const a=await setup(H(C,id('化学_1:001')+'&p=2&n=2'));
 assert.equal(a.title,'Split first');assert.match(a.printed,/印刷页 1/);assert.match(a.printed,/#page=15/);
});
test('page-only boot hits independently split item',async()=>{
 const a=await setup(H(C,'p=2'));assert.equal(a.title,'Split second');
 assert.match(a.printed,/印刷页 2/);assert.match(a.printed,/#page=16/);
});
test('cold page hash resolves after loading another volume',async()=>{
 const a=await setup(H(P,'n=1'));await a.hash(H(A,'p=140'));
 assert.equal(a.title,'Shared first');assert.ok(a.loads.includes('data/vols/animals_1.js'));
});
test('warm shared-page fallback is first; sibling still addressable',async()=>{
 const a=await setup(H(A,'p=140'));await a.hash(H(A,'p=140&'+id('动物_1:143')));
 assert.equal(a.title,'Shared exact');await a.hash(H(A,'p=140'));assert.equal(a.title,'Shared first');
 assert.equal(a.loads.filter(x=>x==='data/vols/animals_1.js').length,1);
});
test('old ordinal survives absent, malformed, and unknown IDs',async()=>{
 const a=await setup(H(A,'n=3'));assert.equal(a.title,'Shared exact');
 await a.hash(H(A,'id=%FF&n=2'));assert.equal(a.title,'Shared first');
 await a.hash(H(A,id('动物_1:999')+'&n=3'));assert.equal(a.title,'Shared exact');
});
test('legacy page hash keeps precedence over legacy n',async()=>assert.equal((await setup(H(A,'p=140&n=3'))).title,'Shared first'));
for(const [term,title] of [
 ['exact row','Shared exact'],['old positional row','Shared exact'],
 ['old page row','Shared first'],['wrong volume row','Shared exact']
])test('interactive global search: '+term,async()=>{const a=await setup(H(P,'n=1'));await a.search(term);assert.equal(a.title,title);});
test('related exact ID and page-only link resolve distinctly',async()=>{
 const a=await setup(H(P,'n=1'));await a.note(0);assert.equal(a.title,'Shared exact');
 await a.hash(H(P,'n=1'));await a.note(1);assert.equal(a.title,'Shared first');
});
test('modern notes appear before both related-reading sections in the reader shell',()=>{
 const modern=index.indexOf('id="modern-notes"');
 assert.ok(modern>=0&&modern<index.indexOf('id="notes"')&&modern<index.indexOf('id="pilot-related"'));
});
test('related reading keeps printed provenance without repeating the article introduction',async()=>{
 const source=art(1,'物理_1:121',1,'Physics opening',[
  {v:P,p:4,sourceId:'物理_1:001',t:'Printed reference',c:'原书参见',status:'unique_title',built:true},
  {v:A,p:140,sourceId:'动物_1:143',t:'Related suggestion',c:'fixture',status:'unique_title',built:true}
 ]);
 const data={...D,[P]:vol([source,D[P].articles[1]])};
 const a=await setup(H(P,id(source.sourceId)),[],{data,rows,verified:true});
 assert.match(a.notes,/延伸阅读 · 相关篇目/);
 assert.doesNotMatch(a.notes,/知识导读|核心概念|guide-text|Synthetic harmless fixture/);
 const original=a.original;
 await a.button('btn-notes');assert.equal(a.notes,'');assert.equal(a.original,original);
 await a.button('btn-notes');assert.match(a.notes,/延伸阅读 · 相关篇目/);
 await a.button('btn-print');
 assert.match(a.printHtml,/延伸阅读 · 相关篇目/);
 assert.ok(a.printHtml.indexOf('<h2>当代科学进展</h2>')>=0);
 assert.ok(a.printHtml.indexOf('<h2>当代科学进展</h2>')<a.printHtml.indexOf('<h2>延伸阅读 · 相关篇目</h2>'));
 assert.doesNotMatch(a.printHtml,/知识导读|核心概念/);
 assert.match(a.printHtml,/Printed reference（原书参见）/);
 assert.doesNotMatch(a.notes,/不同学科|关联「原书参见」/);
 assert.match(a.notes,/Printed reference<\/span><span class="lm">[^<]+ · 原书参见<\/span>/);
 assert.match(a.notes,/Related suggestion<\/span><span class="lm">[^<]+ · 关联「fixture」<\/span>/);
 await a.note(0);assert.equal(a.title,'Physics second');
 await a.hash(H(P,id(source.sourceId)));await a.note(1);assert.equal(a.title,'Shared exact');
});
test('verified article without related links has no empty guide panel',async()=>{
 const a=await setup(H(P,id('物理_1:001')),[],{data:D,rows,verified:true});
 assert.equal(a.notes,'');assert.match(a.original,/Synthetic harmless fixture/);
 await a.button('btn-print');assert.doesNotMatch(a.printHtml,/延伸阅读 · 相关篇目|知识导读|核心概念/);
});
const scan='../swhy-mathematics_1.pdf#page=26';
test('legacy search row in non-built volume opens original scan',async()=>{
 const a=await setup(H(P,'n=1'));await a.search('scan-only row');
 assert.equal(a.title,'Physics opening');assert.deepEqual(a.scans,[scan]);
});
test('non-built related link opens scan without fetching reader volume',async()=>{
 const a=await setup(H(A,'n=1'));await a.note(0);assert.deepEqual(a.scans,[scan]);
 assert.ok(!a.loads.some(x=>x.endsWith('目录_2.js')));
});
test('next and cross-volume previous maintain stable bookmarks',async()=>{
 const a=await setup(H(P,'n=1'));await a.button('btn-next');
 assert.ok(a.hashValue.includes(id('物理_1:001')));await a.button('btn-next');assert.equal(a.title,'Earlier');
 await a.button('btn-prev');assert.equal(a.title,'Physics second');assert.ok(a.hashValue.includes(id('物理_1:001')));
});
test('older cold request cannot overwrite newer route',async()=>{
 const a=await setup(H(P,'n=1'),['data/vols/animals_1.js']);
 await a.hash(H(A,'p=140'));await a.hash(H(C,'p=2'));
 a.release('data/vols/animals_1.js');await idle();
 assert.equal(a.title,'Split second');assert.ok(a.hashValue.includes(id('化学_1:136')));
});
test('boot to scan-only hash renders usable reader, inline scan and no automatic popup',async()=>{
 const a=await setup(H(U,'p=12'));assert.equal(a.title,'Physics second');
 assert.equal(a.inlineScan.href,scan);assert.equal(a.inlineScan.rel,'noopener');assert.deepEqual(a.scans,[]);
 assert.equal(a.hashValue,H(U,'p=12'));await a.button('btn-prev');assert.equal(a.title,'Physics opening');
});
test('live scan-only hash preserves reader and same inline action without popup',async()=>{
 const a=await setup(H(A,'n=3'));await a.hash(H(U,'p=12'));
 assert.equal(a.title,'Shared exact');assert.equal(a.inlineScan.href,scan);assert.deepEqual(a.scans,[]);
});
{
 const f=structuredClone({data:D,rows}), d=f.data[P], held='物理_1:004';
 const mode=[], byPage=[];
 mode[1]='verified';byPage[1]='物理_1:121';
 mode[2]='scan_only';byPage[2]=held;
 mode[3]='missing';
 mode[4]='verified';byPage[4]='物理_1:001';
 d.articles[0].historicalOrdinal=1;d.articles[1].historicalOrdinal=3;
 d.historicalRoutes={byOrdinal:[null,'物理_1:121',held,'物理_1:001'],byPage,pageMode:mode,
 byId:{'物理_1:121':{n:1,page:1,historicalOrdinal:1},[held]:{n:null,page:2,historicalOrdinal:2,scanAllowed:false},
 '物理_1:001':{n:2,page:4,historicalOrdinal:3}}};
 f.rows.push([P,4,'historical five rows','',3],[P,4,'historical seven rows','',2,'物理_1:001',3]);
 test('old n=3 opens historical ordinal despite closed n=2; relink keeps historical n',async()=>{
  const a=await setup(H(P,'n=3'),[],f);assert.equal(a.title,'Physics second');
  assert.ok(a.hashValue.includes(id('物理_1:001')));assert.match(a.hashValue,/&n=3&/);
 });
 test('old n=2 for withheld entry displays notice and no scan target',async()=>{
  const a=await setup(H(P,'n=2'),[],f);
  assert.match(a.blocked.textContent,/未收录/);assert.deepEqual(a.blocked.children,[]);
  assert.deepEqual(a.scans,[]);assert.ok(a.hashValue.includes(id(held)));
 });
 test('legacy p for withheld article is not silently remapped to a body',async()=>{
  const a=await setup(H(P,'p=2'),[],f);
  assert.match(a.blocked.textContent,/以下显示的是其他篇目/);assert.deepEqual(a.blocked.children,[]);
  assert.ok(a.hashValue.includes('&p=2'));
 });
 test('explicitly missing legacy page results in neutral unavailable notice',async()=>{
  const a=await setup(H(P,'p=3'),[],f);assert.ok(a.blocked);assert.deepEqual(a.blocked.children,[]);
 });
 test('exact withheld ID wins over contradictory approved n and p',async()=>{
  const a=await setup(H(P,id(held)+'&p=1&n=1'),[],f);
  assert.ok(a.blocked);assert.deepEqual(a.scans,[]);
 });
 test('exact approved ID wins over contradictory withheld n and p',async()=>{
  const a=await setup(H(P,id('物理_1:121')+'&p=2&n=2'),[],f);
  assert.equal(a.title,'Physics opening');assert.equal(a.blocked,undefined);
 });
 for(const term of ['historical five rows','historical seven rows'])
  test('historical integration search: '+term,async()=>{
   const a=await setup(H(P,'n=1'),[],f);await a.search(term);
   assert.equal(a.title,'Physics second');assert.match(a.hashValue,/&n=3&/);
  });
 test('ordinary dense next skips withheld manifest entry and shares correct historical ordinal',async()=>{
  const a=await setup(H(P,'n=1'),[],f);await a.button('btn-next');
  assert.equal(a.title,'Physics second');assert.match(a.hashValue,/&n=3&/);
 });
 test('reviewed stable-only suggestion is distinct from pending editorial suggestions',async()=>{
  const testFixture=structuredClone(f), first=testFixture.data[P].articles[0];
  first.stableLinkCandidates=[
   {v:A,p:140,sourceId:'动物_1:143',t:'approved fixture',c:'tests',status:'unique_title',built:false},
   {v:A,p:140,sourceId:'动物_1:080',t:'not approved',status:'pending',built:false}
  ];
  first.pendingLinks=[{v:A,p:140,t:'unresolved split fixture',sourceId:'动物_1:080',built:false}];
  const a=await setup(H(P,'n=1'),[],testFixture);
  const note=a.notes;
  assert.match(note,/approved fixture/);assert.doesNotMatch(note,/not approved|unresolved split fixture/);
  await a.note(2);
  assert.equal(a.title,'Shared exact');
 });
 const approved=structuredClone(f); approved.verified=true;
 // The verified shell never reads raw four/five/six-column fallback rows.
 approved.rows=[[A,140,'exact row','Approved synthetic text.',3,'动物_1:143',3]];
 const opening=approved.data[P].articles[0];
 opening.links[0].status='unique_title';opening.links[0].sourceId='动物_1:143';opening.links[0].historicalOrdinal=3;
 opening.links[1].status='pending_editorial';
 test('real index keeps archive UI inert before reader mode is known',()=>{
   assert.match(index,/<a id="export-index" hidden target="_blank" rel="noopener">/);
   assert.doesNotMatch(index,/href="export\/index\.html"/);
   assert.ok(index.indexOf("'assets/reader-routes.js'")<index.indexOf("'assets/reader-search.js'"));
   assert.ok(index.indexOf("'assets/reader-search.js'")<index.indexOf("'assets/app.js'"));
 });
 test('legacy runtime keeps original scan and export catalogue',async()=>{
   const a=await setup(H(P,'n=1'));
   assert.match(a.printed,/#page=/); assert.equal(a.exportLink.href,'export/index.html');
   assert.equal(a.exportLink.hidden,false);
 });
 test('approved runtime has printed page label and no scan/export guard bypass',async()=>{
   const a=await setup(H(P,'n=1'),[],approved);
   assert.match(a.printed,/印刷页 1/);assert.doesNotMatch(a.printed,/<a |#page=/);
   assert.equal(a.exportLink.href,undefined);assert.equal(a.exportLink.hidden,true);
   await a.hash(H(U,'p=12')); assert.ok(a.blocked);assert.equal(a.inlineScan,undefined);
   assert.deepEqual(a.scans,[]);
 });
 test('verified search never offers scan-only rows for unbuilt volumes',async()=>{
   const a=await setup(H(P,'n=1'),[],approved);
   const list=await a.locateResult('scan-only row');
   assert.doesNotMatch(list,/scan-only row|跳转扫描原页/);
 });
 test('approved recommendation and search produce shareable real hrefs, legacy pending hidden',async()=>{
   const a=await setup(H(P,'n=1'),[],approved);
   assert.match(a.notes,/<a class="link-row"[^>]+href="#v=[^"]+&amp;id=[^"]+/);
   assert.doesNotMatch(a.notes,/legacy page/);
   await a.note(0,{button:0,ctrlKey:true,preventDefault(){throw new Error('modified click hijacked');}});
   assert.equal(a.title,'Physics opening');
   await a.note(0);assert.equal(a.title,'Shared exact');
   const out=await a.locateResult('exact row');
   assert.match(out,/<a class="global-item"[^>]+href="#v=[^"]+&amp;id=[^"]+/);
 });
 test('withheld request stays visible and shares same hash after preference toggles',async()=>{
   const a=await setup(H(P,'n=2'),[],approved);
   const hash=a.hashValue;
   for(const id of ['btn-pinyin','btn-notes','btn-kids']){
     await a.button(id);assert.ok(a.blocked);assert.equal(a.hashValue,hash);
     assert.deepEqual(a.blocked.children,[]);
   }
   await a.button('btn-prev');assert.equal(a.blocked,undefined);
 });

 const rankedFixture=()=>{
   const candidate=structuredClone(approved);
   candidate.fieldsVersion=1;
   candidate.rows=[
    [P,1,'早期查找夹具','甲段末尾接上乙段开头',1,'物理_1:121',1],
    [A,140,'后期查找夹具','安全原文',3,'动物_1:143',3],
   ];
   candidate.fields={
    '物理_1:121':{author:'作者甲',bodyEnds:['甲段末尾'.length]},
    '动物_1:143':{author:'作者乙',caption:['图形标记 <script> & 符号']},
   };
   return candidate;
 };
 test('v1 companion is lazy and byline result is a native valid stable link',async()=>{
   const a=await setup(H(P,'n=1'),[],rankedFixture());
   assert.ok(!a.loads.includes('data/search.js')&&!a.loads.includes('data/search-fields.js'));
   const out=await a.locateResult('作者乙');
   assert.match(out,/data-match="author"/);
   assert.match(out,/class="match-kind">· 作者/);
   assert.match(out,/href="#v=[^"]+&amp;id=[^"]+/);
   await a.search('作者乙');assert.equal(a.title,'Shared exact');
   assert.equal(a.loads.filter(x=>x==='data/search-fields.js').length,1);
 });
 test('missing or partial declared sidecar fails gracefully without joined body fallback',async()=>{
   for(const mode of ['missing','partial']){
     const f=rankedFixture();if(mode==='missing')delete f.fields;
     else delete f.fields['物理_1:121'];
     const a=await setup(H(P,'n=1'),[],f);
     const out=await a.locateResult('尾接');
     assert.match(out,/检索数据暂不可用/);
     assert.doesNotMatch(out,/class="global-item"|甲段末尾/);
   }
 });
 test('complete v1 sidecar never invents a cross-paragraph phrase',async()=>{
   const a=await setup(H(P,'n=1'),[],rankedFixture());
   assert.match(await a.locateResult('尾接'),/没有找到相关内容/);
   assert.doesNotMatch(a.searchHtml,/class="global-item"/);
 });
 test('verified shell refuses oversized scope or markerless raw rows, rather than showing a legacy snippet',async()=>{
   const f=rankedFixture();f.rows.push([P,4,'额外未批准范围','不能显示',2]);delete f.fieldsVersion;
   const a=await setup(H(P,'n=1'),[],f);
   const out=await a.locateResult('额外未批准范围');
   assert.match(out,/检索数据暂不可用/);assert.doesNotMatch(out,/class="global-item"/);
 });
 test('matched caption and snippet remain literal, escaped text',async()=>{
   const a=await setup(H(P,'n=1'),[],rankedFixture());
   const out=await a.locateResult('图形标记');
   assert.match(out,/data-match="caption"/);
   assert.match(out,/<em>图形标记<\/em> &lt;script&gt; &amp; 符号/);
   assert.doesNotMatch(out,/<script>/);
 });
 test('first delayed index cannot render stale results after a more recent query',async()=>{
   const a=await setup(H(P,'n=1'),['data/search-fields.js'],rankedFixture());
   assert.match(await a.locateResult('作者甲'),/检索中/);
   await a.locateResult('作者乙');a.release('data/search-fields.js');await idle();
   assert.match(a.searchHtml,/后期查找夹具/);
   assert.doesNotMatch(a.searchHtml,/data-match="author"[^<]*早期查找夹具/);
   assert.equal(a.loads.filter(x=>x==='data/search-fields.js').length,1);
 });
 test('global hits persist when opening cross-volume body/author results and changing presentation',async()=>{
   const a=await setup(H(P,'n=1'),[],rankedFixture());
   const result=await a.locateResult('作者乙');
   assert.match(result,/全部册/);
   assert.match(result,/data-match="author"/);
   assert.doesNotMatch(result,/本册没有匹配|class="toc-item/);
   await a.search('作者乙');
   assert.equal(a.title,'Shared exact');
   assert.equal(a.searchHtml,result);
   await a.button('btn-pinyin');
   assert.equal(a.searchHtml,result);
   await a.clearSearch();
   assert.doesNotMatch(a.searchHtml,/class="global-item"/);
   assert.match(a.searchHtml,/class="toc-item/);
 });
 test('Escape cancels pending search and keeps delayed results off the page',async()=>{
   const a=await setup(H(P,'n=1'),['data/search-fields.js'],rankedFixture());
   await a.locateResult('作者乙');await a.clearSearch();a.release('data/search-fields.js');await idle();
   assert.doesNotMatch(a.searchHtml,/class="global-item"|全库检索中/);
 });
 test('IME composition waits for committed input before loading ranked search',async()=>{
   const a=await setup(H(P,'n=1'),[],rankedFixture());
   await a.startComposing('作者甲');assert.ok(!a.loads.includes('data/search-fields.js'));
   await a.finishComposing();assert.match(a.searchHtml,/data-match="author"/);
 });

 const pilotFixture=()=>{
   const f=structuredClone(approved), a=f.data[P].articles[0], b=f.data[A].articles[2];
   f.pilotVersion=1;
   for(const [v,art] of [[P,a],[A,b]]){
     art.verification={status:'verified'};
     if(!f.data[v].historicalRoutes)f.data[v].historicalRoutes={byId:{}};
     f.data[v].historicalRoutes.byId[art.sourceId]={n:art.n,page:art.page};
   }
   f.pilotData={
     schemaVersion:1,sourceRevision:'d'.repeat(40),
     provenance:{origin:'assistant',basis:'verified-title',labelZh:'由助手依据已校对篇名；不是原书内容，未经人工审定。'},
     concepts:[{id:'solar-terms',type:'topic',label:'节气',aliases:['廿四个节气']}],
     articleTags:[a,b].map(art=>({
       articleId:art.sourceId,conceptId:'solar-terms',title:art.title,printedPage:art.page,
       decision:'approved',evidence:'verified-title',contentSha256:'a'.repeat(64)
     })),
     edges:[{sourceId:a.sourceId,targetId:b.sourceId,type:'same_topic_different_angle',rationaleZh:'试验 <strong>理由</strong>。',decision:'candidate'}]
   };
   return f;
 };
 const pilotRequests=a=>a.loads.filter(n=>n==='assets/reader-knowledge.js'||n==='data/knowledge-pilot.js');
 test('default and legacy-mode marked reader leave Stage 3 inactive with no requests',async()=>{
   for(const fixture of [approved,{...pilotFixture(),verified:false}]){
     const a=await setup(H(P,'n=1&pilot=1'),[],fixture);
     assert.equal(a.pilot.shell.hidden,true);
     assert.equal(a.pilot.related.hidden,true);
     assert.deepEqual(pilotRequests(a),[]);
   }
 });
 test('explicit pilot opt-in validates registered active IDs and preserves original prose and legacy notes',async()=>{
   const a=await setup(H(P,'n=1&pilot=1'),[],pilotFixture());
   assert.equal(a.pilot.shell.hidden,false);
   assert.equal(a.pilot.panel.hidden,true);
   assert.deepEqual(pilotRequests(a),[]);
   const prose=a.original, notes=a.notes, hash=a.hashValue;
   await a.button('pilot-toggle');
   assert.equal(a.pilot.panel.hidden,false);
   assert.equal(a.pilot.toggle['aria-expanded'],'true');
   assert.equal(a.pilot.related.hidden,false);
   assert.match(a.pilot.related.innerHTML,/编辑试验 · 非原书内容/);
   assert.match(a.pilot.related.innerHTML,/&lt;strong&gt;理由&lt;\/strong&gt;/);
   assert.doesNotMatch(a.pilot.related.innerHTML,/<strong>/);
   assert.match(a.pilot.provenance,/未经人工审定/);
   assert.equal(a.original,prose);assert.equal(a.notes,notes);assert.equal(a.hashValue,hash);
   assert.deepEqual(pilotRequests(a),['assets/reader-knowledge.js','data/knowledge-pilot.js']);
   await a.button('pilot-toggle');
   assert.equal(a.pilot.panel.hidden,true);assert.equal(a.pilot.related.hidden,true);
   assert.equal(a.original,prose);
   await a.button('pilot-toggle');assert.equal(pilotRequests(a).length,2);
 });
 test('topic aliases filter without search-index or article changes; native stable href has no page fallback',async()=>{
   const a=await setup(H(P,'n=1'),[],pilotFixture());
   await a.button('pilot-toggle');
   a.filterPilot('廿四个节气');
   assert.match(a.pilot.topics,/Physics opening/);assert.match(a.pilot.topics,/Shared exact/);
   assert.ok(!a.loads.includes('data/search.js'));assert.ok(!a.loads.includes('data/search-fields.js'));
   const href=a.pilot.topics.match(/href="([^"]+)">Shared exact/)[1].split('href="').pop().replace(/&amp;/g,'&');
   assert.ok(href.includes(id('动物_1:143')));assert.doesNotMatch(href,/&[np]=/);
   await a.hash(href);assert.equal(a.title,'Shared exact');
   assert.equal(a.pilot.related.hidden,false);
   a.filterPilot('太阳日');assert.equal(a.pilot.topics,'');assert.match(a.pilot.status,/没有匹配/);
 });
 test('missing sidecar or an unverified destination shows no editorial links and leaves original visible',async()=>{
   for(const failure of ['missing','unverified']){
     const f=pilotFixture();
     if(failure==='missing')delete f.pilotData;else f.data[A].articles[2].verification.status='pending';
     const a=await setup(H(P,'n=1'),[],f), before=a.original;
     await a.button('pilot-toggle');
     assert.match(a.pilot.status,/暂不可用/);
     assert.equal(a.pilot.topics,'');assert.equal(a.pilot.related.hidden,true);
     assert.equal(a.original,before);
   }
 });
 test('closing the pilot during a lazy request cannot show editorial content after it resolves',async()=>{
   const a=await setup(H(P,'n=1'),['data/knowledge-pilot.js'],pilotFixture());
   await a.button('pilot-toggle');assert.match(a.pilot.status,/正在/);
   await a.button('pilot-toggle');a.release('data/knowledge-pilot.js');await idle();
   assert.equal(a.pilot.panel.hidden,true);assert.equal(a.pilot.related.hidden,true);
   await a.button('pilot-toggle');assert.equal(a.pilot.related.hidden,false);
   assert.equal(pilotRequests(a).length,2);
 });
}


/* Bookmarks compose with the real app shell, using only synthetic approved IDs. */
function bookmarkFixture(options={}) {
 const base=structuredClone(D);
 for(const d of Object.values(base)) {
   d.articles.forEach(a=>a.verification={status:'verified'});
   const byId={},byOrdinal=[null],byPage=[],pageMode=[];
   for(const a of d.articles){
     byId[a.sourceId]={n:a.n,page:a.page};byOrdinal[a.n]=a.sourceId;
     if(!byPage[a.page])byPage[a.page]=a.sourceId;
     pageMode[a.page]='verified';
   }
   d.historicalRoutes={byId,byOrdinal,byPage,pageMode};
 }
 base[C].historicalRoutes.byId['化学_1:099']={n:null,page:10};
 base[C].historicalRoutes.byOrdinal[19]='化学_1:099';
 base[C].historicalRoutes.pageMode[10]='scan_only';
 base[C].historicalRoutes.byPage[10]='化学_1:099';
 return {data:base,rows,verified:true,...options};
}
function bookmarkStorage(initial=null){
 return {value:initial, writes:0, getItem(){return this.value;},setItem(key,text){
  assert.equal(key,'swhy-bookmarks-v1');this.writes++;this.value=text;
 }};
}
test('bookmark verified boot is dormant; first explicit save stores exact split stable ID only',async()=>{
 const storage=bookmarkStorage(), a=await setup(H(C,id('化学_1:136')),[],bookmarkFixture({storage}));
 const original=a.original, hash=a.hashValue;
 assert.equal(a.bookmarks.storageReads,0);
 assert.ok(!a.loads.includes('assets/reader-bookmarks.js'));
 assert.equal(a.bookmarks.save.hidden,false);assert.equal(a.bookmarks.save.disabled,false);
 await a.button('bookmark-save');assert.deepEqual(JSON.parse(storage.value),{version:1,ids:['化学_1:136']});
 assert.equal(storage.writes,1);assert.equal(a.bookmarks.save['aria-pressed'],'true');
 await a.button('bookmark-toggle');
 assert.equal(a.bookmarks.heading.focused,true);
 assert.match(a.bookmarks.list,new RegExp('href="[^"]*&amp;'+id('化学_1:136')+'"'));
 assert.doesNotMatch(a.bookmarks.list,/Split first/);
 assert.equal(a.original,original);assert.equal(a.hashValue,hash);
 assert.equal(a.loads.filter(x=>x==='assets/reader-bookmarks.js').length,1);
 await a.removeBookmark();assert.deepEqual(JSON.parse(storage.value).ids,[]);
});
test('persisted exact ID survives fresh page, initial unpressed Save cannot remove it',async()=>{
 const storage=bookmarkStorage('{"version":1,"ids":["化学_1:136"]}');
 const a=await setup(H(C,id('化学_1:136')),[],bookmarkFixture({storage}));
 assert.equal(a.bookmarks.save['aria-pressed'],'false');
 await a.button('bookmark-save');
 assert.deepEqual(JSON.parse(storage.value).ids,['化学_1:136']);
 assert.equal(storage.writes,0);assert.equal(a.bookmarks.save['aria-pressed'],'true');
});
test('never save held, unknown, wrong-volume, malformed, missing legacy or external fallbacks',async()=>{
 const storage=bookmarkStorage(), a=await setup(H(C,id('化学_1:136')),[],bookmarkFixture({storage}));
 for(const hash of [
  H(C,id('化学_1:099')),H(C,id('化学_1:999')+'&n=2'),H(C,id('动物_1:079')+'&n=2'),
  H(C,'id=%FF&n=2'),H(C,'id=&n=2'),H(C,id('化学_1:136')+'&id=%FF'),
  H(C,'p=10'),H(C,'p=999'),H(C,'n=19'),H(C,'n=999'),H('未知卷',id('化学_1:136')),
  H(U,'p=12')
 ]){
   await a.hash(hash);assert.equal(a.bookmarks.save.disabled,true,hash);
   await a.button('bookmark-save');
 }
 assert.equal(storage.writes,0);assert.equal(a.bookmarks.storageReads,0);
 await a.hash(H(C,'p=2'));assert.equal(a.bookmarks.save.disabled,false);
 await a.hash(H(C,'n=2'));assert.equal(a.bookmarks.save.disabled,false);
});
test('verified manifest without exact approved article proof cannot save',async()=>{
 const f=bookmarkFixture({storage:bookmarkStorage()});f.data[C].articles[1].verification.status='pending';
 const a=await setup(H(C,id('化学_1:136')),[],f);
 assert.equal(a.bookmarks.save.disabled,true);
 await a.button('bookmark-save');assert.equal(f.storage.writes,0);
});
test('pending load or navigation during helper initialization never saves stale article',async()=>{
 const fixture=bookmarkFixture({storage:bookmarkStorage()});
 const a=await setup(H(C,id('化学_1:136')),['assets/reader-bookmarks.js','data/vols/animals_1.js'],fixture);
 await a.button('bookmark-save');await a.hash(H(A,id('动物_1:079')));
 assert.equal(a.bookmarks.save.disabled,true);
 a.release('assets/reader-bookmarks.js');await idle();
 assert.equal(fixture.storage.writes,0);
 a.release('data/vols/animals_1.js');await idle();
 assert.equal(a.bookmarks.save.disabled,false);
 await a.button('bookmark-save');assert.deepEqual(JSON.parse(fixture.storage.value).ids,['动物_1:079']);
});
test('portable JSON merges exact approved IDs; omits held/unknown refs and exports no text',async()=>{
 const storage=bookmarkStorage('{"version":1,"ids":["化学_1:099","化学_1:136"]}');
 const a=await setup(H(C,id('化学_1:136')),[],bookmarkFixture({storage}));
 await a.button('bookmark-toggle');
 assert.match(a.bookmarks.status,/1 条书签在当前版本不可用/);
 await a.importBookmark('{"version":1,"ids":["动物_1:143","化学_1:999","化学_1:136"]}');
 assert.match(a.bookmarks.status,/导入 1 条；跳过 2 条/);
 assert.doesNotMatch(a.bookmarks.list,/099|999|Synthetic/);
 await a.button('bookmark-export');
 assert.deepEqual(JSON.parse(a.bookmarks.exportData[0]),{version:1,ids:['化学_1:136','动物_1:143']});
 const before=storage.value;
 await a.importBookmark('{"version":1,"ids":["动物_1:080"],"title":"not allowed"}');
 assert.match(a.bookmarks.status,/书签文件无效/);assert.equal(storage.value,before);
 await a.importBookmark('{"version":1,"ids":["动物_1:080"]}',32769);
 assert.match(a.bookmarks.status,/32 KB/);assert.equal(storage.value,before);
});
test('denied browser access and writes fall back to explicit memory-only book marks',async()=>{
 for(const options of [
  {blockStorage:true}, {storage:{getItem(){return null;},setItem(){throw new Error('blocked');}}}
 ]){
  const a=await setup(H(C,id('化学_1:136')),[],bookmarkFixture(options));
  await a.button('bookmark-save');await a.button('bookmark-toggle');
  assert.equal(a.bookmarks.save['aria-pressed'],'true');
  assert.match(a.bookmarks.status,/只在此标签页有效/);assert.match(a.bookmarks.list,/Split second/);
  await a.button('bookmark-export');
  assert.deepEqual(JSON.parse(a.bookmarks.exportData[0]).ids,['化学_1:136']);
 }
});
test('legacy reader never activates bookmark controls or optional helper',async()=>{
 const a=await setup(H(C,id('化学_1:136')));
 assert.equal(a.bookmarks.save.hidden,true);assert.equal(a.bookmarks.toggle.hidden,true);
 assert.equal(a.bookmarks.storageReads,0);assert.ok(!a.loads.includes('assets/reader-bookmarks.js'));
});

test('opening bookmark list disables existing rows immediately during revalidation',async()=>{
 const storage=bookmarkStorage('{"version":1,"ids":["化学_1:136"]}');
 const a=await setup(H(C,id('化学_1:136')),['data/vols/animals_1.js'],bookmarkFixture({storage}));
 await a.button('bookmark-toggle');assert.doesNotMatch(a.bookmarks.list,/ disabled/);
 await a.button('bookmark-close');
 storage.value='{"version":1,"ids":["化学_1:136","动物_1:143"]}';
 a.clickNow('bookmark-toggle');
 assert.equal(a.bookmarkControls.export.disabled,true);
 assert.equal(a.bookmarkControls.import.disabled,true);
 assert.match(a.bookmarks.list,/class="bookmark-remove"[^>]+ disabled/);
 a.release('data/vols/animals_1.js');await idle();
 assert.equal(a.bookmarkControls.export.disabled,false);
 await a.removeBookmark();
 assert.deepEqual(JSON.parse(storage.value).ids,['动物_1:143']);
});


function modernFixture(options={}) {
 const f=bookmarkFixture({modernVersion:1});
 const note=(id,articleId,articleTitle)=>({id,articleId,articleTitle,title:'现代补注小标题',contentSha256:'b'.repeat(64),
  asOf:'2026-12-17',text:'Sourced fixture & plain text.\nSecond line.',
  sources:[{title:'Source & context',url:'https://science.nasa.gov/test-page',published:'2024-03'}]});
 f.modernData={schemaVersion:1,sourceRevision:'a'.repeat(40),
  provenance:{origin:'assistant',labelZh:'助手编写的现代补注，不是原书内容。'},
  notes:[note('split-other','化学_1:136','Split second'),note('motion','物理_1:121','Physics opening')]};
 return Object.assign(f,options);
}
test('modern notes show automatically only with a compatible reader and registry',async()=>{
 for(const [verified,modernVersion] of [[true,undefined],[false,1],[true,2]]){
  const a=await setup(H(C,id('化学_1:136')),[],modernFixture({verified,modernVersion}));
  assert.equal(a.modern.toggle.hidden,true);assert.equal(a.modern.section.hidden,true);
  assert.ok(!a.loads.some(x=>x.includes('modern-notes.js')));
 }
 const a=await setup(H(C,id('化学_1:136')),[],modernFixture());
 assert.equal(a.modern.toggle.hidden,true);assert.equal(a.modern.section.hidden,false);
 assert.equal(a.loads.filter(x=>x.includes('modern-notes.js')).length,2);
});
test('automatic notes stay separate from original and print, with citations and dates',async()=>{
 const a=await setup(H(C,id('化学_1:136')),[],modernFixture()), before=a.original, originalNotes=a.notes, originalHash=a.hashValue;
 assert.equal(a.modern.section.hidden,false);
 assert.match(a.modern.section.innerHTML,/现代补注 · 非原书内容/);
 assert.match(a.modern.section.innerHTML,/<h3>现代补注小标题<\/h3>/);
 assert.match(a.modern.section.innerHTML,/<p class="modern-note-meta">助手编写<\/p>/);
 assert.doesNotMatch(a.modern.section.innerHTML,/不是原书内容/);
 assert.equal((a.modern.section.innerHTML.match(/非原书内容/g)||[]).length,1);
 assert.match(a.modern.section.innerHTML,/time datetime="2026-12-17"/);
 assert.match(a.modern.section.innerHTML,/time datetime="2024-03"/);
 assert.match(a.modern.section.innerHTML,/href="https:\/\/science\.nasa\.gov\/test-page" target="_blank" rel="noopener noreferrer"/);
 assert.match(a.modern.section.innerHTML,/Sourced fixture &amp; plain text/);
 assert.equal(a.original,before);assert.equal(a.notes,originalNotes);assert.equal(a.hashValue,originalHash);
 assert.equal(a.loads.filter(x=>x.includes('modern-notes.js')).length,2);
 assert.ok(!a.loads.some(x=>x.startsWith('http')));
 await a.button('btn-print');
 assert.match(a.printHtml,/Synthetic harmless fixture/);
 assert.doesNotMatch(a.printHtml,/Sourced fixture|参考来源|现代补注/);
 await a.hash(H(C,id('化学_1:001')));assert.equal(a.modern.section.hidden,true);
 assert.doesNotMatch(a.modern.section.innerHTML,/https/);
 await a.hash(H(C,id('化学_1:136')));
 assert.equal(a.loads.filter(x=>x.includes('modern-notes.js')).length,2);
});
test('modern notes follow exact approved IDs only, unavailable/unknown fallback stays free of additions',async()=>{
 const a=await setup(H(C,id('化学_1:136')),[],modernFixture());
 assert.equal(a.modern.section.hidden,false);
 for(const query of [id('化学_1:001'),id('化学_1:099'),id('化学_1:999')+'&n=2','p=777','id=%FF&n=2']){
  await a.hash(H(C,query));assert.equal(a.modern.section.hidden,true,query);
  assert.equal(a.modern.status,'');
 }
 await a.hash(H(P,id('物理_1:121')));assert.equal(a.modern.section.hidden,false);
 assert.equal(a.loads.filter(x=>x.includes('modern-notes.js')).length,2);
});
test('verified source errata stay in one always-on note section without leaking to original, search or print',async()=>{
 const f=modernFixture({modernVersion:undefined});
 const row={title:'排印勘误',text:'Source-only errata <b>fixture</b>',printedPage:53,pdfPage:67};
 const x=f.data[C].articles.find(a=>a.sourceId==='化学_1:136');
 x.sourceErrata=[row,{...row},{...row,printedPage:0},{...row,pdfPage:'67'}];
 const a=await setup(H(C,id(x.sourceId)+'&notes=0'),[],f);
 assert.equal(a.modern.section.hidden,false);
 assert.equal((a.modern.section.innerHTML.match(/<h2 /g)||[]).length,1);
 assert.equal((a.modern.section.innerHTML.match(/排印勘误/g)||[]).length,1);
 assert.match(a.modern.section.innerHTML,/原书勘误 · 正文照录 · 原书第 53 页（PDF 第 67 页）/);
 assert.match(a.modern.section.innerHTML,/Source-only errata &lt;b&gt;fixture&lt;\/b&gt;/);
 assert.doesNotMatch(a.modern.section.innerHTML,/<a /);
 assert.equal(a.notes,'');
 const original=a.original;
 const notes=a.modern.section.innerHTML;
 await a.button('btn-notes');await a.button('btn-notes');
 assert.equal(a.original,original);
 assert.equal(a.modern.section.innerHTML,notes);
 assert.doesNotMatch(a.original,/排印勘误|Source-only errata/);
 assert.doesNotMatch(await a.locateResult('Source-only errata'),/化学_1:136|errata &lt;b/);
 await a.button('btn-print');
 assert.match(a.printHtml,/Synthetic harmless fixture/);
 assert.doesNotMatch(a.printHtml,/排印勘误|Source-only errata/);
 for(const query of [id('化学_1:001'),id('化学_1:099'),id('化学_1:999')+'&n=2','p=777']){
  await a.hash(H(C,query));assert.equal(a.modern.section.hidden,true,query);
  assert.doesNotMatch(a.modern.section.innerHTML,/排印勘误|Source-only errata/);
 }
});
test('archive and annotated excerpt routes do not receive verified source errata',async()=>{
 const erratum={title:'不应显示的原书勘误',text:'hidden correction',printedPage:53,pdfPage:67};
 const archive=modernFixture({verified:false,modernVersion:undefined});
 const archiveArticle=archive.data[C].articles[1];
 archiveArticle.sourceErrata=[erratum];
 const legacy=await setup(H(C,id(archiveArticle.sourceId)),[],archive);
 assert.equal(legacy.modern.section.hidden,true);
 const f=modernFixture({modernVersion:undefined});
 const x=f.data[C].articles[1];
 x.sourceErrata=[erratum];
 x.verification.status='editorial_excerpt';
 x.editorialModernNote={placement:'progress',text:'Normal excerpt note',sources:[]};
 const excerpt=await setup(H(C,id(x.sourceId)),[],f);
 assert.match(excerpt.modern.section.innerHTML,/Normal excerpt note/);
 assert.doesNotMatch(excerpt.modern.section.innerHTML,/原书勘误|hidden correction/);
});
test('modern notes are not searchable or coupled to bookmark or topic controls',async()=>{
 const f=modernFixture();f.pilotVersion=1;
 const a=await setup(H(C,id('化学_1:136')),[],f);
 assert.ok(!a.loads.some(x=>x.includes('reader-knowledge')||x.includes('knowledge-pilot')||x.includes('reader-bookmarks')));
 assert.equal(a.pilot.panel.hidden,true);assert.equal(a.bookmarks.storageReads,0);
 assert.doesNotMatch(await a.locateResult('Sourced fixture'),/Sourced fixture/);
 assert.equal(a.modern.section.hidden,false);
});
test('modern notes cannot survive stale title or load failure, original reader still works',async()=>{
 const stale=modernFixture();stale.modernData.notes[0].articleTitle='Stale exact ID/title pair';
 for(const fixture of [stale,modernFixture({noModernHelper:true}),modernFixture({modernData:undefined})]){
  const a=await setup(H(C,id('化学_1:136')),[],fixture);
   assert.equal(a.modern.section.hidden,true);assert.match(a.modern.status,/^(?:|现代补注暂不可用。)$/);
  assert.match(a.original,/Synthetic harmless fixture/);
 }
});
test('late automatic note load follows the current article',async()=>{
 const a=await setup(H(C,id('化学_1:136')),['data/modern-notes.js'],modernFixture());
 assert.equal(a.modern.section.hidden,true);
 await a.hash(H(C,id('化学_1:001')));
 a.release('data/modern-notes.js');await idle();assert.equal(a.modern.section.hidden,true);
 await a.hash(H(C,id('化学_1:136')));assert.equal(a.modern.section.hidden,false);
});
test('an edited reading uses a regular route and displays a distinct safety note',async()=>{
 const f=modernFixture();
 const x=f.data[C].articles.find(a=>a.sourceId==='化学_1:136');
 x.verification.status='editorial_excerpt';
 x.blocks=[{kind:'historical',notice:'Do not imitate this archival reference.'}];
 x.editorialModernNote={warning:'Safety fixture & context',text:'Modern science fixture',
  sources:[{url:'https://science.nasa.gov/test-page',label:'Primary source'}]};
 const a=await setup(H(C,id('化学_1:136')),[],f);
 assert.match(a.original,/Synthetic harmless fixture/);
 assert.ok(a.original.indexOf('Do not imitate') >= 0);
 assert.ok(a.original.indexOf('Do not imitate') < a.original.indexOf('Synthetic harmless fixture'));
 await a.button('btn-print');
 assert.ok(a.printHtml.indexOf('Do not imitate') >= 0);
 assert.ok(a.printHtml.indexOf('Do not imitate') < a.printHtml.indexOf('Synthetic harmless fixture'));
 assert.match(a.original,/class="modern-note-safety article-safety-lead"[^>]*aria-label="安全提示"/);
 assert.match(a.original,/Safety fixture &amp; context/);
 assert.doesNotMatch(a.original,/Modern science fixture/);
 assert.equal(a.modern.section.hidden,false);
 assert.match(a.modern.section.innerHTML,/Modern science fixture/);
 assert.match(a.modern.section.innerHTML,/href="https:\/\/science\.nasa\.gov\/test-page"/);
 assert.doesNotMatch(a.modern.section.innerHTML,/Safety fixture/);
 await a.hash(H(C,id('化学_1:001')));
 assert.doesNotMatch(a.modern.section.innerHTML,/Modern science fixture/);
});


test('a footer-placed editorial note stays visible at notes=0 and leaves inline warning intact',async()=>{
 const f=modernFixture({modernVersion:undefined});
 const x=f.data[C].articles.find(a=>a.sourceId==='化学_1:136');
 x.verification.status='editorial_excerpt';
 x.blocks=[{kind:'historical',notice:'注意',noticePy:'zhù yì'}];
 x.editorialModernNote={placement:'progress',warning:'No duplicated top warning',
   text:'Modern explanation unchanged & plain.',
   sources:[{url:'https://science.nasa.gov/sun/sunspots/',label:'NASA science',role:'science'},
            {url:'https://eclipse.aas.org/eye-safety',label:'AAS eye safety',role:'safety'}]};
 const a=await setup(H(C,id('化学_1:136')+'&notes=0&py=1'),[],f);
 assert.equal(a.modern.section.hidden,false);
 assert.match(a.modern.section.innerHTML,/现代补注 · 非原书内容/);
 assert.match(a.modern.section.innerHTML,/Modern explanation unchanged &amp; plain/);
 assert.match(a.modern.section.innerHTML,/科学来源[^]*science.nasa.gov[^]*观测安全参考[^]*eclipse.aas.org/);
 assert.doesNotMatch(a.original+a.notes+a.modern.section.innerHTML,/当代科学进展 · 按主题补注|展开 0 条|No duplicated top warning/);
 assert.match(a.original,/<ruby>注<rt>zhù<\/rt><\/ruby>/);
 await a.button('btn-pinyin');
 assert.match(a.original,/<p>注意<\/p>/);
 assert.match(a.modern.section.innerHTML,/Modern explanation unchanged/);
 assert.doesNotMatch(a.notes,/Modern explanation unchanged/);
 await a.button('btn-print');
 assert.match(a.printHtml,/<p>注意<\/p>/);
 await a.button('btn-notes');
 assert.match(a.modern.section.innerHTML,/Modern explanation unchanged/);
 assert.doesNotMatch(a.notes,/Modern explanation unchanged/);
 await a.hash(H(C,id('化学_1:001')+'&notes=0'));
 assert.doesNotMatch(a.modern.section.innerHTML,/Modern explanation unchanged/);
});

function pinyinFixture(options={}) {
 const f=bookmarkFixture(options);
 const a=f.data[A].articles[0];
 a.paras=['鳖〔biē〕字（原书）','地方台表〔xuǎn〕','<演〔yǎn〕>','对照样式〔1〕','补充〔zhū rú解释〕'];
 a.py=['bié zì yuán shū','dì fāng tái biǎo','yán','duì zhào yàng shì','bǔ chōng jiě shì'];
 a.blocks=[{kind:'paragraph'},{kind:'table'},{kind:'heading'},{kind:'paragraph',asset:'assets/fixture.jpg'},{kind:'paragraph'}];
 return f;
}
test('verified screen converts recognized printed gloss to one ruby, toggle off removes just annotation',async()=>{
 const a=await setup(H(A,id('动物_1:079')),[],pinyinFixture());
 assert.match(a.original,/<ruby>鳖<rt>biē<\/rt><\/ruby>/);
 assert.doesNotMatch(a.original,/〔biē〕|bié/);
 assert.match(a.original,/<ruby>字<rt>zì<\/rt><\/ruby>/);
 assert.match(a.original,/<pre[^>]*>地方台表〔xuǎn〕<\/pre>/);
 assert.match(a.original,/对照样式〔1〕/);
 assert.match(a.original,/<h3>&lt;<ruby>演<rt>yǎn<\/rt><\/ruby><wbr>&gt;<\/h3>/);
 await a.button('btn-pinyin');
 assert.match(a.original,/<p>鳖字（原书）<\/p>/);
 assert.doesNotMatch(a.original,/<rt>|biē/);
 assert.match(a.original,/补充〔zhū rú解释〕/);
 await a.button('btn-kids');
 assert.match(a.original,/<ruby>鳖<rt>biē<\/rt><\/ruby>/);
});
test('Math I vertical addition stays aligned in the scrollable reader without changing print text',async()=>{
 const q=art(1,'数学_1:120',75,'Vertical arithmetic');
 q.paras=['  1  50\n100  51','Other equation'];
 q.py=['',''];
 q.blocks=[{id:'eq001',kind:'equation'},{id:'eq002',kind:'equation'}];
 const data={...D,[P]:vol([q])};
 const a=await setup(H(P,'n=1'),[],{data,rows});
 assert.match(a.original,/<pre class="body-structured body-structured-aligned" tabindex="0" role="region"[^>]*>  1  50\n100  51<\/pre>/);
 assert.match(a.original,/<pre class="body-structured">Other equation<\/pre>/);
 await a.button('btn-print');
 assert.match(a.printHtml,/<pre class="body-structured">  1  50\n100  51<\/pre>/);
 assert.doesNotMatch(a.printHtml,/body-structured-aligned/);
});
test('monthly rabbit counts keep the original column pairs at narrow widths',async()=>{
 const row=art(1,'数学_1:060',151,'Rabbit count');
 row.paras=['月份\t12（去年）\t1\t12\n兔子的对数\t1\t1\t233'];
 row.py=[''];row.blocks=[{id:'table-rabbit-months',kind:'table'}];
 const a=await setup(H(P,'n=1'),[],{data:{...D,[P]:vol([row])},rows});
 assert.match(a.original,/<th scope="col">12（去年）<\/th><th scope="col">1<\/th><th scope="col">12<\/th>/);
 assert.match(a.original,/<th scope="row">兔子的对数<\/th><td>1<\/td><td>1<\/td><td>233<\/td>/);
 await a.button('btn-print');
 assert.match(a.printHtml,/<pre class="body-structured">/);
 assert.doesNotMatch(a.printHtml,/body-table-scroll/);
});
test('Jia Xian’s triangle keeps its centered preformatted rows in the reader',async()=>{
 const row=art(1,'数学_1:031',67,'Triangle');
 row.paras=['    1\n  1   1'];row.py=[''];row.blocks=[{id:'table001',kind:'table'}];
 const a=await setup(H(P,'n=1'),[],{data:{...D,[P]:vol([row])},rows});
 assert.match(a.original,/<pre class="body-structured body-structured-aligned"[^>]*>    1\n  1   1<\/pre>/);
});
test('print keeps the verified historical 壑 gloss without contradictory ruby',async()=>{
 const q={...art(1,'地学_1:043',100,'Earth fixture'),verification:{status:'verified'}};
 q.paras=['沟壑〔huò〕深。','沟壑〔huò〕深。'];
 q.py=['gōu hè shēn','gōu hè shēn'];
 q.blocks=[{id:'p006',kind:'paragraph'},{id:'p007',kind:'paragraph'}];
 const a=await setup(H(P,'n=1&py=1'),[],{data:{...D,[P]:vol([q])},rows,verified:true});
 await a.button('btn-print');
 assert.match(a.printHtml,/<ruby>壑<rt><\/rt><\/ruby><wbr>〔huò〕<ruby>深<rt>shēn/);
 assert.equal((a.printHtml.match(/〔huò〕/g)||[]).length,2);
 assert.equal((a.printHtml.match(/<rt>hè<\/rt>/g)||[]).length,1);
 await a.button('btn-pinyin');await a.button('btn-print');
 assert.equal((a.printHtml.match(/沟壑〔huò〕深。/g)||[]).length,2);
 assert.doesNotMatch(a.printHtml,/<rt>/);
});
test('verified print preserves historical inline pronunciation while legacy display is unchanged',async()=>{
 const a=await setup(H(A,id('动物_1:079')+'&py=0'),[],pinyinFixture());
 assert.doesNotMatch(a.original,/〔biē〕/);
 await a.button('btn-print');
 assert.match(a.printHtml,/鳖〔biē〕/);
 assert.match(a.printHtml,/地方台表〔xuǎn〕/);
 const legacy=await setup(H(A,id('动物_1:079')),[],pinyinFixture({verified:false}));
 assert.match(legacy.original,/〔biē〕/);
 assert.match(legacy.original,/<ruby>鳖<rt>bié<\/rt><\/ruby>/);
 const oldShell=await setup(H(A,id('动物_1:079')),[],pinyinFixture({noPinyinHelper:true}));
 assert.match(oldShell.original,/〔biē〕/);
});
