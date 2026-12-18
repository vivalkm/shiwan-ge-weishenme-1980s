'use strict';

const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const helperPath = path.join(__dirname, '../assets/reader-bookmarks.js');
const B = require(fs.existsSync(helperPath) ? helperPath : './reader-bookmarks.js');

const X = '化学_1:001';
const Y = '化学_1:136';
const Z = '天文_1:137';
const MIS = '化学_1:008';
const SOME = id => [X, Y, Z].includes(id);
function mem(raw = null) {
  return {
    raw, writes: 0,
    getItem(key) { assert.equal(key, B.KEY); return this.raw; },
    setItem(key, value) { assert.equal(key, B.KEY); this.writes++; this.raw = value; }
  };
}

test('portable IDs only, exact version, order and idempotence', () => {
  const s = B.exportBookmarks([Y, X, Y]);
  assert.equal(s, '{"version":1,"ids":["化学_1:136","化学_1:001"]}');
  assert.deepEqual(B.parse(s), {ids:[Y,X]});
  assert.deepEqual(B.parse(' { "ids" : [], "version":1 } '), {ids:[]});
  assert.equal(B.exportBookmarks(B.parse(s).ids), s);
});

test('strict schema rejects unknown fields, repeated fields, invalid IDs and fallback coordinates', () => {
  for (const raw of ['null','[]','{"version":true,"ids":[]}',
    '{"version":1,"ids":[],"title":"extra"}', '{"version":1,"version":1,"ids":[]}',
    '{"version":1,"ids":[],"ids":[]}', '{"version":2,"ids":[]}', '{"version":1.0,"ids":[]}',
    '{"version":1,"ids":[1]}', '{"version":1,"ids":["化学_1:000"]}',
    '{"version":1,"ids":["化学_1:1"]}', '{"version":1,"ids":["化学_1:001\\n"]}',
    '{"version":1,"ids":["#化学_1:001"]}', '{"version":1,"ids":["化学_1:001?x=1"]}',
    '{"version":1,"ids":["/化学_1:001"]}', '{"version":1,"ids":["<script>"]}',
    '{"version":1,"ids":[["化学_1:001"]]}', '{"version":1,"ids":[{"p":42}]}',
    '{"version":1,"ids":["化学_1:001",]}', '{"ve\\u0072sion":1,"ids":[]}']) {
    assert.throws(() => B.parse(raw), TypeError, raw);
  }
});

test('byte and raw item limits count UTF-8 and duplicate entries before normalization', () => {
  const nominal = B.exportBookmarks([]);
  assert.deepEqual(B.parse(nominal + ' '.repeat(B.MAX_BYTES - nominal.length)), {ids:[]});
  assert.throws(() => B.parse(nominal + ' '.repeat(B.MAX_BYTES - nominal.length + 1)), RangeError);
  assert.throws(() => B.parse(nominal + '　'.repeat(12_000)), RangeError);
  assert.throws(() => B.parse(JSON.stringify({version:1,ids:Array(201).fill(X)})), RangeError);
  assert.throws(() => B.exportBookmarks(Array(201).fill(X)), RangeError);
});

test('explicit save/remove only and no effect from inactive ID or repeated save', () => {
  const s=mem();
  assert.deepEqual(B.read(s), {ids:[],available:true});
  assert.equal(s.writes,0);
  assert.equal(B.setSaved(s,MIS,true,SOME).reason,'inactive');
  assert.equal(B.setSaved(s,X,true,() => 'yes').reason,'inactive');
  assert.equal(B.setSaved(s,X,true,() => {throw Error('bad resolver');}).reason,'inactive');
  assert.equal(s.writes,0);
  assert.equal(B.setSaved(s,X,true,SOME).added,true);
  assert.equal(B.setSaved(s,X,true,SOME).added,undefined);
  assert.equal(s.writes,1);
  // Explicit removal is permitted even when the saved entry is no longer active.
  assert.equal(B.setSaved(s,X,false,() => false).removed,true);
  assert.equal(s.writes,2);
  assert.deepEqual(B.read(s).ids,[]);
});

test('explicit merge preserves order, skips duplicates/inactive IDs and never exceeds cap', () => {
  const s=mem(B.exportBookmarks([X]));
  const result=B.importBookmarks(s,B.exportBookmarks([MIS,Y,X,Z]),SOME);
  assert.deepEqual(result,{ids:[X,Y,Z],available:true,added:2,skipped:2});
  assert.equal(s.writes,1);
  assert.equal(B.importBookmarks(s,B.exportBookmarks([MIS]),SOME).added,0);
  assert.equal(s.writes,1);
  const ids=Array.from({length:199},(_,i) => '物理_1:' + String(i+1).padStart(3,'0'));
  const almost=mem(B.exportBookmarks(ids));
  assert.equal(B.importBookmarks(almost,B.exportBookmarks([X,Y]),SOME).ids.length,200);
  assert.equal(B.setSaved(almost,Y,true,SOME).reason,'limit');
  assert.equal(almost.writes,1);
});

test('read or write failures safely return detached snapshots without losing persistent entries', () => {
  const badRead={getItem(){throw new Error('disabled');}};
  assert.deepEqual(B.read(badRead),{ids:[],available:false,reason:'storage'});
  assert.equal(B.setSaved(badRead,X,true,SOME).available,false);
  const badWrite=mem(B.exportBookmarks([X]));
  badWrite.setItem=()=>{throw new Error('quota');};
  assert.deepEqual(B.importBookmarks(badWrite,B.exportBookmarks([Y]),SOME),
    {ids:[X],available:false,reason:'storage',added:0,skipped:1});
  assert.equal(B.setSaved(badWrite,X,false,SOME).available,false);
  assert.equal(B.read(badWrite).ids[0],X);
  const corrupt=mem('{"bad":"tampered"}');
  assert.equal(B.read(corrupt).reason,'invalid');
  assert.equal(B.setSaved(corrupt,X,true,SOME).reason,'invalid');
  assert.equal(corrupt.writes,0);
});

test('browser export works with no local storage, DOM or network', () => {
  const vm=require('node:vm');
  const ctx={window:{}, TextEncoder};
  vm.runInNewContext(fs.readFileSync(require.resolve(fs.existsSync(helperPath)?helperPath:'./reader-bookmarks.js'),'utf-8'),ctx);
  assert.equal(ctx.window.SWHY_BOOKMARKS.KEY,B.KEY);
  assert.equal(ctx.window.SWHY_BOOKMARKS.exportBookmarks([Y]),B.exportBookmarks([Y]));
});
