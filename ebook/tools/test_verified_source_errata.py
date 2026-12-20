"""Focused tests for scan-backed, explicitly pinned source errata."""
import copy
import json
import sqlite3
import unittest

from verified_reader_scope import article_path, sha
from verified_source_errata import REGISTRY, note_digest, read_source_errata


AID = '数学_1:071'
BODY_SHA = 'a' * 64
NOTE = {'kind': 'source_note', 'status': 'approved', 'title': '原书分数说明',
        'text': '把 1/3 称为无理数是不准确的。正文照录。',
        'sources': ['原书第 191 页（PDF 第 205 页）']}
PROFILE = {'articleId': AID, 'blockId': 'p006', 'printedPage': 191, 'pdfPage': 205,
           'contentSha256': BODY_SHA, 'noteSha256': note_digest(NOTE)}


def encoded(value):
    return json.dumps(value, ensure_ascii=False).encode('utf-8')


class FrozenFixture:
    def __init__(self, values):
        self.objects = values
        self.reads = []

    def read(self, path):
        self.reads.append(path)
        return self.objects[path]


def fixture(profile=None, note=None, additional=()):
    profile = copy.deepcopy(PROFILE if profile is None else profile)
    note = copy.deepcopy(NOTE if note is None else note)
    article = encoded({'id': AID, 'publication': {'notes': [note, *additional]}})
    frozen = FrozenFixture({REGISTRY: encoded({'schemaVersion': 1, 'profiles': [profile]}),
                            article_path(AID): article})
    db = sqlite3.connect(':memory:')
    db.row_factory = sqlite3.Row
    db.executescript('''
        CREATE TABLE article(id,source_sha256,reviewed_content_sha256,start_page,last_page,eligible);
        CREATE TABLE identity(id,volume_id,eligible);
        CREATE TABLE volume(id,pdf_offset);
        CREATE TABLE block(article_id,id,kind,pdf_pages_json);
        CREATE TABLE scan_folio(volume_id,pdf_page,candidate_printed,observed_printed,mapping_status,inclusion);
        CREATE TABLE article_evidence(article_id,pdf_pages_json);
    ''')
    db.execute('INSERT INTO article VALUES(?,?,?,?,?,?)', (AID, sha(article), BODY_SHA, 190, 195, 1))
    db.execute('INSERT INTO identity VALUES(?,?,?)', (AID, '数学_1', 1))
    db.execute('INSERT INTO volume VALUES(?,?)', ('数学_1',14))
    db.execute('INSERT INTO block VALUES(?,?,?,?)', (AID, 'p006', 'paragraph', '[205]'))
    db.execute('INSERT INTO scan_folio VALUES(?,?,?,?,?,?)', ('数学_1',205,191,191,'verified','included'))
    db.execute('INSERT INTO article_evidence VALUES(?,?)', (AID, '[204,205,206]'))
    return frozen, db


