/* Optional, local editorial metadata for the verified reader. No I/O or DOM work in this helper. */
(function (root, create) {
  var pilot = create();
  if (typeof module === 'object' && module.exports) module.exports = pilot;
  else root.SWHY_READER_KNOWLEDGE = pilot;
})(typeof window === 'object' ? window : globalThis, function () {
  'use strict';

  const stableId = /^([\u4e00-\u9fff]+_[12]):[0-9]{3,}$/;
  const conceptId = /^[a-z][a-z0-9_-]{1,63}$/;
  const edgeTypes = new Set(['same_topic_different_angle', 'background_for']);
  const object = o => !!o && typeof o === 'object' && !Array.isArray(o);
  const text = (s, max) => typeof s === 'string' && s.trim() && s.length <= max;
  const page = n => Number.isSafeInteger(n) && n > 0;
  const must = (ok, msg) => { if (!ok) throw Error(msg); };

  function read(raw, builtIds) {
    must(object(raw) && raw.schemaVersion === 1 && typeof raw.sourceRevision === 'string' &&
      /^[0-9a-f]{40}$/.test(raw.sourceRevision), 'invalid pilot revision');
    const p = raw.provenance;
    must(object(p) && p.origin === 'assistant' && p.basis === 'verified-title' &&
      text(p.labelZh, 220), 'invalid pilot provenance');
    must(Array.isArray(raw.concepts) && raw.concepts.length > 0 && raw.concepts.length <= 28 &&
      Array.isArray(raw.articleTags) && raw.articleTags.length > 0 && raw.articleTags.length <= 64 &&
      Array.isArray(raw.edges) && raw.edges.length <= 44, 'pilot size or shape');
    const built = new Set(builtIds), concepts = new Map(), tags = new Map(), refs = new Map(), volumes = new Set();
    const edges = [], seenEdges = new Set();
    for (const c of raw.concepts) {
      must(object(c) && c.type === 'topic' && typeof c.id === 'string' && conceptId.test(c.id) &&
        !concepts.has(c.id) && text(c.label, 45) && Array.isArray(c.aliases) && c.aliases.length <= 12 &&
        c.aliases.every(s => text(s, 45)), 'invalid concept');
      const aliases = [...new Set(c.aliases)];
      concepts.set(c.id, {id: c.id, label: c.label, aliases, broader: c.broader});
      tags.set(c.id, []);
    }
    for (const c of concepts.values()) {
      const parents = new Set([c.id]);
      for (let next = c.broader; next != null; next = concepts.get(next).broader) {
        must(concepts.has(next) && !parents.has(next), 'invalid topic parent');
        parents.add(next);
      }
    }
    const tagged = new Set();
    for (const t of raw.articleTags) {
      const parts = object(t) && typeof t.articleId === 'string' && stableId.exec(t.articleId);
      must(parts && concepts.has(t.conceptId) && t.decision === 'approved' &&
        t.evidence === 'verified-title' && text(t.title, 180) && page(t.printedPage) &&
        typeof t.contentSha256 === 'string' && /^[0-9a-f]{64}$/.test(t.contentSha256), 'invalid article tag');
      const volume = '《十万个为什么》' + parts[1], key = t.articleId + ':' + t.conceptId;
      must(built.has(volume) && !tagged.has(key), 'unbuilt or duplicate pilot tag');
      const ref = {id:t.articleId, volume, title:t.title, printedPage:t.printedPage, sha:t.contentSha256};
      const prior = refs.get(ref.id);
      must(!prior || (prior.title === ref.title && prior.printedPage === ref.printedPage &&
        prior.sha === ref.sha), 'inconsistent pilot article reference');
      if (!prior) refs.set(ref.id, ref);
      tags.get(t.conceptId).push(prior || ref);
      tagged.add(key);
      volumes.add(volume);
    }
    for (const e of raw.edges) {
      must(object(e) && e.decision === 'candidate' && edgeTypes.has(e.type) &&
        refs.has(e.sourceId) && refs.has(e.targetId) && e.sourceId !== e.targetId &&
        text(e.rationaleZh, 200), 'invalid pilot edge');
      const pair = [e.sourceId, e.targetId];
      const key = e.type + ':' + (e.type === 'same_topic_different_angle' ? pair.sort() : pair).join('|');
      must(!seenEdges.has(key), 'duplicate pilot relation');
      seenEdges.add(key);
      edges.push({sourceId:e.sourceId, targetId:e.targetId, type:e.type, rationaleZh:e.rationaleZh});
    }
    return {concepts, tags, refs, volumes: [...volumes], edges, provenance:p.labelZh};
  }

  function confirm(model, loaded) {
    for (const ref of model.refs.values()) {
      const v = loaded.get(ref.volume);
      const index = v && v.historicalRoutes && v.historicalRoutes.byId;
      const r = index && Object.prototype.hasOwnProperty.call(index, ref.id) && index[ref.id];
      const a = r && page(r.n) && Array.isArray(v.articles) && v.articles[r.n - 1];
      must(a && a.sourceId === ref.id && a.title === ref.title && a.page === ref.printedPage &&
        r.page === ref.printedPage && a.verification && a.verification.status === 'verified',
      'pilot article not verified in this visible reader');
    }
    return model;
  }

  function topics(model, query) {
    const needle = String(query || '').trim().toLowerCase();
    if (needle.length > 80) return [];
    return [...model.concepts.values()].filter(c => model.tags.get(c.id).length &&
      (!needle || [c.label].concat(c.aliases).some(label => label.toLowerCase().includes(needle))))
      .map(c => ({id:c.id, label:c.label, aliases:c.aliases, articles:model.tags.get(c.id)}));
  }

  function related(model, id) {
    const rows = [];
    for (const e of model.edges) {
      const target = e.sourceId === id ? e.targetId :
        (e.type === 'same_topic_different_angle' && e.targetId === id ? e.sourceId : null);
      if (target) rows.push({article:model.refs.get(target), type:e.type, rationaleZh:e.rationaleZh});
    }
    return rows;
  }

  return {read, confirm, topics, related};
});
