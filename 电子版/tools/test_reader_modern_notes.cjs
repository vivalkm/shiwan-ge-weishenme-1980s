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

test('modern registry accepts 384 unique article notes and rejects 385',()=>{
  const raw=make(), template=raw.notes[0];
  raw.notes=Array.from({length:385},(_,i)=>({...template,
    id:'sourced-note-'+(i+1), articleId:'天文_1:'+String(i+1).padStart(3,'0'),
  }));
  assert.equal(M.read({...raw,notes:raw.notes.slice(0,384)},[V]).byArticle.size,384);
  assert.throws(()=>M.read(raw,[V]),/Invalid modern-note registry/);
});
