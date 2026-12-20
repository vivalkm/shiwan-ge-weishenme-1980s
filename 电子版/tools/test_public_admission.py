"""Synthetic public-admission tests. No real Git object or corpus body is opened."""
import io
import json
from types import SimpleNamespace
import unittest

import verified_reader_scope as scope


CHECKS = ("title", "text")
FIRST = "Fixture_A:001"
SECOND = "Fixture_B:001"
HELD = "Fixture_A:002"
PARTIAL = "Fixture_A:003"
UNSEALED = "Fixture_B:002"
RESEALED = "Fixture_B:003"
MISSING_BODY = "Fixture_B:004"
UNKNOWN = "Fixture_B:999"


class FrozenMemory(scope.Frozen):
    """Exercise the real Frozen gate/read code with an in-memory cat-file response."""

    def __init__(self, objects):
        super().__init__(None, "synthetic-commit")
        self.objects = {path: f"{i:040x}" for i, path in enumerate(objects, 1)}
        self.data = {self.objects[path]: (path, payload) for path, payload in objects.items()}
        self.admissions = []
        self.read_paths = []
        self.child = SimpleNamespace(
            stdout=io.BytesIO(),
            stdin=SimpleNamespace(write=self._response, flush=lambda: None),
        )

    def _response(self, request):
        oid = request.decode("ascii").strip()
        path, body = self.data[oid]
        self.read_paths.append(path)
        self.child.stdout = io.BytesIO(f"{oid} blob {len(body)}\n".encode("ascii") + body + b"\n")

    def admit_bodies(self, ids):
        self.admissions.append(frozenset(ids))
        super().admit_bodies(ids)


def frozen(*, omit=()):
    store = {}
    prefix = scope.PREFIX

    def put(path, value):
        store[path] = json.dumps(value, ensure_ascii=False).encode("utf-8")

    one = [FIRST, HELD, PARTIAL]
    two = [SECOND, UNSEALED, RESEALED, *omit]
    put(prefix + "tools/pipeline.json", {"volumes": ["Fixture_A", "Fixture_B"]})
    put(prefix + "source/volumes/Fixture_A.json", {"id": "Fixture_A", "article_ids": one})
    put(prefix + "source/volumes/Fixture_B.json", {"id": "Fixture_B", "article_ids": two})
    store["docs/migration/c7-unresolved-articles.csv"] = (
        "stable_article_id,status\n"
        f"{UNSEALED},earlier batch exception\n"
        f"{RESEALED},earlier batch exception\n"
    ).encode("utf-8")
    put(prefix + "review/findings/hold.json", {
        "id": "hold", "status": "open", "related_article_ids": [HELD],
    })

    records = {}
    for i, aid in enumerate(one + two, 1):
        rid = records[aid] = f"seal-{i}"
        put(prefix + f"review/records/{rid}.json", {
            "id": rid,
            "kind": "article_transcription",
            "article_id": aid,
            "volume_id": aid.split(":")[0],
            "result": "verified",
            "reviewer": "Synthetic reviewer",
            "method": "Synthetic full review",
            "reviewed_at": "2026-12-19T19:00:00+00:00",
            "pdf_pages": [1],
            "evidence": [{"pdf_page": 1}],
            "checks": {"title": True, "text": aid != PARTIAL},
            "unresolved": [],
        })
        if aid not in omit:
            put(scope.article_path(aid), {"id": aid, "text": "Synthetic ordinary article."})

    put(prefix + "review/batches/seal.json", {
        "article_ids": [UNSEALED, RESEALED],
        "remaining": [UNSEALED],
        "sealed_articles": {UNSEALED: records[UNSEALED], RESEALED: records[RESEALED]},
    })
    return FrozenMemory(store)


class PublicAdmissionTests(unittest.TestCase):
    def assert_never_opened_body(self, g):
        self.assertFalse(g.admissions)
        self.assertFalse(g.body_reads)
        self.assertFalse(any(p.startswith(scope.PREFIX + "source/articles/") for p in g.read_paths))

    def test_public_subset_is_the_only_admission_and_body_read(self):
        g = frozen()
        volumes, allowed, findings, excluded, positive = scope.dataset(
            g, CHECKS, public_article_ids=[RESEALED, SECOND],
        )
        self.assertEqual(g.admissions, [frozenset({SECOND, RESEALED})])
        self.assertEqual(allowed, {SECOND, RESEALED})
        self.assertEqual(excluded, {FIRST, HELD, PARTIAL, UNSEALED})
        self.assertEqual([v["id"] for v in volumes], ["Fixture_A", "Fixture_B"])
        self.assertEqual(findings["hold"]["related_article_ids"], [HELD])
        self.assertIn(FIRST, positive)  # The review itself was not downgraded.
        self.assertIn(HELD, positive)  # A positive record does not override a hold.
        self.assertFalse(g.body_reads)  # The dataset phase is metadata only.

        # This mirrors the builder's narrowed manifest-order reads. An accidental
        # lookup outside the public subset must fail before contacting cat-file.
        for v in volumes:
            for aid in v["article_ids"]:
                if aid in allowed:
                    self.assertEqual(g.json(scope.article_path(aid))["id"], aid)
        self.assertEqual(g.body_reads, {scope.article_path(SECOND), scope.article_path(RESEALED)})
        prior_reads = list(g.read_paths)
        for aid in (FIRST, HELD, PARTIAL, UNSEALED):
            with self.subTest(aid=aid):
                with self.assertRaisesRegex(ValueError, "outside the verified metadata gate"):
                    g.json(scope.article_path(aid))
        self.assertEqual(g.read_paths, prior_reads)

    def test_default_and_explicit_none_keep_private_gate_unchanged(self):
        default, explicit = frozen(), frozen()
        baseline = scope.dataset(default, CHECKS)
        self.assertEqual(baseline, scope.dataset(explicit, CHECKS, public_article_ids=None))
        self.assertEqual(baseline[1], {FIRST, SECOND, RESEALED})
        self.assertEqual(baseline[3], {HELD, PARTIAL, UNSEALED})
        self.assertEqual(default.admissions, [frozenset({FIRST, SECOND, RESEALED})])
        self.assertFalse(default.body_reads)

    def test_bad_requests_abort_entire_gate_before_reading_any_article(self):
        for requested, expected, omit in [
            ([], "nonempty", ()),
            ([FIRST, FIRST], "Duplicate public article IDs", ()),
            ([FIRST, "Fixture_A:1"], "exact stable ID", ()),
            ([FIRST, HELD], "held IDs", ()),
            ([FIRST, PARTIAL], "without complete review", ()),
            ([FIRST, UNSEALED], "without complete review", ()),
            ([FIRST, UNKNOWN], "unknown IDs", ()),
            ([FIRST, MISSING_BODY], "missing body blobs", (MISSING_BODY,)),
        ]:
            with self.subTest(requested=requested):
                g = frozen(omit=omit)
                with self.assertRaisesRegex(ValueError, expected):
                    scope.dataset(g, CHECKS, public_article_ids=requested)
                self.assert_never_opened_body(g)


if __name__ == "__main__":
    unittest.main()
