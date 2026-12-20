"""The reviewed science excerpt is admitted without touching its archived body."""
import copy
import json
import sqlite3
import unittest
from pathlib import Path

from verified_editorial_excerpt import PREFIX, validate_science_excerpt
from repo_paths import physical


class ScienceExcerptTests(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).resolve().parents[2]
        registry = json.loads((root / physical(PREFIX + 'knowledge/editorial-excerpts.json')).read_bytes())
        self.entry = next(e for e in registry['entries'] if e['articleId'] == '物理_2:046')
        self.read = []

        class Evidence:
            def read(evidence, path):
                self.read.append(path)
                return (root / physical(path)).read_bytes()

        self.evidence = Evidence()
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.executescript("""
            CREATE TABLE identity(id,eligible);
            CREATE TABLE volume(id,pdf_sha256);
            CREATE TABLE scan_folio(volume_id,pdf_page,candidate_printed,observed_printed);
            CREATE TABLE scan_identity(volume_id,pdf_page,article_id);
        """)
        self.db.execute("INSERT INTO identity VALUES ('物理_2:046',0)")
        self.db.execute("INSERT INTO volume VALUES ('物理_2',?)", (self.entry['pdfSha256'],))
        self.db.executescript("""
            INSERT INTO scan_folio VALUES ('物理_2',82,68,NULL),('物理_2',83,69,69);
            INSERT INTO scan_identity VALUES ('物理_2',82,'物理_2:046'),('物理_2',83,'物理_2:046');
        """)

    def test_exact_excerpt_reads_only_its_scan_crops_and_illustration(self):
        self.assertEqual(validate_science_excerpt(self.evidence, self.db, self.entry), '物理_2:046')
        self.assertEqual(len(self.read), 7)
        self.assertEqual(sum('/review/evidence/' in p for p in self.read), 6)
        self.assertTrue(self.read[-1].endswith('046-basin-refraction.png'))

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
