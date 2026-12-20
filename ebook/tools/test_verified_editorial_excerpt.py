"""The science excerpt gate admits only sealed excerpts for held identities."""
import copy
import hashlib
import json
import sqlite3
import unittest
from unittest.mock import patch

from verified_editorial_excerpt import PREFIX, SCIENCE_EXCERPTS, validate_science_excerpt


class ScienceExcerptTests(unittest.TestCase):
    def setUp(self):
        self.aid = '测试_1:001'
        self.vid = '测试_1'
        self.entry = {
            'articleId': self.aid,
            'pdfPages': [82, 83],
            'printedPages': [68, 69],
            'pdfSha256': 'c' * 64,
            'blocks': [{'pdfPage': 82, 'kind': 'original', 'text': 'Synthetic excerpt text'}],
        }
        crop_dir = PREFIX + 'review/evidence/pilot/'
        self.images = {
            crop_dir + 'synthetic-heading.png': b'\x89PNG\r\n\x1a\nsynthetic heading',
            crop_dir + 'synthetic-body.png': b'\x89PNG\r\n\x1a\nsynthetic body',
        }
        canonical = json.dumps(self.entry, ensure_ascii=False, sort_keys=True,
                               separators=(',', ':')).encode('utf-8')
        profile = {
            'entry_sha256': hashlib.sha256(canonical).hexdigest(),
            'crops': {path[len(crop_dir):]: hashlib.sha256(image).hexdigest()
                      for path, image in self.images.items()},
        }
        patcher = patch.dict(SCIENCE_EXCERPTS, {self.aid: profile}, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.read = []

        class Evidence:
            def read(evidence, path):
                self.read.append(path)
                return self.images[path]

        self.evidence = Evidence()
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.executescript("""
            CREATE TABLE identity(id,eligible);
            CREATE TABLE volume(id,pdf_sha256);
            CREATE TABLE scan_folio(volume_id,pdf_page,candidate_printed,observed_printed);
            CREATE TABLE scan_identity(volume_id,pdf_page,article_id);
        """)
        self.db.execute("INSERT INTO identity VALUES (?,0)", (self.aid,))
        self.db.execute("INSERT INTO volume VALUES (?,?)", (self.vid, self.entry['pdfSha256']))
        self.db.executemany("INSERT INTO scan_folio VALUES (?,?,?,?)",
                            [(self.vid, 82, 68, None), (self.vid, 83, 69, 69)])
        self.db.executemany("INSERT INTO scan_identity VALUES (?,?,?)",
                            [(self.vid, page, self.aid) for page in self.entry['pdfPages']])

    def test_exact_excerpt_reads_only_its_scan_crops(self):
        self.assertEqual(validate_science_excerpt(self.evidence, self.db, self.entry), self.aid)
        self.assertEqual(self.read, list(self.images))

    def test_unreviewed_block_change_is_rejected(self):
        changed = copy.deepcopy(self.entry)
        changed['blocks'][0]['text'] += '未经复核'
        with self.assertRaisesRegex(ValueError, 'Reviewed science excerpt changed'):
            validate_science_excerpt(self.evidence, self.db, changed)
        self.assertEqual(self.read, [])

    def test_excerpt_may_not_shadow_a_full_article(self):
        self.db.execute("UPDATE identity SET eligible=1")
        with self.assertRaisesRegex(ValueError, 'must not replace'):
            validate_science_excerpt(self.evidence, self.db, self.entry)
        self.assertEqual(self.read, [])

    def test_changed_scan_crop_is_rejected(self):
        self.images[next(iter(self.images))] += b'changed'
        with self.assertRaisesRegex(ValueError, 'scan crop missing or changed'):
            validate_science_excerpt(self.evidence, self.db, self.entry)
