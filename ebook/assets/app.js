/* 十万个为什么 · 电子版阅读器：目录 / 拼音 / 注记分层 / 跨学科关联 / 当代科学进展 */
(function () {
  'use strict';
  var M = window.SWHY_MANIFEST, C = window.SWHY_CONCEPTS, CAT = window.SWHY_CATALOG;
  var $ = function (id) { return document.getElementById(id); };
  var state = { v: M.builtIds[0], n: 22, py: 1, size: 1, notes: 1, kids: 0, toc: 1 };
  var routes = window.SWHY_ROUTES, readerSearch = window.SWHY_READER_SEARCH;
  var navSerial = 0, routeMessage = null, scanNotice = null, searchRevision = 0, readerBound = false;
  var searchView = {q:'', state:'idle'}, paintedSearch = null, paintedSearchVolume = '';
  // A verified-only bundle does not ship archive PDFs or static unverified exports.
  var verifiedMode = M.sourceMode === 'verified-reader-v1';
  var archiveLinks = !verifiedMode && !(M.verification && M.verification.scanFilesIncluded === false);
  var bookmarkEnabled = verifiedMode && !!M.verification && M.verification.scanFilesIncluded === false;
  var modernNotesEnabled = bookmarkEnabled && M.modernNotesVersion === 1;
  var modernNotesData = null, modernNotesLoading = null, modernNotesError = false;
  var pilotEnabled = M.knowledgePilotVersion === 1 && !archiveLinks;
  var pilotOpen = false, pilotData = null, pilotLoading = null, pilotError = false;
  var conceptMap = {};
  C.concepts.forEach(function (c) { conceptMap[c.id] = c; });
  var volCache = {}, searchData = null, loadingSearch = null;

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
  function assetPath(path) {
    var names = {'动物':'animals', '化学':'chemistry', '医学':'medicine', '地学':'earth-science',
      '天文':'astronomy', '数学':'mathematics', '植物':'plants', '气象':'meteorology', '物理':'physics'};
    return path.replace(/《十万个为什么》/g, 'swhy-').replace(/(动物|化学|医学|地学|天文|数学|植物|气象|物理)(?=_[12])/g,
      function (name) { return names[name]; });
  }
  function volFile(v) {
    var m = /《十万个为什么》(.+)_([12])/.exec(v);
    return 'data/vols/' + assetPath(m ? m[1] + '_' + m[2] : v) + '.js';
  }
  function getVol(v) {
    if (volCache[v]) return Promise.resolve(volCache[v]);
    return loadScript(volFile(v)).then(function () {
      volCache[v] = window.SWHY_VOL[v];
      if (!volCache[v]) throw new Error('册数据为空：' + v);
      return volCache[v];
    });
  }
  function volName(v) { return (CAT[v] || {}).name || v; }
  function pdfUrl(v, p) {
    var c = CAT[v], page = Number(p), offset = Number(c && c.offset);
    if (!archiveLinks || !c || typeof c.pdf !== 'string' || !c.pdf ||
        !Number.isSafeInteger(page) || page <= 0 || !Number.isSafeInteger(offset)) return null;
    return '../' + encodeURIComponent(assetPath(c.pdf)) + '#page=' + (page + offset);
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
    var request = routes.parse(location.hash, state.v, M.builtIds, Object.keys(CAT));
    if (bookmarkEnabled) request.bookmarkInvalid = bookmarkRawRouteInvalid(location.hash);
    return request;
  }
  function writeHash(push) {
    var d = volCache[state.v], next;
    if (routeMessage) next = routes.blockedHash(routeMessage.v, routeMessage.request, routeMessage.outcome);
    else if (scanNotice) next = articleHref(scanNotice.v, null, null, scanNotice.p);
    else next = routes.toHash(state, d && currentArticle(d));
    if (push && location.hash !== next) history.pushState(null, '', next);
    else history.replaceState(null, '', next);
  }
  function navigate(request) {
    var v = request.v, serial = ++navSerial;
    bookmarkPendingNav = true; refreshBookmarkSave(); renderModernNotes();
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
      bookmarkPendingNav = false;
      bookmarkEligibleRoute = bookmarkExactRoute(request, resolved, d);
      writeHash(request.userGesture && (v !== previousVolume || state.n !== previousArticle));
      if (!readerBound) { bind(); readerBound = true; }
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
  function rich(text, py, rare) {
    if (!py) return esc(text);
    var syl = py ? py.split(' ') : [], i = 0, out = '';
    for (var k = 0; k < text.length; k++) {
      var ch = text[k];
      if (/[\u4e00-\u9fff]/.test(ch)) {
        var rt = syl[i++] || '';
        // 相邻 ruby 之间没有天然断点，补 wbr 保证各引擎都能逐字换行
        out += '<ruby>' + esc(ch) + '<rt>' + esc(rt) + '</rt></ruby><wbr>';
      } else out += esc(ch);
    }
    return out;
  }

  /* ---------- 渲染 ---------- */
  function renderToc(data, q) {
    var cur = currentArticle(data);
    var parsed = q && readerSearch.query(q);
    var list = data.toc.filter(function (t) { return !q || readerSearch.titleMatches(t[1], parsed); });
    $('toc-count').textContent = data.toc.length + ' 篇';
    $('toc-list').innerHTML = list.map(function (t) {
      return '<div class="toc-item' + (cur && cur.n === t[0] ? ' active' : '') + '" data-n="' + t[0] + '">' +
        '<span class="t">' + esc(t[1]) + '</span><span class="p">' + t[2] + '</span></div>';
    }).join('') || '<div class="global-head">本册没有匹配的题目</div>';
    Array.prototype.forEach.call($('toc-list').querySelectorAll('.toc-item'), function (el) {
      el.onclick = function () { go(+el.dataset.n); };
    });
    // 目录跟随当前篇：只调整侧栏滚动，不动正文滚动位置
    if (!q && state.toc) {
      var box = $('toc-list'), act = box.querySelector('.toc-item.active');
      if (act) {
        var r = act.getBoundingClientRect(), b = box.getBoundingClientRect();
        if (r.top < b.top + 8 || r.bottom > b.bottom - 8) {
          box.scrollTop += (r.top - b.top) - (box.clientHeight - r.height) / 2;
        }
      }
    }
    return list.length;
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
  function legacyModernNotes(a, v) {
    var cards = (a.notes || []).map(function (note) {
      return {title:(note.kind === 'correction' ? '今天的认识（更正）：' : '') + note.title,
        text:note.text, meta:note.year || '今天', quote:note.kind === 'correction' && note.quote,
        sourceGroups:[(note.sources || []).map(legacyModernSource)]};
    });
    function topical(note, name) {
      if (!note) return;
      cards.push({title:note.title, text:note.text, meta:[note.year, name].filter(Boolean).join(' · '),
        sourceGroups:note.source ? [[legacyModernSource(note.source)]] : []});
    }
    (a.progress || []).forEach(function (cid) {
      var concept = conceptMap[cid];
      if (concept) topical(concept.note, concept.name);
    });
    topical(C.subjects[(CAT[v] || {}).subject]);
    return cards;
  }
  function editorialModernNote(note) {
    var refs = note.sources.map(function (s) { return {title:s.label, href:s.url, role:s.role}; });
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
        ' 页 · ' + (l.c === '原书参见' ? '原书参见' : '关联「' + esc(l.c) + '」') + '</span></a>';
    }).join('');
    var html = rows ? '<section class="note-card related-reading" aria-labelledby="related-reading-heading">' +
      '<h2 id="related-reading-heading">延伸阅读 · 相关篇目</h2>' + rows + '</section>' : '';
    if (state.kids) {
      html += '<div class="kids-card"><b>一句话说清：</b>' + esc(a.summary) +
        (a.rare && a.rare.length ? '<br><b>难字提示：</b>' + a.rare.slice(0, 6).map(function (c) {
          return '<span class="rare">' + esc(c) + '</span>';
        }).join('') + '（打开拼音就能读出它们）' : '') + '</div>';
    }
    return html;
  }
  function illusOf(a) {
    var m = window.SWHY_ILLUS || {};
    return (m[state.v] || {})[a ? a.n : 0] || [];
  }
  function cleanCaption(s) {
    // Editable captions are authoritative; rendering must not filter their text.
    return String(s || '');
  }
  function bodyBlockHtml(a, txt, i, py, readerView) {
    var b = a.blocks && a.blocks[i], kind = b ? b.kind : 'paragraph';
    if (b && b.notice) {
      var warningPyOn = readerView && readerView.pronunciationOn;
      var original = b.asset ? '<img src="' + esc(assetPath(b.asset)) + '" alt="' + esc(txt) + '">' :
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
      return '<p class="body-structured-asset"><img aria-hidden="true" alt="" src="' + esc(assetPath(b.asset)) + '"><span class="sr-only">' + esc(txt) + '</span></p>';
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
    var pronunciation = readerView && bookmarkEnabled && window.SWHY_READER_PINYIN && (kind === 'paragraph' || kind === 'heading') ?
      window.SWHY_READER_PINYIN.render(txt, a.py && a.py[i], readerView.pronunciationOn, a.sourceId) : null;
    return '<' + tag + '>' + (pronunciation == null ? rich(txt, py) : pronunciation) + '</' + tag + '>';
  }
  function illusHtml(list) {
    if (!list.length) return '';
    return '<div class="illus-head"><span>本篇插图 · ' + list.length + ' 幅</span>' +
      '<span>按印刷页归集</span></div><div class="illus-grid">' +
      list.map(function (x) {
        var cap = cleanCaption(x.caption);
        return '<figure><img loading="lazy" src="' + esc(assetPath(x.src)) + '" alt="' + esc(cap || '插图') + '">' +
          '<figcaption>' + (cap ? '图注（识别）：' + esc(cap) + '<br>' : '') +
          '原页第 ' + x.page + ' 页</figcaption></figure>';
      }).join('') + '</div>';
  }
  function contentHtml(a) {
    if (!a || !a.paras || !a.paras.length)
      return '<p style="text-indent:0;color:#999">这一篇没有可用的文字。</p>';
    var pyOn = state.py || state.kids;
    var out = '', editorial = a.editorialModernNote;
    // Keep distinct article-wide safety guidance before the prose, without a second note section.
    // Contextual records already repeat the same warning at their affected blocks.
    if (editorial && editorial.placement !== 'progress' && editorial.warning &&
        !(a.blocks || []).some(function (b) { return b.notice === editorial.warning; })) {
      out += '<aside class="modern-note-safety article-safety-lead" role="note" aria-label="安全提示">' +
        '<strong>' + rich('安全提示 · 非原书内容', pyOn ? 'ān quán tí shì fēi yuán shū nèi róng' : null) +
        '</strong><p>' + rich(editorial.warning, pyOn ? editorial.warningPy : null) + '</p></aside>';
    }
    a.paras.forEach(function (txt, i) {
      out += bodyBlockHtml(a, txt, i, pyOn && a.py ? a.py[i] : null, {pronunciationOn:!!pyOn});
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
        if (M.builtIds.indexOf(v) >= 0) switchVol(v, 1, 1);
        else if (archiveLinks && CAT[v]) {
          window.open('export/' + volFile(v).split('/').pop().replace('.js', '') + '/index.html', '_blank', 'noopener');
          sel.value = state.v; toast('该册尚未电子化，已打开它的目录（可跳扫描原页）');
        } else { sel.value = state.v; }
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
    content.className = 'content' + (state.size === 2 ? ' size2' : '') + (state.kids ? ' kids' : '') + ((state.py || state.kids) ? ' pinyin' : '');
    content.innerHTML = contentHtml(a);
    // Do not let browser-native printing reuse a previous article's rendered page.
    var printArea = $('print-area');
    if (printArea) printArea.innerHTML = '';
    renderUnavailable(content);
    renderPilotRelated(a);
    refreshBookmarkSave();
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
    $('side-foot').textContent = (archiveLinks ? '文本由扫描件识别生成 · 可对照原页' : '只收录已校对篇目') +
      ' · 版本 ' + (M.stamp || '—');
    $('layout').className = 'layout' + (state.toc ? '' : ' no-toc');
    $('btn-pinyin').className = 'tool' + ((state.py || state.kids) ? ' on' : '');
    $('btn-notes').className = 'tool' + (state.notes ? ' primary' : '');
    $('btn-notes').setAttribute('aria-pressed', String(!!state.notes));
    $('btn-kids').className = 'tool' + (state.kids ? ' on' : '');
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

  /* Modern additions stay outside original article, index and print. */
  function ensureModernNotes() {
    if (modernNotesData) return Promise.resolve(modernNotesData);
    if (modernNotesLoading) return modernNotesLoading;
    var helper = window.SWHY_READER_MODERN_NOTES ? Promise.resolve() : loadScript('assets/reader-modern-notes.js');
    modernNotesLoading = Promise.all([helper, loadScript('data/modern-notes.js')]).then(function () {
      modernNotesData = window.SWHY_READER_MODERN_NOTES.read(window.SWHY_MODERN_NOTES, M.builtIds);
      return modernNotesData;
    }).catch(function (error) {
      modernNotesLoading = null;
      throw error;
    });
    return modernNotesLoading;
  }
  function sourceErratumCards(verified) {
    if (!verified || verified.verification.status !== 'verified' || !Array.isArray(verified.sourceErrata)) return [];
    var seen = new Set(), cards = [];
    verified.sourceErrata.forEach(function (row) {
      if (!row || typeof row.title !== 'string' || !row.title.trim() ||
          typeof row.text !== 'string' || !row.text.trim() ||
          !Number.isSafeInteger(row.printedPage) || row.printedPage < 1 ||
          !Number.isSafeInteger(row.pdfPage) || row.pdfPage < 1) return;
      var key = JSON.stringify([row.title.trim(), row.text.trim(), row.printedPage, row.pdfPage]);
      if (seen.has(key)) return;
      seen.add(key);
      cards.push({title:row.title, text:row.text, meta:'原书勘误 · 正文照录 · 原书第 ' +
        row.printedPage + ' 页（PDF 第 ' + row.pdfPage + ' 页）'});
    });
    return cards;
  }
  function renderModernNotes() {
    var box = $('modern-notes'), status = $('modern-notes-status');
    if (!box || !status) return;
    var verified = activeVerifiedArticle();
    var data = volCache[state.v];
    var a = bookmarkEnabled ? verified :
      (data && !bookmarkPendingNav && !routeMessage && !scanNotice ? currentArticle(data) : null);
    var cards = a ? legacyModernNotes(a, state.v) : [];
    if (a && a.editorialModernNote) cards.unshift(editorialModernNote(a.editorialModernNote));
    cards.push.apply(cards, sourceErratumCards(verified));
    var sourced = modernNotesData && verified ?
      window.SWHY_READER_MODERN_NOTES.notes(modernNotesData, verified) : [];
    sourced.forEach(function (note) {
      cards.push({title:note.title, text:note.text, meta:'助手编写',
        asOf:note.asOf, sourceGroups:[note.sources]});
    });
    box.hidden = !cards.length;
    box.innerHTML = cards.length ? '<h2 id="modern-notes-heading">现代补注 · 非原书内容</h2>' +
      cards.map(modernNoteCard).join('') : '';
    status.textContent = a && modernNotesError ? (cards.length ? '部分现代补注暂不可用。' : '现代补注暂不可用。') : '';
  }
  function bindModernNotes() {
    if (!modernNotesEnabled) return;
    ensureModernNotes().then(renderModernNotes).catch(function () {
      modernNotesError = true;
      renderModernNotes();
    });
  }

  function ensurePilot() {
    if (pilotData) return Promise.resolve(pilotData);
    if (pilotLoading) return pilotLoading;
    var helper = window.SWHY_READER_KNOWLEDGE ? Promise.resolve() : loadScript('assets/reader-knowledge.js');
    pilotLoading = Promise.all([helper, loadScript('data/knowledge-pilot.js')]).then(function () {
      var api = window.SWHY_READER_KNOWLEDGE;
      var model = api.read(window.SWHY_KNOWLEDGE_PILOT, M.builtIds);
      return Promise.all(model.volumes.map(function (v) {
        return getVol(v).then(function (data) { return [v, data]; });
      })).then(function (pairs) { return api.confirm(model, new Map(pairs)); });
    }).then(function (model) {
      pilotData = model;
      return model;
    }).catch(function (error) {
      pilotLoading = null;
      throw error;
    });
    return pilotLoading;
  }
  function pilotHref(article) {
    // Native anchors keep browser history and share only an exact verified identity.
    return articleHref(article.volume, article.id, null, null);
  }
  function renderPilotTopics() {
    if (!pilotEnabled || !pilotOpen) return;
    var query = $('pilot-query'), status = $('pilot-status'), box = $('pilot-topics');
    query.disabled = !pilotData;
    if (!pilotData) {
      $('pilot-provenance').textContent = '';
      status.textContent = pilotError ? '主题试验暂不可用。原书阅读不受影响。重新打开可重试。' : '正在核对试验导航…';
      box.innerHTML = '';
      return;
    }
    $('pilot-provenance').textContent = pilotData.provenance;
    var shown = window.SWHY_READER_KNOWLEDGE.topics(pilotData, query.value);
    status.textContent = shown.length ? '显示 ' + shown.length + ' 个主题' : '没有匹配的主题。';
    box.innerHTML = shown.map(function (topic) {
      var names = topic.aliases.length ? '<p class="pilot-aliases">别名：' + esc(topic.aliases.join('、')) + '</p>' : '';
      return '<section class="pilot-topic"><h3>' + esc(topic.label) + '</h3>' + names + '<ul>' +
        topic.articles.map(function (a) {
          return '<li><a class="pilot-topic-link" href="' + esc(pilotHref(a)) + '">' + esc(a.title) + '</a></li>';
        }).join('') + '</ul></section>';
    }).join('');
    Array.prototype.forEach.call(box.querySelectorAll('.pilot-topic-link'), function (link) {
      link.onclick = function (e) {
        // Do not hijack native hash navigation or modifier-clicks.
        if (window.innerWidth < 900 && e && !e.defaultPrevented && e.button === 0 &&
            !e.ctrlKey && !e.metaKey && !e.shiftKey && !e.altKey) {
          setToc(false);
          $('btn-toc').focus();
        }
      };
    });
  }
  function renderPilotRelated(a) {
    if (!pilotEnabled) return;
    var box = $('pilot-related');
    var rows = pilotOpen && pilotData && a && !routeMessage ?
      window.SWHY_READER_KNOWLEDGE.related(pilotData, a.sourceId) : [];
    box.hidden = !rows.length;
    box.innerHTML = rows.length ? '<h2 id="pilot-related-heading">编辑试验 · 非原书内容</h2>' +
      '<p class="pilot-provenance">' + esc(pilotData.provenance) + '</p><ul>' +
      rows.map(function (entry) {
        var kind = entry.type === 'same_topic_different_angle' ? '同主题，不同角度' : '由背景到延伸';
        return '<li><a class="pilot-related-link" href="' + esc(pilotHref(entry.article)) + '">' +
          esc(entry.article.title) + '</a><span class="pilot-relation-kind">' + kind +
          '</span><p>' + esc(entry.rationaleZh) + '</p></li>';
      }).join('') + '</ul>' : '';
  }
  function refreshPilotRelated() {
    var data = volCache[state.v];
    renderPilotRelated(data && currentArticle(data));
  }
  function bindPilot() {
    if (!pilotEnabled) return;
    var toggle = $('pilot-toggle'), panel = $('pilot-panel');
    $('pilot-shell').hidden = false;
    $('pilot-query').oninput = renderPilotTopics;
    toggle.onclick = function () {
      pilotOpen = !pilotOpen;
      toggle.setAttribute('aria-expanded', String(pilotOpen));
      panel.hidden = !pilotOpen;
      if (pilotOpen) {
        pilotError = false;
        renderPilotTopics();
        if (!pilotData) ensurePilot().then(function () {
          if (pilotOpen) { renderPilotTopics(); refreshPilotRelated(); }
        }).catch(function () {
          pilotError = true;
          if (pilotOpen) { renderPilotTopics(); refreshPilotRelated(); }
        });
      }
      refreshPilotRelated();
    };
  }


  /* Personal bookmarks: explicit local actions, no navigation recording. */
  var bookmarkOpen = false, bookmarkApi = null, bookmarkLoading = null, bookmarkStore = null;
  var bookmarkEligibleRoute = false, bookmarkPendingNav = false, bookmarkBusy = false;
  var bookmarkRows = new Map(), bookmarkPendingVerifications = new Map();
  var bookmarkMessage = '', bookmarkSaved = [];
  function bookmarkRawRouteInvalid(hash) {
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
  function bookmarkExactArticle(data, id) {
    var byId = data && data.historicalRoutes && data.historicalRoutes.byId;
    if (!byId || !Object.hasOwn(byId, id)) return null;
    var entry = byId[id], a = entry && Number.isSafeInteger(entry.n) && data.articles[entry.n - 1];
    return a && a.sourceId === id && a.verification && (a.verification.status === 'verified' || a.verification.status === 'editorial_excerpt' && a.editorialModernNote) ? a : null;
  }
  function bookmarkExactRoute(request, resolved, data) {
    if (!bookmarkEnabled || request.bookmarkInvalid || request.externalRoute || resolved.blocked) return false;
    var a = data.articles[resolved.n - 1];
    if (!a || bookmarkExactArticle(data, a.sourceId) !== a) return false;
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
    if (!bookmarkEnabled || !bookmarkEligibleRoute || bookmarkPendingNav || routeMessage || scanNotice) return null;
    var d = volCache[state.v], a = d && currentArticle(d);
    return a && bookmarkExactArticle(d, a.sourceId) === a ? a : null;
  }
  function refreshBookmarkSave() {
    if (!bookmarkEnabled) return;
    var button = $('bookmark-save');
    if (!button) return;
    var a = activeVerifiedArticle(), yes = !!(a && bookmarkSaved.indexOf(a.sourceId) >= 0);
    button.disabled = !a || bookmarkBusy;
    button.setAttribute('aria-pressed', String(yes));
    button.textContent = yes ? '已收藏' : '收藏本篇';
  }
  function ensureBookmarks() {
    if (bookmarkApi) return Promise.resolve(bookmarkApi);
    if (bookmarkLoading) return bookmarkLoading;
    var loaded = window.SWHY_BOOKMARKS ? Promise.resolve() : loadScript('assets/reader-bookmarks.js');
    bookmarkLoading = loaded.then(function () {
      var api = window.SWHY_BOOKMARKS;
      if (!api || !['read', 'parse', 'setSaved', 'importBookmarks', 'exportBookmarks'].every(function (k) {
        return typeof api[k] === 'function';
      })) throw new Error('invalid bookmarks helper');
      try { bookmarkStore = window.localStorage; } catch (_) { bookmarkStore = null; }
      bookmarkApi = api;
      var read = api.read(bookmarkStore);
      if (!read.available) useBookmarkMemory(read.ids);
      if (read.reason === 'invalid') bookmarkMessage = '既有书签记录格式无效，未覆盖该记录。';
      bookmarkSaved = read.ids;
      return resolveBookmarkIds(read.ids).then(function () { return api; });
    }).catch(function (error) {
      bookmarkApi = null; bookmarkLoading = null;
      throw error;
    });
    return bookmarkLoading;
  }
  var bookmarkMemory = false;
  function useBookmarkMemory(ids) {
    var snapshot = bookmarkApi.exportBookmarks(ids || []);
    bookmarkStore = {
      getItem: function () { return snapshot; },
      setItem: function (_, next) { snapshot = next; }
    };
    bookmarkMemory = true;
  }
  function resolveBookmarkIds(ids) {
    return Promise.all(ids.map(function (id) {
      if (bookmarkRows.has(id)) return id;
      var stem = id.split(':')[0], v = '《十万个为什么》' + stem;
      if (M.builtIds.indexOf(v) < 0) return null;
      if (!bookmarkPendingVerifications.has(v)) {
        bookmarkPendingVerifications.set(v, getVol(v).catch(function () { return null; }));
      }
      return bookmarkPendingVerifications.get(v).then(function (d) {
        if (!d) bookmarkPendingVerifications.delete(v);
        var a = bookmarkExactArticle(d, id);
        if (!a) return null;
        bookmarkRows.set(id, {id:id, v:v, title:a.title});
        return id;
      });
    })).then(function (checked) { return checked.filter(Boolean); });
  }
  function renderBookmarkList() {
    refreshBookmarkSave();
    if (!bookmarkEnabled) return;
    var list = $('bookmark-list');
    var saved = bookmarkSaved.filter(function (id) { return bookmarkRows.has(id); });
    var unavailable = bookmarkSaved.length - saved.length;
    var status = [
      bookmarkMessage,
      bookmarkMemory ? '浏览器无法保存书签，当前只在此标签页有效。请导出以保留。' : '',
      unavailable ? unavailable + ' 条书签在当前版本不可用，未显示。' : ''
    ].filter(Boolean).join(' ');
    $('bookmark-announcement').textContent = bookmarkOpen ? '' : status;
    if (!bookmarkOpen) return;
    $('bookmark-status').textContent = status;
    $('bookmark-export').disabled = bookmarkBusy || !saved.length;
    $('bookmark-import').disabled = bookmarkBusy || !bookmarkApi;
    list.innerHTML = saved.map(function (id) {
      var a = bookmarkRows.get(id);
      return '<li><a class="bookmark-link" href="' + esc(articleHref(a.v, a.id, null, null)) + '">' +
        esc(a.title) + '</a><button type="button" class="bookmark-remove" data-id="' + esc(a.id) +
        '" aria-label="移除书签：' + esc(a.title) + '"' + (bookmarkBusy ? ' disabled' : '') + '>移除</button></li>';
    }).join('');
    $('bookmark-empty').hidden = saved.length > 0 || bookmarkBusy;
    Array.prototype.forEach.call(list.querySelectorAll('.bookmark-link'), function (link) {
      link.onclick = function (event) {
        if (event.defaultPrevented || event.button !== 0 || event.metaKey ||
            event.ctrlKey || event.shiftKey || event.altKey) return;
        toggleBookmarkPanel(false);
      };
    });
    Array.prototype.forEach.call(list.querySelectorAll('.bookmark-remove'), function (button) {
      button.onclick = function () {
        var nextFocus = $('bookmark-toggle');
        bookmarkAction(function () {
          return changeBookmark(button.dataset.id, false);
        }).then(function () { if (bookmarkOpen) nextFocus.focus(); });
      };
    });
  }
  function bookmarkMutation(action) {
    var old = bookmarkApi.read(bookmarkStore), next = action();
    if (!next.available || next.reason === 'storage') {
      useBookmarkMemory(old.ids);
      next = action();
    }
    bookmarkSaved = next.ids;
    return next;
  }
  function changeBookmark(id, saved) {
    var a = activeVerifiedArticle();
    if (saved && (!a || a.sourceId !== id)) return;
    if (saved) bookmarkRows.set(id, {id:id, v:state.v, title:a.title});
    var result = bookmarkMutation(function () {
      return bookmarkApi.setSaved(bookmarkStore, id, saved, function (key) { return bookmarkRows.has(key); });
    });
    if (result.reason) {
      bookmarkMessage = result.reason === 'limit' ? '书签已满，请先移除一条。' : '未能更改书签。';
    } else bookmarkMessage = saved ? '已收藏本篇。' : '已移除书签。';
  }
  function bookmarkAction(action, waiting) {
    if (bookmarkBusy) return Promise.resolve();
    bookmarkBusy = true;
    bookmarkMessage = waiting || '';
    renderBookmarkList();
    return ensureBookmarks().then(action).catch(function () {
      bookmarkMessage = '暂时无法读取或更改书签。原书阅读不受影响。';
    }).finally(function () {
      bookmarkBusy = false;
      if (waiting && bookmarkMessage === waiting) bookmarkMessage = '';
      renderBookmarkList();
    });
  }
  function toggleBookmarkPanel(open) {
    bookmarkOpen = open;
    $('bookmark-panel').hidden = !open;
    var toggle = $('bookmark-toggle');
    toggle.setAttribute('aria-expanded', String(open));
    if (!open) { toggle.focus(); return; }
    $('main').scrollTop = 0;
    $('bookmark-heading').focus();
    if (bookmarkApi) {
      bookmarkAction(function () {
        var read = bookmarkApi.read(bookmarkStore);
        if (!read.available) useBookmarkMemory(bookmarkSaved);
        else bookmarkSaved = read.ids;
        if (read.reason === 'invalid') bookmarkMessage = '既有书签记录格式无效，未覆盖该记录。';
        return resolveBookmarkIds(bookmarkSaved);
      }, '正在读取书签…');
    } else {
      bookmarkAction(function () {}, '正在读取书签…');
    }
  }
  function bindBookmarks() {
    if (!bookmarkEnabled || !$('bookmark-save')) return;
    var save = $('bookmark-save'), toggle = $('bookmark-toggle');
    save.hidden = toggle.hidden = false;
    save.onclick = function () {
      var a = activeVerifiedArticle(), nav = navSerial;
      if (!a) return;
      var id = a.sourceId, alreadyShown = bookmarkSaved.indexOf(id) >= 0;
      bookmarkAction(function () {
        if (nav !== navSerial || activeVerifiedArticle() !== a) return;
        // A new tab has intentionally not touched storage. An initially unpressed
        // Save must be idempotent, never remove a saved article unseen by the user.
        changeBookmark(id, !alreadyShown);
        toast(bookmarkMessage + (bookmarkMemory ? ' 当前仅在此标签页有效。' : ''));
      });
    };
    toggle.onclick = function () { toggleBookmarkPanel(!bookmarkOpen); };
    $('bookmark-close').onclick = function () { toggleBookmarkPanel(false); };
    $('bookmark-panel').onkeydown = function (event) {
      if (event.key === 'Escape') { event.preventDefault(); toggleBookmarkPanel(false); }
    };
    $('bookmark-export').onclick = function () {
      if (bookmarkBusy || !bookmarkApi) return;
      try {
        var ids = bookmarkSaved.filter(function (id) { return bookmarkRows.has(id); });
        if (!ids.length) return;
        var url = URL.createObjectURL(new Blob([bookmarkApi.exportBookmarks(ids)], {type:'application/json'}));
        var link = document.createElement('a');
        link.href = url; link.download = '十万个为什么-书签.json';
        document.body.appendChild(link);
        try { link.click(); }
        finally { document.body.removeChild(link); setTimeout(function () { URL.revokeObjectURL(url); }, 1000); }
        bookmarkMessage = '已请求下载书签文件。';
      } catch (_) { bookmarkMessage = '无法下载书签文件。'; }
      renderBookmarkList();
    };
    $('bookmark-import').onchange = function () {
      var file = this.files && this.files[0];
      this.value = '';
      if (!file) return;
      bookmarkAction(function () {
        if (file.size > 32768 || typeof file.text !== 'function') {
          bookmarkMessage = '请选择不超过 32 KB 的书签 JSON 文件。';
          return;
        }
        return file.text().then(function (json) {
          var incoming;
          try { incoming = bookmarkApi.parse(json).ids; }
          catch (_) { bookmarkMessage = '书签文件无效。没有更改现有书签。'; return; }
          return resolveBookmarkIds(incoming).then(function () {
            var result = bookmarkMutation(function () {
              return bookmarkApi.importBookmarks(bookmarkStore, json, function (id) { return bookmarkRows.has(id); });
            });
            if (result.reason && result.reason !== 'limit') bookmarkMessage = '未能导入书签。';
            else bookmarkMessage = '导入 ' + result.added + ' 条；跳过 ' + result.skipped + ' 条重复、超限或不可用的书签。';
          });
        });
      });
    };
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
    bookmarkPendingNav = false; bookmarkEligibleRoute = exactDense;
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
  var matchLabels = {author:'作者', caption:'图注', formula:'公式', table:'表格', body:'原文', context:'标题＋原文'};
  function usableSearchRow(row) {
    if (!Array.isArray(row) || typeof row[0] !== 'string' || !Number.isSafeInteger(row[1]) ||
        row[1] <= 0 || typeof row[2] !== 'string' || !row[2].trim()) return false;
    var built = M.builtIds.indexOf(row[0]) >= 0;
    if (archiveLinks) return built || !!pdfUrl(row[0], row[1]);
    // Never use position-only/title-only archive data from a verified shell.
    var hit = routes.fromHit(row);
    return built && row.length === 7 && typeof row[3] === 'string' && hit.id &&
      row[0] === '《十万个为什么》' + hit.id.split(':')[0] &&
      Number.isSafeInteger(row[4]) && row[4] > 0 && Number.isSafeInteger(row[6]) && row[6] > 0;
  }
  function ensureSearch() {
    if (searchData) return Promise.resolve(searchData);
    if (loadingSearch) return loadingSearch;
    var version = M.searchFieldsVersion;
    if (version != null && version !== 1) return Promise.reject(new Error('unsupported search index'));
    var companion = version === 1 ? loadScript('data/search-fields.js') : Promise.resolve(null);
    loadingSearch = Promise.all([loadScript('data/search.js'), companion]).then(function () {
      var raw = window.SWHY_SEARCH, fields = version === 1 ? window.SWHY_SEARCH_FIELDS : null;
      if (!Array.isArray(raw) || (version === 1 && (!fields || typeof fields !== 'object' || Array.isArray(fields)))) {
        throw new Error('incomplete reader search data');
      }
      var rows = raw.filter(usableSearchRow);
      if (!archiveLinks) {
        var expected = M.verification && (M.verification.renderedArticles ?? M.verification.verifiedArticles);
        if (rows.length !== raw.length || new Set(rows.map(function (r) { return r[5]; })).size !== rows.length ||
            (Number.isSafeInteger(expected) && expected !== rows.length)) {
          throw new Error('verified search scope mismatch');
        }
      }
      searchData = readerSearch.prepare(rows, fields);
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
    if (!data) return;
    var list = $('toc-list'), count = $('toc-count'), view = searchView;
    if (!view.q) {
      paintedSearch = null;
      renderToc(data, '');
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
      var local = renderToc(data, view.q);
      count.textContent = '本册 ' + local + ' 条';
      list.insertAdjacentHTML('afterbegin', '<div class="global-head" role="status">检索数据暂不可用。下方仅显示本册匹配的题目。</div>');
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
    list.innerHTML = '<div class="global-head" role="status">全部册 · ' +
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
          ((M.contextNoteArticleIds || []).includes(hit.id) ? ' · 有现代安全补注' : '') +
          (label ? ' <span class="match-kind">· ' + label + '</span>' : '') + '</span>' +
          (label ? '<span class="snip">' + snippetHtml(h.match) + '</span>' : '') + '</a>';
      }).join('') || '<div class="global-head">没有找到相关内容</div>');
    Array.prototype.forEach.call(list.querySelectorAll('.global-item'), function (el) {
      el.onclick = function (event) {
        if (!followClick(event)) return;
        var hit = routes.fromHit(hits[+el.dataset.hit].row);
        switchVol(hit.v, hit.p, hit.n == null ? undefined : hit.n, hit.id, hit);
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
      if (revision === searchRevision) finish('ready', readerSearch.search(indexed, parsed, 18));
    }).catch(function () { finish('error'); });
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
  function printArticle() {
    if (routeMessage) { toast('请先选择一篇已收录的文章'); return; }
    var d = volCache[state.v], a = currentArticle(d);
    if (!a) { toast('当前页没有可打印的篇目'); return; }
    var html = '<div class="meta">十万个为什么 · 《' + esc(volName(state.v)) + '》 · 第 ' + a.n +
      ' 篇 · 印刷页 ' + a.page + ((a.last || a.page) > a.page ? '—' + a.last : '') + ' · 电子版整理</div>' +
      '<h1>' + esc(a.title) + '</h1>' +
      '<h2>正文</h2>';
    a.paras.forEach(function (txt, i) {
      var py = (state.py || state.kids) && a.py ? a.py[i] : null;
      html += bodyBlockHtml(a, txt, i, historicalPrintPinyin(a, i, txt, py));
    });
    if (a.author) html += '<p style="text-align:right;text-indent:0">（' + esc(a.author) + '）</p>';
    var imgs = illusOf(a);
    if (imgs.length) {
      html += '<h2>本篇插图</h2>' + imgs.map(function (x) {
        var cap = cleanCaption(x.caption);
        return '<div class="pfig"><img src="' + esc(assetPath(x.src)) + '"><div>' +
          (cap ? '图注（识别）：' + esc(cap) + ' · ' : '') + '原页第 ' + x.page + ' 页</div></div>';
      }).join('');
    }
    html += '<h2>当代科学进展</h2>' + (a.notes || []).map(function (x) {
        return '<div class="pi">' + esc(x.year || '') + ' ' + esc(x.title) + '：' + esc(x.text) +
          '（来源：' + (x.sources || []).map(esc).join('；') + '）</div>';
      }).join('') + (a.progress || []).map(function (cid) {
        var c = conceptMap[cid]; return c ? '<div class="pi">' + esc(c.note.year) + ' ' +
          esc(c.note.title) + '：' + esc(c.note.text) + '（来源：' + esc(c.note.source) + '）</div>' : '';
      }).join('');
    var related = readerLinks(a);
    if (related.length) {
      html += '<h2>延伸阅读 · 相关篇目</h2><div class="pi">' + related.map(function (l) {
        return '《' + esc(volName(l.v)) + '》第 ' + l.p + ' 页 ' + esc(l.t) +
          (l.c === '原书参见' ? '（原书参见）' : '（关联「' + esc(l.c) + '」）');
      }).join('；') + '</div>';
    }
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
    bindPilot();
    bindBookmarks();
    bindModernNotes();
    var exportIndex = $('export-index');
    if (archiveLinks && exportIndex) {
      exportIndex.href = 'export/index.html';
      exportIndex.hidden = false;
    }

    $('btn-prev').onclick = $('btn-prev2').onclick = function () { go(state.n - 1, true); };
    $('btn-next').onclick = $('btn-next2').onclick = function () { go(state.n + 1); };
    $('page-no').onchange = function () { go(+this.value); };
    $('page-no').onkeydown = function (e) { if (e.key === 'Enter') { go(+this.value); this.blur(); } };
    $('btn-toc').onclick = function () { setToc(!state.toc); };
    $('btn-pinyin').onclick = function () { state.py = state.py ? 0 : 1; writeHash(); render(); };
    $('btn-notes').onclick = function () { state.notes = state.notes ? 0 : 1; writeHash(); render(); };
    $('btn-kids').onclick = function () {
      state.kids = state.kids ? 0 : 1; if (state.kids) state.notes = 1;
      writeHash(); render();
      toast(state.kids ? '已切换到少儿版：自动标注拼音、放大字号、给出一句话说清' : '已退出少儿版');
    };
    Array.prototype.forEach.call(document.querySelectorAll('.size-btn'), function (b) {
      b.onclick = function () { state.size = +b.dataset.size; writeHash(); render(); };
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
    function scheduleSearch(now) {
      clearTimeout(timer);
      var revision = ++searchRevision, q = input.value.trim();
      var parsed = q && readerSearch.query(q);
      if (q === searchView.q && searchView.state === 'ready') return;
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
      if (e.key !== 'Escape') return;
      clearTimeout(timer); ++searchRevision;
      searchView = {q:'', state:'idle'};
      input.value = ''; renderSidebar(volCache[state.v]); input.blur();
    };
    document.addEventListener('keydown', function (e) {
      if ($('app').hidden || /INPUT|TEXTAREA/.test(document.activeElement.tagName) ||
          (bookmarkOpen && $('bookmark-panel').contains(document.activeElement))) return;
      if (e.key === '/') { e.preventDefault(); $('search').focus(); $('search').select(); }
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
  }
  function fallbackCopy(text) {
    var t = document.createElement('textarea'); t.value = text; document.body.appendChild(t);
    t.select(); try { document.execCommand('copy'); toast('链接已复制，可分享本页'); }
    catch (e) { toast('链接：' + text); } document.body.removeChild(t);
  }

  function renderShelf() {
    var list = $('shelf-books');
    if (list.firstChild) return;
    $('shelf-count').textContent = M.builtIds.length + ' 册';
    list.innerHTML = M.builtIds.map(function (v) {
      var cat = CAT[v], slug = assetPath(v.replace('《十万个为什么》', ''));
      return '<li><a class="shelf-book" href="' + esc(articleHref(v)) + '">' +
        '<span class="shelf-book-cover"><img src="assets/covers/' + esc(slug) + '.jpg" alt="" loading="lazy"></span>' +
        '<span class="shelf-book-name">' + esc(volName(v)) + '</span>' +
        '<span class="shelf-book-count">' + cat.entries.length + ' 篇</span></a></li>';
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
      if (focus && changedView) $('shelf-title').focus({preventScroll:true});
      return;
    }
    shelf.hidden = true;
    app.hidden = false;
    var request = readHash();
    request.first = /^#v=[^&]+$/.test(hash);
    navigate(request).then(function (d) {
      if (!d) return;
      if (focus && changedView) $('article-title').focus({preventScroll:true});
      checkUpdate();
    }).catch(function (e) {
      if (!app.hidden) $('content').innerHTML = '<p>数据加载失败：' + esc(e.message) + '</p>';
    });
  }

  function startReader() {
    if (window.innerWidth < 900) state.toc = 0;
    $('shelf-browse').onclick = function () {
      var heading = $('shelf-heading');
      heading.focus({preventScroll:true});
      heading.scrollIntoView({
        behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth'
      });
    };
    $('return-to-shelf').onclick = function (event) {
      if (!followClick(event)) return;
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
