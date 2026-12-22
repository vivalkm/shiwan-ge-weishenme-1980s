(function (root, create) {
  const routes = create();
  if (typeof module === 'object' && module.exports) module.exports = routes;
  else root.SWHY_ROUTES = routes;
})(typeof window === 'object' ? window : globalThis, function () {
  'use strict';

  function positiveInt(value) {
    if (typeof value === 'number') return Number.isSafeInteger(value) && value > 0 ? value : null;
    if (typeof value !== 'string' || !/^\d+$/.test(value)) return null;
    const n = Number(value);
    return Number.isSafeInteger(n) && n > 0 ? n : null;
  }

  function sourceId(value) {
    return typeof value === 'string' && /^[^\s:&=%?#/]+:[0-9]{3,}$/.test(value) ? value : null;
  }

  function parse(hash, initialVolume, builtIds, catalogIds = builtIds) {
    const values = Object.create(null);
    String(hash || '').replace(/^#/, '').split('&').forEach(pair => {
      const cut = pair.indexOf('=');
      if (cut < 1) return;
      const key = pair.slice(0, cut);
      if (!/^(?:v|id|p|n|py|size|notes|toc)$/.test(key)) return;
      try { values[key] = decodeURIComponent(pair.slice(cut + 1)); }
      catch (_) { /* Ignore only malformed fields; preserve remaining legacy route. */ }
    });
    const id = sourceId(values.id);
    // New links keep v explicitly; permit an unambiguous ID-only link when the known
    // built-volume stem can be inferred from the canonical full-volume name.
    let target = catalogIds.includes(values.v) ? values.v : initialVolume;
    if (!Object.hasOwn(values, 'v') && id) {
      const short = id.split(':')[0];
      const matching = builtIds.filter(v => v === short || v.endsWith('》' + short));
      if (matching.length === 1) target = matching[0];
    }
    const prefs = Object.create(null);
    ['py', 'notes', 'toc'].forEach(k => {
      if (values[k] === '0' || values[k] === '1') prefs[k] = Number(values[k]);
    });
    if (values.size === '1' || values.size === '2') prefs.size = Number(values.size);
    return {v: target, id, p: positiveInt(values.p), n: positiveInt(values.n), prefs};
  }

  function pageOrdinal(data, p) {
    const indexed = (data.pageMap || [])[p];
    if (Number.isInteger(indexed) && indexed >= 0 && indexed < data.articles.length) return indexed + 1;
    // Missing legacy page map: same latest-start rule as the reader's map.
    // At a tied start, prefer the first item in manifest order.
    let bestPage = -Infinity, best = 1;
    for (let i = 0; i < data.articles.length; i++) {
      const page = data.articles[i].page;
      if (page <= p && page > bestPage) { bestPage = page; best = i + 1; }
    }
    return best;
  }

  function entryAt(data, id, fallback) {
    if (!id) return null;
    const hist = data.historicalRoutes;
    const byId = hist && hist.byId;
    if (byId && Object.hasOwn(byId, id)) {
      const meta = byId[id] || {};
      const n = positiveInt(meta.n);
      if (n && data.articles[n - 1]?.sourceId === id) return {n};
      return {n: fallback, blocked: true, id, scan: meta.scanAllowed === true ? positiveInt(meta.page) : null};
    }
    const index = data.articles.findIndex(a => a.sourceId === id);
    return index < 0 ? null : {n: index + 1};
  }

  function resolveEntry(data, request, fallback) {
    const count = data.articles.length;
    if (!count) return {n: 0};
    const clamp = n => Math.max(1, Math.min(count, positiveInt(n) || 1));
    const onMissing = clamp(fallback);
    const hist = data.historicalRoutes;
    const exact = entryAt(data, request.id, onMissing);
    if (exact) return exact;
    if (request.id) return {n: onMissing, blocked: true, id: request.id, scan: null};
    if (request.last === true) return {n: count};
    function atOrdinal(ordinal) {
      if (!ordinal) return null;
      if (hist?.byOrdinal && !request.denseOrdinal)
        return entryAt(data, hist.byOrdinal[ordinal], onMissing);
      const pos = !hist ? positiveInt(request.denseFallback) || ordinal : ordinal;
      return pos <= count ? {n: pos} : null;
    }
    const page = positiveInt(request.p), ordinal = positiveInt(request.n);
    if (request.preferOrdinal) {
      const byNumber = atOrdinal(ordinal);
      if (byNumber) return byNumber;
    }
    if (page) {
      const mode = hist?.pageMode?.[page];
      // Approved-only pack publishes no held source/body or scan links.
      if (mode === 'scan_only' || mode === 'missing')
        return {n: onMissing, blocked: true, id: hist?.byPage?.[page], scan: null};
      const byPrinted = entryAt(data, hist?.byPage?.[page], onMissing);
      if (byPrinted) return byPrinted;
      if (mode === 'verified') return {n: onMissing, blocked: true, scan: null};
      return {n: pageOrdinal(data, page)};
    }
    return atOrdinal(ordinal) || {n: (!hist || request.denseOrdinal) && ordinal ? clamp(ordinal) : onMissing};
  }

  function resolve(data, request, fallback) {
    return resolveEntry(data, request, fallback).n;
  }

  function fromHit(row) {
    const dense = positiveInt(row[4]), historical = positiveInt(row[6]);
    const usesHistorical = row.length === 5 || historical != null;
    return {v: row[0], p: positiveInt(row[1]), n: historical || dense,
      denseFallback: dense, denseOrdinal: !usesHistorical, id: sourceId(row[5]), preferOrdinal: true};
  }

  function blockedHash(v, request, outcome) {
    const pairs = [['v', v]];
    const id = sourceId(outcome.id);
    if (id) pairs.push(['id', id]);
    if (positiveInt(request.p)) pairs.push(['p', request.p]);
    if (positiveInt(request.n)) pairs.push(['n', request.n]);
    return '#' + pairs.map(pair => pair[0] + '=' + encodeURIComponent(pair[1])).join('&');
  }

  function toHash(state, article) {
    const pairs = [['v', state.v]];
    const id = article && sourceId(article.sourceId);
    if (id) pairs.push(['id', id]);
    // Writing n keeps older versions able to open the page; new versions prefer id.
    pairs.push(['n', positiveInt(article && article.historicalOrdinal) || state.n], ['py', state.py], ['size', state.size], ['notes', state.notes]);
    return '#' + pairs.map(pair => pair[0] + '=' + encodeURIComponent(pair[1])).join('&');
  }

  return {parse, resolve, resolveEntry, fromHit, toHash, blockedHash};
});
