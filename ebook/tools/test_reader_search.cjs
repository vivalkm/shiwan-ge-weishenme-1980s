'use strict';

const assert = require('node:assert/strict');
const {test} = require('node:test');
const S = require('../assets/reader-search.js');

const vol = '《十万个为什么》数学_1';
const stable = i => '数学_1:' + String(i).padStart(3, '0');
const row = (i, title, body = '') => [vol, i, title, body, i, stable(i), i];
function run(rows, fields, query, cap) {
  return S.search(S.prepare(rows, fields), S.query(query), cap);
}
function ranked(rows, fields, query, cap) {
  return run(rows, fields, query, cap).hits.map(h => [h.row[5], h.kind]);
}

test('rank across all hits before truncating, so late exact titles win', () => {
  const rows = Array.from({length:25}, (_,i) => row(i+1, '前置记录'+i, '这里介绍森林生态。'));
  rows.push(row(26,'森林？'), row(27,'森林里的故事'));
  const result = run(rows, null, '森林', 3);
  assert.equal(result.total,27);
  assert.deepEqual(result.hits.map(h=>[h.row[5],h.kind]),[
    [stable(26),'exact-title'],[stable(27),'title'],[stable(1),'body']
  ]);
});
test('seven legacy slots stay untouched and stable ID survives ranking', () => {
  const r=row(5,'以前的序号','拥有稳定编号。'); r[6]=50;
  const out=run([r],null,'稳定编号');
  assert.equal(out.hits[0].row,r); assert.equal(out.hits[0].row.length,7);
  assert.equal(out.hits[0].row[6],50);
});
test('four and five columns remain markerless title and body routes', () => {
  const data=[['a',2,'最早的标题','正文甲'],['b',3,'后来','正文乙',2]];
  assert.equal(run(data,null,'标题').hits[0].row,data[0]);
  assert.equal(run(data,null,'正文乙').hits[0].row,data[1]);
});
test('focused original fields outrank body, never attach one byline to another ID', () => {
  const rows=[row(1,'概览','文本有张曼丽。'),row(2,'内容'),row(3,'图画')];
  const fields={[stable(1)]:{},[stable(2)]:{author:'张曼丽'},[stable(3)]:{caption:['张曼丽题图']}};
  const [a,b,c]=ranked(rows,fields,'张曼丽');
  assert.deepEqual([a,b,c],[[stable(2),'author'],[stable(3),'caption'],[stable(1),'body']]);
});
test('caption, formula and table are distinct focused labels', () => {
  const rows=[row(1,'图册'),row(2,'计算'),row(3,'数表')];
  const fields={[stable(1)]:{caption:['地衣的诞生']},[stable(2)]:{formula:['0.8125×2=1.6250']},
    [stable(3)]:{table:['矿石\n含量'] }};
  assert.deepEqual(ranked(rows,fields,'地衣的诞生'),[[stable(1),'caption']]);
  assert.deepEqual(ranked(rows,fields,'0.8125×2=1.6250'),[[stable(2),'formula']]);
  assert.deepEqual(ranked(rows,fields,'矿石 含量'),[[stable(3),'table']]);
});
test('width-only title normalization and omission of a trailing question mark', () => {
  const rows=[row(1,'什么叫Ｘ？')];
  assert.deepEqual(ranked(rows,null,'什么叫X?'),[[stable(1),'exact-title']]);
  assert.deepEqual(ranked(rows,null,'什么叫X'),[[stable(1),'exact-title']]);
  assert.deepEqual(ranked(rows,null,'什么叫x'),[]);
});
test('Chinese substring and ordered nearby title keywords', () => {
  const rows=[row(1,'什么是分子？什么是原子？')];
  assert.deepEqual(ranked(rows,null,'分子 原子'),[[stable(1),'title']]);
  assert.deepEqual(ranked(rows,null,'原子 分子'),[]);
});
test('library search supports reversed Chinese keywords, note matches, block IDs and volume filters', () => {
  const rows = [row(1, '太阳上的黑子是什么？', '演示。光合作用。'), row(2, '电脑')];
  rows[1][0] = '另一册';
  const fields = {
    [stable(1)]: {bodyEnds:['演示。'.length], bodyIds:['intro', 'photosynthesis']},
    [stable(2)]: {note:['以 AlphaZero 为例。']}
  };
  const records = S.prepare(rows, fields);
  assert.equal(S.search(records, S.query('黑子 太阳')).hits[0].kind, 'title');
  assert.equal(S.search(records, S.query('光合作用')).hits[0].blockId, 'photosynthesis');
  assert.equal(S.search(records, S.query('AlphaZero'), 18, '另一册').hits[0].kind, 'note');
  assert.equal(S.search(records, S.query('光合作用'), 18, '另一册').total, 0);
});
test('literal scientific notation and unit case remain distinct', () => {
  const rows=[row(1,'公式'),row(2,'单位'),row(3,'公式差异')];
  const f={[stable(1)]:{formula:['A×B=4', 'm² − 1']},[stable(2)]:{table:['3 mA', 'NaCl', '150 s']},
    [stable(3)]:{formula:['A x B=4', 'm2 - 1']}};
  assert.deepEqual(ranked(rows,f,'A×B=4'),[[stable(1),'formula']]);
  assert.deepEqual(ranked(rows,f,'AxB=4'),[]);
  assert.deepEqual(ranked(rows,f,'A x B=4'),[[stable(3),'formula']]);
  assert.deepEqual(ranked(rows,f,'m² − 1'),[[stable(1),'formula']]);
  assert.deepEqual(ranked(rows,f,'m2 - 1'),[[stable(3),'formula']]);
  assert.deepEqual(ranked(rows,f,'mA'),[[stable(2),'table']]);
  assert.deepEqual(ranked(rows,f,'MA'),[]);
  assert.deepEqual(ranked(rows,f,'Na'),[]);
  assert.deepEqual(ranked(rows,f,'50 s'),[]);
});
test('literal HTML-like characters remain raw text in snippet parts', () => {
  const rows=[row(1,'字符')], fields={[stable(1)]:{formula:['Ａ＜Ｂ & <tag>，原文。']}};
  const result=run(rows,fields,'A<B');
  const p=S.snippet(result.hits[0].match);
  assert.deepEqual(p.parts,[{text:'Ａ＜Ｂ',highlight:true},{text:' & <tag>，原文。',highlight:false}]);
});
test('no phrase or ordered token match invented across original body boundaries', () => {
  const end='物门”。'.length;
  const rows=[row(1,'原本','物门”。自然界动物')], fields={[stable(1)]:{bodyEnds:[end]}};
  assert.deepEqual(ranked(rows,fields,'物门”。自然界动'),[]);
  assert.deepEqual(ranked(rows,fields,'物门 自然界'),[]);
  assert.deepEqual(ranked(rows,null,'物门”。自然界动'),[[stable(1),'body']]);
});
test('focused fragment arrays are never combined into one imaginary caption or formula', () => {
  const r=[row(1,'没有目标词')], f={[stable(1)]:{caption:['动物甲','乙尾'],formula:['AX','XB']}};
  assert.deepEqual(ranked(r,f,'甲 乙'),[]);
  assert.deepEqual(ranked(r,f,'甲乙'),[]);
  assert.deepEqual(ranked(r,f,'AX XB'),[]);
});
test('explicit title plus one original block ranks below a full body match', () => {
  const rows=[row(1,'其他题名','二进位制的示例 10111。'),row(2,'十进与二进位制','给出的表示为 10111。')];
  const fields={[stable(1)]:{},[stable(2)]:{}};
  assert.deepEqual(ranked(rows,fields,'二进位制 10111'),[[stable(1),'body'],[stable(2),'context']]);
  assert.deepEqual(ranked(rows,null,'二进位制 10111'),[[stable(1),'body']]);
  assert.deepEqual(ranked(rows,fields,'二进位制10111'),[]);
});
test('title contextual search never joins the tail across original blocks', () => {
  const r=[row(1,'二进位制的故事','数字 10111。其他的字符结尾')];
  const f={[stable(1)]:{bodyEnds:['数字 10111。'.length]}};
  assert.deepEqual(ranked(r,f,'二进位制 10111 结尾'),[]);
});
test('malformed or incomplete metadata fails; empty row is legal', () => {
  const rows=[row(1,'文章一'),row(2,'文章二')];
  assert.throws(()=>S.prepare(rows,{}),/exactly once/);
  assert.throws(()=>S.prepare(rows,{[stable(1)]:{}}),/exactly once/);
  assert.throws(()=>S.prepare(rows,{[stable(1)]:{},[stable(9)]:{}}),/outside reader scope/);
  assert.throws(()=>S.prepare([rows[0],rows[0]],{[stable(1)]:{}}),/exactly once/);
  assert.throws(()=>S.prepare(rows,{[stable(1)]:{caption:'malformed'},[stable(2)]:{}}),/invalid original search field/);
  assert.doesNotThrow(()=>S.prepare(rows,{[stable(1)]:{},[stable(2)]:{}}));
});
test('invalid UTF-16 boundaries do not allow joined results', () => {
  const rows=[row(1,'字形','甲𠮷乙')];
  for (const bodyEnds of [[0],[2],[4],[3,1],[1,1]]) {
    assert.throws(()=>S.prepare(rows,{[stable(1)]:{bodyEnds}}),/invalid original search field/);
  }
  const f={[stable(1)]:{bodyEnds:[1,3]}};
  assert.deepEqual(ranked(rows,f,'𠮷'),[[stable(1),'body']]);
  assert.deepEqual(ranked(rows,f,'甲𠮷'),[]);
});
test('queries are bounded without converting an overlong query into another term', () => {
  assert.equal(S.query('字'.repeat(161)),null);
  assert.equal(S.query('一 二 三 四 五 六 七 八 九'),null);
  assert.equal(S.query('  '),null);
});