class SourceErrataTest(unittest.TestCase):
    def setup_fixture(self, **kw):
        frozen, db = fixture(**kw)
        self.addCleanup(db.close)
        return frozen, db

    def test_absent_registry_leaves_older_commit_unchanged(self):
        frozen = FrozenFixture({})
        self.assertEqual(read_source_errata(frozen, None), ({}, None))
        self.assertEqual(frozen.reads, [])

    def test_exact_match_is_projected_without_legacy_notes_or_urls(self):
        extra = {'kind': 'correction', 'title': '<img src=unsafe>', 'status': 'approved',
                 'text': '不应输出', 'sources': ['file://private']}
        other = {**NOTE, 'text': '并未列入白名单的同页说明'}
        frozen, db = self.setup_fixture(additional=(extra,other))
        out, meta = read_source_errata(frozen, db)
        self.assertEqual(out, {AID:[{'title':NOTE['title'], 'text':NOTE['text'],
                                     'printedPage':191, 'pdfPage':205}]})
        self.assertEqual(meta, {'schema_version':1, 'registry_sha256':sha(frozen.objects[REGISTRY]), 'notes':1})
        self.assertEqual(frozen.reads, [REGISTRY, article_path(AID)])

    def test_held_and_stale_rows_are_refused_before_any_article_read(self):
        for mutation in ('DELETE FROM article', 'UPDATE identity SET eligible=0',
                         "UPDATE article SET reviewed_content_sha256='other'"):
            with self.subTest(mutation=mutation):
                frozen, db = self.setup_fixture()
                db.execute(mutation)
                with self.assertRaisesRegex(ValueError, 'held, absent or stale'):
                    read_source_errata(frozen, db)
                self.assertEqual(frozen.reads,[REGISTRY])

    def test_source_note_overlap_is_refused_before_article_read(self):
        frozen, db = self.setup_fixture()
        with self.assertRaisesRegex(ValueError, 'duplicate a sourced'):
            read_source_errata(frozen, db, {'notes':[{'articleId':AID}]})
        self.assertEqual(frozen.reads,[REGISTRY])

    def test_block_folio_and_evidence_must_agree(self):
        for mutation, detail in (
            ('UPDATE volume SET pdf_offset=13','outside the original span'),
            ("UPDATE block SET pdf_pages_json='[204]'",'block/page anchor'),
            ("UPDATE block SET kind='illustration'",'block/page anchor'),
            ('UPDATE scan_folio SET observed_printed=NULL','direct verified scan mapping'),
            ("UPDATE scan_folio SET mapping_status='inferred'",'direct verified scan mapping'),
            ('DELETE FROM article_evidence','current scan-review evidence'),
        ):
            with self.subTest(mutation=mutation):
                frozen, db = self.setup_fixture()
                db.execute(mutation)
                with self.assertRaisesRegex(ValueError, detail):
                    read_source_errata(frozen, db)
                self.assertEqual(frozen.reads,[REGISTRY])

    def test_wrong_article_blob_is_refused(self):
        frozen, db = self.setup_fixture()
        frozen.objects[article_path(AID)] += b' '
        with self.assertRaisesRegex(ValueError, 'blob changed'):
            read_source_errata(frozen, db)

    def test_changed_note_unapproved_note_or_duplicate_is_refused(self):
        for note, extra in (({**NOTE,'text':'修改过的注记'},()),({**NOTE,'status':'pending'},()),
                            (NOTE,(NOTE,))):
            with self.subTest(note=note, extra=extra):
                frozen, db = self.setup_fixture(note=note,additional=extra)
                with self.assertRaisesRegex(ValueError, 'approval, text or folio'):
                    read_source_errata(frozen, db)

    def test_even_matching_hash_cannot_authorize_markup_url_or_wrong_folio(self):
        for note in ({**NOTE,'text':'<b>HTML</b>'},{**NOTE,'text':'file://private'},
                     {**NOTE,'sources':['https://example.org/']},
                     {**NOTE,'sources':['原书第 190 页（PDF 第 204 页）']},
                     {**NOTE,'title':'控制符\u202e'}):
            with self.subTest(note=note):
                profile = {**PROFILE,'noteSha256':note_digest(note)}
                frozen, db = self.setup_fixture(profile=profile,note=note)
                with self.assertRaisesRegex(ValueError, 'approval, text or folio'):
                    read_source_errata(frozen, db)

    def test_registry_is_bounded_and_exact(self):
        variants = [encoded({'schemaVersion':1, 'profiles':[PROFILE,PROFILE]}),
                    encoded({'schemaVersion':1, 'profiles':[{**PROFILE, 'file':'../scan.pdf'}]}),
                    encoded({'schemaVersion':1, 'profiles':[{**PROFILE, 'printedPage':True}]}),
                    encoded({'schemaVersion':1, 'profiles':[{**PROFILE, 'articleId':'地学_1:071'}]}),
                    b'{"schemaVersion":1,"schemaVersion":1,"profiles":[]}',
                    b' ' * (16 * 1024 + 1)]
        for data in variants:
            frozen, db = self.setup_fixture()
            frozen.objects[REGISTRY] = data
            with self.assertRaises(ValueError):
                read_source_errata(frozen, db)
            self.assertEqual(frozen.reads,[REGISTRY])


if __name__ == '__main__':
    unittest.main()
