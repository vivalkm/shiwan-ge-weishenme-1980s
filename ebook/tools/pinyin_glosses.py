"""Pinned article-level pronunciations preserved from the original scans."""
import re


HAN_RUN = re.compile(r'[\u4e00-\u9fff]+')

# Weather I :086, p001, PDF 177 / printed 162: 霿〔mèng〕淞.
# The standalone gloss stays in the review record, not the reading text.
# Plant I :001, p004, PDF 17 / printed 2: 萎蔫〔wěi niān〕.
PROSE_GLOSSES = {
    # Plant I :055, original printed glosses, PDF 133–135.
    '植物_1:055': (('芫荽', ('yán', 'sui')), ('甙', ('gān',)), ('羟', ('qiǎng',)), ('氰', ('qíng',)), ('莨菪', ('làng', 'dàng'))),
    # Plant I :099, PDF 242 / printed 227: 东莨菪〔làng dàng〕碱.
    '植物_1:099': (('莨菪', ('làng', 'dàng')),),
    # Medicine II :111 PDF 197–198 / printed 183–184: 嗌〔ài〕, 骶〔dí〕.
    '医学_2:111': (('嗌', ('ài',)), ('尾骶', ('wěi', 'dí'))),
    # Medicine II :023, p001, PDF 48 / printed 34: 耵聍〔díng níng〕.
    '医学_2:023': (('耵聍', ('díng', 'níng')),),
    '气象_1:086': (('霿淞', ('mèng', 'sōng')),),
    '植物_1:001': (('萎蔫', ('wěi', 'niān')),),
    # Plant I :141 p003, PDF 175 / printed 160: 收敛〔liàn〕.
    '植物_1:141': (('收敛', ('shōu', 'liàn')),),
    # Plant II :079 p005, PDF 169 / printed 154: 栟〔bīng〕柑.
    '植物_2:079': (('栟柑', ('bīng', 'gān')),),
    # Animal I :011 p001, PDF 37 / printed 23: 嘬〔zuō〕食.
    '动物_1:011': (('嘬食', ('zuō', 'shí')),),
}


def syllables(text, pinyin, tone_style, article_id=None):
    # Earth Science I :125, p001, PDF 139 / printed 126. The inline scan
    # gloss divides the Han run, so join this one phrase for pronunciation only.
    if article_id == '地学_1:125':
        text = text.replace('浩浩汤〔shāng〕汤', '浩浩汤汤')
    readings = []
    overrides = PROSE_GLOSSES.get(article_id, ())
    for run in HAN_RUN.findall(text):
        tokens = [item[0] for item in pinyin(run, style=tone_style, heteronym=False)]
        for word, replacement in overrides:
            start = run.find(word)
            while start != -1:
                if len(tokens) != len(run) or len(word) != len(replacement):
                    raise ValueError(f'{article_id}: printed-gloss pinyin alignment failed')
                tokens[start:start + len(word)] = replacement
                start = run.find(word, start + len(word))
        readings.extend(tokens)
    return ' '.join(readings)
