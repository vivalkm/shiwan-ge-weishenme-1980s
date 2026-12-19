'use strict';

// The reader runs against an in-memory page and search index. No book data is loaded.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const app = fs.readFileSync(path.join(__dirname, '../assets/app.js'), 'utf8');
const flush = () => new Promise(resolve => setImmediate(resolve));

async function fixture(py, { publicNotes, dataMeta = { id: 'synthetic' }, legacyNotes } = {}) {
  const elements = new Map(), timers = new Map(), indexLoads = [];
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
      querySelectorAll() { return []; },
      blur() { this.blurred = true; }, focus() {}, select() {}
    };
  }
  function get(id) {
    if (!elements.has(id)) elements.set(id, element(id === 'search' ? 'INPUT' : 'DIV'));
    return elements.get(id);
  }

  const a = { n: 1, page: 1, title: '甲样本', paras: ['字 < 值'], core: [] };
  if (py !== undefined) a.py = py;
  if (legacyNotes !== undefined) a.notes = legacyNotes;
  const data = { meta: dataMeta, toc: [[1, a.title, 1]], articles: [a] };
  const window = {
    SWHY_MANIFEST: { builtIds: ['synthetic'], volumes: [{ id: 'synthetic', name: '测试卷' }] },
    SWHY_CONCEPTS: { concepts: [], subjects: {} },
    SWHY_CATALOG: { synthetic: { name: '测试卷', offset: 0 } },
    SWHY_VOL: { synthetic: data },
    innerWidth: 1024,
    addEventListener() {},
    print() { prints++; }
  };
  if (publicNotes !== undefined) window.SWHY_PUBLIC_MODERN_NOTES = publicNotes;
  const document = {
    getElementById: get, querySelectorAll() { return []; },
    createElement(tag) { return element(tag.toUpperCase()); },
    body: element('BODY'), addEventListener() {},
    head: {
      appendChild(script) {
        // Explicitly handle only the reader's existing paths; never fetch them.
        if (script.src === 'data/search.js') indexLoads.push(script);
        else if (script.src === 'data/vols/synthetic.js' || /^data\/manifest\.js\?v=/.test(script.src)) {
          script.onload();
        } else {
          throw new Error('Unexpected script: ' + script.src);
        }
      }
    }
  };
  vm.runInNewContext(app, {
    window, document, URL, location: { hash: '' }, history: { replaceState() {} },
    setTimeout(fn) { const id = ++nextTimer; timers.set(id, fn); return id; },
    clearTimeout(id) { timers.delete(id); }
  });
  await flush();
  const input = get('search');
  assert.equal(typeof input.oninput, 'function', 'reader initialized');
  return {
    input, indexLoads, get, timers,
    async runTimers() {
      for (const [id, fn] of Array.from(timers)) {
        if (timers.delete(id)) fn();
      }
      await flush();
    },
    async resolveSearch() {
      assert.equal(indexLoads.length, 1);
      window.SWHY_SEARCH = [
        ['synthetic', 1, '甲样本', '恰当的甲'],
        ['synthetic', 2, '乙样本', '恰当的乙']
      ];
      indexLoads[0].onload();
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

test('an exact authored note stays visible with plain original text and independent legacy toggle', async () => {
  const f = await fixture(undefined, { publicNotes: [noteRow()] });
  const section = f.get('public-modern-note'), shown = section.innerHTML;
  assert.equal(section.hidden, false);
  assert.match(shown, /现代补注 · 非原书内容/);
  assert.match(shown, /补注 &lt;新&gt;/);
  assert.match(shown, /解释 &amp; 例子/);
  assert.match(shown, /2026-12-19/);
  assert.match(shown, /href="https:\/\/example\.test\/note\?a=1&amp;b=2"/);
  assert.match(shown, /rel="noopener noreferrer">来源 &lt;一&gt;<\/a>/);
  const original = f.get('content').innerHTML;
  assert.match(original, /<p>字 &lt; 值<\/p>/);
  assert.doesNotMatch(original, /现代补注/);
  assert.match(f.get('notes').innerHTML, /知识导读|当代科学进展/);
  f.get('btn-notes').onclick();
  assert.equal(f.get('notes').innerHTML, '');
  assert.equal(section.hidden, false);
  assert.equal(section.innerHTML, shown);
  assert.equal(f.get('content').innerHTML, original);
  f.get('btn-notes').onclick();
  assert.match(f.get('notes').innerHTML, /知识导读/);
  assert.equal(section.innerHTML, shown);
  f.get('btn-print').onclick();
  assert.doesNotMatch(f.get('print-area').innerHTML, /现代补注|补注 &lt;新&gt;/);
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

test('missing, malformed or unsourced authored notes do not change the legacy reader', async () => {
  await checkHidden({});
  await checkHidden({ publicNotes: {} });
  await checkHidden({ publicNotes: [null] });
  await checkHidden({ publicNotes: [noteRow({ text: '' })] });
  await checkHidden({ publicNotes: [noteRow({ sources: [] })] });
  const f = await checkHidden({
    publicNotes: [noteRow()],
    legacyNotes: [{ title: '已有补注', text: '此前的说明' }]
  });
  assert.match(f.get('notes').innerHTML, /已有补注/);
  f.get('btn-notes').onclick();
  assert.equal(f.get('public-modern-note').hidden, true);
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
