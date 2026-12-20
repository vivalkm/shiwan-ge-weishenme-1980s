'use strict';

// The reader runs against an in-memory page and search index. No book data is loaded.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const app = fs.readFileSync(path.join(__dirname, '../assets/app.js'), 'utf8');
const flush = () => new Promise(resolve => setImmediate(resolve));

async function fixture(py, { publicNotes, volumeId = 'synthetic', dataMeta = { id: volumeId },
  legacyNotes, titleCorrections, textCorrections, searchGuards, articleOverrides, toc, volumes = [],
  initialHash, deferredVolumes = [], headLoading = false } = {}) {
  const elements = new Map(), timers = new Map(), indexLoads = [], volumeLoads = [];
  const windowEvents = new Map(), deferred = new Map(), historyCalls = [];
  let nextTimer = 0, prints = 0;
  function element(tagName = 'DIV') {
    const events = new Map();
    return {
      tagName, value: '', innerHTML: '', textContent: '', options: [], style: {},
      dataset: {}, blurred: false, classList: { add() {}, remove() {}, toggle() {} },
      addEventListener(name, fn) {
        if (!events.has(name)) events.set(name, []);
        events.get(name).push(fn);
      },
      emit(name, props = {}) {
        const event = { type: name, target: this, preventDefault() {}, ...props };
        for (const fn of events.get(name) || []) fn.call(this, event);
        if (typeof this['on' + name] === 'function') this['on' + name](event);
      },
      appendChild(child) {
        if (child.tagName === 'OPTION') this.options.push(child);
        if (!this.firstChild) this.firstChild = child;
      },
      insertAdjacentHTML(_position, html) { this.innerHTML += html; },
      querySelector() { return null; },
      querySelectorAll(selector) {
        if (selector === '.global-item') {
          this.globalHits = Array.from(this.innerHTML.matchAll(/class="global-item"/g), () => ({}));
          return this.globalHits;
        }
        if (selector === '.link-row') {
          this.relatedLinks = Array.from(this.innerHTML.matchAll(/class="link-row" data-i="(\d+)"/g), match =>
            ({dataset: {i: match[1]}}));
          return this.relatedLinks;
        }
        if (selector !== '[data-reader-volume]') return [];
        this.volumeLinks = Array.from(this.innerHTML.matchAll(/data-reader-volume="([^"]+)"/g), match =>
          ({dataset: {readerVolume: match[1]}}));
        return this.volumeLinks;
      },
      setAttribute(name, value) { this[name] = value; },
      blur() { this.blurred = true; }, focus() {}, select() {}
    };
  }
  function get(id) {
    if (!elements.has(id)) {
      const el = element(id === 'search' ? 'INPUT' : 'DIV');
      el.hidden = id === 'volume-list';
      elements.set(id, el);
    }
    return elements.get(id);
  }

  const a = { n: 1, page: 1, title: '甲样本', paras: ['字 < 值'], core: [] };
  Object.assign(a, articleOverrides);
  if (py !== undefined) a.py = py;
  if (legacyNotes !== undefined) a.notes = legacyNotes;
  const articles = Array.from({ length: a.n }, (_, i) => i + 1 === a.n ? a : { n: i + 1 });
  const data = { meta: dataMeta, toc: toc ?? [[a.n, a.title, a.page]], articles };
  const window = {
    SWHY_MANIFEST: {
      builtIds: [volumeId, ...volumes.filter(v => v.data).map(v => v.id)],
      volumes: [{id: volumeId, name: '测试卷'}, ...volumes]
    },
    SWHY_CONCEPTS: { concepts: [], subjects: {} },
    SWHY_CATALOG: { [volumeId]: { name: '测试卷', offset: 0 } },
    SWHY_VOL: { [volumeId]: data },
    innerWidth: 1024,
    addEventListener(type, fn) { windowEvents.set(type, fn); },
    print() { prints++; }
  };
  for (const v of volumes) {
    window.SWHY_CATALOG[v.id] = {name: v.name, offset: 0, pdf: v.pdf};
    if (v.data) window.SWHY_VOL[v.id] = v.data;
  }
  if (publicNotes !== undefined) window.SWHY_PUBLIC_MODERN_NOTES = publicNotes;
  if (titleCorrections !== undefined) window.SWHY_PUBLIC_TITLE_CORRECTIONS = titleCorrections;
  if (textCorrections !== undefined) window.SWHY_PUBLIC_TEXT_CORRECTIONS = textCorrections;
  if (searchGuards !== undefined) window.SWHY_PUBLIC_SEARCH_GUARDS = searchGuards;
  const documentEvents = new Map();
  const document = {
    readyState: headLoading ? 'loading' : 'complete',
    getElementById(id) { return this.readyState === 'loading' ? null : get(id); },
    querySelectorAll() { return []; },
    createElement(tag) { return element(tag.toUpperCase()); },
    body: headLoading ? null : element('BODY'),
    addEventListener(type, fn, options) { documentEvents.set(type, {fn, options}); },
    head: {
      appendChild(script) {
        // Explicitly handle only the reader's existing paths; never fetch them.
        if (script.src === 'data/search.js') indexLoads.push(script);
        else if (/^data\/vols\/.+\.js$/.test(script.src) || /^data\/manifest\.js\?v=/.test(script.src)) {
          if (script.src.startsWith('data/vols/')) volumeLoads.push(script.src);
          if (deferredVolumes.some(v => script.src === 'data/vols/' + v + '.js')) {
            const volume = script.src.slice('data/vols/'.length, -3);
            assert.equal(deferred.has(volume), false, 'one script in flight per volume');
            deferred.set(volume, script);
            return;
          }
          script.onload();
        } else {
          throw new Error('Unexpected script: ' + script.src);
        }
      }
    }
  };
  const location = { hash: initialHash ?? '#n=' + a.n };
  const entries = [location.hash];
  let pointer = 0;
  function push(hash) {
    entries.splice(++pointer, entries.length, hash);
    location.hash = hash;
  }
  function showHash(hash) {
    if (location.hash === hash) return;
    location.hash = hash;
    windowEvents.get('hashchange')?.();
  }
  vm.runInNewContext(app, {
    window, document, URL, location,
    history: {
      replaceState(_state, _title, hash) {
        historyCalls.push('replace');
        entries[pointer] = location.hash = hash;
      },
      pushState(_state, _title, hash) { historyCalls.push('push'); push(hash); },
    },
    setTimeout(fn) { const id = ++nextTimer; timers.set(id, fn); return id; },
    clearTimeout(id) { timers.delete(id); }
  });
  if (headLoading) {
    assert.equal(document.getElementById('btn-prev'), null);
    assert.equal(volumeLoads.length, 0, 'no reader request before the DOM exists');
    const ready = documentEvents.get('DOMContentLoaded');
    assert.equal(ready?.options?.once, true, 'startup listener is one-shot');
    document.readyState = 'interactive';
    document.body = element('BODY');
    ready.fn();
  }
  await flush();
  const input = get('search');
  assert.equal(typeof input.oninput, 'function', 'reader initialized');
  return {
    input, indexLoads, volumeLoads, get, timers, article: a, historyCalls,
    hash() { return location.hash; },
    async setHash(hash) {
      if (hash === location.hash) return;
      entries.splice(++pointer, entries.length, hash);
      showHash(hash);
      await flush();
    },
    async traverse(offset) {
      pointer += offset;
      assert.ok(pointer >= 0 && pointer < entries.length, 'in-document history entry exists');
      showHash(entries[pointer]);
      await flush();
    },
    async completeVolume(volume, succeeds = true) {
      const script = deferred.get(volume);
      assert.ok(script, 'a script is loading for ' + volume);
      deferred.delete(volume);
      if (succeeds) script.onload();
      else script.onerror();
      await flush();
    },
    async runTimers() {
      for (const [id, fn] of Array.from(timers)) {
        if (timers.delete(id)) fn();
      }
      await flush();
    },
    async resolveSearch(rows, attempt = 0) {
      assert.equal(indexLoads.length, attempt + 1);
      window.SWHY_SEARCH = rows ?? [
        ['synthetic', 1, '甲样本', '恰当的甲'],
        ['synthetic', 2, '乙样本', '恰当的乙']
      ];
      indexLoads[attempt].onload();
      await flush();
    },
    results() { return get('toc-list').innerHTML; },
    printCount() { return prints; }
  };
}
function type(f, value, props = {}) {
  f.input.value = value;
  f.input.emit('input', props);
}
function escape(f, props = {}) {
  f.input.emit('keydown', { key: 'Escape', ...props });
}
const countHits = html => (html.match(/class="global-item"/g) || []).length;

