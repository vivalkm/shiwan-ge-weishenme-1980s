(function () {
  'use strict';

  async function readJson(path) {
    const response = await fetch(path, {cache: 'no-store'});
    if (!response.ok) throw new Error('无法读取 ' + path + '（' + response.status + '）');
    return response.json();
  }

  function alignedPinyin(text, pinyin) {
    const count = (text.match(/[\u4e00-\u9fff]/g) || []).length;
    return count && typeof pinyin === 'string' && pinyin.trim().split(/\s+/).length === count ?
      pinyin.trim().split(/\s+/).join(' ') : '';
  }

  function readVolume(index, raw) {
    const ids = new Set();
    const byId = Object.create(null);
    const byOrdinal = [...raw.legacyOrdinals];
    const byPage = [...raw.legacyPages];
    const pageMode = [...raw.legacyPageModes];
    const articles = raw.articles.map((article, i) => {
      const id = article.sourceId;
      const ordinal = article.historicalOrdinal ?? Number(String(id).split(':')[1]);
      if (typeof id !== 'string' || !id.startsWith(index.id.replace('《十万个为什么》', '') + ':') ||
          !/:[0-9]{3,}$/.test(id) || ids.has(id) || !article.title?.trim() ||
          !Number.isSafeInteger(ordinal) || ordinal < 1 || !Number.isSafeInteger(article.page) ||
          article.page < 1 || !Array.isArray(article.blocks) || !article.blocks.length) {
        throw new Error('篇目字段无效或 ID 重复：' + id);
      }
      ids.add(id);
      const n = i + 1;
      byId[id] = {n, page: article.page, historicalOrdinal: ordinal};
      if (!byOrdinal[ordinal]) byOrdinal[ordinal] = id;
      if (!byPage[article.page] || byPage[article.page] === id ||
          [null, 'missing'].includes(pageMode[article.page])) {
        byPage[article.page] = id;
        pageMode[article.page] = 'verified';
      }
      const context = article.context;
      const warningPy = context?.warning ? alignedPinyin(context.warning, context.warningPinyin) : '';
      const blockIds = new Set();
      const blocks = article.blocks.map(block => {
        if (!block.id || blockIds.has(block.id) || typeof block.text !== 'string') {
          throw new Error('正文块字段无效或 ID 重复：' + id);
        }
        blockIds.add(block.id);
        return context?.warning && context.blocks?.includes(block.id) ?
          {...block, notice: context.warning, noticePy: warningPy} : block;
      });
      for (const blockId of [...(context?.blocks || []), ...(context?.excludeFromSearch || [])]) {
        if (!blockIds.has(blockId)) throw new Error('注释指向了不存在的段落：' + id + ' / ' + blockId);
      }
      return {...article, n, historicalOrdinal: ordinal, blocks,
        paras: blocks.map(block => block.text),
        py: blocks.map(block => alignedPinyin(block.text, block.pinyin)),
        editorialModernNote: context && {...context, warningPy},
        links: (article.links || []).map(link => ({...link, status: 'unique_title', built: true})),
        verification: {status: 'verified'}};
    });
    for (const id of byOrdinal) {
      if (id && !byId[id]) byId[id] = {};
    }
    const toc = articles.map(article => [article.n, article.title, article.page]);
    return {meta: index, articles, toc, historicalRoutes: {byOrdinal, byId, byPage, pageMode}};
  }

  function searchInput(volumes) {
    const rows = [];
    const fields = Object.create(null);
    const contextNoteIds = [];
    for (const volume of volumes) {
      for (const article of volume.articles) {
        if (article.editorialModernNote) contextNoteIds.push(article.sourceId);
        const lookup = {};
        if (article.author) lookup.author = article.author;
        const excluded = new Set(article.context?.excludeFromSearch);
        const captions = [], formulas = [], tables = [], ends = [], ids = [];
        let body = '';
        for (const block of article.blocks) {
          if (excluded.has(block.id) || !block.text) continue;
          body += block.text;
          ends.push(body.length);
          ids.push(block.id);
          if (block.kind === 'illustration' || block.kind === 'caption') captions.push(block.text);
          if (block.kind === 'equation') formulas.push(block.text);
          if (block.kind === 'table') tables.push(block.text);
        }
        for (const figure of article.figures || []) {
          if (figure.caption) captions.push(figure.caption);
        }
        if (captions.length) lookup.caption = [...new Set(captions)];
        if (formulas.length) lookup.formula = [...new Set(formulas)];
        if (tables.length) lookup.table = [...new Set(tables)];
        if (article.note) lookup.note = [article.note.title, article.note.text].filter(Boolean);
        if (ids.length) lookup.bodyIds = ids;
        if (ends.length > 1) lookup.bodyEnds = ends.slice(0, -1);
        fields[article.sourceId] = lookup;
        rows.push([volume.meta.id, article.page, article.title, body,
          article.n, article.sourceId, article.historicalOrdinal]);
      }
    }
    return {rows, fields, contextNoteIds};
  }

  async function open() {
    const {volumes} = await readJson('data/library/index.json');
    const catalogue = new Map(volumes.map(volume => [volume.id, volume]));
    const cache = new Map();

    function volume(id) {
      const meta = catalogue.get(id);
      if (!meta) return Promise.reject(new Error('未知分册：' + id));
      if (!cache.has(id)) {
        const request = readJson('data/library/' + meta.file).then(raw => readVolume(meta, raw))
          .catch(error => { cache.delete(id); throw error; });
        cache.set(id, request);
      }
      return cache.get(id);
    }

    async function search() {
      return searchInput(await Promise.all(volumes.map(meta => volume(meta.id))));
    }

    return {volumes, volume, search};
  }

  window.SWHY_LIBRARY = {open};
})();
