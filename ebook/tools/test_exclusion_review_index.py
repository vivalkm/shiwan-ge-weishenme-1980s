import unittest

from build_exclusion_review_index import PREFIX, archive_titles, sha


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


if __name__ == '__main__':
    unittest.main()