test('startup from a synchronous head script waits for the reader DOM', async () => {
  const f = await fixture(undefined, {headLoading: true});
  assert.equal(f.get('article-title').textContent, '甲样本');
  assert.equal(typeof f.get('btn-prev').onclick, 'function');
  assert.deepEqual(f.volumeLoads, ['data/vols/synthetic.js']);
});

test('IME waits for the committed text and does not clear an active composition', async () => {
  const f = await fixture();
  f.input.emit('compositionstart');
  type(f, 'jia', { isComposing: true });
  escape(f, { isComposing: true });
  await f.runTimers();
  assert.equal(f.input.value, 'jia');
  assert.equal(f.input.blurred, false);
  assert.equal(f.indexLoads.length, 0);
  assert.doesNotMatch(f.results(), /jia|全库检索/);
  f.input.value = '甲';
  f.input.emit('compositionend');
  type(f, '甲'); // Browser may also send a terminal input event.
  assert.equal(f.timers.size, 1);
  await f.runTimers();
  await f.resolveSearch();
  assert.equal(countHits(f.results()), 1);
  assert.match(f.results(), /甲样本/);
  assert.doesNotMatch(f.results(), /乙样本/);
});

test('a legacy IME keydown does not clear search before normal Escape', async () => {
  const f = await fixture();
  type(f, '乙');
  escape(f, { isComposing: false, keyCode: 229 });
  assert.equal(f.input.value, '乙');
  assert.equal(f.input.blurred, false);
  escape(f);
  await f.runTimers();
  assert.equal(f.indexLoads.length, 0);
  assert.equal(f.input.value, '');
});

test('Escape cancels queued work and invalidates a delayed search', async () => {
  const f = await fixture();
  type(f, '甲');
  escape(f);
  await f.runTimers();
  assert.equal(f.indexLoads.length, 0);
  type(f, '甲');
  await f.runTimers();
  assert.equal(f.indexLoads.length, 1);
  escape(f);
  await f.resolveSearch();
  assert.equal(f.input.value, '');
  assert.equal(f.input.blurred, true);
  assert.equal(countHits(f.results()), 0);
  assert.doesNotMatch(f.results(), /全库检索/);
});

test('a new input invalidates stale results before its debounce fires', async () => {
  const f = await fixture();
  type(f, '甲');
  await f.runTimers();
  type(f, '乙');
  await f.resolveSearch(); // The first request resolves before the second timer.
  assert.equal(countHits(f.results()), 0);
  await f.runTimers();
  assert.equal(countHits(f.results()), 1);
  assert.match(f.results(), /乙样本/);
  assert.doesNotMatch(f.results(), /甲样本/);
});

test('a new composition invalidates a previously in-flight search', async () => {
  const f = await fixture();
  type(f, '乙');
  await f.runTimers();
  f.input.emit('compositionstart');
  type(f, 'jia', { isComposing: true });
  await f.resolveSearch();
  assert.equal(countHits(f.results()), 0);
  f.input.value = '甲';
  f.input.emit('compositionend');
  await f.runTimers();
  assert.equal(countHits(f.results()), 1);
  assert.match(f.results(), /甲样本/);
  assert.doesNotMatch(f.results(), /乙样本/);
});

test('absent pinyin leaves article and print text intact', async () => {
  const f = await fixture();
  assert.match(f.get('content').innerHTML, /<p>字 &lt; 值<\/p>/);
  f.get('btn-print').onclick();
  await f.runTimers();
  assert.match(f.get('print-area').innerHTML, /<p>字 &lt; 值<\/p>/);
  assert.equal(f.printCount(), 1);
});

