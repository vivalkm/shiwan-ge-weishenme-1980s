"""Exercise both pinyin publishers without building an edition."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import build_verified_reader as V
import export_html as E
import source_build as S


class PrintedGlossPinyinTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        vendor = str(Path(__file__).resolve().parents[1] / '.work' / 'vendor')
        if vendor not in sys.path:
            sys.path.insert(0, vendor)
        from pypinyin import Style, pinyin
        cls.converter = staticmethod(pinyin)
        cls.tone_style = Style

    def both(self, text, article_id=None):
        with patch.multiple(V, Style=self.tone_style, pinyin=self.converter, create=True):
            plain = S.syllables(text, article_id)
            self.assertEqual(V.pinyins(text, article_id), plain)
            self.assertEqual(len(S.CJK.findall(text)), len(plain.split()))
            return plain

    def test_pinned_weather_reading_and_default_isolation(self):
        text = '树稼、霿淞、雾淞。'
        self.assertEqual(self.both(text, '气象_1:086'), 'shù jià mèng sōng wù sōng')
        for other in (None, '气象_1:087'):
            self.assertEqual(self.both(text, other), 'shù jià méng sōng wù sōng')
        self.assertEqual(self.both('霿、淞。', '气象_1:086'), 'méng sōng')
        self.assertEqual(self.both('翳，祛病。'), 'yì qū bìng')

    def test_each_han_gets_one_ruby_and_body_stays_plain(self):
        text = '霿淞、霿淞。'
        pinyin = self.both(text, '气象_1:086')
        html = E.rich(text, pinyin)
        self.assertEqual(html.count('<ruby>'), 4)
        self.assertEqual(html.count('<ruby>霿<rt>mèng</rt></ruby>'), 2)
        self.assertNotIn('〔', html)
        self.assertEqual(E.rich(text, ''), text)

    def test_pinned_plant_reading_does_not_change_other_articles(self):
        text = '萎蔫、萎蔫。'
        pinyin = self.both(text, '植物_1:001')
        self.assertEqual(pinyin, 'wěi niān wěi niān')
        self.assertEqual(self.both(text, '植物_1:002'), 'wēi niān wēi niān')
        html = E.rich(text, pinyin)
        self.assertEqual(html.count('<ruby>萎<rt>wěi</rt></ruby>'), 2)
        self.assertEqual(E.rich(text, ''), text)

    def test_historical_word_variant_is_article_scoped(self):
        text = '收敛。'
        self.assertEqual(self.both(text, '植物_1:141'), 'shōu liàn')
        self.assertEqual(self.both(text, '植物_1:142'), 'shōu liǎn')
        self.assertEqual(E.rich(text, ''), text)

    def test_printed_plant_name_is_article_scoped(self):
        self.assertEqual(self.both('栟柑。', '植物_2:079'), 'bīng gān')
        self.assertEqual(self.both('栟柑。', '植物_2:080'), 'bēn gān')

    def test_printed_animal_gloss_is_article_scoped(self):
        self.assertEqual(self.both('嘬食。', '动物_1:011'), 'zuō shí')
        self.assertEqual(self.both('嘬食。', '动物_1:012'), 'chuài shí')

    def test_inline_gloss_stays_in_text_and_does_not_split_reading(self):
        text = '浩浩汤〔shāng〕汤，喝汤。'
        pinyin = self.both(text, '地学_1:125')
        self.assertEqual(pinyin, 'hào hào shāng shāng hē tāng')
        self.assertEqual(self.both(text, '地学_1:124'), self.both(text))
        self.assertEqual(E.rich(text, ''), text)
        html = E.rich(text, pinyin)
        self.assertEqual(html.count('<ruby>汤<rt>shāng</rt></ruby>'), 2)
        self.assertIn('〔shāng〕', html)


if __name__ == '__main__':
    unittest.main()
