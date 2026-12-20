(function (root, create) {
  const api = create();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.SWHY_READER_MODERN_NOTES = api;
})(typeof window === 'object' ? window : globalThis, function () {
  'use strict';

  const ARTICLE = /^[\p{Script=Han}]{1,24}_[1-9][0-9]?:[0-9]{3}$/u;
  const NOTE = /^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$/;
  const SHA = /^[0-9a-f]{64}$/;
  const REVISION = /^(?:[0-9a-f]{40}|[0-9a-f]{64})$/;
  const MAX_NOTES = 384;
  const PROVENANCE = '助手编写的现代补注，不是原书内容。';
  const PUBLIC_SCHEMA = 'public-modern-notes-v1';
  const NON_PUBLIC = new Set(['localhost','local','localdomain','internal','onion','test','invalid','example','lan','home']);
  function shape(record, required, optional = []) {
    return !!record && typeof record === 'object' && !Array.isArray(record) &&
      required.every(key => Object.hasOwn(record, key)) &&
      Object.keys(record).every(key => required.includes(key) || optional.includes(key));
  }
  function text(value, max, multi = false) {
    return typeof value === 'string' && value === value.trim() && !!value &&
      [...value].length <= max && !/[<>]/.test(value) && !/\p{C}/u.test(multi ? value.replace(/\n/g, '') : value);
  }
  function date(value, partial) {
    if (typeof value !== 'string') return false;
    const m = /^([0-9]{4})(?:-(0[1-9]|1[0-2])(?:-(0[1-9]|[12][0-9]|3[01]))?)?$/.exec(value);
    if (!m || m[0] !== value || m[1] === '0000' || (!partial && !m[3])) return false;
    if (!m[3]) return true;
    const year = Number(m[1]), month = Number(m[2]), day = Number(m[3]);
    const iso = new Date(0);
    iso.setUTCFullYear(year, month - 1, day);
    return iso.getUTCDate() === day;
  }
  function citation(source, asOf) {
    if (!shape(source, ['title','url'], ['published']) || !text(source.title, 400) ||
        typeof source.url !== 'string' || !source.url || source.url.length > 500 ||
        (Object.hasOwn(source, 'published') && (!date(source.published, true) ||
          (source.published.length === 4 ? source.published + '-01-01' :
            source.published.length === 7 ? source.published + '-01' : source.published) > asOf))) {
      throw new TypeError('Invalid modern-note source');
    }
    const match = /^https:\/\/((?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,24})(\/(?:[A-Za-z0-9._~-]+\/)*[A-Za-z0-9._~-]*)?$/.exec(source.url);
    if (!match || match[0] !== source.url || NON_PUBLIC.has(match[1].split('.').at(-1)) ||
        match[1].split('.').some(label => label.startsWith('xn--')) ||
        (match[2] || '').split('/').some(segment => segment === '.' || segment === '..')) {
      throw new TypeError('Unsupported modern-note source URL');
    }
    return {title:source.title, href:source.url, published:source.published || ''};
  }
  function read(raw, volumes) {
    if (!shape(raw, ['schemaVersion','sourceRevision','provenance','notes']) ||
        raw.schemaVersion !== 1 || typeof raw.sourceRevision !== 'string' ||
        !REVISION.test(raw.sourceRevision) || raw.sourceRevision !== raw.sourceRevision.trim() || !Array.isArray(volumes) ||
        !shape(raw.provenance, ['origin','labelZh']) || raw.provenance.origin !== 'assistant' ||
        raw.provenance.labelZh !== PROVENANCE ||
        !Array.isArray(raw.notes) || !raw.notes.length || raw.notes.length > MAX_NOTES) {
      throw new TypeError('Invalid modern-note registry');
    }
    const used = new Set(), byArticle = new Map();
    for (const note of raw.notes) {
      if (!shape(note, ['id','articleId','articleTitle','title','contentSha256','asOf','text','sources']) ||
          typeof note.id !== 'string' || note.id.length > 64 || note.id !== note.id.trim() || !NOTE.test(note.id) || used.has(note.id) ||
          typeof note.articleId !== 'string' || !ARTICLE.test(note.articleId) || note.articleId !== note.articleId.trim() || note.articleId.endsWith(':000') ||
          typeof note.contentSha256 !== 'string' || !SHA.test(note.contentSha256) || note.contentSha256 !== note.contentSha256.trim() ||
          !text(note.articleTitle, 400) || !text(note.title, 400) || !text(note.text, 1600, true) || !date(note.asOf, false) ||
          !Array.isArray(note.sources) || !note.sources.length || note.sources.length > 6) {
        throw new TypeError('Invalid modern-note entry');
      }
      const volume = '《十万个为什么》' + note.articleId.split(':')[0];
      if (!volumes.includes(volume)) throw new TypeError('Unknown modern-note volume');
      const sources = note.sources.map(source => citation(source, note.asOf));
      if (new Set(sources.map(s => s.href)).size !== sources.length) throw new TypeError('Duplicate modern-note citation');
      const rows = byArticle.get(note.articleId) || [];
      if (rows.length) throw new TypeError('Duplicate modern-note article');
      rows.push({articleTitle:note.articleTitle, title:note.title, text:note.text, sources, asOf:note.asOf, contentSha256:note.contentSha256});
      byArticle.set(note.articleId, rows);
      used.add(note.id);
    }
    return {provenance:raw.provenance.labelZh, byArticle};
  }
  function notes(model, article) {
    if (!model || !article || article.verification?.status !== 'verified') return [];
    const rows = model.byArticle.get(article.sourceId) || [];
    return rows.filter(note => note.articleTitle === article.title &&
      // Current immutable pack format verifies the full body hash before emission.
      // If an article digest is available in a reader format, require agreement here too.
      (!Object.hasOwn(article, 'contentSha256') || article.contentSha256 === note.contentSha256));
  }
  function readPublic(raw, volumes) {
    if (!shape(raw, ['schemaVersion','notes']) || raw.schemaVersion !== PUBLIC_SCHEMA ||
        !Array.isArray(volumes) || !Array.isArray(raw.notes) || raw.notes.length > MAX_NOTES) {
      throw new TypeError('Invalid public modern-note registry');
    }
    const noteIds = new Set(), byArticle = new Map();
    for (const note of raw.notes) {
      if (!shape(note, ['articleId','id','title','text','asOf','sources']) ||
          typeof note.id !== 'string' || note.id.length > 64 || note.id !== note.id.trim() ||
          !NOTE.test(note.id) || noteIds.has(note.id) || typeof note.articleId !== 'string' ||
          note.articleId !== note.articleId.trim() || !ARTICLE.test(note.articleId) || note.articleId.endsWith(':000') ||
          byArticle.has(note.articleId) || !text(note.title, 400) || !text(note.text, 1600, true) ||
          !date(note.asOf, false) || !Array.isArray(note.sources) || !note.sources.length || note.sources.length > 6) {
        throw new TypeError('Invalid public modern-note entry');
      }
      const volume = '《十万个为什么》' + note.articleId.split(':')[0];
      if (!volumes.includes(volume)) throw new TypeError('Unknown public modern-note volume');
      const sources = note.sources.map(source => {
        if (!shape(source, ['label','url'])) throw new TypeError('Invalid public modern-note source');
        return citation({title:source.label, url:source.url}, note.asOf);
      });
      if (new Set(sources.map(source => source.href)).size !== sources.length) {
        throw new TypeError('Duplicate public modern-note citation');
      }
      noteIds.add(note.id);
      byArticle.set(note.articleId, [{title:note.title, text:note.text, asOf:note.asOf, sources}]);
    }
    return {schemaVersion:PUBLIC_SCHEMA, byArticle};
  }
  function publicNotes(model, article) {
    if (!model || model.schemaVersion !== PUBLIC_SCHEMA || !article || article.verification?.status !== 'verified') return [];
    return model.byArticle.get(article.sourceId) || [];
  }
  return Object.freeze({read, notes, readPublic, publicNotes});
});
