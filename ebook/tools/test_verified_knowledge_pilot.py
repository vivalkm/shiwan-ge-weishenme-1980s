"""Synthetic tests for the pilot schema; contains no book or held article data."""
import copy
import itertools
import json
import unittest

from verified_knowledge_pilot import LIMIT, PROVENANCE, validated_payload

BASE='a'*40
APPROVED={'v:001':('甲？',1,'b'*64),'v:002':('乙？',2,'c'*64)}
A={'articleId':'v:001','conceptId':'topic-a','title':'甲？','printedPage':1,
   'decision':'approved','evidence':'verified-title','contentSha256':'b'*64}
B=dict(A,articleId='v:002',title='乙？',printedPage=2,contentSha256='c'*64)
E={'sourceId':'v:001','targetId':'v:002','type':'same_topic_different_angle',
   'rationaleZh':'两篇说明不同角度。','decision':'candidate'}
GOOD={'schemaVersion':1,'sourceRevision':BASE,'provenance':PROVENANCE,
      'concepts':[{'id':'topic-a','type':'topic','label':'甲乙','aliases':['甲与乙']}],
      'articleTags':[A,B],'edges':[E]}


def validate(payload):
    return validated_payload(json.dumps(payload).encode(),APPROVED,lambda value:value==BASE)


class PilotTest(unittest.TestCase):
    def test_good(self):
        self.assertEqual(validate(GOOD),GOOD)

    def test_topic_cap_keeps_the_pilot_small(self):
        def with_topics(count):
            p=copy.deepcopy(GOOD)
            for i in range(1,count):
                cid=f'topic-extra-{i}'
                p['concepts'].append(dict(id=cid,type='topic',label=f'主题{i}',aliases=[]))
                p['articleTags'].append(dict(A,conceptId=cid))
            return p
        self.assertEqual(len(validate(with_topics(31))['concepts']),31)
        with self.assertRaisesRegex(ValueError,'concept count'):
            validate(with_topics(32))

    def test_article_tag_cap(self):
        p=copy.deepcopy(GOOD)
        approved=dict(APPROVED)
        for i in range(3,73):
            aid=f'v:{i:03d}'
            approved[aid]=APPROVED['v:001']
            p['articleTags'].append(dict(A,articleId=aid))
        def check():
            return validated_payload(json.dumps(p).encode(),approved,lambda v:v==BASE)
        with self.assertRaisesRegex(ValueError,'article tag count'):
            check()
        p['articleTags'].pop()
        self.assertEqual(len(check()['articleTags']),71)

    def test_edge_cap_and_registry_byte_budget(self):
        p=copy.deepcopy(GOOD)
        approved=dict(APPROVED)
        for i in range(3,12):
            aid=f'v:{i:03d}'
            approved[aid]=APPROVED['v:001']
            p['articleTags'].append(dict(A,articleId=aid))
        edges=[dict(E,sourceId=a,targetId=b) for a,b in itertools.combinations(approved,2)]
        self.assertEqual(LIMIT,42 * 1024)
        p['edges']=edges[:46]
        raw=json.dumps(p).encode()
        self.assertEqual(len(validated_payload(raw.ljust(LIMIT),approved,lambda v:v==BASE)['edges']),46)
        with self.assertRaisesRegex(ValueError,'registry size'):
            validated_payload(raw.ljust(LIMIT+1),approved,lambda v:v==BASE)
        p['edges']=edges[:47]
        with self.assertRaisesRegex(ValueError,'edge count'):
            validated_payload(json.dumps(p).encode(),approved,lambda v:v==BASE)

    def test_tag_edits(self):
        for field, value in [('title','wrong'),('printedPage',True),('printedPage',2),('contentSha256','d'*64),
                             ('decision','candidate'),('evidence','ocr'),('articleId','held')]:
            with self.subTest(field=field,value=value):
                p=copy.deepcopy(GOOD)
                p['articleTags'][0][field]=value
                with self.assertRaises(ValueError):validate(p)

    def test_stale_linked_endpoint_fingerprint(self):
        raw=json.dumps(GOOD).encode()
        for endpoint in (E['sourceId'],E['targetId']):
            with self.subTest(endpoint=endpoint):
                known=dict(APPROVED)
                title,printed,_=known[endpoint]
                known[endpoint]=(title,printed,'e'*64)
                with self.assertRaisesRegex(ValueError,'reviewed fingerprint is stale'):
                    validated_payload(raw,known,lambda revision:revision==BASE)

    def test_require_version_provenance_and_ancestor(self):
        for field,value in [('schemaVersion',True),('sourceRevision','b'*40),('sourceRevision','HEAD'),
                            ('provenance',dict(PROVENANCE,origin='other'))]:
            with self.subTest(field=field,value=value):
                with self.assertRaises(ValueError):validate(dict(GOOD,**{field:value}))

    def test_no_markup_alias_shadow_or_duplicate_key(self):
        for aliases in [['甲乙'],['<img>'],['Ａ','a'],['甲\u202e乙']]:
            with self.subTest(aliases=aliases):
                p=copy.deepcopy(GOOD); p['concepts'][0]['aliases']=aliases
                with self.assertRaises(ValueError):validate(p)
        with self.assertRaisesRegex(ValueError,'Duplicate JSON key'):
            validated_payload(b'{"x":1,"x":2}',APPROVED,bool)

    def test_no_payload_extras_or_unconnected_topics(self):
        p=copy.deepcopy(GOOD); p['articleTags'][0]['body']='not metadata'
        with self.assertRaises(ValueError):validate(p)
        p=copy.deepcopy(GOOD); p['concepts'].append({'id':'topic-b','type':'topic','label':'丙丁','aliases':[]})
        with self.assertRaises(ValueError):validate(p)

    def test_link_decision_scope_and_direction(self):
        for bad in [dict(E,targetId='held'),dict(E,targetId=E['sourceId']),
                    dict(E,type='related'),dict(E,decision='approved'),dict(E,rationaleZh='\x00')]:
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):validate(dict(GOOD,edges=[bad]))
        reverse=dict(E,sourceId=E['targetId'],targetId=E['sourceId'])
        with self.assertRaises(ValueError):validate(dict(GOOD,edges=[E,reverse]))
        forward=dict(E,type='background_for')
        backward=dict(reverse,type='background_for')
        self.assertEqual(validate(dict(GOOD,edges=[forward,backward]))['edges'],[forward,backward])


if __name__=='__main__':unittest.main()