test('supplied pinyin still renders on screen and in print', async () => {
  const f = await fixture(['zì zhí']);
  assert.match(f.get('content').innerHTML, /<ruby>字<rt>zì<\/rt><\/ruby>/);
  f.get('btn-print').onclick();
  await f.runTimers();
  assert.match(f.get('print-area').innerHTML, /<ruby>值<rt>zhí<\/rt><\/ruby>/);
});

function noteRow(overrides = {}) {
  return {
    volume: 'synthetic', number: 1, articleTitle: '甲样本',
    title: '补注 <新>', text: '解释 & 例子', asOf: '2026-12-19',
    sources: [{ title: '来源 <一>', url: 'https://example.test/note?a=1&b=2' }],
    ...overrides
  };
}
async function checkHidden(options) {
  const f = await fixture(undefined, options);
  assert.equal(f.get('public-modern-note').hidden, true);
  assert.equal(f.get('public-modern-note').innerHTML, '');
  return f;
}

test('one approved modern note stays visible after the body while only related reading can be toggled', async () => {
  const f = await fixture(undefined, {
    publicNotes: [noteRow()],
    articleOverrides: {summary: '重复导读不再渲染', core: ['原来的通用概念'],
      links: [{v: 'synthetic', p: 1, t: '有效的相关篇目', c: '原书参见', built: true}]},
  });
  const section = f.get('public-modern-note'), shown = section.innerHTML;
  const related = f.get('notes'), toggle = f.get('btn-notes');
  assert.equal(section.hidden, false);
  assert.equal((shown.match(/现代补注 · 非原书内容/g) || []).length, 1);
  assert.match(shown, /<h2 id="modern-notes-heading">现代补注 · 非原书内容<\/h2>/);
  assert.match(shown, /补注 &lt;新&gt;/);
  assert.match(shown, /解释 &amp; 例子/);
  assert.match(shown, /2026-12-19/);
  assert.match(shown, /href="https:\/\/example\.test\/note\?a=1&amp;b=2"/);
  assert.match(shown, /rel="noopener noreferrer">来源 &lt;一&gt;<\/a>/);
  const original = f.get('content').innerHTML;
  assert.match(original, /<p>字 &lt; 值<\/p>/);
  assert.doesNotMatch(original, /现代补注|重复导读/);
  assert.match(related.innerHTML, /延伸阅读 · 相关篇目/);
  assert.doesNotMatch(related.innerHTML, /知识导读|核心概念|当代科学进展/);
  assert.equal(toggle['aria-pressed'], 'true');
  toggle.onclick();
  assert.equal(related.hidden, true);
  assert.equal(related.innerHTML, '');
  assert.equal(toggle['aria-pressed'], 'false');
  assert.equal(section.hidden, false);
  assert.equal(section.innerHTML, shown);
  assert.equal(f.get('content').innerHTML, original);
  f.get('btn-kids').onclick();
  assert.equal(related.hidden, true, 'kids mode does not enable related reading');
  assert.equal(f.get('btn-pinyin')['aria-pressed'], 'true');
  toggle.onclick();
  assert.equal(related.hidden, false);
  assert.equal(toggle['aria-pressed'], 'true');
  assert.equal(section.innerHTML, shown);
  f.get('btn-print').onclick();
  const printed = f.get('print-area').innerHTML;
  assert.match(printed, /延伸阅读 · 相关篇目/);
  assert.doesNotMatch(printed, /现代补注|补注 &lt;新&gt;|知识导读|核心概念|当代科学进展|重复导读/);
});

test('authored notes fail closed on wrong metadata, wrong exact keys or duplicate rows', async () => {
  const row = noteRow();
  await checkHidden({ publicNotes: [row], dataMeta: {} });
  await checkHidden({ publicNotes: [row], dataMeta: { id: 'other-volume' } });
  await checkHidden({ publicNotes: [noteRow({ volume: 'other-volume' })] });
  await checkHidden({ publicNotes: [noteRow({ number: '1' })] });
  await checkHidden({ publicNotes: [noteRow({ number: 2 })] });
  await checkHidden({ publicNotes: [noteRow({ articleTitle: '甲样本 ' })] });
  await checkHidden({ publicNotes: [row, noteRow({ title: '重复记录' })] });
});

test('no approved note or valid link means no empty headings and no generic fallback', async () => {
  await checkHidden({});
  await checkHidden({ publicNotes: {} });
  await checkHidden({ publicNotes: [null] });
  await checkHidden({ publicNotes: [noteRow({ text: '' })] });
  await checkHidden({ publicNotes: [noteRow({ sources: [] })] });
  const f = await checkHidden({
    publicNotes: [noteRow()],
    legacyNotes: [{ title: '已有补注', text: '此前的说明' }],
    articleOverrides: {progress: ['generic-unapproved-note'],
      summary: '旧的概述', links: [{v: 'unknown', p: 1, t: '不会添加', built: true}]},
  });
  assert.equal(f.get('notes').hidden, true);
  assert.equal(f.get('notes').innerHTML, '');
  assert.equal(f.get('btn-notes').disabled, true);
  assert.equal(f.article.notes[0].title, '已有补注', 'legacy source remains untouched');
  f.get('btn-print').onclick();
  assert.doesNotMatch(f.get('print-area').innerHTML, /已有补注|此前的说明|旧的概述|当代科学进展|延伸阅读/);
});

test('unsafe sources never become anchors and a valid HTTPS source is retained', async () => {
  const unsafe = [
    { title: 'script', url: 'javascript:alert(1)' },
    { title: 'cleartext', url: 'http://example.test/' },
    { title: 'protocol relative', url: '//example.test/' },
    { title: 'credential', url: 'https://user:password@example.test/' },
    { title: 'malformed', url: 'https://' },
    { title: 'control', url: 'https://example.test/a\nb' }
  ];
  const f = await fixture(undefined, {
    publicNotes: [noteRow({ sources: [...unsafe, ...noteRow().sources] })]
  });
  const rendered = f.get('public-modern-note').innerHTML;
  assert.equal((rendered.match(/<a /g) || []).length, 1);
  assert.match(rendered, /href="https:\/\/example\.test\/note\?a=1&amp;b=2"/);
  assert.doesNotMatch(rendered, /javascript:|http:|credential|protocol relative|malformed|control/);
  await checkHidden({ publicNotes: [noteRow({ sources: unsafe })] });
});

