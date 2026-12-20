"""Integration checks: edit a disposable source copy; publish without OCR."""
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

import baseline as B
import export_html as E
import source_build as S
import body_blocks
from source_checks import ArticleHTML


class SourceBuildTests(unittest.TestCase):
    def test_structured_blocks_escape_and_round_trip(self):
        blocks = [
            {'kind': 'heading', 'text': 'Heading < & >'},
            {'kind': 'equation', 'text': 'x < y & z\n  + 1'},
            {'kind': 'table', 'text': 'A  B\n1  2'},
            {'kind': 'equation', 'text': 'scan < & >', 'asset': 'assets/a&b.png'},
        ]
        article = {'blocks': blocks, 'py': [''] * len(blocks)}
        html = body_blocks.render(article, lambda text, py: E.esc(text), '../')
        self.assertIn('<pre class="body-structured">x &lt; y &amp; z\n  + 1</pre>', html)
        self.assertIn('src="../assets/a&amp;b.png"', html)
        parser = ArticleHTML()
        parser.feed('<div class="body">' + html + '</div>')
        self.assertEqual(parser.bodies, [[b['text'] for b in blocks]])

    def test_edit_publish_repeat_and_reject_invalid_source(self):
        original_hashes = {p: B.digest_file(p) for p in (S.APP / 'source').rglob('*.json')}
        cache = S.APP / '.work'
        cache.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='source-build-test-', dir=cache) as folder:
            root = Path(folder)
            app = root / 'ebook'
            shutil.copytree(S.APP / 'source', app / 'source')
            if (S.APP / 'review').exists():
                shutil.copytree(S.APP / 'review', app / 'review', copy_function=os.link)
            shutil.copytree(S.APP / 'assets', app / 'assets', copy_function=os.link)
            (app / 'tools').mkdir()
            for name in ('pipeline.json', 'import_source.py', 'export_html.py', 'body_blocks.py'):
                shutil.copy2(S.APP / 'tools' / name, app / 'tools' / name)
            shutil.copy2(S.APP / 'requirements-publish.txt', app / 'requirements-publish.txt')
            for pdf in S.APP.parent.glob('*.pdf'):
                (root / pdf.name).hardlink_to(pdf)
            path = app / 'source/articles/mathematics_1/001.json'
            article = json.loads(path.read_text(encoding='utf-8'))
            article['title'] = '校验：×、÷ & < >？'
            article['blocks'][0]['text'] = '校验钓自沫 2 < 3 & 4。'
            path.write_text(json.dumps(article, ensure_ascii=False, indent=2), encoding='utf-8')
            # Legacy data, corrections and OCR cache are deliberately absent.
            before = {p: B.digest_file(p) for p in (app / 'source').rglob('*.json')}
            outputs = S.run('build', app=app)
            physics = outputs['vols/物理_1.js'][1]
            self.assertEqual(physics['articles'][0]['sourceId'], '物理_1:121')
            self.assertEqual(physics['pageMap'][1:4], [0, 0, 0])
            self.assertEqual(physics['pageMap'][4], 1)
            generated = B.load_js(app / 'data/vols/mathematics_1.js')['articles'][0]
            self.assertEqual(generated['title'], article['title'])
            self.assertEqual(generated['paras'][0], '校验钓自沫 2 < 3 & 4。')
            self.assertEqual(len(S.CJK.findall(generated['paras'][0])), len(generated['py'][0].split()))
            self.assertIn('校验钓自沫 2 < 3 & 4。', ''.join(row[3] for row in outputs['search.js'][1]))
            volume = outputs['vols/数学_1.js'][1]
            stem = volume['meta']['id']
            concepts = outputs['concepts.js'][1]
            figures = {'1': [{'caption': '图 1: x=2 & y<3', 'page': 1, 'src': 'assets/illus/test.jpg'}]}
            html = E.page(generated, outputs['catalog.js'][1][stem], concepts['concepts'], concepts['subjects'], figures, len(volume['articles']), 'test', '')
            parser = ArticleHTML()
            parser.feed(html)
            self.assertEqual(parser.titles, [article['title']])
            self.assertEqual(parser.bodies, [generated['paras']])
            self.assertIn(E.esc('图 1: x=2 & y<3'), html)
            S.run('check', app=app)
            output_hashes = {p: B.digest_file(p) for p in (app / 'data').rglob('*.js')}
            S.run('build', app=app)
            self.assertEqual(output_hashes, {p: B.digest_file(p) for p in (app / 'data').rglob('*.js')})
            self.assertEqual(before, {p: B.digest_file(p) for p in (app / 'source').rglob('*.json')})
            asset_block = next(b for b in article['blocks'] if b.get('asset'))
            original_asset_hash = asset_block['asset_sha256']
            asset_block['asset_sha256'] = '0' * 64
            path.write_text(json.dumps(article, ensure_ascii=False), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'structured asset changed'):
                S.run('build', app=app)
            self.assertEqual(output_hashes, {p: B.digest_file(p) for p in (app / 'data').rglob('*.js')})
            asset_block['asset_sha256'] = original_asset_hash
            article['verification'] = {'status': 'verified', 'record_ids': ['mapping-数学_1-initial']}
            path.write_text(json.dumps(article, ensure_ascii=False, indent=2), encoding='utf-8')
            claimed_source = path.read_bytes()
            reviewed_outputs = S.run('build', app=app)
            self.assertEqual(reviewed_outputs['vols/数学_1.js'][1]['articles'][0]['verification']['status'], 'needs_review')
            self.assertEqual(reviewed_outputs['manifest.js'][1]['verification']['verifiedArticles'], outputs['manifest.js'][1]['verification']['verifiedArticles'])
            self.assertEqual(path.read_bytes(), claimed_source)
            output_hashes = {p: B.digest_file(p) for p in (app / 'data').rglob('*.js')}
            article['blocks'][0]['kind'] = 'equation'
            article['blocks'][0]['format'] = 'latex'
            path.write_text(json.dumps(article, ensure_ascii=False), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'unsupported block format'):
                S.run('build', app=app)
            self.assertEqual(output_hashes, {p: B.digest_file(p) for p in (app / 'data').rglob('*.js')})
            article['blocks'][0]['kind'] = 'paragraph'
            article['blocks'][0].pop('format')
            article['blocks'][0]['text'] += '改字'
            path.write_text(json.dumps(article, ensure_ascii=False), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'stale'):
                S.run('check', app=app)
        self.assertEqual(original_hashes, {p: B.digest_file(p) for p in (S.APP / 'source').rglob('*.json')})


if __name__ == '__main__':
    unittest.main()
