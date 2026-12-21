'use strict';
const assert=require('node:assert/strict'),{test}=require('node:test');
const M=require('../assets/reader-modern-notes.js');
const V='《十万个为什么》天文_1', id='天文_1:047', title='题目';
const make=()=>({schemaVersion:1,sourceRevision:'a'.repeat(40),
  provenance:{origin:'assistant',labelZh:'助手编写的现代补注，不是原书内容。'},
  notes:[{id:'sourced-note',articleId:id,articleTitle:title,title:'补注题名',asOf:'2026-12-17',contentSha256:'b'.repeat(64),
  text:'独立补注 & 仅为测试。\n第二行。',sources:[{title:'研究来源',url:'https://science.nasa.gov/moon-phase',published:'2026-02'}]}]});
const article={sourceId:id,title,verification:{status:'verified'}};
test('modern notes exact identity/title/status and optional digest, preserving citation data',()=>{
 const model=M.read(make(),[V]), selected=M.notes(model,article);
 assert.equal(selected[0].sources[0].published,'2026-02');
 assert.equal(selected[0].sources[0].href,'https://science.nasa.gov/moon-phase');
 assert.match(selected[0].text,/\n/);
 for(const a of [{...article,sourceId:'天文_1:048'},{...article,title:'旧标题'},
  {...article,verification:{status:'held'}},{...article,verification:{}},{...article,contentSha256:'f'.repeat(64)}]){
   assert.deepEqual(M.notes(model,a),[]);
 }
});
test('modern registry rejects stale/missing schema, unrelated volumes and unsafe citation shapes',()=>{
 for(const update of [
  x=>delete x.schemaVersion,x=>x.schemaVersion=2,x=>x.provenance.origin='reader',
  x=>x.provenance.labelZh='像原书一样',x=>x.sourceRevision='latest',x=>x.notes[0].articleId='化学_1:136',
  x=>x.notes[0].contentSha256='x'.repeat(64),x=>x.notes[0].sources[0].href='https://example.org/',
  x=>x.notes[0].text='<img src=x>',x=>x.notes[0].id='a--b',
  x=>x.notes.push({...x.notes[0],id:'related-note'}),x=>x.notes.push({...x.notes[0],articleId:'天文_1:048'}),
  x=>x.notes[0].sources.push({...x.notes[0].sources[0]}),
 ]){
  const raw=make();update(raw);assert.throws(()=>M.read(raw,[V]));
 }
 for(const url of [
  'javascript:alert(1)','http://science.nasa.gov/','https://127.0.0.1/','https://science.nasa.gov:443/',
  'https://science.nasa.gov@evil.test/','https://a.localhost/foo','https://science.nasa.gov/%41',
  'https://science.nasa.gov/foo?track=abc','https://science.nasa.gov/foo#section',
  'https://xn--o1.net/','https://science.nasa.gov/foo/../bar','https://science.nasa.gov//bar',
  'https://SCIENCE.nasa.gov/foo','https://science.nasa.gov/foo\n'
 ]) {
  const raw=make();raw.notes[0].sources[0].url=url;assert.throws(()=>M.read(raw,[V]),{name:'TypeError'},url);
 }
});
test('modern note date validates calendar, source dates are optional/partial and not after review',()=>{
 for(const publication of ['2027','2026-12-18','2024-02-30','2026-13','2026-08-9','0000','2024-13-01']){
  const raw=make();raw.notes[0].sources[0].published=publication;
  assert.throws(()=>M.read(raw,[V]),{name:'TypeError'},publication);
 }
 for(const date of ['2026','2026-12','2026-02-29','2026-04-31']){
  const raw=make();raw.notes[0].asOf=date;assert.throws(()=>M.read(raw,[V]));
 }
 for(const publication of ['2024','2024-02','2024-02-29','2026-12-17',undefined]){
  const raw=make();
  if(publication===undefined)delete raw.notes[0].sources[0].published;else raw.notes[0].sources[0].published=publication;
  assert.equal(M.notes(M.read(raw,[V]),article)[0].sources[0].published,publication||'');
 }
});

