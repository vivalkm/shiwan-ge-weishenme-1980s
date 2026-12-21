(function (root, create) {
  const api = create();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.SWHY_READER_PINYIN = api;
})(typeof window === 'object' ? window : globalThis, function () {
  'use strict';

  // A finite standard Mandarin inventory rejects incidental accented Latin words.
  const SYLLABLES = new Set((
    'a ai an ang ao ba bai ban bang bao bei ben beng bi bian biao bie bin bing bo bu ' +
    'ca cai can cang cao ce cen ceng cha chai chan chang chao che chen cheng chi chong chou chu chua chuai chuan chuang chui chun chuo ' +
    'ci cong cou cu cuan cui cun cuo da dai dan dang dao de dei den deng di dia dian diao die ding diu dong dou du duan dui dun duo ' +
    'e ê ei en eng er fa fan fang fei fen feng fo fou fu ga gai gan gang gao ge gei gen geng gong gou gu gua guai guan guang gui gun guo ' +
    'ha hai han hang hao he hei hen heng hm hng hong hou hu hua huai huan huang hui hun huo ' +
    'ji jia jian jiang jiao jie jin jing jiong jiu ju juan jue jun ka kai kan kang kao ke ken keng kong kou ku kua kuai kuan kuang kui kun kuo ' +
    'la lai lan lang lao le lei leng li lia lian liang liao lie lin ling liu lo long lou lu luan lun luo lü lüe ' +
    'm ma mai man mang mao me mei men meng mi mian miao mie min ming miu mo mou mu ' +
    'n na nai nan nang nao ne nei nen neng ng ni nian niang niao nie nin ning niu nong nou nu nuan nun nuo nü nüe ' +
    'o ou pa pai pan pang pao pei pen peng pi pian piao pie pin ping po pou pu ' +
    'qi qia qian qiang qiao qie qin qing qiong qiu qu quan que qun ran rang rao re ren reng ri rong rou ru rua ruan rui run ruo ' +
    'sa sai san sang sao se sen seng sha shai shan shang shao she shei shen sheng shi shou shu shua shuai shuan shuang shui shun shuo ' +
    'si song sou su suan sui sun suo ta tai tan tang tao te teng ti tian tiao tie ting tong tou tu tuan tui tun tuo ' +
    'wa wai wan wang wei wen weng wo wu xi xia xian xiang xiao xie xin xing xiong xiu xu xuan xue xun ' +
    'ya yan yang yao ye yi yin ying yo yong you yu yuan yue yun ' +
    'za zai zan zang zao ze zei zen zeng zha zhai zhan zhang zhao zhe zhei zhen zheng zhi zhong zhou zhu zhua zhuai zhuan zhuang zhui zhun zhuo ' +
    'zi zong zou zu zuan zui zun zuo'
  ).split(' '));
  // Exact reader-only anchors for independently checked two-character glosses.
  // No inference from joined or spaced Latin punctuation elsewhere in the book.
  const COMPOUNDS = new Map([
    ['动物_1:007', ['玛瑙', 'mǎnǎo', ['mǎ','nǎo']]],
    ['动物_1:012', ['蛞蝓', 'kuòyú', ['kuò','yú']]],
    ['动物_1:024', ['蜥蜴', 'xīyì', ['xī','yì']]],
    ['动物_1:038', ['螽蟖', 'zhōngsī', ['zhōng','sī']]],
    ['动物_2:033', ['胫跗', 'jìngfū', ['jìng','fū']]],
    ['动物_2:041', ['鹭鸶', 'lùsī', ['lù','sī']]],
    ['化学_2:111', ['嘌呤', 'piāo lǐng', ['piāo','lǐng']]],
    ['医学_1:001', ['胼胝', 'pián zhī', ['pián','zhī']]],
    ['地学_1:021', ['淳祐', 'chún yòu', ['chún','yòu']]],
    ['植物_1:001', ['萎蔫', 'wěi niān', ['wěi','niān']]],
    ['植物_1:009', ['茼蒿', 'tóng hāo', ['tóng','hāo']]],
    ['植物_1:036', ['吲哚', 'yǐn duǒ', ['yǐn','duǒ']]],
    ['植物_1:103', ['桫椤', 'suō luó', ['suō','luó']]]
  ]);
  // Fullwidth parentheses/squares are otherwise ordinary punctuation. Only
  // these exact, independently confirmed article/phrase anchors participate.
  const DELIMITED = new Map([
    ['数学_1:105', ['棰','chuí','（','）']],
    ['植物_2:131', ['桃蝽','chūn','（','）']],
    ['植物_1:118', ['银装素裹','guǒ','［','］']]
  ]);
  // A different generated base is not proof of an OCR error or of the
  // immediately preceding glyph's intended reading. These audited
  // ambiguities stay literal instead of being interpreted as ruby.
  const AMBIGUOUS = new Map([
    ['动物_1:006', ['蛇','zhà']],
    ['化学_2:074', ['柏','jiù']]
  ]);
  // Suppress only the conflicting generated slot at each confirmed phrase.
  // The source's inline gloss and punctuation are always kept.
  const LITERAL_WITHOUT_CONFLICT = new Map([
    ['数学_1:056', ['“盈朒（róu）”', 2, 'nǜ']], // PDF 154, printed 140
    ['动物_1:006', ['葡蛇〔zhà〕”', 1, 'shé']] // PDF 30, printed 16
  ]);
  const BASIC_HAN = /^[\u4e00-\u9fff]$/;
  const HAN = /^(?:\p{Unified_Ideograph}|〇)$/u;
  const TONE = /[\u0300\u0301\u0304\u030c]/g;
  const VOWEL = /[aeiouüê]/;
  function base(value) { return value.normalize('NFD').replace(TONE, '').normalize('NFC'); }
  function markedSyllable(value) {
    const nfd = value.normalize('NFD');
    const tones = Array.from(nfd.matchAll(TONE));
    if (tones.length !== 1) return false;
    const plain = base(nfd);
    if (!SYLLABLES.has(plain)) return false;
    const beforeTone = nfd.slice(0, tones[0].index).normalize('NFC');
    let mark = plain.indexOf('a');
    if (mark < 0) mark = plain.search(/[eê]/);
    if (mark < 0) mark = plain.indexOf('ou');
    if (mark < 0) {
      for (let i = plain.length - 1; i >= 0; i--) {
        if (VOWEL.test(plain[i])) { mark = i; break; }
      }
    }
    if (mark < 0) mark = plain.search(/[mn]/);
    return mark >= 0 && beforeTone === plain.slice(0, mark + 1);
  }
  function printedGlosses(points, articleId, generated) {
    const skip = new Map(), readings = new Map(), compound = COMPOUNDS.get(articleId), delimited = DELIMITED.get(articleId), ambiguous = AMBIGUOUS.get(articleId);
    let slot = 0;
    const generatedAt = points.map(ch => BASIC_HAN.test(ch) ? (generated?.[slot++] || '') : '');

    let start = -1, depth = 0;
    for (let i = 0; i < points.length; i++) {
      const ch = points[i];
      if (delimited && ch === delimited[2] && !depth) {
        const phrase = Array.from(delimited[0]), pronunciation = Array.from(delimited[1]);
        const after = i + pronunciation.length + 1;
        if (i >= phrase.length && points[after] === delimited[3] &&
            points.slice(i - phrase.length, i).join('') === delimited[0] &&
            points.slice(i + 1, after).join('') === delimited[1] &&
            base(generatedAt[i - 1]) === base(delimited[1])) {
          readings.set(i - 1, delimited[1]);
          skip.set(i, after);
          i = after;
        }
      } else if (ch === '〔') {
        if (!depth) start = i;
        depth++;
      } else if (ch === '〕' && depth && !--depth) {
        // Animal II :088, p004 (PDF 156 / printed 142): the two rare
        // characters have no generated slots, and the gloss follows the quote.
        if (articleId === '动物_2:088' && start >= 4 && i - start === 6 &&
            points.slice(start - 4, start).join('') === '“𫘝𫘨”' &&
            points.slice(start + 1, i).join('') === 'juétí' && points[i + 1] !== '〔') {
          readings.set(start - 3, 'jué');
          readings.set(start - 2, 'tí');
          skip.set(start, i);
          continue;
        }
        // Only an unambiguous single syllable on the immediately preceding Han.
        // Alternatives, nested/doubled brackets, joined multi-syllable tokens,
        // unmarked words, and labels never get removed or reassigned.
        if (start < 1 || !HAN.test(points[start - 1]) || points[i + 1] === '〔' || i - start > 14) continue;
        const raw = points.slice(start + 1, i).join(''), reading = raw.trim();
        if (ambiguous && points[start - 1] === ambiguous[0] && reading.normalize('NFC') === ambiguous[1]) continue;
        if (markedSyllable(reading)) {
          readings.set(start - 1, reading);
          skip.set(start, i);
        } else if (compound && start >= 2 && !readings.has(start - 2) &&
            points.slice(start - 2, start).join('') === compound[0] && raw === compound[1] &&
            compound[2].every((part, n) => base(part) === base(generatedAt[start - 2 + n]))) {
          compound[2].forEach((part, n) => readings.set(start - 2 + n, part));
          skip.set(start, i);
        }
      }
    }
    return {skip, readings};
  }
  function esc(s) {
    return String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[c]);
  }

  const OPEN_PUNCTUATION = /^[（【〔《〈「『［〖｛“‘(\[{<]$/;
  const CLOSE_PUNCTUATION = /^[、，。！？；：％）】〕》〉」』］〗｝”’.,!?;:%)\]}>·‧・\/／…—]$/;
  const INLINE_SPACE = /^[ \t\u00a0\u3000]$/;

  function rubyHtml(points, annotations) {
    let out = '';
    for (let i = 0; i < points.length;) {
      const start = i;
      while (i < points.length &&
             (OPEN_PUNCTUATION.test(points[i]) || (i > start && INLINE_SPACE.test(points[i])))) i++;
      const reading = annotations[i];
      if (reading == null) {
        out += esc(points.slice(start, ++i).join(''));
        continue;
      }
      const ruby = '<ruby>' + esc(points[i]) + '<rt>' + esc(reading) + '</rt></ruby>';
      let end = i + 1;
      for (let next = end; next < points.length; next++) {
        if (CLOSE_PUNCTUATION.test(points[next])) end = next + 1;
        else if (!INLINE_SPACE.test(points[next])) break;
      }
      const before = points.slice(start, i).join(''), after = points.slice(i + 1, end).join('');
      // Keep punctuation and its neighbour together without adding characters to the text.
      out += (before || after ? '<span class="ruby-unit">' + esc(before) + ruby + esc(after) + '</span>' : ruby) + '<wbr>';
      i = end;
    }
    return out;
  }

  function annotate(points, generated, skip, readings, suppressedAt, conflicting) {
    const visible = [], annotations = [];
    let slot = 0;
    for (let i = 0; i < points.length; i++) {
      if (skip?.has(i)) { i = skip.get(i); continue; }
      const ch = points[i], index = BASIC_HAN.test(ch) ? slot++ : -1;
      const reading = readings?.get(i);
      const suppress = i === suppressedAt && generated?.[index] === conflicting;
      visible.push(ch);
      annotations.push(!suppress && (reading != null || (generated && index >= 0)) ?
        reading ?? (generated[index] || '') : null);
    }
    return rubyHtml(visible, annotations);
  }

  function format(text, py) {
    return py ? annotate(Array.from(text), py.split(' ')) : esc(text);
  }

  // Null leaves paragraphs without an original gloss to the ordinary formatter.
  function render(text, py, show, articleId) {
    if (typeof text !== 'string') return null;
    const literal = LITERAL_WITHOUT_CONFLICT.get(articleId);
    const at = literal ? text.indexOf(literal[0]) : -1;
    const suppressedAt = at >= 0 && at === text.lastIndexOf(literal[0]) ?
      Array.from(text.slice(0, at)).length + literal[1] : -1;
    if (suppressedAt < 0 &&
        !text.includes('〔') && !text.includes(DELIMITED.get(articleId)?.[2] || '〔')) return null;
    const points = Array.from(text);
    // The generator only emits slots for U+4E00–U+9FFF. Treat supplementary
    // Han as a whole code point without shifting the next generated slot.
    const generated = typeof py === 'string' && py ? py.split(' ') : null;
    const {skip, readings} = printedGlosses(points, articleId, generated);
    if (!skip.size && suppressedAt < 0) return null;
    return annotate(points, show ? generated : null, skip, show ? readings : null, suppressedAt, literal?.[2]);
  }
  return Object.freeze({render, format});
});
