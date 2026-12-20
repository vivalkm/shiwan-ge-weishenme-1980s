(function (root, create) {
  const bookmarks = create();
  if (typeof module === 'object' && module.exports) module.exports = bookmarks;
  else root.SWHY_BOOKMARKS = bookmarks;
})(typeof window === 'object' ? window : globalThis, function () {
  'use strict';

  const KEY = 'swhy-bookmarks-v1';
  const MAX_IDS = 200;
  const MAX_BYTES = 32 * 1024;
  const ID = /^[\p{Script=Han}]{1,24}_[1-9][0-9]?:[0-9]{3}$/u;
  // Constrain both literal top-level fields and enforce exactly one of each.
  // JSON.parse alone would silently accept repeated keys. Lists never nest.
  const SHAPE = /^\s*\{\s*(?:"version"\s*:\s*1\s*,\s*"ids"\s*:\s*\[[^\[\]{}]*\]|"ids"\s*:\s*\[[^\[\]{}]*\]\s*,\s*"version"\s*:\s*1)\s*\}\s*$/u;

  function validId(value) {
    return typeof value === 'string' && value.trim() === value && ID.test(value) && !value.endsWith(':000');
  }

  function normalizedIds(ids) {
    if (!Array.isArray(ids)) throw new TypeError('Bookmark IDs must be an array');
    if (ids.length > MAX_IDS) throw new RangeError('Too many bookmark IDs');
    const unique = new Set();
    for (const id of ids) {
      if (!validId(id)) throw new TypeError('Invalid bookmark ID');
      unique.add(id);
    }
    return Array.from(unique);
  }

  function parse(text) {
    if (typeof text !== 'string') throw new TypeError('Bookmarks must use JSON text');
    if (text.length > MAX_BYTES || new TextEncoder().encode(text).length > MAX_BYTES) {
      throw new RangeError('Bookmark file exceeds 32 KiB');
    }
    if (!SHAPE.test(text)) throw new TypeError('Invalid bookmark snapshot fields or version');
    let value;
    try { value = JSON.parse(text); }
    catch (_) { throw new TypeError('Invalid bookmark JSON'); }
    return {ids: normalizedIds(value.ids)};
  }

  function exportBookmarks(ids) {
    return JSON.stringify({version: 1, ids: normalizedIds(ids)});
  }

  function read(storage) {
    let text;
    try { text = storage.getItem(KEY); }
    catch (_) { return {ids: [], available: false, reason: 'storage'}; }
    if (text === null) return {ids: [], available: true};
    try { return {...parse(text), available: true}; }
    catch (_) { return {ids: [], available: true, reason: 'invalid'}; }
  }

  function persist(storage, before, ids) {
    try { storage.setItem(KEY, exportBookmarks(ids)); }
    catch (_) { return {ids: before.ids, available: false, reason: 'storage'}; }
    return {ids, available: true};
  }

  function active(isActive, id) {
    try { return typeof isActive === 'function' && isActive(id) === true; }
    catch (_) { return false; }
  }

  function setSaved(storage, id, saved, isActive) {
    const before = read(storage);
    if (before.reason) return before;
    if (!validId(id) || typeof saved !== 'boolean') return {...before, reason: 'invalid'};
    const at = before.ids.indexOf(id);
    if (saved) {
      if (!active(isActive, id)) return {...before, reason: 'inactive'};
      if (at !== -1) return before;
      if (before.ids.length >= MAX_IDS) return {...before, reason: 'limit'};
      const result = persist(storage, before, [...before.ids, id]);
      return result.reason ? result : {...result, added: true};
    }
    // Stale IDs cannot be added, but can always be explicitly removed.
    if (at === -1) return before;
    const result = persist(storage, before, before.ids.filter(other => other !== id));
    return result.reason ? result : {...result, removed: true};
  }

  function importBookmarks(storage, text, isActive) {
    const before = read(storage);
    if (before.reason) return {...before, added: 0, skipped: 0};
    let incoming;
    try { incoming = parse(text).ids; }
    catch (error) {
      return {...before, added: 0, skipped: 0, reason: error instanceof RangeError ? 'limit' : 'invalid'};
    }
    const ids = new Set(before.ids);
    for (const id of incoming) {
      if (ids.size === MAX_IDS) break;
      if (!ids.has(id) && active(isActive, id)) ids.add(id);
    }
    const added = ids.size - before.ids.length;
    const skipped = incoming.length - added;
    if (!added) return {...before, added, skipped};
    const result = persist(storage, before, Array.from(ids));
    return result.reason ? {...result, added: 0, skipped: incoming.length} : {...result, added, skipped};
  }

  return Object.freeze({KEY, MAX_IDS, MAX_BYTES, validId, parse, exportBookmarks, read, setSaved, importBookmarks});
});