function titleRow(overrides = {}) {
  return {
    volume: 'synthetic', number: 1, page: 1, rawTitle: '甲样本',
    title: '校正样本 <新>', ...overrides
  };
}

test('exact title correction reaches headings and local search without changing raw keys or body', async () => {
  const f = await fixture(undefined, { titleCorrections: [titleRow()], publicNotes: [noteRow()] });
  assert.equal(f.get('article-title').textContent, '校正样本 <新>');
  assert.match(f.get('page-title').textContent, /校正样本 <新>/);
  assert.match(f.results(), /校正样本 &lt;新&gt;/);
  assert.equal(f.article.title, '甲样本');
  assert.match(f.get('content').innerHTML, /<p>字 &lt; 值<\/p>/);
  assert.match(f.get('public-modern-note').innerHTML, /现代补注/);
  for (const term of ['校正样本', '甲样本']) {
    type(f, term);
    await f.runTimers();
    assert.match(f.results(), /class="toc-item active" data-n="1"/);
    assert.match(f.results(), /校正样本 &lt;新&gt;/);
  }
  f.get('btn-print').onclick();
  assert.match(f.get('print-area').innerHTML, /<h1>校正样本 &lt;新&gt;<\/h1>/);
});

test('title corrections require matching article and TOC identity and one exact row', async () => {
  const correct = titleRow();
  for (const options of [
    { titleCorrections: undefined },
    { titleCorrections: [titleRow({ volume: 'other-volume' })] },
    { titleCorrections: [titleRow({ number: '1' })] },
    { titleCorrections: [titleRow({ number: 2 })] },
    { titleCorrections: [titleRow({ page: 2 })] },
    { titleCorrections: [titleRow({ rawTitle: '甲样本 ' })] },
    { titleCorrections: [correct, titleRow({ title: '重复题名' })] },
    { titleCorrections: [correct], dataMeta: { id: 'other-volume' } },
    { titleCorrections: [correct], toc: [[1, '甲样本', 2]] },
    { titleCorrections: [correct], toc: [[1, '异文', 1]] },
    { titleCorrections: [correct], toc: [[1, '甲样本', 1], [1, '异文', 1]] },
    { titleCorrections: [correct], articleOverrides: { page: 2 }, toc: [[1, '甲样本', 1]] },
    { titleCorrections: [correct], articleOverrides: { title: '异文' }, toc: [[1, '甲样本', 1]] }
  ]) {
    const f = await fixture(undefined, options);
    assert.equal(f.get('article-title').textContent, f.article.title);
    assert.doesNotMatch(f.results(), /校正样本|重复题名/);
    f.get('btn-print').onclick();
    assert.ok(f.get('print-area').innerHTML.includes('<h1>' + f.article.title + '</h1>'));
  }
});

const rawGloss = '“四月八，一哺雨，一葡蛇〔zha］”';
const printedGloss = '“四月八，一哺雨，一葡蛇〔zhà〕”';
function glossFixture(paras = ['前' + rawGloss + '后蛇']) {
  const volumeId = '《十万个为什么》动物_1', title = '为什么海蜇会螫人？';
  return {
    volumeId,
    articleOverrides: { n: 6, title, page: 15, paras },
    textCorrections: [{volume: volumeId, number: 6, rawTitle: title, page: 15, paragraph: 0,
      original: rawGloss, corrected: printedGloss, pinyinMap: [0,1,2,3,4,5,6,7,null]}]
  };
}
const glossPinyin = 'qián sì yuè bā yī bǔ yǔ yī pú shé hòu shé';

test('the one verified gloss displays as printed with no conflicting ruby or shifted neighbours', async () => {
  const f = await fixture([glossPinyin], glossFixture());
  const on = f.get('content').innerHTML;
  assert.match(on, /<ruby>葡<rt>pú<\/rt><\/ruby><wbr>蛇〔zhà〕”<ruby>后<rt>hòu<\/rt><\/ruby>/);
  assert.equal((on.match(/<ruby>蛇<rt>shé<\/rt><\/ruby>/g) || []).length, 1);
  assert.doesNotMatch(on, /zha］/);
  assert.equal(f.article.paras[0], '前' + rawGloss + '后蛇');
  f.get('btn-print').onclick();
  assert.ok(f.get('print-area').innerHTML.includes(on));
  f.get('btn-pinyin').onclick();
  assert.equal(f.get('content').innerHTML, '<p>前' + printedGloss + '后蛇</p>');
  f.get('btn-print').onclick();
  assert.ok(f.get('print-area').innerHTML.includes('<p>前' + printedGloss + '后蛇</p>'));
  assert.doesNotMatch(f.get('print-area').innerHTML, /〔zha］/);
});

test('the gloss correction ignores near-miss articles, TOC, text or paragraph positions', async () => {
  const exact = glossFixture();
  for (const [options, expected] of [
    [{ ...exact, dataMeta: { id: 'other-volume' } }, rawGloss],
    [{ ...exact, articleOverrides: { ...exact.articleOverrides, page: 16 } }, rawGloss],
    [{ ...exact, articleOverrides: { ...exact.articleOverrides, n: 7 } }, rawGloss],
    [{ ...exact, articleOverrides: { ...exact.articleOverrides, title: '另一题名' } }, rawGloss],
    [{ ...exact, toc: [[6, exact.articleOverrides.title, 16]] }, rawGloss],
    [glossFixture([rawGloss.replace('zha］', 'zha〕')]), 'zha〕'],
    [glossFixture([rawGloss + rawGloss]), rawGloss],
    [glossFixture(['另一段', rawGloss]), rawGloss]
  ]) {
    const f = await fixture(undefined, options);
    assert.ok(f.get('content').innerHTML.includes(expected));
    assert.doesNotMatch(f.get('content').innerHTML, /zhà/);
  }
});

