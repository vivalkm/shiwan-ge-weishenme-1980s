"""Evidence integrity, stale-review detection and interruption-safe coverage tests."""
import copy
import json
import tempfile
import unittest
from pathlib import Path

import baseline as B
import review as R
from import_source import validate


class WholePageTests(unittest.TestCase):
    def test_missing_shared_article_cannot_complete_page(self):
        page = {'inclusion': 'included', 'mapping_status': 'verified',
                'candidate_article_ids': ['V:003', 'V:004']}
        observed = {'observed_article_ids': ['V:003', 'V:004']}
        states = {'V:003': 'verified', 'V:004': 'unverified'}
        self.assertFalse(R.complete_page(page, observed, states))
        page['candidate_article_ids'].pop()
        self.assertFalse(R.complete_page(page, observed, states))
        self.assertFalse(R.complete_page(page, None, states))
        page['candidate_article_ids'].append('V:004')
        states['V:004'] = 'verified'
        self.assertFalse(R.complete_page(page, observed, states, open_finding=True))
        self.assertTrue(R.complete_page(page, observed, states))


class InferredFolioTests(unittest.TestCase):
    def test_folio_requires_immediate_visible_anchors_and_never_counts_as_observed(self):
        def anchor(n, printed):
            return {'pdf_page': n, 'mapping_status': 'verified', 'inclusion': 'included',
                    'classification': 'body', 'observed_printed_page': printed,
                    'candidate_printed_page': printed, 'mapping_record_ids': [f'mapping-{n}']}
        left, right = anchor(77, 63), anchor(79, 65)
        page = {'pdf_page': 78, 'mapping_status': 'inferred', 'candidate_printed_page': 64,
                'observed_printed_page': None, 'mapping_record_ids': [], 'inclusion': 'included',
                'classification': 'body', 'candidate_article_ids': ['V:001'],
                'inference': {'printed_page': 64, 'anchors': [77, 79], 'note': 'Single page gap'}}
        self.assertTrue(R.valid_inferred_mapping(page, {77: left, 79: right}))
        self.assertFalse(R.complete_page(page, {'observed_article_ids': ['V:001']}, {'V:001': 'verified'}))
        for bad in (
            {77: left},
            {77: left, 79: dict(right, mapping_status='inferred')},
            {77: left, 79: dict(right, observed_printed_page=66)},
            {77: left, 79: dict(right, mapping_record_ids=[])},
        ):
            self.assertFalse(R.valid_inferred_mapping(page, bad))
        self.assertFalse(R.valid_inferred_mapping(dict(page, observed_printed_page=64), {77: left, 79: right}))
        self.assertFalse(R.valid_inferred_mapping(dict(page, candidate_printed_page=65), {77: left, 79: right}))
        self.assertFalse(R.valid_inferred_mapping(dict(page, observed_printed_page=33), {77: left, 79: right}))
        conflict = dict(page, observed_printed_page=33, mapping_record_ids=['mapping-conflict'])
        self.assertTrue(R.valid_inferred_mapping(conflict, {77: left, 79: right}))
        conflict['observed_printed_page'] = 64
        self.assertFalse(R.valid_inferred_mapping(conflict, {77: left, 79: right}))


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.app = self.root / 'ebook'
        self.pdf = self.root / 'original.pdf'
        # File hashing is exercised here; actual PDF parsing is covered by the
        # real 3,820-page inventory, not by this synthetic unit-test document.
        self.pdf.write_bytes(b'PDF test identity')
        sha = B.digest_file(self.pdf)
        self.article = {
            'id': 'V:001', 'volume_id': 'V', 'legacy_n': 1, 'title': 'Title', 'author': '',
            'blocks': [{'id': 'p001', 'kind': 'paragraph', 'text': '原文', 'pdf_pages': None}],
            'source': {'pdf_path': 'original.pdf', 'pdf_sha256': sha, 'printed_start': 1,
                       'printed_last': 1, 'legacy_end_exclusive': 2, 'pdf_offset': 0,
                       'mapping_status': 'unverified'},
            'verification': {'status': 'verified', 'record_ids': ['article-V-001']},
        }
        self.write('source/articles/V/001.json', self.article)
        self.write('source/volumes/V.json', {'id': 'V', 'pdf_path': 'original.pdf',
                   'pdf_sha256': sha, 'article_ids': ['V:001']})
        self.write('source/context/illus.json', {'《十万个为什么》V': {'1': []}})
        image = self.app / 'review/evidence/page.png'
        image.parent.mkdir(parents=True)
        image.write_bytes(b'test-only rendered evidence')
        self.mapping = {
            'schema_version': 1, 'id': 'mapping-V', 'kind': 'page_mapping', 'volume_id': 'V',
            'pdf_sha256': sha, 'reviewer': 'unit-test', 'reviewed_at': '2026-12-15T00:00:00+00:00',
            'method': 'test fixture; no real review claimed',
            'observations': [{'pdf_page': 1, 'printed_page': 1, 'classification': 'body',
                              'inclusion': 'included', 'note': 'Test fixture only'}],
            'images': [{'path': 'review/evidence/page.png', 'sha256': B.digest_file(image), 'pdf_pages': [1]}],
        }
        self.write('review/records/mapping-V.json', self.mapping)
        self.coverage = {
            'schema_version': 1, 'volume_id': 'V', 'pdf_path': 'original.pdf',
            'pdf_sha256': sha, 'pdf_page_count': 1,
            'source_extent_sha256': R.extent_hash({'V:001': self.article}),
            'pages': [{'pdf_page': 1, 'inclusion': 'included', 'classification': 'body',
                       'candidate_article_ids': ['V:001'],
                       'inclusion_basis': 'visual_mapping_observation',
                       'candidate_printed_page': 1, 'observed_printed_page': 1,
                       'mapping_status': 'verified', 'mapping_record_ids': ['mapping-V'],
                       'transcription_status': 'unreviewed'}],
        }
        self.write('review/coverage/V.json', self.coverage)
        self.record = {
            'schema_version': 1, 'id': 'article-V-001', 'kind': 'article_transcription',
            'article_id': 'V:001', 'volume_id': 'V', 'pdf_sha256': sha,
            'content_sha256': R.content_hash(self.article, []), 'result': 'verified',
            'reviewer': 'unit-test', 'reviewed_at': '2026-12-15T00:00:00+00:00',
            'method': 'test fixture; no real review claimed', 'pdf_pages': [1],
            'checks': {k: True for k in R.CHECKS}, 'changes': [], 'unresolved': [],
            'evidence': [{'pdf_page': 1, 'view': 'full_page', 'note': 'Test fixture only'}], 'images': [],
        }
        self.write('review/records/article-V-001.json', self.record)

    def write(self, relative, value):
        path = self.app / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value, ensure_ascii=False), encoding='utf-8')

    def state(self, article=None, figures=None):
        return R.effective_state(article or self.article, figures or [], R.load_index(self.app))['status']

    def test_verified_record_then_text_title_and_caption_invalidation(self):
        self.assertEqual(self.state(), 'verified')
        for target in ('title', 'text'):
            changed = copy.deepcopy(self.article)
            if target == 'title':
                changed['title'] += 'new'
            else:
                changed['blocks'][0]['text'] += '改字'
            self.assertEqual(self.state(changed), 'needs_review')
        self.assertEqual(self.state(figures=[{'caption': 'new caption'}]), 'needs_review')
        unchanged_text = copy.deepcopy(self.article)
        unchanged_text['legacy_generated'] = {'py': ['arbitrary derived metadata']}
        self.assertEqual(self.state(unchanged_text), 'verified')

    def test_evidence_image_tampering_is_rejected(self):
        (self.app / 'review/evidence/page.png').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'evidence image'):
            R.load_index(self.app)

    def test_restored_png_evidence_checks_current_bytes_and_page(self):
        rel = 'assets/restored/V/figure.png'
        asset = self.app / rel
        asset.parent.mkdir(parents=True)
        fixture = b'\x89PNG\r\n\x1a\n' + b'fixture-only original crop'
        asset.write_bytes(fixture)
        self.record['images'] = [{'path': rel, 'sha256': B.digest_file(asset), 'pdf_pages': [1]}]
        record_path = 'review/records/article-V-001.json'
        self.write(record_path, self.record)
        R.load_index(self.app)

        asset.write_bytes(fixture + b'tampered')
        with self.assertRaisesRegex(ValueError, 'missing/changed durable evidence image'):
            R.load_index(self.app)
        asset.unlink()
        with self.assertRaisesRegex(ValueError, 'missing/changed durable evidence image'):
            R.load_index(self.app)

        asset.write_bytes(fixture)
        self.record['images'][0]['pdf_pages'] = [2]
        self.write(record_path, self.record)
        with self.assertRaisesRegex(ValueError, 'image pages outside review scope'):
            R.load_index(self.app)

        asset.write_bytes(b'not a PNG, even with a matching hash')
        self.record['images'][0].update(pdf_pages=[1], sha256=B.digest_file(asset))
        self.write(record_path, self.record)
        with self.assertRaisesRegex(ValueError, 'restored evidence image is not a PNG'):
            R.load_index(self.app)

    def test_restored_evidence_rejects_disallowed_paths_and_mapping_use(self):
        for path in ('assets/restored/V/../figure.png', 'assets/illus/V/figure.png',
                     'assets/restored/V/figure.svg', 'assets/restored/V\\figure.png'):
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, 'unsupported review evidence'):
                R.review_image_path(self.app, self.record, {'path': path, 'pdf_pages': [1]})
        with self.assertRaisesRegex(ValueError, 'unsupported review evidence'):
            R.review_image_path(self.app, self.mapping,
                                {'path': 'assets/restored/V/figure.png', 'pdf_pages': [1]})

    def test_changed_original_pdf_is_rejected(self):
        self.pdf.write_bytes(b'different PDF')
        with self.assertRaisesRegex(ValueError, 'original PDF'):
            R.load_index(self.app)

    def test_mapping_check_alone_does_not_verify_transcription(self):
        self.article['verification']['record_ids'] = ['mapping-V']
        self.assertEqual(self.state(), 'needs_review')

    def test_missing_checks_unresolved_or_draft_do_not_count(self):
        for key in ('checks', 'unresolved', 'result'):
            record = copy.deepcopy(self.record)
            if key == 'checks':
                record['checks']['body'] = False
            elif key == 'unresolved':
                record['unresolved'] = ['Ambiguous number']
            else:
                record['result'] = 'draft'
            self.write('review/records/article-V-001.json', record)
            self.assertEqual(self.state(), 'needs_review')

    def test_coverage_holes_and_unsupported_claims_fail(self):
        self.coverage['pages'] = []
        self.write('review/coverage/V.json', self.coverage)
        with self.assertRaisesRegex(ValueError, 'missing/duplicate'):
            R.load_index(self.app)

    def test_integer_is_not_boolean_and_timezone_is_required(self):
        record = copy.deepcopy(self.record)
        record['checks']['body'] = 1
        with self.assertRaises(ValueError):
            validate(record, R.read_json(R.SCHEMA))
        record = copy.deepcopy(self.record)
        record['reviewed_at'] = '2026-12-15T00:00:00'
        self.write('review/records/article-V-001.json', record)
        with self.assertRaisesRegex(ValueError, 'timezone'):
            R.load_index(self.app)

    def test_changed_page_extents_require_explicit_refresh(self):
        article = copy.deepcopy(self.article)
        article['source']['printed_last'] = 2
        self.write('source/articles/V/001.json', article)
        with self.assertRaisesRegex(ValueError, 'extents changed'):
            R.load_index(self.app)

    def test_refresh_retains_observations_and_exposes_exceptions(self):
        changed = copy.deepcopy(self.coverage)
        changed['pages'][0]['candidate_printed_page'] = 2
        changed['source_extent_sha256'] = 'changed'
        merged = R.reconcile_coverage(self.coverage, changed)
        self.assertEqual(merged['pages'][0]['mapping_record_ids'], ['mapping-V'])
        self.assertEqual(merged['pages'][0]['observed_printed_page'], 1)
        self.assertEqual(merged['pages'][0]['mapping_status'], 'needs_review')
        self.assertEqual(merged['offset_status'], 'needs_review')
        self.assertEqual(len(merged['exceptions']), 1)

    def test_open_findings_prevent_verified_claim(self):
        self.write('review/findings/F.json', {
            'id': 'F', 'status': 'open', 'volume_id': 'V', 'pdf_sha256': self.record['pdf_sha256'],
            'pdf_pages': [1], 'summary': 'Missing passage', 'next_action': 'Compare scan',
            'evidence_record_ids': ['mapping-V'], 'related_article_ids': ['V:001'],
        })
        self.assertEqual(self.state(), 'needs_review')

    def test_draft_never_changes_the_source_or_marks_it_verified(self):
        path = self.app / 'source/articles/V/001.json'
        before = path.read_bytes()
        record = R.draft('V:001', self.app)
        self.assertEqual(record['result'], 'draft')
        self.assertFalse(any(record['checks'].values()))
        self.assertEqual(before, path.read_bytes())


if __name__ == '__main__':
    unittest.main()
