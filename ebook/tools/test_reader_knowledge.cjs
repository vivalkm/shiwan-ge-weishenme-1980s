'use strict';

const {test}=require('node:test'), assert=require('node:assert/strict');
const K=require('../assets/reader-knowledge.js');
const A='《十万个为什么》天文_1', B='《十万个为什么》气象_1';
const first='天文_1:129',second='气象_1:045';
const signature='0'.repeat(64);
const title1='什么是二十四节气？', title2='节气与季候';
const raw=()=>({
 schemaVersion:1, sourceRevision:'a'.repeat(40),
 provenance:{origin:'assistant',basis:'verified-title',labelZh:'由助手依据已校对篇名拟订；不是原书内容，未经人工审定。'},
 concepts:[{id:'solar-terms',type:'topic',label:'二十四节气',aliases:['廿四节气','廿四个节气']}],
 articleTags:[
  {articleId:first,conceptId:'solar-terms',title:title1,printedPage:283,decision:'approved',evidence:'verified-title',contentSha256:signature},
  {articleId:second,conceptId:'solar-terms',title:title2,printedPage:91,decision:'approved',evidence:'verified-title',contentSha256:signature}
 ],
 edges:[{sourceId:first,targetId:second,type:'same_topic_different_angle',rationaleZh:'同一个主题的另一篇。',decision:'candidate'}]
});
function vol(id,title,p) {
 return {articles:[{sourceId:id,title,page:p,verification:{status:'verified'}}],historicalRoutes:{byId:{[id]:{n:1,page:p}}}};
}
const loaded=()=>new Map([[A,vol(first,title1,283)],[B,vol(second,title2,91)]]);
test('vetted registry confirms exact same title, printed page and verified active article',()=>{
 const m=K.read(raw(),[A,B]);assert.deepEqual(m.volumes,[A,B]);
 assert.equal(K.confirm(m,loaded()),m);
});
test('strict approved decisions, helper schema and source/provenance validation',()=>{
 for (const mutate of [
  x=>x.schemaVersion=2,x=>x.sourceRevision='latest',x=>delete x.provenance,
  x=>x.provenance.origin='human',x=>x.articleTags[0].decision='candidate',
  x=>x.articleTags[0].evidence='archive',x=>x.articleTags[0].contentSha256='x'.repeat(64)
 ]){
  const f=raw();mutate(f);assert.throws(()=>K.read(f,[A,B]));
 }
});
test('unbuilt IDs and duplicate or inconsistent references are rejected',()=>{
 assert.throws(()=>K.read(raw(),[A]),/unbuilt/);
 const f=raw();f.articleTags.push({...f.articleTags[0]});
 assert.throws(()=>K.read(f,[A,B]),/duplicate/);
 const c=raw();c.concepts.push({id:'other-topic',type:'topic',label:'另一主题',aliases:[]});
 c.articleTags.push({...c.articleTags[0],conceptId:'other-topic',title:'不一致'});
 assert.throws(()=>K.read(c,[A,B]),/inconsistent/);
});
test('unknown topic parent, cyclic hierarchy, malformed candidate edge or inverse duplicate fail closed',()=>{
 for (const change of [
  f=>f.concepts[0].broader='ghost',f=>f.concepts[0].broader='solar-terms',
  f=>f.edges[0].type='endorsed',f=>f.edges[0].decision='approved',
  f=>f.edges[0].targetId='气象_1:999',
  f=>f.edges.push({...f.edges[0],sourceId:second,targetId:first})
 ]) {
  const f=raw();change(f);assert.throws(()=>K.read(f,[A,B]));
 }
});
test('withheld/dense mismatch, wrong page/title and missing verified status are not eligible',()=>{
 for (const change of [
  d=>d.get(A).historicalRoutes.byId[first].n=null,d=>d.get(A).historicalRoutes.byId[first].n=2,
  d=>d.get(A).historicalRoutes.byId[first].page=284,d=>d.get(A).articles[0].page=284,
  d=>d.get(A).articles[0].title='另题',d=>d.get(A).articles[0].verification.status='pending',
  d=>d.delete(A),
 ]) {
  const d=loaded();change(d);assert.throws(()=>K.confirm(K.read(raw(),[A,B]),d),/not verified/);
 }
});
test('filter by reviewed topic title or exact per-topic aliases, not body text',()=>{
 const m=K.confirm(K.read(raw(),[A,B]),loaded());
 assert.deepEqual(K.topics(m,'  廿四个节气  ')[0].articles.map(a=>a.id),[first,second]);
 assert.equal(K.topics(m,'二十四')[0].id,'solar-terms');
 assert.deepEqual(K.topics(m,'太阳日'),[]);
});
test('same-topic candidate is symmetric; background links do not imply an inverse edge',()=>{
 let f=raw(),m=K.read(f,[A,B]);
 assert.equal(K.related(m,first)[0].article.id,second);
 assert.equal(K.related(m,second)[0].article.id,first);
 f=raw();f.edges[0].type='background_for';m=K.read(f,[A,B]);
 assert.equal(K.related(m,first)[0].article.id,second);
 assert.deepEqual(K.related(m,second),[]);
});

test('pilot admits the bounded topic and edge sample but rejects one beyond',()=>{
 const f=raw();
 for (let i=1;i<31;i++){
  const id='topic-extra-'+i;
  f.concepts.push({id,type:'topic',label:'主题'+i,aliases:[]});
  f.articleTags.push({...f.articleTags[0],conceptId:id});
 }
 assert.equal(K.read(f,[A,B]).concepts.size,31);
 f.concepts.push({id:'over-limit',type:'topic',label:'额外主题',aliases:[]});
 f.articleTags.push({...f.articleTags[0],conceptId:'over-limit'});
 assert.throws(()=>K.read(f,[A,B]),/pilot size or shape/);
 const e=raw();
 for(let i=1;i<=9;i++){
  e.articleTags.push({...e.articleTags[0],articleId:'天文_1:'+String(i).padStart(3,'0')});
 }
 const edges=[];
 for(let i=0;i<e.articleTags.length;i++){
  for(let j=i+1;j<e.articleTags.length;j++){
   edges.push({...e.edges[0],sourceId:e.articleTags[i].articleId,targetId:e.articleTags[j].articleId});
  }
 }
 e.edges=edges.slice(0,46);
 assert.equal(K.read(e,[A,B]).edges.length,46);
 e.edges=edges.slice(0,47);
 assert.throws(()=>K.read(e,[A,B]),/pilot size or shape/);
});

test('pilot admits exactly 71 approved tags and rejects one more',()=>{
 const f=raw();
 for (let i=1;i<=69;i++){
  f.articleTags.push({...f.articleTags[0],articleId:'天文_1:'+String(i).padStart(3,'0')});
 }
 assert.equal(K.read(f,[A,B]).refs.size,71);
 f.articleTags.push({...f.articleTags[0],articleId:'天文_1:070'});
 assert.throws(()=>K.read(f,[A,B]),/pilot size or shape/);
});