function textRow(overrides = {}) {
  return {
    volume: 'synthetic', number: 1, rawTitle: '甲样本', page: 1, paragraph: 1,
    original: '显著的', corrected: '的显著', pinyinMap: [2, 0, 1],
    ...overrides
  };
}

const ruby = (han, py) => '<ruby>' + han + '<rt>' + py + '</rt></ruby><wbr>';

test('the exact body correction reorders ruby slots while source, print and neighbours stay intact', async () => {
  const f = await fixture(['bié', 'qián xiǎn zhù de hòu'], {
    articleOverrides: { paras: ['别', '前显著的后'] }, textCorrections: [textRow()]
  });
  assert.equal(f.get('content').innerHTML, '<p>' + ruby('别', 'bié') + '</p><p>' +
    ruby('前', 'qián') + ruby('的', 'de') + ruby('显', 'xiǎn') + ruby('著', 'zhù') + ruby('后', 'hòu') + '</p>');
  f.get('btn-print').onclick();
  assert.ok(f.get('print-area').innerHTML.includes(f.get('content').innerHTML));
  f.get('btn-pinyin').onclick();
  assert.equal(f.get('content').innerHTML, '<p>别</p><p>前的显著后</p>');
  assert.deepEqual(f.article.paras, ['别', '前显著的后']);
  assert.deepEqual(f.article.py, ['bié', 'qián xiǎn zhù de hòu']);
  f.get('btn-print').onclick();
  assert.match(f.get('print-area').innerHTML, /<p>前的显著后<\/p>/);
});

test('the inserted 的 has its own pinyin without displacing the surrounding characters', async () => {
  const f = await fixture(['qián huāng liáng jiǎo luò hòu'], {
    articleOverrides: { paras: ['前荒凉角落后'] },
    textCorrections: [textRow({ paragraph: 0, original: '荒凉角落', corrected: '荒凉的角落',
      pinyinMap: [0, 1, 'de', 2, 3] })]
  });
  assert.equal(f.get('content').innerHTML, '<p>' + ruby('前', 'qián') +
    ruby('荒', 'huāng') + ruby('凉', 'liáng') + ruby('的', 'de') +
    ruby('角', 'jiǎo') + ruby('落', 'luò') + ruby('后', 'hòu') + '</p>');
  f.get('btn-pinyin').onclick();
  assert.equal(f.get('content').innerHTML, '<p>前荒凉的角落后</p>');
});

test('a body correction requires its exact tuple, paragraph, phrase and unique candidate', async () => {
  const base = { articleOverrides: { paras: ['别', '前显著的后'] }, textCorrections: [textRow()] };
  for (const options of [
    { ...base, dataMeta: { id: 'other' }, textCorrections: [textRow({volume: 'other'})] },
    { ...base, dataMeta: { id: 'other' } },
    { ...base, toc: [[1, '甲样本', 2]] },
    { ...base, toc: [[1, '甲样本', 1], [1, '甲样本', 1]] },
    ...[{ number: 2 }, { page: 2 }, { rawTitle: '另一题名' }, { volume: 'other' }, { paragraph: 0 },
      { original: '显著地' }].map(change => ({ ...base, textCorrections: [textRow(change)] })),
    { ...base, textCorrections: [textRow(), textRow()] },
    { ...base, articleOverrides: { paras: ['别', '显著的及显著的'] } },
    { ...base, articleOverrides: { paras: ['显著的', '前显著的后'] } }
  ]) {
    const f = await fixture(undefined, options);
    const visible = f.get('content').innerHTML;
    assert.match(visible, /显著的/);
    assert.doesNotMatch(visible, /的显著/);
    f.get('btn-print').onclick();
    assert.ok(f.get('print-area').innerHTML.includes(visible));
  }
});

test('unusable correction syllables render only the patched phrase without ruby', async () => {
  const articleOverrides = { paras: ['前显著的后'] };
  const f = await fixture(['qián xiǎn zhù  hòu'], {
    articleOverrides, textCorrections: [textRow({paragraph: 0})]
  });
  assert.equal(f.get('content').innerHTML, '<p>' + ruby('前', 'qián') + '的显著' + ruby('后', 'hòu') + '</p>');
  f.get('btn-print').onclick();
  assert.ok(f.get('print-area').innerHTML.includes(f.get('content').innerHTML));
  const noPinyin = await fixture(undefined, {
    articleOverrides, textCorrections: [textRow({paragraph: 0})]
  });
  assert.equal(noPinyin.get('content').innerHTML, '<p>前的显著后</p>');
});

test('a printed two-character gloss suppresses only the two corresponding generated ruby slots', async () => {
  const articleOverrides = { paras: ['前学名叫桫椤〔suoluo］。后桫椤'] };
  const textCorrections = [textRow({paragraph: 0, original: '学名叫桫椤〔suoluo］。',
    corrected: '学名叫桫椤〔suō luó〕。', pinyinMap: [0, 1, 2, null, null]})];
  const f = await fixture(['qián xué míng jiào suō luó hòu suō luó'], { articleOverrides, textCorrections });
  assert.equal(f.get('content').innerHTML, '<p>' + ruby('前', 'qián') + ruby('学', 'xué') +
    ruby('名', 'míng') + ruby('叫', 'jiào') + '桫椤〔suō luó〕。' + ruby('后', 'hòu') +
    ruby('桫', 'suō') + ruby('椤', 'luó') + '</p>');
  f.get('btn-print').onclick();
  assert.ok(f.get('print-area').innerHTML.includes(f.get('content').innerHTML));
  f.get('btn-pinyin').onclick();
  assert.equal(f.get('content').innerHTML, '<p>前学名叫桫椤〔suō luó〕。后桫椤</p>');
  f.get('btn-print').onclick();
  assert.match(f.get('print-area').innerHTML, /前学名叫桫椤〔suō luó〕。后桫椤/);
  assert.doesNotMatch(f.get('print-area').innerHTML, /suoluo］/);
  assert.equal(f.article.paras[0], '前学名叫桫椤〔suoluo］。后桫椤');

  const nearMiss = await fixture(undefined, {
    articleOverrides: {paras: ['前学名叫桫椤〔suoluo〕。后桫椤']}, textCorrections
  });
  assert.match(nearMiss.get('content').innerHTML, /suoluo〕/);
  assert.doesNotMatch(nearMiss.get('content').innerHTML, /suō luó/);
});

