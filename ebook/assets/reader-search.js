/* Static reader search; normalize for matching without altering displayed original text. */
(function (root, create) {
  var search = create();
  if (typeof module === 'object' && module.exports) module.exports = search;
  else root.SWHY_READER_SEARCH = search;
})(typeof window === 'object' ? window : globalThis, function () {
  'use strict';

  const focus = ['author', 'caption', 'formula', 'table', 'note'];
  const rank = {'exact-title': 4, title: 3, author: 2, caption: 2, formula: 2, table: 2, body: 1, note: 1, context: 0};
  const identifiers = /[A-Za-z0-9_]/;
  const own = (o, k) => Object.prototype.hasOwnProperty.call(o, k);
  const object = v => !!v && typeof v === 'object' && !Array.isArray(v);

  function normalize(s) {
    // All replacements are one UTF-16 code unit wide, so match offsets are also original offsets.
    // No compatibility normalization, case folding, symbol folding, or collapsing original units.
    return s.replace(/[\uFF01-\uFF5E\u3000\u00A0\t\r\n\f\v]/g, c =>
      c >= '\uFF01' && c <= '\uFF5E' ? String.fromCharCode(c.charCodeAt(0) - 0xFEE0) : ' ');
  }

  function exactTitle(s) { return s.trim().replace(/ +/g, ' ').replace(/[?。!]$/, '').trim(); }

  function query(value) {
    if (typeof value !== 'string') return null;
    const text = normalize(value).trim().replace(/ +/g, ' ');
    if (!text || text.length > 160) return null;
    const terms = text.split(' ');
    if (terms.length > 8) return null;
    // Formulas and numeric units tolerate whitespace, not intervening unrelated words.
    const tight = terms.some((t, i) => /[=<>≤≥±−+×÷⋅·*/^]/.test(t) ||
      (/^\d+(?:\.\d+)?$/.test(t) && /^[A-Za-z]{1,4}$/.test(terms[i + 1] || '')));
    const splits = [];
    if (!tight) {
      for (let i = terms.length - 1; i > 0; i--) {
        const first = terms.slice(0, i), last = terms.slice(i);
        // Explicitly spaced title keywords plus a local body keyword group. This is not a phrase match.
        if (first.join('').length >= 2) splits.push([
          {text:first.join(' '), terms:first, tight:false},
          {text:last.join(' '), terms:last, tight:false}
        ]);
      }
    }
    return {text, terms, title: exactTitle(text), tight, splits};
  }

  function find(text, term, from, end, start, maxEnd = end) {
    const left = identifiers.test(term.charAt(0)), right = identifiers.test(term.slice(-1));
    for (let at = text.indexOf(term, from); at >= 0 && at + term.length <= maxEnd;
      at = text.indexOf(term, at + 1)) {
      if (left && at > start && identifiers.test(text.charAt(at - 1))) continue;
      if (right && at + term.length < end && identifiers.test(text.charAt(at + term.length))) continue;
      return at;
    }
    return -1;
  }

  function match(value, q, start, end, allowedGap) {
    const s = value.norm;
    const at = find(s, q.text, start, end, start);
    if (at >= 0) return {value, start, end, literal: true, ranges: [[at, at + q.text.length]]};
    if (q.terms.length < 2 || q.terms.some(t => find(s, t, start, end, start) < 0)) return null;
    const limit = q.tight ? q.text.length + 16 : q.text.length + allowedGap;
    const first = q.terms[0];
    // Prefer the shortest local span; never combine terms from different original fields/blocks.
    let best = null;
    for (let begin = find(s, first, start, end, start); begin >= 0;
      begin = find(s, first, begin + 1, end, start)) {
      let prev = begin + first.length;
      const spans = [[begin, prev]];
      for (const term of q.terms.slice(1)) {
        const i = find(s, term, prev, end, start, Math.min(end, begin + limit));
        if (i < 0 || (q.tight && /[^ ]/.test(s.slice(prev, i)))) break;
        prev = i + term.length;
        spans.push([i, prev]);
      }
      if (spans.length !== q.terms.length) continue;
      if (!best || (prev - begin) < width(best)) best = {value, start, end, literal: false, ranges: spans};
    }
    if (best || !q.unordered) return best;
    for (const anchor of q.terms) {
      for (let begin = find(s, anchor, start, end, start); begin >= 0;
        begin = find(s, anchor, begin + 1, end, start)) {
        const ranges = q.terms.map(term => {
          const at = term === anchor ? begin : find(s, term, begin, end, start, begin + limit);
          return [at, at + term.length];
        }).sort((a, b) => a[0] - b[0]);
        if (ranges[0][0] < 0 || ranges.some((r, i) => i && r[0] < ranges[i - 1][1])) continue;
        const candidate = {value, start, end, literal:false, ranges};
        if (!best || width(candidate) < width(best)) best = candidate;
      }
    }
    return best;
  }

  function width(m) { return m.ranges[m.ranges.length - 1][1] - m.ranges[0][0]; }
  const valueOf = raw => ({raw, norm: normalize(raw)});

  function titleMatches(value, q) {
    if (typeof value !== 'string' || !q) return false;
    const title = valueOf(value);
    return !!match(title, q, 0, title.raw.length, 44);
  }

  function validateFields(fields, rows) {
    if (!object(fields)) throw Error('invalid search metadata');
    const indices = new Map(rows.filter(r => typeof r[5] === 'string' && typeof r[3] === 'string').map(r => [r[5], r]));
    const entries = Object.entries(fields);
    if (indices.size !== rows.length || entries.length !== indices.size) {
      throw Error('search metadata must cover each reader identity exactly once');
    }
    for (const [id, side] of entries) {
      if (!indices.has(id) || !object(side)) throw Error('search metadata is outside reader scope');
      for (const [k, v] of Object.entries(side)) {
        if (k === 'author' && typeof v === 'string') continue;
        if (['caption', 'formula', 'table', 'note'].includes(k) && Array.isArray(v) &&
          v.every(s => typeof s === 'string')) continue;
        if (k === 'bodyIds' && Array.isArray(v) && v.length === (side.bodyEnds?.length || 0) + 1 &&
          v.every(id => typeof id === 'string' && id)) continue;
        if (k === 'bodyEnds' && Array.isArray(v)) {
          const raw = indices.get(id)[3];
          let prior = 0;
          if (v.every(p => {
            const ok = Number.isSafeInteger(p) && p > prior && p < raw.length &&
              !(/[\uDC00-\uDFFF]/.test(raw.charAt(p)) && /[\uD800-\uDBFF]/.test(raw.charAt(p - 1)));
            prior = p;
            return ok;
          })) continue;
        }
        throw Error('invalid original search field');
      }
    }
  }

  function prepare(rows, fields) {
    if (fields) validateFields(fields, rows);
    return rows.map((row, order) => {
      const id = row[5];
      const meta = fields && typeof id === 'string' && own(fields, id) ? fields[id] : null;
      const focused = [];
      for (const kind of focus) {
        const content = meta && meta[kind];
        const values = kind === 'author' && typeof content === 'string' ? [content] : content;
        if (values) values.forEach(s => { if (s.trim()) focused.push({kind, value: valueOf(s)}); });
      }
      const body = valueOf(typeof row[3] === 'string' ? row[3] : '');
      return {row, order, title: valueOf(row[2]), body, focused, scoped: !!fields,
        bodyIds: meta?.bodyIds || [],
        bodyEnds: meta && meta.bodyEnds ? meta.bodyEnds.concat(body.raw.length) : [body.raw.length]};
    });
  }

  function better(a, b) {
    return rank[b.kind] - rank[a.kind] || Number(b.whole) - Number(a.whole) ||
      Number(b.match.literal) - Number(a.match.literal) || width(a.match) - width(b.match) ||
      a.order - b.order;
  }

  function search(records, q, limit = 18, volume = '') {
    if (!q) return {total: 0, hits: []};
    if (!q.tight && q.terms.every(term => /^\p{Script=Han}{2,}$/u.test(term)) &&
      new Set(q.terms).size === q.terms.length && records.some(record => record.scoped)) {
      q = {...q, unordered: true};
    }
    const hits = [];
    for (const record of records) {
      const {row, title, focused, body, bodyEnds, bodyIds, scoped, order} = record;
      if (volume && row[0] !== volume) continue;
      const hit = (kind, m, whole = false) => ({row, kind, match: m, whole, order});
      let m = match(title, q, 0, title.raw.length, 44);
      if (m || (q.title && exactTitle(title.norm) === q.title)) {
        const exact = !!q.title && exactTitle(title.norm) === q.title;
        if (!m) m = {value:title, start:0, end:title.raw.length, literal:true, ranges:[[0,title.raw.length]]};
        hits.push(hit(exact ? 'exact-title' : 'title', m, exact));
        continue;
      }
      let best = null;
      for (const field of focused) {
        m = match(field.value, q, 0, field.value.raw.length, 66);
        if (!m) continue;
        const h = hit(field.kind, m, field.value.norm.trim().replace(/ +/g, ' ') === q.text);
        if (!best || better(h, best) < 0) best = h;
      }
      if (best && best.kind !== 'note') { hits.push(best); continue; }
      let start = 0;
      for (const [i, end] of bodyEnds.entries()) {
        m = match(body, q, start, end, 86);
        if (m) {
          const h = {...hit('body', m), blockId:bodyIds[i]};
          if (!best || better(h, best) < 0) best = h;
        }
        start = end;
      }
      if (best) { hits.push(best); continue; }
      // No cross-block phrase or joined legacy body fallback. Use a narrowly ranked,
      // explicitly spaced title-prefix query plus one original body block.
      if (scoped && q.splits.length) {
        for (const [prefix, suffix] of q.splits) {
          if (!match(title, prefix, 0, title.raw.length, 44)) continue;
          start = 0;
          for (const [i, end] of bodyEnds.entries()) {
            m = match(body, suffix, start, end, 65);
            if (m) {
              const h = {...hit('context', m), blockId:bodyIds[i]};
              if (!best || better(h, best) < 0) best = h;
            }
            start = end;
          }
          if (best) break;
        }
        if (best) hits.push(best);
      }
    }
    hits.sort(better);
    return {total: hits.length, hits: hits.slice(0, limit)};
  }

  function snippet(m) {
    const raw = m.value.raw;
    let left = Math.max(m.start, m.ranges[0][0] - 21);
    let right = Math.min(m.end, Math.max(left + 1, m.ranges[m.ranges.length - 1][1] + 24));
    if (/[\uDC00-\uDFFF]/.test(raw.charAt(left)) && left > m.start) left--;
    if (/[\uDC00-\uDFFF]/.test(raw.charAt(right)) && right < m.end) right++;
    let at = left;
    const parts = [];
    for (const [from, to] of m.ranges) {
      if (from > at) parts.push({text: raw.slice(at, from), highlight: false});
      parts.push({text: raw.slice(from, to), highlight: true});
      at = to;
    }
    if (at < right) parts.push({text: raw.slice(at, right), highlight: false});
    return {before: left > m.start, after: right < m.end, parts};
  }

  return {normalize, query, titleMatches, prepare, search, snippet};
});
