"""Validate the committed text-only metadata registry for the private reader pilot."""
from __future__ import annotations

import json
import re
import subprocess
import unicodedata

from verified_reader_scope import PREFIX, require, sha

REGISTRY = PREFIX + 'knowledge/pilot.json'
VERSION = 1
LIMIT = 40 * 1024
MAX_TOPICS = 28
MAX_ARTICLE_TAGS = 64
MAX_EDGES = 44
EDGE_TYPES = {'same_topic_different_angle', 'background_for'}
PROVENANCE = {
    'origin': 'assistant',
    'basis': 'verified-title',
    'labelZh': '由助手依据已校对篇名拟订；属于试验性的编辑导航，不是原书内容，未经人工审定。',
}


def no_duplicate_keys(pairs):
    value = {}
    for k, v in pairs:
        require(k not in value, 'Duplicate JSON key in knowledge pilot')
        value[k] = v
    return value


def shape(value, keys, label):
    require(isinstance(value, dict) and set(value) == set(keys.split()),
            f'Invalid knowledge pilot {label} fields')


def items(value, label, minimum, maximum):
    require(isinstance(value, list) and minimum <= len(value) <= maximum,
            f'Invalid knowledge pilot {label} count')
    return value


def safe_text(value, label, length):
    require(isinstance(value, str) and 1 <= len(value) <= length and value.strip() == value
            and not any(c in '<>' or unicodedata.category(c).startswith('C') for c in value),
            f'Invalid text-only knowledge pilot {label}')
    return value


def exact_hex(value, length):
    return isinstance(value, str) and re.fullmatch(r'[0-9a-f]{'+str(length)+r'}', value) is not None


def validated_payload(raw, verified, is_ancestor):
    """Return only schema-approved metadata; `verified` contains no withheld articles."""
    require(1 <= len(raw) <= LIMIT, 'Knowledge pilot registry size outside allowed bound')
    try:
        payload = json.loads(raw.decode('utf-8'), object_pairs_hook=no_duplicate_keys)
    except (RecursionError, UnicodeError) as exc:
        raise ValueError('Malformed knowledge pilot registry') from exc
    shape(payload, 'schemaVersion sourceRevision provenance concepts articleTags edges', 'registry')
    require(type(payload['schemaVersion']) is int and payload['schemaVersion'] == VERSION,
            'Unsupported knowledge pilot registry version')
    revision = payload['sourceRevision']
    require((exact_hex(revision, 40) or exact_hex(revision, 64)) and is_ancestor(revision),
            'Knowledge pilot baseline is not an immutable ancestor of selected commit')
    require(payload['provenance'] == PROVENANCE, 'Missing or incorrect knowledge pilot provenance')

    topics = set()
    labels = set()
    for concept in items(payload['concepts'], 'concept', 1, MAX_TOPICS):
        shape(concept, 'id type label aliases', 'concept')
        cid = concept['id']
        require(isinstance(cid, str) and len(cid) <= 64 and re.fullmatch(r'[a-z][a-z0-9]*(?:-[a-z0-9]+)*', cid)
                and cid not in topics and concept['type'] == 'topic', 'Invalid or duplicate pilot topic ID/type')
        topics.add(cid)
        for name in [concept['label'], *items(concept['aliases'], 'aliases', 0, 8)]:
            normalized = unicodedata.normalize('NFKC',safe_text(name,'name/alias',80)).casefold()
            require(normalized not in labels, 'Duplicate knowledge pilot topic label/alias')
            labels.add(normalized)

    tags = set()
    appearances = set()
    endpoints = set()
    for tag in items(payload['articleTags'], 'article tag', 1, MAX_ARTICLE_TAGS):
        shape(tag, 'articleId conceptId title printedPage decision evidence contentSha256', 'article tag')
        aid, cid = tag['articleId'], tag['conceptId']
        require(isinstance(aid, str) and aid in verified, 'Knowledge pilot article ID is not verified')
        require(isinstance(cid, str) and cid in topics and (aid, cid) not in tags,
                'Unknown or duplicate topic in knowledge pilot article tag')
        require(tag['decision']=='approved' and tag['evidence']=='verified-title',
                'Pilot title tag is missing its approval/evidence')
        title, page, review_hash = verified[aid]
        require(safe_text(tag['title'],'title',400)==title and type(tag['printedPage']) is int
                and tag['printedPage']==page and exact_hex(tag['contentSha256'],64)
                and tag['contentSha256']==review_hash,
                'Knowledge pilot title, printed start, or reviewed fingerprint is stale')
        tags.add((aid, cid))
        endpoints.add(aid)
        appearances.add(cid)
    require(appearances==topics,'Knowledge pilot topic has no approved tags')

    edges = set()
    for edge in items(payload['edges'], 'edge', 0, MAX_EDGES):
        shape(edge, 'sourceId targetId type rationaleZh decision', 'edge')
        a,b,kind = edge['sourceId'],edge['targetId'],edge['type']
        require(isinstance(a,str) and isinstance(b,str) and a in endpoints and b in endpoints and a!=b,
                'Invalid or untagged knowledge pilot edge endpoint')
        require(isinstance(kind,str) and kind in EDGE_TYPES and edge['decision']=='candidate',
                'Knowledge pilot links must be typed candidates')
        safe_text(edge['rationaleZh'],'candidate rationale',240)
        key = (*sorted((a,b)),kind) if kind=='same_topic_different_angle' else (a,b,kind)
        require(key not in edges, 'Duplicate knowledge pilot link')
        edges.add(key)
    return payload


def read_pilot(frozen, db):
    """Read metadata only from the exact selected Git object; no paths in pilot input."""
    require(REGISTRY in frozen.objects, 'Selected revision has no committed knowledge pilot registry')
    raw = frozen.read(REGISTRY)
    verified = {r[0]:tuple(r[1:]) for r in db.execute(
        'SELECT id,title,start_page,reviewed_content_sha256 FROM article')}
    def is_ancestor(revision):
        cmd=['git','-C',str(frozen.root)]
        resolved=subprocess.run([*cmd,'rev-parse','--verify',revision+'^{commit}'],
                                capture_output=True,encoding='ascii')
        return (resolved.returncode==0 and resolved.stdout.strip()==revision and
                subprocess.run([*cmd,'merge-base','--is-ancestor',revision,frozen.commit],
                               stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0)
    pilot = validated_payload(raw, verified, is_ancestor)
    return pilot, {'schema_version':VERSION,'registry_sha256':sha(raw),
                   'baseline_commit':pilot['sourceRevision'],'concepts':len(pilot['concepts']),
                   'article_tags':len(pilot['articleTags']),'candidate_edges':len(pilot['edges'])}