test('modern registry accepts 4096 unique article notes and rejects 4097',()=>{
  const raw=make(), template=raw.notes[0];
  const sections=['天文_1','天文_2','地学_1','地学_2','动物_1'];
  const volumes=sections.map(section=>'《十万个为什么》'+section);
  raw.notes=Array.from({length:4097},(_,i)=>({...template,
    id:'sourced-note-'+(i+1),
    articleId:sections[Math.floor(i/999)]+':'+String(i%999+1).padStart(3,'0'),
  }));
  assert.equal(M.read({...raw,notes:raw.notes.slice(0,4096)},volumes).byArticle.size,4096);
  assert.throws(()=>M.read(raw,volumes),/Invalid modern-note registry/);
});

// Exercise the actual app renderer without starting its navigation or requiring a browser.
const fs=require('node:fs'), vm=require('node:vm');
function appFixture({verified=true, legacyTopic=false}={}) {
 const script=fs.readFileSync(require.resolve('../assets/app.js'),'utf8');
 const boot=script.lastIndexOf('  function startReader() {');
 assert.ok(boot>0);
 const nodes={'modern-notes':{},'modern-notes-status':{}};
 const w={
  SWHY_MANIFEST:{builtIds:[V],sourceMode:verified?'verified-reader-v1':'archive',
   verification:{scanFilesIncluded:!verified},modernNotesVersion:verified?1:0},
  SWHY_CONCEPTS:{concepts:legacyTopic?[{id:'test-topic',name:'专题',note:{year:'2019',title:'主题材料',
   text:'主题补注全文。',source:'学术文献'}}]:[],subjects:{}},
  SWHY_CATALOG:{[V]:{}},SWHY_READER_MODERN_NOTES:M
 };
 vm.runInNewContext(script.slice(0,boot)+`
  window.renderNoteFixture = function(article, raw, options) {
    volCache[state.v]={articles:[article],historicalRoutes:{byId:{[article.sourceId]:{n:1}}}};
    state.n=1; state.py=options.py; state.notes=options.notes;
    routeIsExact=!options.blocked;
    routeMessage=options.blocked ? {} : null;
    modernNotesData=raw ? window.SWHY_READER_MODERN_NOTES.read(raw,M.builtIds) : null;
    renderModernNotes();
    return {body:contentHtml(article),guide:state.notes?relatedReadingHtml(article):''};
  };
 })();`, {window:w,document:{getElementById:k=>nodes[k]},URL});
 return (a,raw=null,options={})=>{
  const rendered=w.renderNoteFixture(a,raw,{py:0,notes:1,...options});
  return {...rendered,notes:nodes['modern-notes'].innerHTML,hidden:nodes['modern-notes'].hidden};
 };
}
const shownArticle={...article,n:1,core:[],paras:['原文'],py:['yuán wén'],summary:'导读',blocks:[{kind:'paragraph'}]};
const warningSource={label:'美国地质调查局',url:'https://www.usgs.gov/faqs/can-you-predict-earthquakes'};
test('one always-on section for sourced, editorial and legacy notes, separate from inline warning',()=>{
 const a={...shownArticle,notes:[{year:'2020',title:'旧版补注',kind:'correction',quote:'旧版引句',
  text:'旧版补注全文没有截短。'.repeat(12),sources:['https://example.org/research','其他正式资料','javascript:alert(1)']}],
  progress:['test-topic'],blocks:[{kind:'paragraph',notice:'警告',noticePy:'jǐng gào'}],
  editorialModernNote:{warning:'警告',warningPy:'jǐng gào',text:'背景全文',sources:[warningSource]}};
 const view=appFixture({legacyTopic:true})(a,make(),{py:1,notes:0});
 assert.equal(view.hidden,false);
 assert.equal((view.notes.match(/<h2 /g)||[]).length,1);
 for(const x of ['背景全文','旧版引句',a.notes[0].text,'主题补注全文。','独立补注 &amp; 仅为测试。','第二行。',
   '<p class="modern-note-meta">助手编写</p>','2026-02','其他正式资料','https://example.org/research',
   'https://www.usgs.gov/faqs/can-you-predict-earthquakes']) assert.ok(view.notes.includes(x),x);
 assert.doesNotMatch(view.notes,/不是原书内容/);
 assert.doesNotMatch(view.notes,/href="javascript:/);
 assert.equal(view.guide,'');
 assert.match(view.body,/class="historical-context".*<ruby>警<rt>jǐng/);
 assert.doesNotMatch(view.body,/article-safety-lead/);
 assert.doesNotMatch(view.body,/现代补注 · 非原书内容|背景全文/);
});
test('sunspot editorial placement and separate safety lead retain provenance without extra note cards',()=>{
 const fixture=appFixture();
 const a={...shownArticle,sourceId:'天文_1:056',title:'太阳上的黑子是什么？',
  verification:{status:'editorial_excerpt'},
  blocks:[{kind:'paragraph',notice:'不要直视'}],
  editorialModernNote:{placement:'progress',warning:'这里已有就地提示',text:'太阳黑子说明',
   sources:[{label:'科学',url:'https://science.nasa.gov/sun/sunspots/',role:'science'},
    {label:'安全',url:'https://eclipse.aas.org/eye-safety',role:'safety'}]}};
 const view=fixture(a,null,{notes:0});
 assert.match(view.notes,/太阳黑子说明/);
 assert.match(view.notes,/科学来源/);
 assert.match(view.notes,/观测安全参考/);
 assert.doesNotMatch(view.body,/article-safety-lead/);
 assert.match(view.body,/不要直视/);
 const withLead=fixture({...a,editorialModernNote:{...a.editorialModernNote,placement:undefined,warning:'不要裸眼观察'}});
 assert.match(withLead.body,/article-safety-lead.*不要裸眼观察.*historical-context/s);
 assert.doesNotMatch(withLead.notes,/不要裸眼观察/);
 assert.match(withLead.notes,/太阳黑子说明/);
});
test('a repeated contextual warning shows one full note and a linked reminder',()=>{
 const warning='全文警示';
 const shown={...shownArticle,paras:['原文甲','原文乙'],py:['',''],
  blocks:[{kind:'paragraph',notice:warning},{kind:'paragraph',notice:warning}],
  editorialModernNote:{warning,text:'背景全文',sources:[warningSource]}};
 const render=appFixture();
 const view=render(shown);
 assert.equal(view.body.split(warning).length-1,1);
 assert.match(view.body,/id="article-safety-note"/);
 assert.match(view.body,/href="#article-safety-note" data-safety-reference/);
 assert.match(view.notes,/背景全文/);
 const backgroundOnly=render({...shown,blocks:shown.blocks.map(({kind})=>({kind})),
  editorialModernNote:{text:'背景全文',sources:[warningSource]}});
 assert.doesNotMatch(backgroundOnly.body,/modern-note-safety/);
 assert.match(backgroundOnly.notes,/背景全文/);
});
test('the regular browser entry ships the verified notes and inline notices',()=>{
 const entry=fs.readFileSync(require.resolve('../../index.html'),'utf8');
 assert.match(entry,/id="reader-entry" href="ebook\/index\.html"/);
 const site={window:{SWHY_VOL:{}}};
 for(const file of ['manifest.js','vols/astronomy_1.js','modern-notes.js']) {
  vm.runInNewContext(fs.readFileSync(require.resolve('../data/'+file),'utf8'),site);
 }
 const {SWHY_MANIFEST:manifest,SWHY_VOL:volumes,SWHY_MODERN_NOTES:notes}=site.window;
 assert.equal(manifest.sourceMode,'verified-reader-v1');
 assert.equal(manifest.modernNotesVersion,notes.schemaVersion);
 assert.ok(M.read(notes,manifest.builtIds).byArticle.has(id));
 const sunspot=volumes[V].articles.find(a=>a.sourceId==='天文_1:056');
 const view=appFixture()({...sunspot,n:1},null,{notes:0});
 assert.match(view.notes,/现代补注 · 非原书内容/);
 assert.match(view.notes,/磁场集中的较冷区域/);
 assert.match(view.notes,/https:\/\/science\.nasa\.gov\/sun\/sunspots\//);
 assert.match(view.notes,/https:\/\/eclipse\.aas\.org\/eye-safety/);
 assert.equal((view.body.match(/class="historical-context"/g)||[]).length,
              sunspot.blocks.filter(block=>block.notice).length);
 assert.ok(sunspot.blocks.some(block=>block.notice));
 assert.match(view.body,/id="article-safety-note"/);
});
test('legacy reader uses same section and verified fallback never receives the previous note',()=>{
 const a={...shownArticle,notes:[{title:'旧补注',text:'旧说明'}]};
 const legacy=appFixture({verified:false})(a);
 assert.match(legacy.notes,/现代补注 · 非原书内容.*旧补注/s);
 assert.doesNotMatch(legacy.guide,/低频友好|低频提示|旧补注/);
 const fixture=appFixture();
 assert.equal(fixture(shownArticle).hidden,true);
 assert.equal(fixture(a,make(),{blocked:true}).hidden,true);
});