test('verified literal corrections update only the matching replacement glyph and keep neighbours in place', async () => {
  for (const [old, replacement, py, map, correctedHtml] of [
    ['拾起', '抬起', 'shí qǐ', ['tái', 1], ruby('抬', 'tái') + ruby('起', 'qǐ')],
    ['门关', '门因关', 'mén guān', [0, 'yīn', 1], ruby('门', 'mén') + ruby('因', 'yīn') + ruby('关', 'guān')],
    ['拾起', '抬起', 'shí qǐ', ['yīn', 1], '抬起']
  ]) {
    const f = await fixture(['qián ' + py + ' hòu'], {
      articleOverrides: { paras: ['前' + old + '后'] },
      textCorrections: [textRow({paragraph: 0, original: old, corrected: replacement, pinyinMap: map})]
    });
    assert.equal(f.get('content').innerHTML, '<p>' + ruby('前', 'qián') + correctedHtml + ruby('后', 'hòu') + '</p>');
    f.get('btn-pinyin').onclick();
    assert.equal(f.get('content').innerHTML, '<p>前' + replacement + '后</p>');
  }
});

test('an inline one-character gloss preserves ruby on the neighbours and ignores a near match', async () => {
  const row = textRow({paragraph: 0, original: '聚伞〔san］花序',
    corrected: '聚伞〔sǎn〕花序', pinyinMap: [0, null, 2, 3]});
  const f = await fixture(['jù sǎn huā xù sǎn'], {
    articleOverrides: {paras: [row.original + '伞']}, textCorrections: [row]
  });
  assert.equal(f.get('content').innerHTML, '<p>' + ruby('聚', 'jù') + '伞〔sǎn〕' +
    ruby('花', 'huā') + ruby('序', 'xù') + ruby('伞', 'sǎn') + '</p>');
  f.get('btn-pinyin').onclick();
  assert.equal(f.get('content').innerHTML, '<p>聚伞〔sǎn〕花序伞</p>');
  const near = await fixture(undefined, {articleOverrides: {paras: ['聚伞〔san〕花序']}, textCorrections: [row]});
  assert.equal(near.get('content').innerHTML, '<p>聚伞〔san〕花序</p>');
});

