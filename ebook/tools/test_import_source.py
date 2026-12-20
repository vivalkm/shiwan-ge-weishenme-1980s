"""Safety and fidelity checks for the one-time migration (standard library)."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import import_source as I


class ImportTests(unittest.TestCase):
    def test_round_trip_preserves_unknown_fields_and_optional_absence(self):
        original = {'n': 1, 'title': '×，原文', 'paras': ['a  b', '另段\n末尾'],
                    'page': 1, 'links': [], 'unknown': {'nested': [True, None]}}
        volume = {'meta': {'pdf': 'original.pdf'}, 'offset': 14}
        source = I.article_source(original, volume, {'published_path': 'old.js'}, 'a' * 64, 'test')
        self.assertEqual(I.reconstruct(source), original)
        self.assertEqual(source['verification']['status'], 'unverified')
        self.assertTrue(all(b['pdf_pages'] is None for b in source['blocks']))
        I.validate(source, I.read_json(I.SCHEMA))
        source['blocks'][0]['pdf_pages'] = [True]
        with self.assertRaises(ValueError):
            I.validate(source, I.read_json(I.SCHEMA))

    def test_resume_accepts_partial_import_and_rejects_edited_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            expected = {'one.json': {'text': 'original'}, 'two.json': {'text': 'second'}}
            (root / 'one.json').write_text('{"text":"original"}', encoding='utf-8')
            self.assertEqual(len(I.check_existing(root, expected, False)), 1)
            with self.assertRaisesRegex(ValueError, 'Incomplete'):
                I.check_existing(root, expected, True)
            (root / 'one.json').write_text('{"text":"edited"}', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'refusing to overwrite'):
                I.check_existing(root, expected, False)
            self.assertFalse((root / 'two.json').exists())

    def test_exclusive_atomic_save_retains_existing_content(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(I, 'APP', root):
                path = root / 'source' / 'one.json'
                I.save_exclusive(path, {'text': 'original'})
                with self.assertRaises(FileExistsError):
                    I.save_exclusive(path, {'text': 'replacement'})
                self.assertEqual(I.read_json(path), {'text': 'original'})
                self.assertEqual(list((root / '.work').rglob('*.json')), [])

    def test_baseline_rejects_changed_frozen_input(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / 'original.json'
            path.write_text('original', encoding='utf-8')
            saved = {'files': [{'path': 'original.json', 'bytes': path.stat().st_size,
                                'sha256': I.B.digest_file(path)}]}
            with patch.object(I, 'ROOT', root), patch.object(I, 'APP', root / 'app'), patch.object(I.B, 'inputs', return_value=[path]):
                I.check_baseline(saved)
                path.write_text('modified', encoding='utf-8')
                with self.assertRaisesRegex(ValueError, 'Frozen input changed'):
                    I.check_baseline(saved)


if __name__ == '__main__':
    unittest.main()
