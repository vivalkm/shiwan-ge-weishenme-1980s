'use strict';
const assert = require('node:assert/strict');
const {test} = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const routes = require('../assets/reader-routes.js');
const search = require('../assets/reader-search.js');
const runtime = fs.readFileSync(require.resolve('../assets/reader-library.js'), 'utf8');

const A = '《十万个为什么》动物_1';
const B = '《十万个为什么》天文_1';
const a1 = '动物_1:001', a2 = '动物_1:002', a3 = '动物_1:003', b1 = '天文_1:001';
const index = {volumes: [
  {id:A, name:'动物', file:'animals_1.json'}, {id:B, name:'天文', file:'astronomy_1.json'}
]};
const fixtures = {
  'index.json': index,
  'animals_1.json': {
    legacyOrdinals:[null,a1,a2,a3], legacyPages:[null,a1,a2,a3],
    legacyPageModes:[null,'verified','scan_only','verified'],
    articles:[
      {sourceId:a1, title:'鲸鱼', author:'甲作者', page:1, blocks:[
        {id:'first',kind:'paragraph',text:'海洋',pinyin:'hǎi yáng'},
        {id:'second',kind:'paragraph',text:'研究',pinyin:'yán jiū'},
        {id:'third',kind:'paragraph',text:'提示前的文字'}
      ], context:{warning:'安全提示',blocks:['third'],excludeFromSearch:['third']},
      note:{title:'现代补注',text:'这里是补注'}},
      {sourceId:a3, title:'森林', page:3, blocks:[{id:'first',kind:'paragraph',text:'树林'}]}
    ]
  },
  'astronomy_1.json': {legacyOrdinals:[null,b1], legacyPages:[null,b1],
    legacyPageModes:[null,'verified'],
    articles:[{sourceId:b1, title:'月球', page:1, blocks:[{id:'first',kind:'paragraph',text:'卫星'}]}]}
};
const plain = x => JSON.parse(JSON.stringify(x));

async function open(data = fixtures) {
  const loads = [];
  const window = {};
  vm.runInNewContext(runtime, {window, fetch:async (url, options) => {
    assert.equal(options.cache,'no-store');
    loads.push(url);
    const file = data[url.replace('data/library/','')];
    return {ok:!!file, status:file?200:404, json:async()=>plain(file)};
  }});
  return {library:await window.SWHY_LIBRARY.open(), loads};
}

test('reader starts with the index and caches one request per volume', async () => {
  const {library,loads}=await open();
  assert.deepEqual(loads,['data/library/index.json']);
  const [left,right]=await Promise.all([library.volume(A),library.volume(A)]);
  assert.equal(left,right);
  assert.deepEqual(loads,['data/library/index.json','data/library/animals_1.json']);
  assert.deepEqual(plain(left.toc),[[1,'鲸鱼',1],[2,'森林',3]]);
  assert.equal(left.articles[0].py[0],'hǎi yáng');
  assert.equal(left.articles[0].blocks[2].notice,'安全提示');
});

test('stable ID, printed page, and old ordinal continue to route correctly', async () => {
  const {library}=await open();
  const volume=await library.volume(A);
  const req=routes.parse('#id='+encodeURIComponent(a3)+'&n=1&p=1',B,[A,B],[A,B]);
  assert.equal(req.v,A);
  assert.equal(routes.resolveEntry(volume,req,1).n,2);
  assert.equal(routes.resolveEntry(volume,{p:3,n:1},1).n,2);
  assert.equal(routes.resolveEntry(volume,{n:3},1).n,2);
  assert.equal(routes.resolveEntry(volume,{n:2},1).blocked,true);
  assert.equal(routes.resolveEntry(volume,{id:a2,n:1},1).blocked,true);
  assert.equal(routes.resolveEntry(volume,{id:'动物_1:999'},1).blocked,true);
});

test('reading and search use the same edited data after refresh, including new and removed IDs', async () => {
  const edited=plain(fixtures);
  const doc=edited['animals_1.json'];
  doc.articles[0].blocks[0].text='深海洋流';
  doc.articles[0].blocks[0].pinyin='shēn hǎi yáng liú';
  doc.articles.splice(1,1,{sourceId:'动物_1:004',title:'珊瑚',page:4,
    blocks:[{id:'first',kind:'paragraph',text:'礁石'}]});
  const {library}=await open(edited);
  const volume=await library.volume(A);
  assert.equal(volume.articles[0].paras[0],'深海洋流');
  assert.equal(volume.articles[0].py[0],'shēn hǎi yáng liú');
  assert.equal(routes.resolveEntry(volume,{id:'动物_1:004'},1).n,2);
  assert.equal(routes.resolveEntry(volume,{id:a3},1).blocked,true);
  const {rows,fields}=await library.search();
  const ids=plain(rows.map(r=>r[5]));
  assert.deepEqual(ids,[a1,'动物_1:004',b1]);
  search.prepare(rows,fields);
  assert.match(rows[0][3],/深海洋流/);
  assert.doesNotMatch(rows[0][3],/提示前的文字|这里是补注/);
  assert.equal(fields[a1].author,'甲作者');
  assert.deepEqual(plain(fields[a1].bodyEnds),[4]);
});

test('misaligned pinyin is hidden, while a missing inline anchor is rejected', async () => {
  const edited=plain(fixtures);
  const row=edited['animals_1.json'].articles[0];
  row.blocks[0].text='深海洋流';
  const {library}=await open(edited);
  assert.equal((await library.volume(A)).articles[0].py[0],'');
  row.blocks.pop();
  await assert.rejects((await open(edited)).library.volume(A),/不存在的段落/);
});

test('the released JSON library loads every unique article and searchable field', async () => {
  const data=Object.fromEntries(
    fs.readdirSync(path.join(__dirname,'../data/library')).map(name=>
      [name,JSON.parse(fs.readFileSync(path.join(__dirname,'../data/library',name),'utf8'))]));
  for (const {articles} of Object.values(data)) {
    for (const article of articles || []) {
      const images = [...article.blocks.map(block => block.asset).filter(Boolean),
        ...(article.figures || []).map(figure => figure.src)];
      for (const image of images) {
        assert.match(image, /^assets\/(?:[\w.-]+\/)*[\w.-]+$/, article.sourceId);
        assert.ok(!image.split('/').includes('..') && fs.existsSync(path.join(__dirname, '..', image)), image);
      }
    }
  }
  const {library}=await open(data);
  const {rows,fields}=await library.search();
  assert.equal(library.volumes.length,14);
  assert.ok(rows.length>0);
  assert.equal(new Set(rows.map(row=>row[5])).size,rows.length);
  assert.equal(search.prepare(rows,fields).length,rows.length);
});
