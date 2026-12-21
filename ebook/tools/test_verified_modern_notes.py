"""Synthetic schema tests; no archive or original article content."""
import copy
import json
import unittest

from verified_modern_notes import (LIMIT, MAX_NOTES, PROVENANCE, project_registry,
                                   safe_citation_url, validated_payload)

BASE='a'*40
APPROVED={'v:001':('甲？','b'*64),'v:002':('乙？','c'*64)}
URL='https://www.nasa.gov/news-release/moon/'
SOURCE={'title':'Primary report','url':URL,'published':'2020-10-26'}
NOTE={'id':'lunar-water','articleId':'v:001','articleTitle':'甲？','title':'补充说明','contentSha256':'b'*64,
      'asOf':'2026-12-17','text':'第一段。\n第二段。','sources':[SOURCE]}
GOOD={'schemaVersion':1,'sourceRevision':BASE,'provenance':PROVENANCE,'notes':[NOTE]}


def validate(value):
    return validated_payload(json.dumps(value).encode(),APPROVED,lambda s:s==BASE)


class ModernNotesTest(unittest.TestCase):
    def test_combined_registry_keeps_cards_and_optional_safety_distinct(self):
        ordinary={k:v for k,v in NOTE.items() if k not in ('title','asOf','text','sources')}
        ordinary['note']={k:NOTE[k] for k in ('title','asOf','text','sources')}
        context={'articleId':'v:002','articleTitle':'乙？','contentSha256':'c'*64,
                 'note':{'text':'背景补充。','sources':[{'title':'来源','url':URL}],
                         'protectedBlocks':['p002']}}
        merged=dict(GOOD,schemaVersion=2,notes=[ordinary,context])

        def project():
            return project_registry(json.dumps(merged).encode(),APPROVED,bool,
                                    lambda aid:{'p001','p002'})

        ordinary_payload,contextual=project()
        self.assertEqual(ordinary_payload,GOOD)
        self.assertNotIn('warning',contextual['v:002'])
        self.assertEqual(contextual['v:002']['protectedBlocks'],['p002'])
        context['note']['safety']={'warning':'安全提示。','affectedBlocks':['p001']}
        self.assertEqual(project()[1]['v:002']['affectedBlocks'],['p001'])
        context['note']['safety']['affectedBlocks']=['not-in-article']
        with self.assertRaisesRegex(ValueError,'context block IDs'):
            project()

    def test_exact_positive_metadata_and_optional_source_dates(self):
        self.assertEqual(validate(GOOD),GOOD)
        for when in ('2026','2026-12','2026-12-17',None):
            p=copy.deepcopy(GOOD)
            cite=p['notes'][0]['sources'][0]
            if when is None:cite.pop('published')
            else:cite['published']=when
            self.assertEqual(validate(p),p)

    def test_stale_held_or_mismatched_article_binding(self):
        for field,value in [('articleId','held'),('articleId','v:002'),('articleTitle','陈旧？'),
                            ('contentSha256','c'*64),('contentSha256','bad')]:
            with self.subTest(field=field,value=value):
                p=copy.deepcopy(GOOD)
                p['notes'][0][field]=value
                with self.assertRaises(ValueError):validate(p)

    def test_public_static_https_only(self):
        self.assertEqual(safe_citation_url(URL),URL)
        failures=['http://nasa.gov/news','javascript:alert(1)','//nasa.gov/news',
                   'https://name:pass@nasa.gov/news','https://nasa.gov:443/news',
                   'https://nasa.gov/news?redirect=https://elsewhere.test',
                   'https://nasa.gov/news#after','https://nasa.gov/../elsewhere',
                   'https://nasa.gov/%2e%2e/news','https://nasa.gov/a//b',
                   'https://nasa.gov\\@elsewhere.test','https://nasa.gov\n/news',
                   'https://127.0.0.1/news','https://host.internal/news',
                   'https://xn--evil.org/news','https://nasa.gov./news','https://NASA.gov/news']
        for url in failures:
            with self.subTest(url=url):
                with self.assertRaises(ValueError):safe_citation_url(url)

    def test_reject_invalid_or_future_source_dates(self):
        for bad in ('2027','2026-12-18','2026-15','2026-02-29','2026-12-1','not dated'):
            with self.subTest(date=bad):
                p=copy.deepcopy(GOOD)
                p['notes'][0]['sources'][0]['published']=bad
                with self.assertRaises(ValueError):validate(p)
        for bad in ('2026','2025-02-29','2026-12',None):
            p=copy.deepcopy(GOOD)
            p['notes'][0]['asOf']=bad
            with self.assertRaises(ValueError):validate(p)

    def test_refuse_html_control_duplicate_metadata_and_source_extras(self):
        for bad in ('<script>alert(1)</script>','文字\u202e','文字\x00'):
            p=copy.deepcopy(GOOD); p['notes'][0]['text']=bad
            with self.assertRaises(ValueError):validate(p)
        for p in (dict(GOOD,notes=[NOTE,NOTE]),dict(GOOD,notes=[dict(NOTE,sources=[SOURCE,SOURCE])]),
                  dict(GOOD,notes=[dict(NOTE,originalBody='not permitted')]),
                  dict(GOOD,notes=[dict(NOTE,title='<b>')]),
                  dict(GOOD,notes=[dict(NOTE,sources=[dict(SOURCE,html='<b>')])]),
                  dict(GOOD,schemaVersion=True),dict(GOOD,sourceRevision='HEAD'),
                  dict(GOOD,provenance=dict(PROVENANCE,origin='other'))):
            with self.assertRaises(ValueError):validate(p)
        with self.assertRaisesRegex(ValueError,'Duplicate JSON key'):
            validated_payload(b'{"x":1,"x":2}',APPROVED,bool)

    def test_registry_byte_ceiling_accepts_exact_capacity(self):
        # Include non-ASCII content to exercise the serialized UTF-8 byte bound.
        payload=json.dumps(GOOD,ensure_ascii=False).encode('utf-8')
        exact=payload+b' '*(LIMIT-len(payload))
        self.assertEqual(len(exact),LIMIT)
        self.assertEqual(validated_payload(exact,APPROVED,bool),GOOD)
        with self.assertRaisesRegex(ValueError,'size bound'):
            validated_payload(exact+b' ',APPROVED,bool)

    def test_note_count_ceiling_accepts_exact_capacity(self):
        approved={}
        entries=[]
        for i in range(1,MAX_NOTES+2):
            aid=f'v:{i:03d}'
            digest=f'{i:064x}'
            entries.append(dict(NOTE,id=f'sourced-note-{i}',articleId=aid,contentSha256=digest))
            approved[aid]=(NOTE['articleTitle'],digest)
        payload=dict(GOOD,notes=entries[:MAX_NOTES])
        accepted=validated_payload(json.dumps(payload).encode(),approved,lambda s:s==BASE)
        self.assertEqual(len(accepted['notes']),MAX_NOTES)
        payload['notes']=entries
        with self.assertRaisesRegex(ValueError,'Invalid modern note item count'):
            validated_payload(json.dumps(payload).encode(),approved,lambda s:s==BASE)


    def test_context_notes_scale_beyond_pilot_and_remain_bounded(self):
        approved={}
        contexts=[]
        for i in range(1,386):
            aid=f'v:{i:03d}'
            digest=f'{i:064x}'
            approved[aid]=('原文？',digest)
            contexts.append({'articleId':aid,'articleTitle':'原文？','contentSha256':digest,
                             'note':{'text':'背景。','sources':[{'title':'来源','url':URL}],
                                     'safety':{'warning':'注意。','affectedBlocks':['p001']}}})
        ordinary={k:v for k,v in NOTE.items() if k not in ('title','asOf','text','sources')}
        ordinary['note']={k:NOTE[k] for k in ('title','asOf','text','sources')}
        ordinary['articleId']='ordinary:001'
        approved[ordinary['articleId']]=(ordinary['articleTitle'],ordinary['contentSha256'])
        def project(count):
            payload=dict(GOOD,schemaVersion=2,notes=[ordinary,*contexts[:count]])
            return project_registry(json.dumps(payload,ensure_ascii=False).encode(),approved,
                                    lambda s:s==BASE,lambda aid:{'p001'})
        self.assertEqual(len(project(17)[1]),17)
        self.assertEqual(len(project(384)[1]),384)
        with self.assertRaisesRegex(ValueError,'Too many context annotations'):
            project(385)


if __name__=='__main__':unittest.main()