test('site root redirects into the one reader, preserves route parameters and offers a fallback link', () => {
  const html = fs.readFileSync(path.join(__dirname, '../../index.html'), 'utf8');
  assert.match(html, /<a id="reader-entry" href="电子版\/index\.html">打开阅读器<\/a>/);
  assert.doesNotMatch(html, /export\//);
  const script = html.match(/<script>([\s\S]+?)<\/script>/)[1];
  const link = { href: 'https://example.test/project/%E7%94%B5%E5%AD%90%E7%89%88/index.html' };
  const location = { search: '?source=test', hash: '#v=sample&n=2&py=0', replace(url) { this.target = url; } };
  vm.runInNewContext(script, { document: {getElementById() { return link; }}, location });
  assert.equal(location.target, link.href);
  assert.equal(location.target, 'https://example.test/project/%E7%94%B5%E5%AD%90%E7%89%88/index.html?source=test#v=sample&n=2&py=0');
});

test('the native volume directory opens another volume in place, with scan-only fallback and no export route', async () => {
  const other = { n: 1, page: 1, title: '乙本第一篇', paras: ['乙本正文'], core: [] };
  const f = await fixture(undefined, {volumes: [
    {id: 'second', name: '第二卷', pdf: '第二卷.pdf', data: {meta: {id:'second'}, articles:[other], toc:[[1, other.title, 1]]}},
    {id: 'scan', name: '只有原书的册', pdf: '原书.pdf'}
  ]});
  const toggle = f.get('btn-volumes'), directory = f.get('volume-list');
  assert.equal(directory.hidden, true);
  assert.equal(f.get('vol-select').options.length, 2);
  toggle.onclick();
  assert.equal(directory.hidden, false);
  assert.equal(f.get('toc-list').hidden, true);
  assert.equal(toggle['aria-expanded'], 'true');
  assert.match(directory.innerHTML, /data-reader-volume="second" href="#v=second&amp;n=1&amp;py=1/);
  assert.match(directory.innerHTML, /\.\.\/%E5%8E%9F%E4%B9%A6\.pdf#page=1/);
  assert.doesNotMatch(directory.innerHTML, /export\//);

  let intercepted = false;
  directory.volumeLinks[1].onclick({ctrlKey: true, preventDefault() { intercepted = true; }});
  assert.equal(intercepted, false);
  directory.volumeLinks[1].onclick({preventDefault() { intercepted = true; }});
  await flush();
  assert.equal(intercepted, true);
  assert.equal(directory.hidden, true);
  assert.equal(toggle['aria-expanded'], 'false');
  assert.equal(f.get('toc-list').hidden, false);
  assert.match(f.results(), /乙本第一篇/);
  assert.equal(f.get('article-title').textContent, '乙本第一篇');
  assert.match(f.hash(), /^#v=second&n=1&py=1/);

  f.get('vol-select').value = 'synthetic';
  f.get('vol-select').onchange();
  await flush();
  assert.match(f.hash(), /^#v=synthetic&n=1/);
  toggle.onclick();
  type(f, '甲');
  await f.runTimers();
  assert.equal(directory.hidden, true);
  assert.match(f.results(), /全库检索/);
});

function guardedSearchFixture(overrides = {}) {
  const raw = '序😀拾起旧词然后第二旧词 < &';
  const article = {n: 1, page: 6, title: '原题甲', paras: [raw.slice(0, raw.indexOf('第二')), raw.slice(raw.indexOf('第二'))], core: []};
  const other = {n: 2, page: 6, title: '同页第二篇', paras: ['乙本文字'], core: []};
  const identity = {volume: 'second', page: 6, number: 1, rawTitle: article.title};
  const guard = {...identity, body: [{paragraph: 0, offset: raw.indexOf('拾起旧词')}, {paragraph: 1, offset: raw.indexOf('第二旧词')}], length: raw.length};
  const data = {meta: {id:'second'}, articles:[article, other], toc:[[1, article.title, 6],[2, other.title, 6]]};
  const options = {
    searchGuards: [guard],
    titleCorrections: [{...identity, title:'正题甲'}],
    textCorrections: [
      {...identity, paragraph: 0, original:'拾起旧词', corrected:'抬起新词及增补'},
      {...identity, paragraph: 1, original:'第二旧词', corrected:'第二新词'}
    ],
    volumes: [{id: 'second', name: '第二卷', data}],
    ...overrides
  };
  const index = [[identity.volume, identity.page, article.title, raw]];
  return {options, guard, raw, index, article, data};
}

test('a guarded cross-volume result uses corrected title and snippets, and opens the exact same-page article', async () => {
  const s = guardedSearchFixture();
  const f = await fixture(undefined, s.options);
  type(f, '第二新词');
  await f.runTimers();
  assert.deepEqual(f.volumeLoads, ['data/vols/synthetic.js']);
  await f.resolveSearch(s.index);
  assert.match(f.results(), /正题甲/);
  assert.match(f.results(), /抬起新词及增补然后<em>第二新词<\/em> &lt; &amp;/);
  assert.equal(s.index[0][2], '原题甲');
  assert.equal(s.index[0][3], s.raw);
  assert.equal(s.article.paras.join(''), s.raw);
  assert.deepEqual(f.volumeLoads, ['data/vols/synthetic.js']);

  for (const word of ['正题甲', '原题甲', '抬起新词']) {
    type(f, word);
    await f.runTimers();
    assert.match(f.results(), /class="global-item"[^>]*>正题甲/);
  }
  assert.equal(f.indexLoads.length, 1);
  f.get('toc-list').globalHits[0].onclick();
  await flush();
  assert.deepEqual(f.volumeLoads, ['data/vols/synthetic.js','data/vols/second.js']);
  assert.match(f.hash(), /^#v=second&n=1&/);
  assert.equal(f.get('article-title').textContent, '正题甲');
});

test('mismatched guard identity, lengths and offsets, duplicates, and overlapping edits leave the raw index intact', async () => {
  const base = guardedSearchFixture();
  const original = base.options.textCorrections;
  const overlap = {...base.guard, body: [base.guard.body[0],
    {paragraph:1, offset:base.raw.indexOf('旧词然后')}]};
  for (const [s, index] of [
    [guardedSearchFixture({searchGuards: [{...base.guard, page: 7}]}), base.index],
    [guardedSearchFixture({searchGuards: [{...base.guard, length: base.raw.length + 1}]}), base.index],
    [guardedSearchFixture({searchGuards: [{...base.guard, body: [{...base.guard.body[0], offset: 2}, base.guard.body[1]]}]}), base.index],
    [guardedSearchFixture({searchGuards: [base.guard, base.guard]}), base.index],
    [base, [...base.index, ...base.index]],
    [guardedSearchFixture({searchGuards: [overlap], textCorrections: [
      original[0], {...original[1], original:'旧词然后', corrected:'旧词并'}
    ]}), base.index],
    [guardedSearchFixture({textCorrections: [original[0], original[0]]}), base.index]
  ]) {
    const f = await fixture(undefined, s.options);
    type(f, '拾起旧词');
    await f.runTimers();
    await f.resolveSearch(index);
    assert.match(f.results(), /原题甲/);
    assert.match(f.results(), /<em>拾起旧词<\/em>/);
    assert.doesNotMatch(f.results(), /正题甲|抬起新词|第二新词/);
  }
});

test('guarded search rechecks the legacy tuple and article slot after loading before using its ordinal', async () => {
  for (const fault of ['toc','ordinal']) {
    const s = guardedSearchFixture();
    if (fault === 'toc') s.data.toc[0][2] = 5;
    else s.data.articles.reverse();
    const f = await fixture(undefined, s.options);
    type(f, '正题甲');
    await f.runTimers();
    await f.resolveSearch(s.index);
    assert.match(f.results(), /正题甲/);
    s.data.pageMap = [];
    s.data.pageMap[6] = 1; // legacy navigation would choose slot 2
    f.get('toc-list').globalHits[0].onclick();
    await flush();
    assert.match(f.hash(), /^#v=second&n=2&/);
  }
});

test('a lazy corrected-index projection does not publish an invalidated query', async () => {
  const s = guardedSearchFixture();
  const f = await fixture(undefined, s.options);
  type(f, '正题甲');
  await f.runTimers();
  type(f, '无关');
  await f.resolveSearch(s.index);
  assert.doesNotMatch(f.results(), /正题甲|class="global-item"/);
  await f.runTimers();
  assert.doesNotMatch(f.results(), /正题甲|class="global-item"/);
  type(f, '第二新词');
  await f.runTimers();
  assert.match(f.results(), /正题甲/);
  assert.equal(f.indexLoads.length, 1);
});

test('a failed search script can be retried by the next query', async () => {
  const s = guardedSearchFixture();
  const f = await fixture(undefined, s.options);
  type(f, '未找到');
  await f.runTimers();
  f.indexLoads[0].onerror();
  await flush();
  type(f, '正题甲');
  await f.runTimers();
  assert.equal(f.indexLoads.length, 2);
  await f.resolveSearch(s.index, 1);
  assert.match(f.results(), /正题甲/);
});

function navigationVolume(id, count) {
  const articles = Array.from({ length: count }, (_, i) => ({
    n: i + 1, page: (i + 1) * 10, title: id + ' article ' + (i + 1),
    paras: ['synthetic text'], core: [],
  }));
  return {id, name: id, pdf: id + '.pdf',
    data: {meta: {id}, articles, toc: articles.map(a => [a.n, a.title, a.page])}};
}

function selectVolume(f, volume) {
  const selector = f.get('vol-select');
  selector.value = volume;
  selector.onchange();
}

test('a cold volume hash resolves its printed page after loading without discarding valid settings', async () => {
  const f = await fixture(undefined, {volumes: [navigationVolume('cold', 3)], deferredVolumes: ['cold']});
  await f.setHash('#v=cold&p=20&py=1&notes=%FF');
  assert.equal(f.get('article-title').textContent, '甲样本');
  assert.equal(f.get('vol-select').value, 'synthetic');
  f.get('btn-pinyin').onclick();
  assert.equal(f.hash(), '#v=cold&p=20&py=1&notes=%FF');
  await f.completeVolume('cold');
  assert.equal(f.get('article-title').textContent, 'cold article 2');
  assert.match(f.hash(), /^#v=cold&n=2&py=0&.*notes=1/);
  assert.ok(!f.historyCalls.includes('push'));
});

test('a malformed hash does not throw at startup or erase another valid field', async () => {
  const f = await fixture(undefined, {initialHash: '#v=%E0%A4%A&n=%&size=2&py=0'});
  assert.equal(f.get('article-title').textContent, '甲样本');
  assert.match(f.hash(), /^#v=synthetic&n=1&py=0&size=2&/);
  await f.setHash('#v=%FF&notes=%GG&py=1');
  assert.match(f.hash(), /^#v=synthetic&n=1&py=1&size=2&notes=1&/);
});

test('Previous crosses to the prior volume end and Back and Forward restore without adding history', async () => {
  const f = await fixture(undefined, {volumes: [navigationVolume('middle', 2), navigationVolume('last', 2)]});
  selectVolume(f, 'last');
  await flush();
  assert.equal(f.get('article-title').textContent, 'last article 1');
  f.get('btn-prev').onclick();
  await flush();
  assert.equal(f.get('article-title').textContent, 'middle article 2');
  const pushes = f.historyCalls.filter(entry => entry === 'push').length;
  assert.equal(pushes, 2);
  await f.traverse(-1);
  assert.equal(f.get('article-title').textContent, 'last article 1');
  await f.traverse(-1);
  assert.equal(f.get('article-title').textContent, '甲样本');
  await f.traverse(1);
  await f.traverse(1);
  assert.equal(f.get('article-title').textContent, 'middle article 2');
  assert.equal(f.historyCalls.filter(entry => entry === 'push').length, pushes);
});

test('a shared slow volume request cannot overwrite a newer volume or article', async () => {
  const f = await fixture(undefined, {
    volumes: [navigationVolume('slow', 3), navigationVolume('fast', 2)], deferredVolumes: ['slow'],
  });
  selectVolume(f, 'slow');
  selectVolume(f, 'slow');
  assert.equal(f.volumeLoads.filter(path => path === 'data/vols/slow.js').length, 1);
  assert.match(f.hash(), /^#v=synthetic&n=1&/);
  selectVolume(f, 'fast');
  await flush();
  f.get('btn-next').onclick();
  await flush();
  const displayedRoute = f.hash();
  await f.completeVolume('slow');
  assert.equal(f.get('article-title').textContent, 'fast article 2');
  assert.equal(f.hash(), displayedRoute);
  assert.equal(f.get('vol-select').value, 'fast');
});

test('failed navigation leaves the displayed route usable and the same script can be retried', async () => {
  const f = await fixture(undefined, {
    volumes: [navigationVolume('retry', 2), navigationVolume('good', 2)], deferredVolumes: ['retry'],
  });
  selectVolume(f, 'good');
  await flush();
  await f.setHash('#v=retry&p=20');
  await f.completeVolume('retry', false);
  assert.equal(f.get('article-title').textContent, 'good article 1');
  assert.equal(f.get('vol-select').value, 'good');
  assert.match(f.hash(), /^#v=good&n=1&/);
  assert.match(f.get('toast').textContent, /无法加载/);
  f.get('btn-next').onclick();
  await flush();
  assert.equal(f.get('article-title').textContent, 'good article 2');
  await f.setHash('#v=retry&p=20');
  assert.equal(f.volumeLoads.filter(path => path === 'data/vols/retry.js').length, 2);
  await f.completeVolume('retry');
  assert.equal(f.get('article-title').textContent, 'retry article 2');
});

test('related reading uses native links, handles exact printed labels and can open a cold volume', async () => {
  const f = await fixture(undefined, {
    volumes: [navigationVolume('related', 2), {id: 'scan-only', name: '仅原书扫描', pdf: 'scan.pdf'}],
    deferredVolumes: ['related'],
    articleOverrides: {links: [
      {v: 'unknown', p: 33, t: '无效册', built: true},
      {v: 'related', p: 20, t: '相关题 <甲>', c: '原书参见', built: true},
      {v: 'scan-only', p: 3, t: '仍可查看原书扫描', c: '相关主题', built: false},
    ]},
  });
  const section = f.get('notes');
  assert.equal(section.hidden, false);
  assert.equal((section.innerHTML.match(/延伸阅读 · 相关篇目/g) || []).length, 1);
  assert.match(section.innerHTML, /href="#v=related&amp;[^"]*&amp;p=20">.*相关题 &lt;甲&gt;/);
  assert.match(section.innerHTML, /第 20 页 · 原书参见/);
  assert.doesNotMatch(section.innerHTML, /关联「原书参见」|无效册/);
  assert.match(section.innerHTML, /href="\.\.\/scan\.pdf#page=3" target="_blank" rel="noopener noreferrer"/);
  const [articleLink, scanLink] = section.relatedLinks;
  assert.equal(typeof scanLink.onclick, 'undefined', 'scan links keep native navigation');
  let intercepted = false;
  articleLink.onclick({ctrlKey: true, preventDefault() { intercepted = true; }});
  assert.equal(intercepted, false, 'modifier clicks follow the native link');
  articleLink.onclick({button: 0, preventDefault() { intercepted = true; }});
  assert.equal(intercepted, true);
  assert.equal(f.get('article-title').textContent, '甲样本');
  await f.completeVolume('related');
  assert.equal(f.get('article-title').textContent, 'related article 2');
  assert.match(f.hash(), /^#v=related&n=2&/);
  assert.equal(section.hidden, true, 'next article without links has no empty heading');
});
