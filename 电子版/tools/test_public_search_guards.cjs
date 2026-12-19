'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const app = path.resolve(__dirname, '..');
const read = rel => fs.readFileSync(path.join(app, rel), 'utf8');
const guardFile = 'assets/public-search-guards.js';
const guardName = 'SWHY_PUBLIC_SEARCH_GUARDS';
const tuple = (volume, page, title) => JSON.stringify([volume, page, title]);

function registry(rel, name) {
  const window = {};
  vm.runInNewContext(read(rel), {window}, {timeout: 1000});
  assert.ok(Array.isArray(window[name]), rel + ': missing registry');
  // Export ordinary same-realm JSON values for strict equality checks.
  return JSON.parse(JSON.stringify(window[name]));
}

function payload(rel, name) {
  const js = read(rel);
  const separator = js.indexOf('=');
  assert.ok(separator >= 0 && js.slice(0, separator).trim() === 'window.' + name,
    rel + ': unexpected payload assignment');
  try {
    return JSON.parse(js.slice(separator + 1).trim().replace(/;$/, ''));
  } catch {
    // Never print archived text in test diagnostics.
    assert.fail(rel + ': malformed JSON payload');
  }
}

function deriveGuards() {
  const approvals = new Map();
  for (const [rel, name, kind] of [
    ['assets/public-title-corrections.js', 'SWHY_PUBLIC_TITLE_CORRECTIONS', 'title'],
    ['assets/public-text-corrections.js', 'SWHY_PUBLIC_TEXT_CORRECTIONS', 'body']
  ]) {
    for (const row of registry(rel, name)) {
      const {volume, number, page, rawTitle} = row;
      assert.ok(typeof volume === 'string' && Number.isInteger(number) && number > 0 &&
        Number.isInteger(page) && page > 0 && typeof rawTitle === 'string' && rawTitle,
      rel + ': malformed public identity');
      const key = tuple(volume, page, rawTitle);
      const entry = approvals.get(key) || {volume, number, page, rawTitle, title: false, body: new Map()};
      assert.equal(entry.number, number, key + ': conflicting ordinal');
      if (kind === 'title') {
        assert.ok(!entry.title && typeof row.title === 'string' && row.title && row.title !== rawTitle,
          key + ': duplicate or invalid title correction');
        entry.title = true;
      } else {
        const {paragraph, original, corrected} = row;
        assert.ok(Number.isInteger(paragraph) && paragraph >= 0 && !entry.body.has(paragraph) &&
          typeof original === 'string' && original && typeof corrected === 'string' && corrected && original !== corrected,
        key + ': duplicate or invalid paragraph correction');
        entry.body.set(paragraph, original);
      }
      approvals.set(key, entry);
    }
  }

  const search = new Map();
  for (const row of payload('data/search.js', 'SWHY_SEARCH')) {
    if (!Array.isArray(row)) continue;
    const key = tuple(row[0], row[1], row[2]);
    if (!approvals.has(key)) continue;
    assert.ok(row.length === 4 && typeof row[3] === 'string' && !search.has(key),
      key + ': invalid or non-unique indexed tuple');
    search.set(key, row[3]);
  }
  const manifest = payload('data/manifest.js', 'SWHY_MANIFEST');
  const volumes = new Map();
  const guards = [];
  // Derive only the registered safe windows. Never republish search text or article paragraphs.
  for (const [key, entry] of approvals) {
    const {volume, number, page, rawTitle} = entry;
    if (!volumes.has(volume)) {
      const match = /^《十万个为什么》([^/\\]+_[12])$/.exec(volume);
      assert.ok(match && manifest.builtIds.filter(v => v === volume).length === 1,
        key + ': volume has no unique built reader route');
      volumes.set(volume, payload('data/vols/' + match[1] + '.js', 'SWHY_VOL[' + JSON.stringify(volume) + ']'));
    }
    const data = volumes.get(volume);
    const article = data.articles[number - 1];
    const toc = data.toc.filter(row => row[0] === number);
    assert.ok(data.meta.id === volume && article && article.n === number &&
      data.articles.filter(a => a.n === number).length === 1 && article.title === rawTitle && article.page === page &&
      toc.length === 1 && toc[0][1] === rawTitle && toc[0][2] === page,
    key + ': article position, identity or TOC disagrees');
    assert.ok(Array.isArray(article.paras) && article.paras.every(p => typeof p === 'string'),
      key + ': invalid source paragraphs');
    const indexed = search.get(key);
    assert.ok(typeof indexed === 'string' && indexed === article.paras.join(''),
      key + ': exact indexed-body/paragraph parity failed');

    const body = [];
    let lastEnd = -1;
    for (const [paragraph, original] of [...entry.body].sort((a, b) => a[0] - b[0])) {
      const p = article.paras[paragraph];
      const start = typeof p === 'string' ? p.indexOf(original) : -1;
      assert.ok(start >= 0 && start === p.lastIndexOf(original),
        key + ': correction not unique within registered paragraph ' + paragraph);
      // Use JS UTF-16 offsets, as in String.slice/indexOf, with no invented boundary separators.
      const offset = article.paras.slice(0, paragraph).reduce((n, s) => n + s.length, 0) + start;
      assert.ok(offset >= lastEnd && offset === indexed.indexOf(original) &&
        offset === indexed.lastIndexOf(original),
      key + ': correction not uniquely aligned in indexed paragraph ' + paragraph);
      body.push({paragraph, offset});
      lastEnd = offset + original.length;
    }
    guards.push({volume, number, page, rawTitle, body, length: indexed.length});
  }
  return guards.sort((a, b) => a.volume < b.volume ? -1 : a.volume > b.volume ? 1 : a.number - b.number);
}

if (process.argv.includes('--emit')) {
  const guards = deriveGuards();
  // Read-only: emit only the small identity/offset guard artifact, never corpus text.
  process.stdout.write('// Verified public correction targets only; regenerate with tools/test_public_search_guards.cjs --emit.\n' +
    'window.' + guardName + ' = [\n  ' + guards.map(row => JSON.stringify(row)).join(',\n  ') + '\n];\n');
} else {
  test('public search guards exactly match the verified correction identities and indexed windows', () => {
    const expected = deriveGuards();
    const saved = registry(guardFile, guardName);
    assert.ok(saved.length === expected.length, 'public guard coverage differs from the correction registries');
    for (const [i, guard] of expected.entries()) {
      const actual = saved[i];
      assert.ok(actual && actual.volume === guard.volume && actual.number === guard.number &&
        actual.page === guard.page && actual.rawTitle === guard.rawTitle && actual.length === guard.length &&
        Array.isArray(actual.body) && actual.body.length === guard.body.length &&
        actual.body.every((b, j) => b && b.paragraph === guard.body[j].paragraph && b.offset === guard.body[j].offset) &&
        Object.keys(actual).length === 6 && actual.body.every(b => Object.keys(b).length === 2),
      tuple(guard.volume, guard.page, guard.rawTitle) + ': stale public search guard');
    }
  });
}
