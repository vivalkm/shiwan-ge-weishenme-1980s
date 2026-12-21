import unittest

from html import unescape
from urllib.parse import parse_qs, urlparse

from build_exclusion_review_index import PREFIX, archive_titles, owner_archive_link, sha


class ArchiveTitleTests(unittest.TestCase):
    aid = '卷_1:001'
    old = '旧题名'
    new = '新题名'
    record = PREFIX + 'review/records/example.json'
    proof = 'review/evidence/pilot/example-title.png'
    crop = b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR' + (300).to_bytes(4,'big') + (80).to_bytes(4,'big')

    def setUp(self):
        self.objects = {
            self.record: {
                'kind': 'article_transcription',
                'id': 'example',
                'volume_id': '卷_1',
                'article_id': self.aid,
                'pdf_pages': [11,12],
                'changes': [{'target': 'title', 'before': self.old, 'after': self.new}],
                'images': [{'path': self.proof, 'sha256': sha(self.crop), 'pdf_pages': [11]}],
            },
            PREFIX + self.proof: self.crop,
        }
        self.reads = []

    def read(self, path):
        self.reads.append(path)
        return self.objects[path]

    json = read

    def names(self, prefix):
        return sorted(path for path in self.objects if path.startswith(prefix))

    def corrections(self):
        return archive_titles(self, {self.aid:self.old})

    def test_uses_bound_heading_and_reads_no_held_body(self):
        self.assertEqual(self.corrections(), {self.aid:self.new})
        self.assertEqual(self.reads, [self.record, PREFIX + self.proof])

    def test_missing_proof_and_unrelated_article_keep_legacy(self):
        self.assertEqual(archive_titles(self, {'卷_1:002':self.old}), {})
        del self.objects[PREFIX + self.proof]
        self.assertEqual(self.corrections(), {})
        self.assertEqual(self.reads, [self.record, self.record])

    def test_wrong_digest_or_legacy_title_keeps_legacy(self):
        self.objects[self.record]['images'][0]['sha256'] = sha(self.crop + b'changed')
        self.assertEqual(self.corrections(), {})
        self.assertEqual(archive_titles(self, {self.aid:'其他题名'}), {})

    def test_adjacent_heading_is_not_evidence(self):
        self.objects[self.record]['images'][0]['path'] = 'review/evidence/pilot/example-next-heading.png'
        self.objects[PREFIX + 'review/evidence/pilot/example-next-heading.png'] = self.crop
        self.assertEqual(self.corrections(), {})
        self.assertEqual(self.reads, [self.record])

    def test_conflicting_titles_keep_legacy(self):
        second = self.objects[self.record].copy()
        second.update(id='conflict', changes=[{'target':'title','before':self.old,'after':'冲突题名'}])
        self.objects[PREFIX + 'review/records/conflict.json'] = second
        self.assertEqual(self.corrections(), {})


class OwnerArchiveLinkTests(unittest.TestCase):
    archived = '医学_2:070'
    target = '医学_1:105'

    def setUp(self):
        self.data = {
            'meta': {'id': '《十万个为什么》医学_1'},
            'historicalRoutes': {'byId': {self.target: {'n': 1}}},
            'articles': [{'sourceId': self.target, 'verification': {'status': 'verified'}}],
        }

    def load_volume(self, volume):
        self.assertEqual(volume, '医学_1')
        return self.data

    def test_links_only_to_verified_alternative(self):
        link = owner_archive_link(self.archived, {self.target}, self.load_volume)
        url = unescape(link.split('"')[1])
        self.assertEqual(urlparse(url).path, 'index.html')
        self.assertEqual(parse_qs(urlparse(url).fragment), {
            'v': [self.data['meta']['id']], 'id': [self.target],
        })
        self.assertTrue(link.endswith('>阅读上册版</a>'))

    def test_normal_unresolved_entries_get_no_link(self):
        self.assertIsNone(owner_archive_link('医学_2:090', set(), self.load_volume))

    def test_invalid_target_cannot_get_link(self):
        with self.assertRaisesRegex(ValueError, 'not fully verified'):
            owner_archive_link(self.archived, set(), self.load_volume)
        self.data['articles'][0]['verification']['status'] = 'editorial_excerpt'
        with self.assertRaisesRegex(ValueError, 'Missing normal route'):
            owner_archive_link(self.archived, {self.target}, self.load_volume)


if __name__ == '__main__':
    unittest.main()
