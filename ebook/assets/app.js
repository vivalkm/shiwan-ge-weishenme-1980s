/* 十万个为什么 · 电子版阅读器：目录 / 拼音 / 注记分层 / 跨学科关联 / 当代科学进展 */
(async function () {
  'use strict';
  var library;
  try {
    library = await window.SWHY_LIBRARY.open();
  } catch (error) {
    var notice = document.getElementById('startup-error');
    notice.hidden = false;
    notice.textContent = '无法打开书架：' + error.message;
    return;
  }
  var M = {volumes: library.volumes, builtIds: library.volumes.map(function (v) { return v.id; }),
    sourceMode: 'verified-reader-v1', verification: {scanFilesIncluded: false}};
  var CAT = Object.fromEntries(library.volumes.map(function (v) { return [v.id, v]; }));
  var $ = function (id) { return document.getElementById(id); };
  var state = { v: M.builtIds[0], n: 22, py: 1, size: 1, notes: 1, toc: 1 };
  var routes = window.SWHY_ROUTES, readerSearch = window.SWHY_READER_SEARCH;
  var navSerial = 0, routeMessage = null, scanNotice = null, searchRevision = 0;
  var searchView = {q:'', state:'idle'}, paintedSearch = null, paintedSearchVolume = '';
  var searchLimit = 18, searchVolume = '';
  // A verified-only bundle does not ship archive PDFs or static unverified exports.
  var routeIsExact = false, pendingArticleNavigation = false;
  var verifiedMode = M.sourceMode === 'verified-reader-v1';
  var archiveLinks = !verifiedMode && !(M.verification && M.verification.scanFilesIncluded === false);
  var verifiedReader = verifiedMode && !!M.verification && M.verification.scanFilesIncluded === false;
  var contextNoteIds = new Set();
  var volCache = {}, searchData = null, loadingSearch = null;

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function getVol(v) {
    if (volCache[v]) return Promise.resolve(volCache[v]);
    return library.volume(v).then(function (data) {
      volCache[v] = data;
      return data;
    });
  }
  function volName(v) { return (CAT[v] || {}).name || v; }
  function pdfUrl(v, p) {
    var c = CAT[v], page = Number(p), offset = Number(c && c.offset);
    if (!archiveLinks || !c || typeof c.pdf !== 'string' || !c.pdf ||
        !Number.isSafeInteger(page) || page <= 0 || !Number.isSafeInteger(offset)) return null;
    return '../' + encodeURIComponent(c.pdf) + '#page=' + (page + offset);
  }
  function openPdf(v, p) {
    var url = pdfUrl(v, p);
    if (url) window.open(url, '_blank', 'noopener');
    else toast('此阅读器不提供原页扫描');
  }
  function articleHref(v, id, n, p) {
    var out = '#v=' + encodeURIComponent(v);
    if (id) out += '&id=' + encodeURIComponent(id);
    if (n) out += '&n=' + encodeURIComponent(n);
    else if (p) out += '&p=' + encodeURIComponent(p);
    return out;
  }
  function followClick(event) {
    if (!event) return true;
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey ||
        event.shiftKey || event.altKey) return false;
    event.preventDefault();
    return true;
  }
  function toast(msg) {
    var t = $('toast'); t.textContent = msg; t.classList.add('show');
    clearTimeout(toast._t); toast._t = setTimeout(function () { t.classList.remove('show'); }, 1900);
  }
  function readHash() {
    var request = routes.parse(location.hash, state.v, M.builtIds, Object.keys(CAT));
    if (verifiedReader) request.invalidRoute = invalidVerifiedRoute(location.hash);
    return request;
  }
  function writeHash(push) {
    var d = volCache[state.v], next;
    if (routeMessage) next = routes.blockedHash(routeMessage.v, routeMessage.request, routeMessage.outcome);
    else if (scanNotice) next = articleHref(scanNotice.v, null, null, scanNotice.p);
    else next = routes.toHash(state, d && currentArticle(d));
    if (push && location.hash !== next) {
      saveReadingPosition();
      history.pushState(null, '', next);
    } else history.replaceState(history.state, '', next);
  }
  function saveReadingPosition() {
    history.replaceState({...history.state, readerScroll:$('main').scrollTop,
      returnToSearch:!!(searchView.q && state.toc)}, '');
  }
  function navigate(request) {
    var v = request.v, serial = ++navSerial;
    pendingArticleNavigation = true; renderModernNotes();
    if (M.builtIds.indexOf(v) < 0) {
      if (request.userGesture) {
        openPdf(v, request.p);
        return Promise.resolve(null);
      }
      // Direct scan-only links must retain a usable reader without opening a popup.
      return navigate({v: state.v, prefs: request.prefs, externalRoute: request});
    }
    var fallback = state.v === v && !request.first ? state.n : 1;
    return getVol(v).then(function (d) {
      if (serial !== navSerial) return null;
      var previousVolume = state.v, previousArticle = state.n;
      state.v = v;
      Object.assign(state, request.prefs || {});
      var resolved = routes.resolveEntry(d, request, fallback);
      var external = request.externalRoute, scan = external && pdfUrl(external.v, external.p);
      routeMessage = resolved.blocked ? {v: v, request: request, outcome: resolved} :
        (external && !scan ? {v: external.v, request: external, outcome: {}} : null);
      scanNotice = scan ? {v: external.v, p: external.p, url: scan} : null;
      state.n = resolved.n;
      pendingArticleNavigation = false;
      routeIsExact = isExactVerifiedRoute(request, resolved, d);
      writeHash(request.userGesture && (v !== previousVolume || state.n !== previousArticle));
      render(); $('main').scrollTop = 0;
      return d;
    });
  }
  function scanAnchor(url, id, text) {
    var link = document.createElement('a');
    if (id) link.id = id;
    link.href = url; link.target = '_blank'; link.rel = 'noopener';
    link.textContent = text;
    return link;
  }
  function renderUnavailable(content) {
    if (!routeMessage) return;
    var notice = document.createElement('aside');
    notice.id = 'route-unavailable';
    notice.setAttribute('role', 'status');
    notice.textContent = '指定篇目或页码未收录于此阅读器。以下显示的是其他篇目。';
    var u = pdfUrl(routeMessage.v, routeMessage.outcome.scan);
    if (u) notice.appendChild(scanAnchor(u, null, ' 打开原页扫描 ↗'));
    content.prepend(notice);
  }

  /* ---------- 拼音（逐字对齐） ---------- */
  function rich(text, py) {
    if (!py) return esc(text);
    var formatter = window.SWHY_READER_PINYIN;
    if (formatter && formatter.format) return formatter.format(text, py);
    var syllables = py.split(' '), index = 0;
    return esc(text).replace(/[\u4e00-\u9fff]/g, function (ch) {
      return '<ruby>' + ch + '<rt>' + esc(syllables[index++] || '') + '</rt></ruby><wbr>';
    });
  }

  /* ---------- 渲染 ---------- */
  function renderToc(data, q) {
    var cur = currentArticle(data);
    var parsed = q && readerSearch.query(q);
    var list = data.toc.filter(function (t) { return !q || readerSearch.titleMatches(t[1], parsed); });
    $('toc-count').textContent = data.toc.length + ' 篇';
    $('toc-list').innerHTML = list.map(function (t) {
      var a = data.articles[t[0] - 1], active = cur && cur.n === t[0];
      var href = articleHref(state.v, a && a.sourceId, a && a.historicalOrdinal || t[0]);
      return '<a class="toc-item' + (active ? ' active' : '') + '" data-n="' + t[0] +
        '" href="' + esc(href) + '"' + (active ? ' aria-current="page"' : '') + '>' +
        '<span class="t">' + esc(t[1]) + '</span><span class="p">' + t[2] + '</span></a>';
    }).join('') || '<div class="global-head">本册没有匹配的题目</div>';
    Array.prototype.forEach.call($('toc-list').querySelectorAll('.toc-item'), function (el) {
      el.onclick = function (event) {
        if (!followClick(event)) return;
        go(+el.dataset.n);
        finishSidebarNavigation(event);
      };
    });
    if (!q && state.toc) revealCurrentTocEntry();
    return list.length;
  }
  function revealCurrentTocEntry() {
    // 目录跟随当前篇：只调整侧栏滚动，不动正文滚动位置
    var box = $('toc-list'), act = box.querySelector('.toc-item.active');
    if (!act) return;
    var r = act.getBoundingClientRect(), b = box.getBoundingClientRect();
    if (r.top < b.top + 8 || r.bottom > b.bottom - 8) {
      box.scrollTop += (r.top - b.top) - (box.clientHeight - r.height) / 2;
    }
  }
  function currentArticle(data) { return data.articles[state.n - 1] || null; }
  function modernNoteSources(sources) {
    if (!sources.length) return '';
    return '<p class="modern-note-meta">' + esc(sources.label || '参考来源') + '</p><ul>' + sources.map(function (source) {
      return '<li>' + (source.href ? '<a class="modern-note-source" href="' + esc(source.href) +
        '" target="_blank" rel="noopener noreferrer">' + esc(source.title) + '</a>' : esc(source.title)) +
        (source.published ? '（发布日期：<time datetime="' + esc(source.published) + '">' +
        esc(source.published) + '</time>）' : '') + '</li>';
    }).join('') + '</ul>';
  }
  function modernNoteCard(note) {
    return '<div class="modern-note"><h3>' + esc(note.title) + '</h3>' +
      (note.meta ? '<p class="modern-note-meta">' + esc(note.meta) + '</p>' : '') +
      (note.asOf ? '<p class="modern-note-date">核对日期：<time datetime="' + esc(note.asOf) + '">' +
        esc(note.asOf) + '</time></p>' : '') +
      (note.quote ? '<p class="modern-note-meta">原文：「' + esc(note.quote) + '」</p>' : '') +
      '<p class="modern-note-text">' + esc(note.text) + '</p>' +
      (note.sourceGroups || []).map(modernNoteSources).join('') + '</div>';
  }
  function legacyModernSource(source) {
    // Legacy sources also include plain-text publication names; keep them as text.
    var href = '';
    try {
      var url = new URL(String(source));
      if ((url.protocol === 'http:' || url.protocol === 'https:') && !url.username && !url.password) href = url.href;
    } catch (_) {}
    return {title: source, href: href};
  }
  function editorialModernNote(note) {
    var refs = note.sources.map(function (s) {
      return {title:s.label, href:legacyModernSource(s.url).href, role:s.role};
    });
    var groups = [refs];
    if (refs.some(function (s) { return s.role; })) {
      groups = [refs.filter(function (s) { return s.role === 'science'; }),
        refs.filter(function (s) { return s.role === 'safety'; }),
        refs.filter(function (s) { return s.role !== 'science' && s.role !== 'safety'; })];
      groups[0].label = '科学来源';
      groups[1].label = '观测安全参考';
    }
    return {title:note.placement === 'progress' ? '当代科学进展' : '背景与说明',
      text:note.text, sourceGroups:groups};
  }
  function relatedRoute(l) {
    return M.builtIds.indexOf(l.v) >= 0 &&
      (l.built || (l.status === 'unique_title' && (l.sourceId || l.targetId)));
  }
  function readerLinks(a) {
    if (!a) return [];
    var links = a.links || [];
    var verifiedLinks = (a.stableLinkCandidates || []).filter(function (l) {
      return l.status === 'unique_title' && (l.sourceId || l.targetId) && M.builtIds.indexOf(l.v) >= 0;
    });
    if (!archiveLinks) links = links.filter(function (l) {
      return l.status === 'unique_title' && (l.sourceId || l.targetId) && relatedRoute(l);
    });
    return links.concat(verifiedLinks);
  }
  function relatedReadingHtml(a) {
    if (!a) return '';
    var rows = readerLinks(a).map(function (l, i) {
      var internal = relatedRoute(l);
      var href = internal ? articleHref(l.v, l.targetId || l.sourceId, l.historicalOrdinal, l.p) : pdfUrl(l.v, l.p);
      if (!href) return '';
      return '<a class="link-row" data-i="' + i + '" href="' + esc(href) + '"' +
        (internal ? '' : ' target="_blank" rel="noopener"') + '><span class="lt">' + esc(l.t) +
        '</span><span class="lm">另见《' + esc(volName(l.v)) + '》· 第 ' + l.p +
        ' 页' + (l.reason ? '' : ' · ' + (l.c === '原书参见' ? '原书参见' : '关联「' + esc(l.c) + '」')) +
        '</span>' + (l.reason ? '<span class="lm related-reason">' + esc(l.reason) + '</span>' : '') + '</a>';
    }).join('');
    var html = rows ? '<section class="note-card related-reading" aria-labelledby="related-reading-heading">' +
      '<h2 id="related-reading-heading">延伸阅读 · 相关篇目</h2>' + rows + '</section>' : '';
    return html;
  }
  function illusOf(a) { return a ? a.figures || [] : []; }
  function cleanCaption(s) {
    // Editable captions are authoritative; rendering must not filter their text.
    return String(s || '');
  }
  function bodyBlockHtml(a, txt, i, py, readerView) {
    var b = a.blocks && a.blocks[i], kind = b ? b.kind : 'paragraph';
    if (b && b.notice) {
      var warningPyOn = readerView && readerView.pronunciationOn;
      var original = b.asset ? '<img src="' + esc(b.asset) + '" alt="' + esc(txt) + '">' :
        '<blockquote>' + rich(txt, py) + '</blockquote>';
      var contextual = a.verification && a.verification.status === 'verified' &&
        a.editorialModernNote && a.editorialModernNote.warning === b.notice;
      if (contextual && a.blocks.slice(0, i).some(function (prior) { return prior.notice === b.notice; })) {
        var reminder = rich('此处也适用前面的安全提示。', warningPyOn ? 'cǐ chù yě shì yòng qián miàn de ān quán tí shì' : null);
        return '<div class="historical-context"><aside class="modern-note-safety" role="note"><p>' +
          (readerView ? '<a href="#article-safety-note" data-safety-reference>' + reminder + '</a>' : reminder) +
          '</p></aside>' + original + '</div>';
      }
      var anchor = contextual && readerView ? ' id="article-safety-note" tabindex="-1"' : '';
      return '<div class="historical-context"><aside class="modern-note-safety" role="note"' + anchor + '>' +
        '<strong>' + rich('安全提示 · 非原书内容', warningPyOn ? 'ān quán tí shì fēi yuán shū nèi róng' : null) +
        '</strong><p>' + rich(b.notice, warningPyOn ? b.noticePy : null) +
        '</p></aside>' + original + '</div>';
    }
    if (b && b.asset) {
      var illustration = kind === 'illustration';
      var assetClass = 'body-structured-asset' + (illustration && b.displaySize === 'large' ? ' body-structured-asset--large' : '');
      if (illustration && b.showCaption && txt) {
        return '<figure class="' + assetClass + '"><img alt="" src="' + esc(b.asset) + '">' +
          '<figcaption>' + esc(txt) + '</figcaption></figure>';
      }
      return '<p class="' + assetClass + '"><img aria-hidden="true" alt="" src="' + esc(b.asset) + '"><span class="sr-only">' + esc(txt) + '</span></p>';
    }
    if (kind === 'equation' || kind === 'table') {
      if (readerView && kind === 'table' && a.sourceId === '数学_1:060' && b.id === 'table-rabbit-months') {
        var rows = txt.split('\n').map(function (line) { return line.split('\t'); });
        if (rows.length === 2 && rows[0].length > 1 && rows[0].length === rows[1].length) {
          var head = rows[0].map(function (cell) { return '<th scope="col">' + esc(cell) + '</th>'; }).join('');
          var rest = '<th scope="row">' + esc(rows[1][0]) + '</th>' +
            rows[1].slice(1).map(function (cell) { return '<td>' + esc(cell) + '</td>'; }).join('');
          return '<div class="body-table-scroll" tabindex="0" role="region" aria-label="可横向滚动的月份与兔子对数表">' +
            '<table><thead><tr>' + head + '</tr></thead><tbody><tr>' + rest + '</tr></tbody></table></div>';
        }
      }
      var addition = kind === 'equation' && a.sourceId === '数学_1:120' && b.id === 'eq001';
      var triangle = kind === 'table' && a.sourceId === '数学_1:031' && b.id === 'table001';
      var aligned = readerView && (addition || triangle);
      return '<pre class="body-structured' + (aligned ? ' body-structured-aligned" tabindex="0" role="region" aria-label="可横向滚动的数学排式"' : '"') +
        '>' + esc(txt) + '</pre>';
    }
    var tag = kind === 'heading' ? 'h3' : 'p';
    // Printed pronunciation glosses are a verified on-screen presentation only.
    // Originals, saved text, typed evidence and the print path remain untouched.
    var pronunciation = readerView && verifiedReader && window.SWHY_READER_PINYIN && (kind === 'paragraph' || kind === 'heading') ?
      window.SWHY_READER_PINYIN.render(txt, a.py && a.py[i], readerView.pronunciationOn, a.sourceId) : null;
    return '<' + tag + '>' + (pronunciation == null ? rich(txt, py) : pronunciation) + '</' + tag + '>';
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
  function articleSafetyLead(a, pyOn) {
    var editorial = a.editorialModernNote;
    // Contextual records already render the same warning at their affected blocks.
    if (!editorial || editorial.placement === 'progress' || !editorial.warning ||
        (a.blocks || []).some(function (b) { return b.notice === editorial.warning; })) return '';
    return '<aside class="modern-note-safety article-safety-lead" role="note" aria-label="安全提示">' +
      '<strong>' + rich('安全提示 · 非原书内容', pyOn ? 'ān quán tí shì fēi yuán shū nèi róng' : null) +
      '</strong><p>' + rich(editorial.warning, pyOn ? editorial.warningPy : null) + '</p></aside>';
  }
  function contentHtml(a) {
    if (!a || !a.paras || !a.paras.length)
      return '<p style="text-indent:0;color:#999">这一篇没有可用的文字。</p>';
    var pyOn = state.py;
    var out = articleSafetyLead(a, pyOn);
    a.paras.forEach(function (txt, i) {
      var block = bodyBlockHtml(a, txt, i, pyOn && a.py ? a.py[i] : null, {pronunciationOn:!!pyOn});
      out += block.replace(/^<([\w-]+)/, '$& data-reader-block="' + esc(a.blocks[i].id) + '"');
    });
    if (a.author) out += '<div class="author">（' + esc(a.author) + '）</div>';
    return out;
  }
  function render() {
    var v = state.v, data = volCache[v];
    if (!data) return;
    var cat = CAT[v], a = currentArticle(data);
    $('vol-name').textContent = cat.name;
    var sel = $('vol-select');
    if (!sel.options.length) {
      M.volumes.forEach(function (m) {
        if (!archiveLinks && M.builtIds.indexOf(m.id) < 0) return;
        var o = document.createElement('option');
        o.value = m.id;
        o.textContent = '《' + m.name + '》' + (M.builtIds.indexOf(m.id) < 0 ? ' · 目录' : '');
        sel.appendChild(o);
      });
      sel.onchange = function () {
        var v = sel.value;
        switchVol(v, 1, 1);
      };
    }
    sel.value = v;
    document.title = '十万个为什么 · ' + cat.name + (routeMessage ? ' · 未收录链接' : ' · 第 ' + state.n + ' 篇');
    renderSidebar(data);
    $('page-title').textContent = a ? '第 ' + a.n + ' 篇 · ' + a.title : cat.name;
    $('article-title').textContent = a ? a.title : '';
    $('article-title').style.display = a ? '' : 'none';
    $('page-no').value = state.n;
    $('page-total').textContent = ' / ' + data.articles.length;
    var i = M.builtIds.indexOf(v), nb = M.builtIds.length;
    $('btn-prev').disabled = $('btn-prev2').disabled = (state.n <= 1 && i <= 0);
    $('btn-next').disabled = $('btn-next2').disabled = (state.n >= data.articles.length && i >= nb - 1);
    $('notes').innerHTML = state.notes ? relatedReadingHtml(a) : '';
    var content = $('content');
    content.className = 'content' + (state.size === 2 ? ' size2' : '') + (state.py ? ' pinyin' : '');
    content.innerHTML = contentHtml(a);
    // Do not let browser-native printing reuse a previous article's rendered page.
    var printArea = $('print-area');
    if (printArea) printArea.innerHTML = '';
    renderUnavailable(content);
    renderModernNotes();
    var imgs = illusOf(a);
    $('illus').innerHTML = illusHtml(imgs);
    $('illus').style.display = imgs.length ? '' : 'none';
    var pages = a ? '印刷页 ' + a.page + ((a.last || a.page) > a.page ? '—' + a.last : '') : '';
    var originalPage = a && pdfUrl(v, a.page);
    $('page-foot').innerHTML = '<span>《' + esc(cat.name) + '》· 第 ' + state.n + ' 篇 · ' + pages + '</span>' +
      (originalPage ? '<a href="' + esc(originalPage) + '" target="_blank" rel="noopener">对照扫描原页 ↗</a>' : '');
    if (scanNotice) $('page-foot').appendChild(scanAnchor(scanNotice.url, 'scan-fallback', '打开指定扫描原页 ↗'));
    $('bottom-label').textContent = a ? '第 ' + a.n + ' / ' + data.articles.length + ' 篇' : cat.name;
    $('side-foot').textContent = '《十万个为什么》电子版';
    setToc(state.toc);
    $('btn-pinyin').className = 'tool' + (state.py ? ' on' : '');
    $('btn-notes').className = 'tool' + (state.notes ? ' primary' : '');
    $('btn-notes').setAttribute('aria-pressed', String(!!state.notes));
    Array.prototype.forEach.call(document.querySelectorAll('.size-btn'), function (b) {
      b.classList.toggle('active', +b.dataset.size === state.size);
    });
    Array.prototype.forEach.call($('notes').querySelectorAll('.link-row'), function (el) {
      el.onclick = function (event) {
        if (!followClick(event)) return;
        var l = readerLinks(a)[+el.dataset.i];
        if (relatedRoute(l)) switchVol(l.v, l.p, undefined, l.targetId || l.sourceId);
        else openPdf(l.v, l.p);
      };
    });
  }

  function renderModernNotes() {
    var box = $('modern-notes');
    var article = activeVerifiedArticle();
    var cards = [];
    if (article && article.editorialModernNote) cards.push(editorialModernNote(article.editorialModernNote));
    if (article && article.note) {
      var note = article.note;
      cards.push({title: note.title, text: note.text, asOf: note.asOf,
        sourceGroups: [(note.sources || []).map(function (source) {
          return {title: source.title, href: legacyModernSource(source.url).href};
        })]});
    }
    box.hidden = !cards.length;
    box.innerHTML = cards.length ? '<h2 id="modern-notes-heading">现代补注 · 非原书内容</h2>' +
      cards.map(modernNoteCard).join('') : '';
  }

  function invalidVerifiedRoute(hash) {
    var seen = new Set();
    return String(hash || '').replace(/^#/, '').split('&').some(function (pair) {
      var parts = /^(v|id|p|n)(?:=(.*))?$/.exec(pair);
      if (!parts) return false;
      if (seen.has(parts[1])) return true;
      seen.add(parts[1]);
      var value;
      try { value = decodeURIComponent(parts[2] || ''); } catch (_) { return true; }
      if (parts[1] === 'v') return Object.keys(CAT).indexOf(value) < 0;
      if (parts[1] === 'id') return !/^[^\s:&=%?#/]+:[0-9]{3,}$/.test(value);
      return !/^\d+$/.test(value) || !Number.isSafeInteger(+value) || +value < 1;
    });
  }
  function verifiedArticleById(data, id) {
    var byId = data && data.historicalRoutes && data.historicalRoutes.byId;
    if (!byId || !Object.hasOwn(byId, id)) return null;
    var entry = byId[id], a = entry && Number.isSafeInteger(entry.n) && data.articles[entry.n - 1];
    return a && a.sourceId === id && a.verification && (a.verification.status === 'verified' || a.verification.status === 'editorial_excerpt' && a.editorialModernNote) ? a : null;
  }
  function isExactVerifiedRoute(request, resolved, data) {
    if (!verifiedReader || request.invalidRoute || request.externalRoute || resolved.blocked) return false;
    var a = data.articles[resolved.n - 1];
    if (!a || verifiedArticleById(data, a.sourceId) !== a) return false;
    if (request.id != null) return request.id === a.sourceId;
    if (request.last === true) return resolved.n === data.articles.length;
    var h = data.historicalRoutes, n = request.n, p = request.p;
    function matchesNumber() {
      return request.denseOrdinal ? n === resolved.n : h.byOrdinal && h.byOrdinal[n] === a.sourceId;
    }
    if (request.preferOrdinal && n != null) return matchesNumber();
    if (p != null) return h.pageMode && h.pageMode[p] === 'verified' && h.byPage[p] === a.sourceId;
    return n == null || matchesNumber();
  }
  function activeVerifiedArticle() {
    if (!verifiedReader || !routeIsExact || pendingArticleNavigation || routeMessage || scanNotice) return null;
    var d = volCache[state.v], a = d && currentArticle(d);
    return a && verifiedArticleById(d, a.sourceId) === a ? a : null;
  }
  function go(n, allowPreviousBoundary) {
    var d = volCache[state.v]; if (!d) return;
    n = +n;
    var exactDense = Number.isSafeInteger(n) && n >= 1 && n <= d.articles.length;
    if (!Number.isSafeInteger(n) || (!n && !allowPreviousBoundary)) n = 1;
    var ids = M.builtIds, i = ids.indexOf(state.v);
    if (n < 1 && i > 0) { switchVol(ids[i - 1], 1, 0); return; }   // 上一篇跨到上一册末篇
    if (n > d.articles.length && i < ids.length - 1) { switchVol(ids[i + 1], 1, 1); return; }
    navSerial++;
    pendingArticleNavigation = false; routeIsExact = exactDense;
    routeMessage = scanNotice = null;
    state.n = Math.max(1, Math.min(d.articles.length, n));
    writeHash(true); render(); $('main').scrollTop = 0;
  }
  function switchVol(v, p, nOverride, id, hit) {
    return navigate({v: v, p: p, n: nOverride, id: id,
      last: nOverride === 0, userGesture: true, preferOrdinal: nOverride != null,
      denseOrdinal: hit ? hit.denseOrdinal : true, denseFallback: hit && hit.denseFallback}).catch(function (e) {
      toast(e.message);
    });
  }

  /* ---------- 全库检索 ---------- */
  var matchLabels = {author:'作者', caption:'图注', formula:'公式', table:'表格', body:'原文', context:'标题＋原文', note:'现代补注'};
  function ensureSearch() {
    if (searchData) return Promise.resolve(searchData);
    if (loadingSearch) return loadingSearch;
    loadingSearch = library.search().then(function (data) {
      contextNoteIds = new Set(data.contextNoteIds);
      searchData = readerSearch.prepare(data.rows, data.fields);
      return searchData;
    }).catch(function (error) {
      loadingSearch = null;
      throw error;
    });
    return loadingSearch;
  }
  function snippetHtml(match) {
    var snippet = readerSearch.snippet(match);
    return (snippet.before ? '…' : '') + snippet.parts.map(function (part) {
      var content = esc(part.text);
      return part.highlight ? '<em>' + content + '</em>' : content;
    }).join('') + (snippet.after ? '…' : '');
  }
  function renderSidebar(data) {
    var list = $('toc-list'), count = $('toc-count'), view = searchView;
    $('sidebar').classList.toggle('search-idle', !view.q);
    $('search-volume').hidden = !view.q;
    if (!view.q) {
      paintedSearch = null;
      if (data && !$('app').hidden) renderToc(data, '');
      return;
    }
    // A navigation or presentation change must not replace global hits with a
    // title-only table of contents, move its scroll position, or steal focus.
    if (view === paintedSearch && (view.state !== 'error' || paintedSearchVolume === state.v)) return;
    var changedQuery = !paintedSearch || paintedSearch.q !== view.q;
    paintedSearch = view;
    paintedSearchVolume = state.v;
    if (changedQuery) list.scrollTop = 0;
    if (view.state === 'error') {
      var local = data && !$('app').hidden ? renderToc(data, view.q) : 0;
      if ($('app').hidden || !data) list.innerHTML = '';
      count.textContent = '本册 ' + local + ' 条';
      list.insertAdjacentHTML('afterbegin', '<div class="global-head" role="status">全库检索暂不可用。' +
        (!$('app').hidden && data ? '下方显示本册匹配的题目。' : '请重试。') + '</div>');
      return;
    }
    if (view.state !== 'ready') {
      count.textContent = '全库检索';
      list.innerHTML = '<div class="global-head" role="status">' +
        (view.state === 'invalid' ? '请使用不超过 160 个字符、8 个词的关键词' : '全库检索中…') + '</div>';
      return;
    }
    var result = view.result, hits = result.hits;
    count.textContent = result.total + ' 条结果';
    list.innerHTML = '<div class="global-head" role="status">' + esc(searchVolume ? volName(searchVolume) : '全部册') + ' · ' +
      (result.total > hits.length ? '显示前 ' + hits.length + ' / ' + result.total : result.total) + ' 条' +
      (archiveLinks ? '（含未上线册的篇名）' : '（已校对篇目）') + '</div>' +
      (hits.map(function (h, i) {
        var hit = routes.fromHit(h.row), built = M.builtIds.indexOf(hit.v) >= 0;
        var href = built ? articleHref(hit.v, hit.id, hit.n, hit.p) : pdfUrl(hit.v, hit.p);
        var label = matchLabels[h.kind];
        return '<a class="global-item" data-hit="' + i + '" data-match="' + h.kind + '" href="' + esc(href) + '"' +
          (built ? '' : ' target="_blank" rel="noopener"') + '>' +
          esc(h.row[2]) + '<span class="meta">《' + esc(volName(hit.v)) + '》· 第 ' + hit.p + ' 页' +
          (!built ? ' · 跳转扫描原页' : '') +
          (contextNoteIds.has(hit.id) ? ' · 有现代安全补注' : '') +
          (label ? ' <span class="match-kind">· ' + label + '</span>' : '') + '</span>' +
          (label ? '<span class="snip">' + snippetHtml(h.match) + '</span>' : '') + '</a>';
      }).join('') || '<div class="global-head">没有找到相关内容</div>') +
      (result.total > hits.length ? '<button class="tool search-more" type="button">显示更多</button>' : '');
    var more = list.querySelector('.search-more');
    if (more) more.onclick = function () {
      searchLimit += 18;
      refreshResults();
      list.querySelectorAll('.global-item')[hits.length]?.focus();
    };
    Array.prototype.forEach.call(list.querySelectorAll('.global-item'), function (el) {
      el.onclick = function (event) {
        if (!followClick(event)) return;
        var resultHit = hits[+el.dataset.hit], hit = routes.fromHit(resultHit.row);
        var target = {
          blockId:resultHit.blockId, kind:resultHit.kind,
          terms:resultHit.match.ranges.map(function (range) {
            return resultHit.match.value.raw.slice(range[0], range[1]);
          })
        };
        if ($('app').hidden) {
          history.replaceState({...history.state, shelfHit:+el.dataset.hit,
            shelfScroll:$('bookshelf').scrollTop, resultScroll:list.scrollTop}, '');
          history.pushState({searchTarget:target}, '', el.getAttribute('href'));
          updateRoute(true);
          return;
        }
        switchVol(hit.v, hit.p, hit.n == null ? undefined : hit.n, hit.id, hit).then(function (data) {
          if (!data) return;
          finishSidebarNavigation(event);
          history.replaceState({...history.state, searchTarget:target, readerScroll:null}, '');
          revealSearchTarget(target, true);
        });
      };
    });
  }
  function runSidebarSearch(q, parsed, revision) {
    function finish(phase, result) {
      if (revision !== searchRevision || $('search').value.trim() !== q) return;
      searchView = {q:q, state:phase, result:result};
      renderSidebar(volCache[state.v]);
    }
    ensureSearch().then(function (indexed) {
      if (revision === searchRevision) finish('ready', readerSearch.search(indexed, parsed, searchLimit, searchVolume));
    }).catch(function () { finish('error'); });
  }
  function refreshResults() {
    if (searchView.state !== 'ready') return;
    searchView = {...searchView, result:readerSearch.search(searchData, readerSearch.query(searchView.q), searchLimit, searchVolume)};
    renderSidebar(volCache[state.v]);
  }
  function revealSearchTarget(target, scroll) {
    document.querySelector('.search-target')?.classList.remove('search-target');
    window.CSS?.highlights?.delete('reader-search-hit');
    if (!target) return;
    var block = target.kind === 'note' ? $('modern-notes').querySelector('.modern-note:last-child') :
      target.blockId ? $('content').querySelector('[data-reader-block="' + CSS.escape(target.blockId) + '"]') : null;
    if (!block) return;
    block.classList.add('search-target');
    if (window.Highlight && CSS.highlights) highlightSearchTerms(block, target.terms);
    if (scroll) {
      block.tabIndex = -1;
      block.focus({preventScroll:true});
      block.scrollIntoView({block:'center'});
    }
  }
  function highlightSearchTerms(block, terms) {
    var walker = document.createTreeWalker(block, NodeFilter.SHOW_TEXT, {
      acceptNode: function (node) {
        return node.parentElement.closest('rt, rp, .modern-note-meta, .modern-note-date, ul, .modern-note-safety') ?
          NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT;
      }
    });
    var nodes = [], combined = '', ranges = [];
    while (walker.nextNode()) {
      nodes.push({node:walker.currentNode, start:combined.length});
      combined += walker.currentNode.data;
    }
    terms.forEach(function (term) {
      var from = combined.indexOf(term);
      if (from < 0) return;
      var end = from + term.length;
      var first = nodes.findLast(function (entry) { return entry.start <= from; });
      var last = nodes.findLast(function (entry) { return entry.start < end; });
      var range = new Range();
      range.setStart(first.node, from - first.start);
      range.setEnd(last.node, end - last.start);
      ranges.push(range);
    });
    CSS.highlights.set('reader-search-hit', new Highlight(...ranges));
  }

  /* ---------- 打印本篇 ---------- */
  function historicalPrintPinyin(a, i, text, py) {
    // This printed gloss is already inline; don't add a conflicting modern ruby.
    if (archiveLinks || !py || !a.verification || a.verification.status !== 'verified' ||
        a.sourceId !== '地学_1:043' || !a.blocks || !a.blocks[i] || a.blocks[i].id !== 'p006') return py;
    var anchor = '沟壑〔huò〕', pos = text.indexOf(anchor);
    if (pos < 0 || pos !== text.lastIndexOf(anchor)) return py;
    var syllables = py.split(' '), count = (text.match(/[\u4e00-\u9fff]/g) || []).length;
    var at = (text.slice(0, pos + 1).match(/[\u4e00-\u9fff]/g) || []).length;
    if (syllables.length !== count || syllables[at] !== 'hè') return py;
    syllables[at] = '';
    return syllables.join(' ');
  }
  function preparePrint() {
    if ($('app').hidden || routeMessage) return;
    var d = volCache[state.v], a = currentArticle(d);
    if (!a) return;
    var html = '<div class="meta">十万个为什么 · 《' + esc(volName(state.v)) + '》 · 第 ' + a.n +
      ' 篇 · 印刷页 ' + a.page + ((a.last || a.page) > a.page ? '—' + a.last : '') + ' · 电子版整理</div>' +
      '<h1>' + esc(a.title) + '</h1>' +
      '<h2>正文</h2>' + articleSafetyLead(a, false);
    a.paras.forEach(function (txt, i) {
      var py = state.py && a.py ? a.py[i] : null;
      html += bodyBlockHtml(a, txt, i, historicalPrintPinyin(a, i, txt, py));
    });
    if (a.author) html += '<p style="text-align:right;text-indent:0">（' + esc(a.author) + '）</p>';
    var imgs = illusOf(a);
    if (imgs.length) {
      html += '<h2>本篇插图</h2>' + imgs.map(function (x) {
        var cap = cleanCaption(x.caption);
        return '<div class="pfig"><img src="' + esc(x.src) + '"><div>' +
          (cap ? '图注（识别）：' + esc(cap) + ' · ' : '') + '原页第 ' + x.page + ' 页</div></div>';
      }).join('');
    }
    if (a.note) html += '<h2>' + esc(a.note.title) + '</h2><p>' + esc(a.note.text) + '</p>';
    if (a.editorialModernNote) html += '<h2>背景与说明</h2><p>' +
      esc(a.editorialModernNote.text) + '</p>';
    var related = readerLinks(a);
    if (related.length) {
      html += '<h2>延伸阅读 · 相关篇目</h2><div class="pi">' + related.map(function (l) {
        return '《' + esc(volName(l.v)) + '》第 ' + l.p + ' 页 ' + esc(l.t) +
          (l.reason ? ' — ' + esc(l.reason) : l.c === '原书参见' ? '（原书参见）' : '（关联「' + esc(l.c) + '」）');
      }).join('；') + '</div>';
    }
    $('print-area').innerHTML = html;
  }

  /* ---------- 事件 ---------- */
  function isNarrowReader() { return window.innerWidth <= 900; }
  function setToc(v, focus) {
    var sidebar = $('sidebar'), toggle = $('btn-toc'), opening = v && sidebar.inert;
    if (!v && (focus || sidebar.contains(document.activeElement))) toggle.focus({preventScroll:true});
    state.toc = v ? 1 : 0;
    $('layout').className = 'layout' + (state.toc ? '' : ' no-toc');
    sidebar.inert = !v;
    toggle.setAttribute('aria-expanded', String(!!v));
    $('btn-search').setAttribute('aria-expanded', String(!!v));
    if (opening && !searchView.q) revealCurrentTocEntry();
    if (v && focus) $('search').focus({preventScroll:true});
  }
  function finishSidebarNavigation(event) {
    if (event && event.detail === 0) $('article-title').focus({preventScroll:true});
    if (isNarrowReader()) setToc(false);
  }
  function bind() {
    window.addEventListener('beforeprint', preparePrint);
    var exportIndex = $('export-index');
    if (archiveLinks && exportIndex) {
      exportIndex.href = 'export/index.html';
      exportIndex.hidden = false;
    }

    $('btn-prev').onclick = $('btn-prev2').onclick = function () { go(state.n - 1, true); };
    $('btn-next').onclick = $('btn-next2').onclick = function () { go(state.n + 1); };
    $('page-no').onchange = function () { go(+this.value); };
    $('page-no').onkeydown = function (e) { if (e.key === 'Enter') { go(+this.value); this.blur(); } };
    $('btn-toc').onclick = function (event) { setToc(!state.toc, event && event.detail === 0); };
    $('btn-search').onclick = function () { setToc(true, true); $('search').select(); };
    $('btn-pinyin').onclick = function () {
      state.py = state.py ? 0 : 1;
      writeHash();
      render();
      revealSearchTarget(history.state?.searchTarget, false);
    };
    $('btn-notes').onclick = function () { state.notes = state.notes ? 0 : 1; writeHash(); render(); };
    Array.prototype.forEach.call(document.querySelectorAll('.size-btn'), function (b) {
      b.onclick = function () { state.size = +b.dataset.size; writeHash(); render(); };
    });
    var timer, composing = false, input = $('search');
    var volumeFilter = $('search-volume');
    volumeFilter.innerHTML = '<option value="">全部书册</option>' + M.volumes.map(function (volume) {
      return '<option value="' + esc(volume.id) + '">' + esc(volume.name) + '</option>';
    }).join('');
    volumeFilter.onchange = function () {
      searchVolume = volumeFilter.value;
      searchLimit = 18;
      $('toc-list').scrollTop = 0;
      refreshResults();
    };
    function scheduleSearch(now) {
      clearTimeout(timer);
      var revision = ++searchRevision, q = input.value.trim();
      var parsed = q && readerSearch.query(q);
      if (q === searchView.q && searchView.state === 'ready') return;
      if (q !== searchView.q) searchLimit = 18;
      searchView = {q:q, state:q ? (parsed ? 'loading' : 'invalid') : 'idle'};
      renderSidebar(volCache[state.v]);
      if (!parsed) return;
      if (now) runSidebarSearch(q, parsed, revision);
      else timer = setTimeout(function () { runSidebarSearch(q, parsed, revision); }, 180);
    }
    input.addEventListener('compositionstart', function () {
      composing = true;
      clearTimeout(timer); searchRevision++;
    });
    input.addEventListener('compositionend', function () {
      composing = false;
      scheduleSearch(false);
    });
    input.oninput = function (event) {
      if (!composing && !(event && event.isComposing)) scheduleSearch(false);
    };
    input.onsearch = function () { if (!composing) scheduleSearch(true); };
    input.onkeydown = function (e) {
      if (composing || e.isComposing || e.keyCode === 229) return;
      if (e.key === 'Enter') { e.preventDefault(); scheduleSearch(true); return; }
      if (e.key !== 'Escape' || (!input.value && !searchView.q)) return;
      e.preventDefault();
      clearTimeout(timer); ++searchRevision;
      searchView = {q:'', state:'idle'};
      input.value = ''; renderSidebar(volCache[state.v]);
    };
    document.addEventListener('keydown', function (e) {
      if ($('app').hidden || e.defaultPrevented || e.isComposing || e.keyCode === 229 ||
          e.altKey || e.ctrlKey || e.metaKey) return;
      var active = document.activeElement;
      if (e.key === 'Escape' && state.toc &&
          (isNarrowReader() || $('sidebar').contains(active) || active === $('btn-toc'))) {
        e.preventDefault(); setToc(false, true); return;
      }
      if (/^(INPUT|TEXTAREA|SELECT)$/.test(active.tagName)) return;
      if (e.key === '/') { e.preventDefault(); setToc(true, true); $('search').select(); }
      else if (e.key === 'ArrowLeft') go(state.n - 1, true);
      else if (e.key === 'ArrowRight') go(state.n + 1);
      else if (e.key === 'p' || e.key === 'P') $('btn-pinyin').click();
    });
    // 窄屏下侧栏是浮层，点正文即可收起
    $('main').addEventListener('click', function (event) {
      if (event.target.closest('[data-safety-reference]')) {
        event.preventDefault();
        $('article-safety-note').focus();
      }
      if (isNarrowReader() && state.toc) setToc(false);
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
    var wasNarrow = isNarrowReader();
    window.addEventListener('resize', function () {
      var narrow = isNarrowReader();
      if (narrow !== wasNarrow) {
        wasNarrow = narrow;
        if ($('app').hidden) state.toc = !narrow;
        else setToc(!narrow);
      }
    });
  }
  function renderShelf() {
    var list = $('shelf-books');
    if (list.firstChild) return;
    $('shelf-count').textContent = M.builtIds.length + ' 册';
    list.innerHTML = M.builtIds.map(function (v) {
      var cover = CAT[v].file.replace(/\.json$/, '.jpg');
      return '<li><a class="shelf-book" href="' + esc(articleHref(v)) + '">' +
        '<span class="shelf-book-cover"><img src="assets/covers/' + esc(cover) + '" alt="" loading="lazy"></span>' +
        '<span class="shelf-book-name">' + esc(volName(v)) + '</span></a></li>';
    }).join('');
  }

  function updateRoute(focus) {
    var shelf = $('bookshelf'), app = $('app');
    var hash = location.hash, showShelf = !hash;
    var changedView = shelf.hidden === showShelf;
    if (showShelf) {
      ++navSerial;
      renderShelf();
      app.hidden = true;
      shelf.hidden = false;
      $('shelf-search').append($('sidebar'));
      $('sidebar').inert = false;
      renderSidebar(volCache[state.v]);
      if (focus && changedView) {
        var entry = history.state || {};
        var result = searchView.q && $('toc-list').querySelectorAll('.global-item')[entry.shelfHit];
        if (result) {
          shelf.scrollTop = entry.shelfScroll;
          $('toc-list').scrollTop = entry.resultScroll;
        }
        (result || $(searchView.q ? 'search' : 'shelf-title')).focus({preventScroll:true});
      }
      return;
    }
    if ($('sidebar').parentElement !== $('layout')) $('layout').prepend($('sidebar'));
    shelf.hidden = true;
    app.hidden = false;
    var request = readHash();
    request.first = /^#v=[^&]+$/.test(hash);
    navigate(request).then(function (d) {
      if (!d) return;
      var entry = history.state || {};
      if (entry.returnToSearch && searchView.q) setToc(true);
      else setToc(state.toc);
      if (focus && changedView) $('article-title').focus({preventScroll:true});
      revealSearchTarget(entry.searchTarget, entry.readerScroll == null);
      if (entry.readerScroll != null) $('main').scrollTop = entry.readerScroll;
    }).catch(function (e) {
      if (!app.hidden) $('content').innerHTML = '<p>数据加载失败：' + esc(e.message) + '</p>';
    });
  }

  function startReader() {
    if (isNarrowReader()) state.toc = 0;
    bind();
    $('shelf-browse').onclick = function (event) {
      event.preventDefault();
      var heading = $('shelf-heading');
      heading.focus({preventScroll:true});
      heading.scrollIntoView({
        behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth'
      });
    };
    $('return-to-shelf').onclick = function (event) {
      if (!followClick(event)) return;
      saveReadingPosition();
      history.pushState(null, '', location.href.split('#')[0]);
      updateRoute(true);
    };
    window.addEventListener('hashchange', function () { updateRoute(true); });
    updateRoute(false);
  }
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', startReader, {once: true});
  } else {
    startReader();
  }
})();
