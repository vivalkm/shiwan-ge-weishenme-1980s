/* 十万个为什么 · 电子版阅读器：目录 / 拼音 / 注记分层 / 跨学科关联 / 当代科学进展 */
(function () {
  'use strict';
  var M = window.SWHY_MANIFEST, C = window.SWHY_CONCEPTS, CAT = window.SWHY_CATALOG;
  var $ = function (id) { return document.getElementById(id); };
  var state = { v: M.builtIds[0], n: 22, py: 1, size: 1, notes: 1, kids: 0, toc: 1 };
  var pendingNavigation = null, hasRoute = false;
  var conceptMap = {};
  C.concepts.forEach(function (c) { conceptMap[c.id] = c; });
  var volCache = Object.create(null), volRequests = Object.create(null);
  var searchData = null, loadingSearch = null, progressOpen = false;
  var searchQuery = '', searchRevision = 0;

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function loadScript(src, force) {
    return new Promise(function (res, rej) {
      var s = document.createElement('script');
      s.src = src + (force ? '?v=' + Date.now() : (window.SWHY_VER ? '?v=' + window.SWHY_VER : ''));
      s.onload = res;
      s.onerror = function () { rej(new Error('无法加载 ' + src)); };
      document.head.appendChild(s);
    });
  }
  function volFile(v) {
    var m = /《十万个为什么》(.+)_([12])/.exec(v);
    return 'data/vols/' + (m ? m[1] + '_' + m[2] : v) + '.js';
  }
  function getVol(v) {
    if (volCache[v]) return Promise.resolve(volCache[v]);
    if (volRequests[v]) return volRequests[v];
    volRequests[v] = loadScript(volFile(v)).then(function () {
      var data = window.SWHY_VOL && window.SWHY_VOL[v];
      if (!data || !Array.isArray(data.articles) || !data.articles.length) throw new Error('册数据为空：' + v);
      volCache[v] = data;
      return data;
    }).finally(function () {
      delete volRequests[v];
    });
    return volRequests[v];
  }
  function volName(v) { return (CAT[v] || {}).name || v; }
  function pdfUrl(v, p) {
    var c = CAT[v]; if (!c) return '#';
    return '../' + encodeURIComponent(c.pdf) + '#page=' + (Number(p) + c.offset);
  }
  function openPdf(v, p) { window.open(pdfUrl(v, p), '_blank'); }
  // 长期开着的标签页可能还停留在旧数据上：回到页面时核对构建指纹
  var checking = false, stampAtLoad = M.stamp || '';
  function checkUpdate() {
    if (checking) return;  // 旧页面可能没有 stamp，也要能检测
    checking = true;
    loadScript('data/manifest.js', true).then(function () {
      checking = false;
      var fresh = window.SWHY_MANIFEST;
      if (!fresh || (fresh.stamp || '') === stampAtLoad) return;
      var b = document.getElementById('update-bar');
      if (!b) {
        b = document.createElement('div'); b.id = 'update-bar';
        b.textContent = '数据已更新，点击刷新到最新版';
        b.onclick = function () { location.reload(); };
        document.body.appendChild(b);
      }
    }).catch(function () { checking = false; /* 离线或尚未构建，忽略 */ });
  }
  function toast(msg) {
    var t = $('toast'); t.textContent = msg; t.classList.add('show');
    clearTimeout(toast._t); toast._t = setTimeout(function () { t.classList.remove('show'); }, 1900);
  }
  function readHash() {
    var request = {v: state.v, settings: {}};
    location.hash.replace(/^#/, '').split('&').forEach(function (kv) {
      var i = kv.indexOf('=');
      if (i < 0) return;
      var key = kv.slice(0, i), value;
      try { value = decodeURIComponent(kv.slice(i + 1)); }
      catch (e) { return; }
      if (key === 'v') {
        if (M.builtIds.indexOf(value) >= 0) request.v = value;
        return;
      }
      var n = /^\d+$/.test(value) ? Number(value) : NaN;
      if ((key === 'n' || key === 'p') && Number.isSafeInteger(n) && n >= 1) request[key] = n;
      else if ((key === 'py' || key === 'notes' || key === 'kids') && (n === 0 || n === 1)) request.settings[key] = n;
      else if (key === 'size' && (n === 1 || n === 2)) request.settings.size = n;
    });
    if (request.n == null) request.n = request.v === state.v ? state.n : 1;
    return request;
  }
  function readerHash(overrides) {
    var route = Object.assign({}, state, overrides), q = [];
    for (var k in route) if (k !== 'toc') q.push(k + '=' + encodeURIComponent(route[k]));
    return '#' + q.join('&');
  }
  function writeHash() {
    var hash = readerHash();
    if (location.hash !== hash) history.replaceState(null, '', hash);
  }
  function updateSettings(changes) {
    Object.assign(state, changes);
    if (pendingNavigation) Object.assign(pendingNavigation.settings, changes);
    // Do not rewrite a URL the browser is restoring while its volume is loading.
    if (hasRoute && (!pendingNavigation || pendingNavigation.method === 'push')) writeHash();
    render();
  }

  /* ---------- 拼音（逐字对齐） ---------- */
  function rich(text, py, omitBlankRuby) {
    if (!py) return esc(text);
    var syl = py ? py.split(' ') : [], i = 0, out = '';
    for (var k = 0; k < text.length; k++) {
      var ch = text[k];
      if (/[\u4e00-\u9fff]/.test(ch)) {
        var rt = syl[i++] || '';
        if (omitBlankRuby && !rt) { out += esc(ch); continue; }
        // 相邻 ruby 之间没有天然断点，补 wbr 保证各引擎都能逐字换行
        out += '<ruby>' + esc(ch) + '<rt>' + esc(rt) + '</rt></ruby><wbr>';
      } else out += esc(ch);
    }
    return out;
  }

  /* ---------- 渲染 ---------- */
  function matchingPublicEntry(data, volume, number, rawTitle, page) {
    if (!data || !data.meta || data.meta.id !== volume || typeof volume !== 'string' ||
        !Number.isInteger(number) || !Number.isInteger(page) || typeof rawTitle !== 'string' ||
        !Array.isArray(data.articles) || !Array.isArray(data.toc)) return false;
    var articles = data.articles.filter(function (a) { return a && a.n === number; });
    var rows = data.toc.filter(function (row) { return row && row[0] === number; });
    return articles.length === 1 && articles[0].title === rawTitle && articles[0].page === page &&
      rows.length === 1 && rows[0][1] === rawTitle && rows[0][2] === page;
  }
  function publicCorrection(data, volume, number, rawTitle, page, rows, paragraphIndex) {
    if (!Array.isArray(rows)) return null;
    var matches = rows.filter(function (row) {
      return row && row.volume === volume && row.number === number && row.rawTitle === rawTitle &&
        row.page === page && (paragraphIndex === undefined || row.paragraph === paragraphIndex);
    });
    return matches.length === 1 && matchingPublicEntry(data, volume, number, rawTitle, page) ? matches[0] : null;
  }
  // Keep these sourced display aliases separate from the legacy article keys.
  function publicDisplayTitle(data, volume, number, rawTitle, page) {
    var correction = publicCorrection(data, volume, number, rawTitle, page, window.SWHY_PUBLIC_TITLE_CORRECTIONS);
    return correction && typeof correction.title === 'string' && correction.title.trim() ? correction.title : rawTitle;
  }
  function renderToc(data, q) {
    var cur = currentArticle(data);
    var list = data.toc.map(function (t) {
      return { row: t, title: publicDisplayTitle(data, state.v, t[0], t[1], t[2]) };
    }).filter(function (item) {
      return !q || item.title.indexOf(q) >= 0 || item.row[1].indexOf(q) >= 0;
    });
    $('toc-count').textContent = data.toc.length + ' 篇';
    $('toc-list').innerHTML = list.map(function (item) {
      var t = item.row;
      return '<div class="toc-item' + (cur && cur.n === t[0] ? ' active' : '') + '" data-n="' + t[0] + '">' +
        '<span class="t">' + esc(item.title) + '</span><span class="p">' + t[2] + '</span></div>';
    }).join('') || '<div class="global-head">本册没有匹配的题目</div>';
    Array.prototype.forEach.call($('toc-list').querySelectorAll('.toc-item'), function (el) {
      el.onclick = function () { go(+el.dataset.n); };
    });
    // 目录跟随当前篇：只调整侧栏滚动，不动正文滚动位置
    if (!q && state.toc && !$('toc-list').hidden) {
      var box = $('toc-list'), act = box.querySelector('.toc-item.active');
      if (act) {
        var r = act.getBoundingClientRect(), b = box.getBoundingClientRect();
        if (r.top < b.top + 8 || r.bottom > b.bottom - 8) {
          box.scrollTop += (r.top - b.top) - (box.clientHeight - r.height) / 2;
        }
      }
    }
  }
  function currentArticle(data) { return data.articles[state.n - 1] || null; }
  function articleAtPage(data, p) {
    var aid = (data.pageMap || [])[p];
    if (aid >= 0) return aid + 1;
    for (var i = data.articles.length - 1; i >= 0; i--) {
      if (data.articles[i].page <= p) return i + 1;
    }
    return 1;
  }
  function ownNotesHtml(a) {
    return (a.notes || []).map(function (x) {
      var host = (x.sources || []).map(function (u) {
        var m = /^https?:\/\/([^/]+)/.exec(u); return m ? m[1] : u;
      }).join('、');
      return '<div class="progress-item own"><div><span class="yr">' + esc(x.year || '今天') + '</span>' +
        '<span class="pt">' + (x.kind === 'correction' ? '今天的认识（更正）：' : '') + esc(x.title) + '</span></div>' +
        (x.kind === 'correction' && x.quote ? '<div class="src">原文：「' + esc(x.quote) + '」</div>' : '') +
        '<div class="ptext">' + esc(x.text) + '</div>' +
        (state.kids ? '' : '<div class="src">来源：' + esc(host) + '</div>') + '</div>';
    }).join('');
  }
  function progressHtml(a, v) {
    var items = (a.progress || []).map(function (cid) { return conceptMap[cid]; }).filter(Boolean);
    var sub = C.subjects[(CAT[v] || {}).subject];
    var own = (a.notes || []).length;
    var total = own + items.length + ((sub && !state.kids) ? 1 : 0);
    var html = '<div class="progress-card"><div class="note-head"><span>当代科学进展 · 按主题补注</span>' +
      '<button class="prog-toggle" id="prog-toggle">' + (progressOpen ? '收起' : '展开 ' + total + ' 条补注') + '</button></div>';
    if (!progressOpen) {
      var c = items[0], n = own ? a.notes[0] : (c && c.note);
      html += '<div class="progress-intro">本书成书于 1980 年代，此处按本篇主题补入此后确立的科学进展。</div>' +
        (n ? '<div class="progress-item compact"><span class="yr">' + esc(n.year || '今天') + '</span>' +
          '<span class="pt">' + esc(n.title) + '</span><span class="ptext"> ' +
          esc((state.kids ? n.text.split('。')[0] + '。' : n.text).slice(0, 64)) + '…</span></div>' : '');
      return html + '</div>';
    }
    html += '<div class="progress-intro">本书成书于 1980 年代，以下按本篇主题补入此后确立的科学与医学进展。</div>';
    html += ownNotesHtml(a);
    items.forEach(function (c) {
      var n = c.note;
      var text = state.kids ? n.text.split('。')[0] + '。' : n.text;
      html += '<div class="progress-item"><div><span class="yr">' + esc(n.year) + '</span>' +
        '<span class="pt">' + esc(n.title) + '</span> <span class="src">· ' + esc(c.name) + '</span></div>' +
        '<div class="ptext">' + esc(text) + '</div>' +
        (state.kids ? '' : '<div class="src">来源：' + esc(n.source) + '</div>') + '</div>';
    });
    if (sub && !state.kids) {
      html += '<div class="progress-item"><div><span class="yr">' + esc(sub.year) + '</span>' +
        '<span class="pt">' + esc(sub.title) + '</span></div><div class="ptext">' + esc(sub.text) +
        '</div><div class="src">来源：' + esc(sub.source) + '</div></div>';
    }
    return html + '</div>';
  }
  function notesHtml(data, a) {
    if (!a) return '';
    var html = '<div class="note-card"><div class="note-head"><span>知识导读 <span class="who">第 ' +
      a.n + ' 篇 · ' + esc(a.title) + '</span></span><span class="badge' + (a.easy ? '' : ' warn') + '">' +
      (a.easy ? '低频友好' : '低频提示') + '</span></div>' +
      '<p class="guide-text">' + esc(a.summary) + '</p>' +
      '<div class="kv"><span class="k">核心概念</span><span class="tags">' +
      a.core.map(function (t) { return '<span class="tag">' + esc(t) + '</span>'; }).join('') + '</span></div>';
    if (a.links && a.links.length) {
      html += '<div class="readmore"><div class="lab">延伸阅读 · 不同学科的相关篇目</div>';
      a.links.forEach(function (l, i) {
        html += '<div class="link-row" data-i="' + i + '"><span class="lt">' + esc(l.t) +
          '</span><span class="lm">另见《' + esc(volName(l.v)) + '》· 第 ' + l.p +
          ' 页 · 关联「' + esc(l.c) + '」</span></div>';
      });
      html += '</div>';
    }
    html += '</div>';
    if (state.kids) {
      html += '<div class="kids-card"><b>一句话说清：</b>' + esc(a.summary) +
        (a.rare && a.rare.length ? '<br><b>难字提示：</b>' + a.rare.slice(0, 6).map(function (c) {
          return '<span class="rare">' + esc(c) + '</span>';
        }).join('') + '（打开拼音就能读出它们）' : '') + '</div>';
    }
    if (state.notes) html += progressHtml(a, state.v);
    return html;
  }
  function illusOf(a) {
    var m = window.SWHY_ILLUS || {};
    return (m[state.v] || {})[a ? a.n : 0] || [];
  }
  function cleanCaption(s) {
    // 图注是扫描小字的 OCR，只保留可读的中文词
    return String(s || '').split(' · ').filter(function (t) {
      return /^[\u4e00-\u9fff]{2,8}$/.test(t);
    }).slice(0, 4).join(' · ');
  }
  function illusHtml(list) {
    if (!list.length) return '';
    return '<div class="illus-head"><span>本篇插图 · ' + list.length + ' 幅</span>' +
      '<span>按印刷页归集</span></div><div class="illus-grid">' +
      list.map(function (x) {
        var cap = cleanCaption(x.caption);
        return '<figure><img loading="lazy" src="' + esc(x.src) + '" alt="' + esc(cap || '插图') + '">' +
          '<figcaption>' + (cap ? '图注（识别）：' + esc(cap) + '<br>' : '') +
          '原页第 ' + x.page + ' 页</figcaption></figure>';
      }).join('') + '</div>';
  }
  function publicTextCorrectionHtml(data, volume, a, text, paragraphIndex, py) {
    var row = publicCorrection(data, volume, a.n, a.title, a.page, window.SWHY_PUBLIC_TEXT_CORRECTIONS, paragraphIndex);
    if (!row) return null;
    var original = row.original, corrected = row.corrected;
    if (typeof original !== 'string' || !original || typeof corrected !== 'string' || !corrected) return null;
    var start = text.indexOf(original);
    if (start < 0 || start !== text.lastIndexOf(original) || a.paras.some(function (p, i) {
      return i !== paragraphIndex && p.indexOf(original) >= 0;
    })) return null;
    var before = text.slice(0, start), after = text.slice(start + original.length);
    if (!py) return esc(before + corrected + after);

    // Reorder or add slots inside the corrected phrase; null marks an inline gloss in place of ruby.
    var hanCount = function (s) { return (s.match(/[\u4e00-\u9fff]/g) || []).length; };
    var slots = py.split(' '), left = hanCount(before), right = left + hanCount(original);
    var correctedHan = corrected.match(/[\u4e00-\u9fff]/g) || [];
    var literalRuby = {de: '的', 'tái': '抬', 'yīn': '因'};
    var mapped = Array.isArray(row.pinyinMap) && row.pinyinMap.length === correctedHan.length &&
      slots.length === right + hanCount(after) && row.pinyinMap.map(function (slot, i) {
        if (slot === null) return null;
        if (typeof slot === 'string') return literalRuby[slot] === correctedHan[i] ? slot : '';
        return Number.isInteger(slot) && slot >= 0 && slot < right - left ? slots[left + slot] : '';
      });
    return rich(before, slots.slice(0, left).join(' ')) +
      (mapped && mapped.every(function (slot) { return slot === null || Boolean(slot); }) ?
        rich(corrected, mapped.join(' '), true) : esc(corrected)) +
      rich(after, slots.slice(right).join(' '));
  }
  function bodyParagraphsHtml(data, volume, a, pyOn) {
    if (!a || !Array.isArray(a.paras)) return '';
    return a.paras.map(function (txt, i) {
      var py = pyOn && a.py && typeof a.py[i] === 'string' ? a.py[i] : null;
      var corrected = publicTextCorrectionHtml(data, volume, a, txt, i, py);
      if (corrected !== null) return '<p>' + corrected + '</p>';
      return '<p>' + rich(txt, py) + '</p>';
    }).join('');
  }
  function contentHtml(data, volume, a, pyOn) {
    var out = bodyParagraphsHtml(data, volume, a, pyOn);
    if (!out) return '<p style="text-indent:0;color:#999">这一篇没有可用的文字。</p>';
    return out + (a.author ? '<div class="author">（' + esc(a.author) + '）</div>' : '');
  }
  function publicModernNoteHtml(data, a) {
    var rows = window.SWHY_PUBLIC_MODERN_NOTES;
    if (!a || !data.meta || data.meta.id !== state.v || !Number.isInteger(a.n) ||
        typeof a.title !== 'string' || (a.notes && a.notes.length) || !Array.isArray(rows)) return '';
    var matches = rows.filter(function (row) {
      return row && row.volume === state.v && row.number === a.n && row.articleTitle === a.title;
    });
    if (matches.length !== 1) return '';
    var note = matches[0];
    if (typeof note.title !== 'string' || !note.title.trim() ||
        typeof note.text !== 'string' || !note.text.trim() ||
        typeof note.asOf !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(note.asOf) ||
        !Array.isArray(note.sources)) return '';
    var sources = note.sources.map(function (source) {
      if (!source || typeof source.title !== 'string' || !source.title.trim() ||
          typeof source.url !== 'string' || !/^https:\/\//i.test(source.url) ||
          /[\x00-\x20\x7f]/.test(source.url)) return '';
      try {
        var url = new URL(source.url);
        if (url.protocol !== 'https:' || !url.hostname || url.username || url.password) return '';
        return '<a href="' + esc(url.href) + '" target="_blank" rel="noopener noreferrer">' +
          esc(source.title) + '</a>';
      } catch (_) { return ''; }
    }).filter(Boolean);
    if (!sources.length) return '';
    return '<div class="progress-card"><div class="note-head"><span>现代补注 · 非原书内容</span></div>' +
      '<div class="progress-item own"><div><span class="yr">' + esc(note.asOf) +
      '</span><span class="pt">' + esc(note.title) + '</span></div>' +
      '<div class="ptext">' + esc(note.text) + '</div><div class="src">来源：' +
      sources.join(' · ') + '</div></div></div>';
  }
  function setDirectory(open) {
    var button = $('btn-volumes'), list = $('volume-list');
    list.hidden = !open;
    $('toc-list').hidden = open;
    button.textContent = open ? '返回本册' : '全书目录';
    button.setAttribute('aria-expanded', String(open));
    if (!open) return;
    list.innerHTML = M.volumes.map(function (m) {
      var label = '<span class="t">《' + esc(m.name) + '》</span>';
      if (M.builtIds.indexOf(m.id) < 0) {
        return '<a class="toc-item" href="' + esc(pdfUrl(m.id, 1)) +
          '" target="_blank" rel="noopener noreferrer">' + label + '<span class="p">原书扫描</span></a>';
      }
      return '<a class="toc-item' + (state.v === m.id ? ' active' : '') +
        '" data-reader-volume="' + esc(m.id) + '" href="' + esc(readerHash({v: m.id, n: 1})) + '">' +
        label + '</a>';
    }).join('');
    Array.prototype.forEach.call(list.querySelectorAll('[data-reader-volume]'), function (el) {
      el.onclick = function (event) {
        if (event.button || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        setDirectory(false);
        $('btn-volumes').focus();
        switchVol(el.dataset.readerVolume, 1, 1);
      };
    });
  }
  function render() {
    var v = state.v, data = volCache[v];
    if (!data) return;
    var cat = CAT[v], a = currentArticle(data);
    $('vol-name').textContent = cat.name;
    var sel = $('vol-select');
    if (!sel.options.length) {
      M.volumes.forEach(function (m) {
        if (M.builtIds.indexOf(m.id) < 0) return;
        var o = document.createElement('option');
        o.value = m.id;
        o.textContent = '《' + m.name + '》';
        sel.appendChild(o);
      });
      sel.onchange = function () {
        setDirectory(false);
        if (M.builtIds.indexOf(sel.value) >= 0) switchVol(sel.value, 1, 1);
      };
    }
    sel.value = v;
    document.title = '十万个为什么 · ' + cat.name + ' · 第 ' + state.n + ' 篇';
    renderToc(data, searchQuery);
    var displayTitle = a ? publicDisplayTitle(data, v, a.n, a.title, a.page) : '';
    $('page-title').textContent = a ? '第 ' + a.n + ' 篇 · ' + displayTitle : cat.name;
    $('article-title').textContent = displayTitle;
    $('article-title').style.display = a ? '' : 'none';
    $('page-no').value = state.n;
    $('page-total').textContent = ' / ' + data.articles.length;
    var i = M.builtIds.indexOf(v), nb = M.builtIds.length;
    $('btn-prev').disabled = $('btn-prev2').disabled = (state.n <= 1 && i <= 0);
    $('btn-next').disabled = $('btn-next2').disabled = (state.n >= data.articles.length && i >= nb - 1);
    $('notes').innerHTML = state.notes ? notesHtml(data, a) : '';
    var content = $('content');
    content.className = 'content' + (state.size === 2 ? ' size2' : '') + (state.kids ? ' kids' : '') + ((state.py || state.kids) ? ' pinyin' : '');
    content.innerHTML = contentHtml(data, v, a, state.py || state.kids);
    var imgs = illusOf(a);
    $('illus').innerHTML = illusHtml(imgs);
    $('illus').style.display = imgs.length ? '' : 'none';
    var publicNote = $('public-modern-note');
    if (publicNote) {
      var authored = publicModernNoteHtml(data, a);
      publicNote.innerHTML = authored;
      publicNote.hidden = !authored;
    }
    var pages = a ? '印刷页 ' + a.page + ((a.last || a.page) > a.page ? '—' + a.last : '') : '';
    $('page-foot').innerHTML = '<span>《' + esc(cat.name) + '》· 第 ' + state.n + ' 篇 · ' + pages + '</span>' +
      (a ? '<a href="' + pdfUrl(v, a.page) + '" target="_blank">对照扫描原页 ↗</a>' : '');
    $('bottom-label').textContent = a ? '第 ' + a.n + ' / ' + data.articles.length + ' 篇' : cat.name;
    $('side-foot').textContent = '文本由扫描件识别生成 · 可对照原页 · 版本 ' + (M.stamp || '—');
    $('layout').className = 'layout' + (state.toc ? '' : ' no-toc');
    $('btn-pinyin').className = 'tool' + ((state.py || state.kids) ? ' on' : '');
    $('btn-notes').className = 'tool' + (state.notes ? ' primary' : '');
    $('btn-kids').className = 'tool' + (state.kids ? ' on' : '');
    Array.prototype.forEach.call(document.querySelectorAll('.size-btn'), function (b) {
      b.classList.toggle('active', +b.dataset.size === state.size);
    });
    var pt = $('prog-toggle');
    if (pt) pt.onclick = function () { progressOpen = !progressOpen; render(); };
    Array.prototype.forEach.call($('notes').querySelectorAll('.link-row'), function (el) {
      el.onclick = function () {
        var l = a.links[+el.dataset.i];
        if (l.built) switchVol(l.v, l.p);
        else openPdf(l.v, l.p);
      };
    });
  }
  function go(n) {
    var d = volCache[state.v]; if (!d) return;
    n = Number.isSafeInteger(n) ? n : 1;
    var ids = M.builtIds, i = ids.indexOf(state.v);
    if (n < 1 && i > 0) { navigate({v: ids[i - 1], last: true}, 'push'); return; }
    if (n > d.articles.length && i < ids.length - 1) { switchVol(ids[i + 1], 1, 1); return; }
    navigate({v: state.v, n: n}, 'push');
  }
  function switchVol(v, p, nOverride, approvedHit) {
    if (M.builtIds.indexOf(v) < 0) { openPdf(v, p); return; }
    navigate({v: v, n: nOverride, p: p, approvedHit: approvedHit}, 'push');
  }
  function navigate(request, method) {
    var v = request.v, approvedHit = request.approvedHit;
    var pending = {method: method, settings: Object.assign({}, request.settings)};
    pendingNavigation = pending; // Only the newest request may commit.
    if (hasRoute) $('vol-select').value = state.v;
    return getVol(v).then(function (d) {
      if (pendingNavigation !== pending) return false;
      var exact = approvedHit && Number.isInteger(approvedHit.number) &&
        d.articles[approvedHit.number - 1] && d.articles[approvedHit.number - 1].n === approvedHit.number &&
        matchingPublicEntry(d, v, approvedHit.number, approvedHit.rawTitle, request.p);
      var n = exact ? approvedHit.number : request.last ? d.articles.length :
        (request.p != null && (method !== 'push' || request.n == null)
          ? articleAtPage(d, +request.p || 1) : request.n);
      n = Math.max(1, Math.min(d.articles.length, Number.isSafeInteger(n) ? n : 1));
      var changed = v !== state.v || n !== state.n;
      Object.assign(state, pending.settings, {v: v, n: n});
      pendingNavigation = null;
      hasRoute = true;
      progressOpen = false;
      var hash = readerHash();
      if (method === 'push' && changed && location.hash !== hash) history.pushState(null, '', hash);
      else writeHash();
      render(); $('main').scrollTop = 0;
      return true;
    }, function (e) {
      if (pendingNavigation !== pending) return false;
      pendingNavigation = null;
      if (hasRoute) {
        $('vol-select').value = state.v;
        $('page-no').value = state.n;
        writeHash();
        toast(e.message);
      } else {
        $('content').innerHTML = '<p>数据加载失败：' + esc(e.message) + '</p>';
      }
      return false;
    });
  }

  /* ---------- 全库检索 ---------- */
  function searchKey(volume, page, rawTitle) {
    return JSON.stringify([volume, page, rawTitle]);
  }
  function projectSearch(rows, guards, titleRows, textRows) {
    if (!Array.isArray(rows)) return [];
    var approved = new Map(), counts = new Map();
    (Array.isArray(guards) ? guards : []).forEach(function (g) {
      if (!g || typeof g.volume !== 'string' || !Number.isInteger(g.page) || typeof g.rawTitle !== 'string') return;
      var key = searchKey(g.volume, g.page, g.rawTitle);
      approved.set(key, approved.has(key) ? null : g);
    });
    var records = rows.filter(function (row) {
      return Array.isArray(row) && typeof row[0] === 'string' &&
        Number.isInteger(row[1]) && typeof row[2] === 'string';
    });
    records.forEach(function (row) {
      var key = searchKey(row[0], row[1], row[2]);
      if (approved.has(key)) counts.set(key, (counts.get(key) || 0) + 1);
    });
    return records.map(function (row) {
      var item = {volume: row[0], page: row[1], rawTitle: row[2], title: row[2],
        body: typeof row[3] === 'string' ? row[3] : '', number: null};
      var key = searchKey(item.volume, item.page, item.rawTitle), guard = approved.get(key);
      if (!guard || counts.get(key) !== 1 || !Number.isInteger(guard.number) || guard.number < 1 ||
          !Number.isInteger(guard.length) || guard.length !== item.body.length || !Array.isArray(guard.body)) return item;

      function sameArticle(entry) {
        return entry && entry.volume === item.volume && entry.page === item.page &&
          entry.rawTitle === item.rawTitle && entry.number === guard.number;
      }
      var titles = Array.isArray(titleRows) ? titleRows.filter(sameArticle) : [];
      var texts = Array.isArray(textRows) ? textRows.filter(sameArticle) : [];
      if (titles.length > 1 || texts.length !== guard.body.length || (!titles.length && !texts.length) ||
          (titles.length && (typeof titles[0].title !== 'string' || !titles[0].title.trim()))) return item;
      var ranges = [], paragraphs = new Set();
      for (var i = 0; i < guard.body.length; i++) {
        var anchor = guard.body[i];
        if (!anchor || !Number.isInteger(anchor.paragraph) || anchor.paragraph < 0 ||
            !Number.isInteger(anchor.offset) || anchor.offset < 0 || paragraphs.has(anchor.paragraph)) return item;
        paragraphs.add(anchor.paragraph);
        var edits = texts.filter(function (entry) { return entry.paragraph === anchor.paragraph; });
        if (edits.length !== 1) return item;
        var edit = edits[0], start = anchor.offset;
        if (typeof edit.original !== 'string' || !edit.original || typeof edit.corrected !== 'string' || !edit.corrected ||
            item.body.indexOf(edit.original) !== start || item.body.lastIndexOf(edit.original) !== start) return item;
        ranges.push({start: start, end: start + edit.original.length, corrected: edit.corrected});
      }
      ranges.sort(function (x, y) { return y.start - x.start; });
      for (var j = 1; j < ranges.length; j++) if (ranges[j].end > ranges[j - 1].start) return item;
      ranges.forEach(function (range) {
        item.body = item.body.slice(0, range.start) + range.corrected + item.body.slice(range.end);
      });
      if (titles.length) item.title = titles[0].title;
      item.number = guard.number;
      return item;
    });
  }
  function ensureSearch() {
    if (searchData) return Promise.resolve(searchData);
    if (loadingSearch) return loadingSearch;
    loadingSearch = loadScript('data/search.js').then(function () {
      searchData = projectSearch(window.SWHY_SEARCH, window.SWHY_PUBLIC_SEARCH_GUARDS,
        window.SWHY_PUBLIC_TITLE_CORRECTIONS, window.SWHY_PUBLIC_TEXT_CORRECTIONS);
      return searchData;
    }).catch(function (error) {
      loadingSearch = null;
      throw error;
    });
    return loadingSearch;
  }
  function snippet(text, q) {
    var i = text.indexOf(q); if (i < 0) return '';
    var s = text.slice(Math.max(0, i - 22), i + 46);
    return esc(s).split(esc(q)).join('<em>' + esc(q) + '</em>');
  }
  function globalSearch(q, revision) {
    if (!q || revision !== searchRevision) return;
    var list = $('toc-list');
    list.insertAdjacentHTML('beforeend', '<div class="global-head">全库检索中…</div>');
    ensureSearch().then(function (rows) {
      if (revision !== searchRevision || !volCache[state.v]) return;
      var hits = [];
      for (var i = 0; i < rows.length && hits.length < 18; i++) {
        var r = rows[i];
        if (r.title.indexOf(q) >= 0 || r.rawTitle.indexOf(q) >= 0) hits.push({ r: r, s: '', k: 2 });
        else if (r.body.indexOf(q) >= 0) hits.push({ r: r, s: snippet(r.body, q), k: 1 });
      }
      hits.sort(function (x, y) { return y.k - x.k; });
      var d = volCache[state.v];
      renderToc(d, q);
      list.insertAdjacentHTML('beforeend', '<div class="global-head">全库检索 · ' + hits.length + ' 条（含未上线册的篇名）</div>');
      list.insertAdjacentHTML('beforeend', hits.map(function (h) {
        return '<div class="global-item" data-v="' + esc(h.r.volume) + '" data-p="' + h.r.page + '">' +
          esc(h.r.title) + '<span class="meta">《' + esc(volName(h.r.volume)) + '》· 第 ' + h.r.page + ' 页' +
          (M.builtIds.indexOf(h.r.volume) < 0 ? ' · 跳转扫描原页' : '') + '</span>' +
          (h.s ? '<span class="snip">…' + h.s + '…</span>' : '') + '</div>';
      }).join('') || '<div class="global-head">没有找到相关内容</div>');
      Array.prototype.forEach.call(list.querySelectorAll('.global-item'), function (el, index) {
        var row = hits[index].r;
        el.onclick = function () { switchVol(row.volume, row.page, undefined, row); };
      });
    }).catch(function () {
      if (revision !== searchRevision) return;
      var h = list.querySelector('.global-head:last-child'); if (h) h.textContent = '检索数据加载失败';
    });
  }

  /* ---------- 打印本篇 ---------- */
  function printArticle() {
    var volume = state.v, d = volCache[volume], a = currentArticle(d);
    if (!a) { toast('当前页没有可打印的篇目'); return; }
    var html = '<div class="meta">十万个为什么 · 《' + esc(volName(volume)) + '》 · 第 ' + a.n +
      ' 篇 · 印刷页 ' + a.page + ((a.last || a.page) > a.page ? '—' + a.last : '') + ' · 电子版整理</div>' +
      '<h1>' + esc(publicDisplayTitle(d, volume, a.n, a.title, a.page)) + '</h1>' +
      '<h2>正文</h2>' + bodyParagraphsHtml(d, volume, a, state.py || state.kids);
    if (a.author) html += '<p style="text-align:right;text-indent:0">（' + esc(a.author) + '）</p>';
    var imgs = illusOf(a);
    if (imgs.length) {
      html += '<h2>本篇插图</h2>' + imgs.map(function (x) {
        var cap = cleanCaption(x.caption);
        return '<div class="pfig"><img src="' + esc(x.src) + '"><div>' +
          (cap ? '图注（识别）：' + esc(cap) + ' · ' : '') + '原页第 ' + x.page + ' 页</div></div>';
      }).join('');
    }
    html += '<h2>知识导读</h2><div class="pi">' + esc(a.summary) + '</div>' +
      '<div class="pi">核心概念：' + a.core.map(esc).join(' / ') + '</div>' +
      (a.links && a.links.length ? '<div class="pi">延伸阅读：' + a.links.map(function (l) {
        return '《' + esc(volName(l.v)) + '》第 ' + l.p + ' 页 ' + esc(l.t) + '（关联「' + esc(l.c) + '」）';
      }).join('；') + '</div>' : '') +
      '<h2>当代科学进展</h2>' + (a.notes || []).map(function (x) {
        return '<div class="pi">' + esc(x.year || '') + ' ' + esc(x.title) + '：' + esc(x.text) +
          '（来源：' + (x.sources || []).map(esc).join('；') + '）</div>';
      }).join('') + (a.progress || []).map(function (cid) {
        var c = conceptMap[cid]; return c ? '<div class="pi">' + esc(c.note.year) + ' ' +
          esc(c.note.title) + '：' + esc(c.note.text) + '（来源：' + esc(c.note.source) + '）</div>' : '';
      }).join('');
    $('print-area').innerHTML = html;
    // 等插图加载完再打印，保证「另存为 PDF」时不丢图
    var pics = [].slice.call($('print-area').querySelectorAll('img'));
    var left = pics.filter(function (i) { return !i.complete; }).length, done = false;
    function doPrint() { if (!done) { done = true; window.print(); } }
    if (!left) { setTimeout(doPrint, 30); return; }
    pics.forEach(function (i) {
      i.onload = i.onerror = function () { if (--left <= 0) setTimeout(doPrint, 60); };
    });
    setTimeout(doPrint, 3000);
  }

  /* ---------- 事件 ---------- */
  function setToc(v) {
    state.toc = v ? 1 : 0;
    $('layout').className = 'layout' + (state.toc ? '' : ' no-toc');
  }
  function bind() {
    $('btn-prev').onclick = $('btn-prev2').onclick = function () { go(state.n - 1); };
    $('btn-next').onclick = $('btn-next2').onclick = function () { go(state.n + 1); };
    $('page-no').onchange = function () { go(+this.value); };
    $('page-no').onkeydown = function (e) { if (e.key === 'Enter') { go(+this.value); this.blur(); } };
    $('btn-toc').onclick = function () { setToc(!state.toc); };
    $('btn-volumes').onclick = function () { setDirectory($('volume-list').hidden); };
    $('btn-pinyin').onclick = function () { updateSettings({py: state.py ? 0 : 1}); };
    $('btn-notes').onclick = function () { updateSettings({notes: state.notes ? 0 : 1}); };
    $('btn-kids').onclick = function () {
      updateSettings(state.kids ? {kids: 0} : {kids: 1, notes: 1});
      toast(state.kids ? '已切换到少儿版：自动标注拼音、放大字号、给出一句话说清' : '已退出少儿版');
    };
    Array.prototype.forEach.call(document.querySelectorAll('.size-btn'), function (b) {
      b.onclick = function () { updateSettings({size: +b.dataset.size}); };
    });
    $('btn-print').onclick = printArticle;
    $('btn-share').onclick = function () {
      var url = location.href;
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(url).then(function () { toast('链接已复制，可分享本页'); },
          function () { fallbackCopy(url); });
      } else fallbackCopy(url);
    };
    var timer, composing = false, input = $('search');
    function invalidateSearch() {
      clearTimeout(timer);
      return ++searchRevision;
    }
    function queueSearch() {
      if (!$('volume-list').hidden) setDirectory(false);
      var revision = invalidateSearch(), q = input.value.trim();
      searchQuery = q;
      timer = setTimeout(function () {
        var data = volCache[state.v];
        if (revision !== searchRevision || !data) return;
        renderToc(data, q);
        if (q) globalSearch(q, revision);
      }, 180);
    }
    input.addEventListener('compositionstart', function () {
      composing = true;
      invalidateSearch();
    });
    input.addEventListener('compositionend', function () {
      composing = false;
      queueSearch();
    });
    input.oninput = function (e) {
      if (composing || e.isComposing) {
        invalidateSearch();
        return;
      }
      queueSearch();
    };
    input.onkeydown = function (e) {
      if (e.key !== 'Escape' || composing || e.isComposing || e.keyCode === 229) return;
      invalidateSearch();
      this.value = searchQuery = '';
      if (volCache[state.v]) renderToc(volCache[state.v], '');
      this.blur();
    };
    document.addEventListener('keydown', function (e) {
      if (/INPUT|TEXTAREA/.test(document.activeElement.tagName)) return;
      if (e.key === '/') { e.preventDefault(); $('search').focus(); $('search').select(); }
      else if (e.key === 'ArrowLeft') go(state.n - 1);
      else if (e.key === 'ArrowRight') go(state.n + 1);
      else if (e.key === 'p' || e.key === 'P') $('btn-pinyin').click();
    });
    // 窄屏下侧栏是浮层，点正文即可收起
    $('main').addEventListener('click', function () {
      if (window.innerWidth < 900 && state.toc) setToc(0);
    });
    var prog = document.createElement('div');
    prog.id = 'read-progress'; prog.appendChild(document.createElement('i'));
    document.body.appendChild(prog);
    var ticking = false;
    $('main').addEventListener('scroll', function () {
      if (ticking) return;
      ticking = true;
      requestAnimationFrame(function () {
        var m = $('main'), h = m.scrollHeight - m.clientHeight;
        prog.firstChild.style.width = (h > 0 ? Math.min(100, m.scrollTop / h * 100) : 0) + '%';
        ticking = false;
      });
    }, { passive: true });
    window.addEventListener('focus', checkUpdate);
    document.addEventListener('visibilitychange', function () { if (!document.hidden) checkUpdate(); });
    var wasNarrow = window.innerWidth < 900;
    window.addEventListener('resize', function () {
      var narrow = window.innerWidth < 900;
      if (narrow !== wasNarrow) { wasNarrow = narrow; setToc(!narrow); }
    });
    window.addEventListener('hashchange', function () {
      if (!$('volume-list').hidden) setDirectory(false);
      navigate(readHash(), 'restore');
    });
  }
  function fallbackCopy(text) {
    var t = document.createElement('textarea'); t.value = text; document.body.appendChild(t);
    t.select(); try { document.execCommand('copy'); toast('链接已复制，可分享本页'); }
    catch (e) { toast('链接：' + text); } document.body.removeChild(t);
  }

  function startReader() {
    if (window.innerWidth < 900) state.toc = 0;
    bind();
    navigate(readHash(), 'restore').then(function (ok) {
      if (ok) checkUpdate();
    });
  }
  // The static shell loads this script synchronously in <head>.
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', startReader, {once: true});
  } else {
    startReader();
  }
})();
