"""Synthetic SQLite tests for the text-only public reader projection."""
import base64
import hashlib
import json
import re
import sqlite3
import unittest
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import public_reader_projection as projection
import public_reader_runtime as runtime
from verified_reader_scope import SCHEMA_FILE, article_path


FIRST = "Fixture_1:003"
SECOND = "Fixture_1:008"
OFF_LIST = "Fixture_1:009"
VOL = "Fixture_1"
PRIVATE = "synthetic-private-marker"
ARTICLE_KEYS = {
    "id", "volume_id", "legacy_n", "historical_ordinal", "printed_start",
    "printed_last", "title", "author", "blocks", "paras", "py",
}
SEARCH_KEYS = {
    "id", "volume_id", "legacy_n", "historical_ordinal", "printed_start",
    "title", "text",
}


def sample_pinyin(text, article_id):
    mapping = {"甲": "jiǎ", "乙": "yǐ", "的": "de", "丙": "bǐng", "丁": "dīng"}
    return " ".join(mapping.get(ch, "zì") for ch in re.findall(r"[\u4e00-\u9fff]", text))


class PublicReaderProjectionTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA_FILE.read_text(encoding="utf-8-sig"))
        self.db.execute("INSERT INTO volume VALUES (?,?,?,?,?,?,?,?)",
                        (VOL, 1, "Synthetic", "Synthetic", f"{PRIVATE}.pdf", "0" * 64, 8, 9))
        self.db.execute("INSERT INTO build_meta VALUES (?,?)", ("internal", PRIVATE))

    def identity(self, aid, *, eligible=1):
        number = int(aid.rsplit(":", 1)[1])
        self.db.execute("INSERT INTO identity VALUES (?,?,?,?,?)", (aid, VOL, number - 1, number, eligible))

    def article(self, aid, title, *, page=12, eligible=1, blocks=None, author=None):
        self.identity(aid, eligible=eligible)
        if not eligible:
            return
        self.db.execute("INSERT INTO article VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (
            aid, 1, title, author, page, page + 1, page + 2, "[]", "[]",
            f"{PRIVATE}-source-object", "1" * 64, "2" * 64,
        ))
        self.db.execute("INSERT INTO article_evidence VALUES (?,?,?,?,?,?)", (
            aid, 1, f"{PRIVATE}-{aid}", PRIVATE, "3" * 64, "[]",
        ))
        texts = blocks if blocks is not None else [("paragraph", "plain", "甲的乙。")]
        # Insert out of order to ensure the canonical rendering uses block.ordinal.
        for ordinal, (kind, form, text) in reversed(list(enumerate(texts, 1))):
            self.db.execute("INSERT INTO block VALUES (?,?,?,?,?,?,?)", (
                aid, f"{PRIVATE}-{ordinal}", ordinal, kind, form, text, "[]",
            ))

    def project(self, ids, *, pinyins=sample_pinyin, sensitive=()):
        return projection.project_articles(
            self.db, ids, pinyins=pinyins, warning_sensitive_article_ids=sensitive,
        )

    def forbid_body_fetch(self):
        attempts = []

        def authorize(action, table, column, _source_db, _trigger):
            if action == sqlite3.SQLITE_READ and (
                table == "block" or (table == "article" and column in {"title", "author"})
            ):
                attempts.append((table, column))
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK

        self.db.set_authorizer(authorize)
        return attempts

    def test_canonical_article_and_search_use_exact_shared_text_and_stable_identity(self):
        self.article(FIRST, "校对后甲？", page=12, author="示例作者",
                     blocks=[("heading", "plain", "甲"), ("paragraph", "plain", "乙的丙。"),
                             ("caption", "plain", "丁"), ("illustration", "plain", PRIVATE)])
        self.article(SECOND, "同页乙？", page=12)
        self.article(OFF_LIST, "例外占位", eligible=0)
        calls = []

        def record_pinyin(text, article_id):
            calls.append((text, article_id))
            return sample_pinyin(text, article_id)

        articles = self.project([SECOND, FIRST], pinyins=record_pinyin)
        self.assertEqual([a["id"] for a in articles], [FIRST, SECOND])
        article = articles[0]
        self.assertEqual(set(article), ARTICLE_KEYS)
        self.assertEqual(
            [article[k] for k in ("volume_id", "legacy_n", "historical_ordinal",
                                 "printed_start", "printed_last", "title", "author")],
            [VOL, 3, 2, 12, 13, "校对后甲？", "示例作者"],
        )
        self.assertEqual(article["blocks"],
                         [{"kind": "heading", "text": "甲"},
                          {"kind": "paragraph", "text": "乙的丙。"},
                          {"kind": "caption", "text": "丁"}])
        self.assertEqual(article["paras"], ["甲", "乙的丙。", "丁"])
        self.assertEqual(article["py"], ["jiǎ", "yǐ de bǐng", "dīng"])
        self.assertEqual(calls, [("甲", None), ("乙的丙。", FIRST), ("丁", None), ("甲的乙。", SECOND)])

        before = json.dumps(articles, ensure_ascii=False, sort_keys=True)
        search = projection.derive_search_documents(articles)
        self.assertEqual(json.dumps(articles, ensure_ascii=False, sort_keys=True), before)
        self.assertEqual([d["id"] for d in search], [FIRST, SECOND])
        self.assertEqual(search[0], {
            "id": FIRST, "volume_id": VOL, "legacy_n": 3, "historical_ordinal": 2,
            "printed_start": 12, "title": "校对后甲？", "text": "".join(article["paras"]),
        })
        self.assertEqual(set(search[1]), SEARCH_KEYS)
        self.assertNotIn(PRIVATE, json.dumps([articles, search], ensure_ascii=False))
        self.assertNotIn(OFF_LIST, json.dumps([articles, search], ensure_ascii=False))

    def test_unexpected_article_or_eligible_identity_is_refused_before_body_fetch(self):
        self.article(FIRST, "甲")
        self.article(OFF_LIST, "未列入")
        attempts = self.forbid_body_fetch()
        with self.assertRaises(ValueError):
            self.project([FIRST])
        self.assertEqual(attempts, [])

        self.db.set_authorizer(None)
        self.db.execute("DELETE FROM article_evidence WHERE article_id=?", (OFF_LIST,))
        self.db.execute("DELETE FROM block WHERE article_id=?", (OFF_LIST,))
        self.db.execute("DELETE FROM article WHERE id=?", (OFF_LIST,))
        attempts = self.forbid_body_fetch()
        with self.assertRaises(ValueError):
            self.project([FIRST])
        self.assertEqual(attempts, [])

    def test_known_sensitive_ids_require_warning_capability_without_fetch(self):
        self.article(FIRST, "甲")
        attempts = self.forbid_body_fetch()
        with self.assertRaises(ValueError):
            self.project([FIRST], sensitive=[FIRST])
        self.assertEqual(attempts, [])

    def test_projection_rejects_unhandled_block_types_or_formats(self):
        self.article(FIRST, "甲")
        for kind, form in (("unknown_kind", "plain"), ("paragraph", "unhandled_format")):
            with self.subTest(kind=kind, form=form):
                self.db.execute("UPDATE block SET kind=?,format=? WHERE article_id=?",
                                (kind, form, FIRST))
                with self.assertRaises(ValueError):
                    self.project([FIRST])

    def test_projection_rejects_asset_backed_equations_in_text_only_output(self):
        self.article(FIRST, "甲", blocks=[("equation", "plain", "1 + 1 = 2")])
        asset = f"assets/{PRIVATE}.png"
        self.db.execute("INSERT INTO asset VALUES (?,?,?,?)", (asset, PRIVATE, "4" * 64, 1))
        self.db.execute("INSERT INTO figure VALUES (?,?,?,?,?,?,?,?,?)", (
            FIRST, 1, "block", f"{PRIVATE}-1", asset, None, None, "[]", 1,
        ))
        with self.assertRaises(ValueError):
            self.project([FIRST])

    def test_projection_rejects_missing_or_extra_pinyin_slots(self):
        self.article(FIRST, "甲")
        for malformed in (None, "", "jiǎ", "jiǎ de yǐ duō"):
            with self.subTest(pinyin=malformed):
                with self.assertRaises(ValueError):
                    self.project([FIRST], pinyins=lambda *_: malformed)


    def test_build_public_payload_checks_arguments_before_loading_tools_or_archive(self):
        for ids, sensitive, pinyins in [
            ([], [], sample_pinyin),
            ([FIRST, FIRST], [], sample_pinyin),
            ([FIRST, "Fixture_1:3"], [], sample_pinyin),
            ([FIRST], None, sample_pinyin),
            ([FIRST], [FIRST], sample_pinyin),
            ([FIRST], [], None),
        ]:
            with self.subTest(ids=ids, sensitive=sensitive, pinyins=pinyins):
                with mock.patch.multiple(
                    projection, Frozen=mock.DEFAULT, trusted_tools=mock.DEFAULT,
                    dataset=mock.DEFAULT, project=mock.DEFAULT,
                ) as calls:
                    with self.assertRaises(ValueError):
                        projection.build_public_payload(
                            "unused", "synthetic", ids, pinyins=pinyins,
                            warning_sensitive_article_ids=sensitive,
                        )
                    for m in calls.values():
                        m.assert_not_called()

    def test_build_public_payload_routes_scoped_ids_and_projects_one_sqlite_canonical_payload(self):
        self.article(FIRST, "校对过的标题？", blocks=[
            ("heading", "plain", "甲"),
            ("paragraph", "plain", "乙的丙。"),
        ])
        self.article(SECOND, "同页乙？")
        self.article(OFF_LIST, "例外占位", eligible=0)
        self.db.commit()
        frozen = SimpleNamespace(body_reads=set(), commit="a" * 40)
        metadata = ([], {FIRST, SECOND}, {}, {OFF_LIST}, {})
        checks = ("synthetic check",)

        def project_from_fixture(in_archive, db, scoped, *, include_reader_links):
            self.assertIs(in_archive, frozen)
            self.assertIs(scoped, metadata)
            self.assertIs(include_reader_links, False)
            self.assertEqual(db.execute("PRAGMA temp_store").fetchone()[0], 2)
            self.db.backup(db)
            frozen.body_reads.update((article_path(FIRST), article_path(SECOND)))

        with mock.patch.multiple(
            projection, Frozen=mock.DEFAULT, trusted_tools=mock.DEFAULT,
            dataset=mock.DEFAULT, project=mock.DEFAULT,
        ) as calls:
            calls["Frozen"].return_value.__enter__.return_value = frozen
            calls["trusted_tools"].return_value = (SimpleNamespace(CHECKS=checks), None)
            calls["dataset"].return_value = metadata
            calls["project"].side_effect = project_from_fixture
            payload = projection.build_public_payload(
                "synthetic-root", "synthetic-commit", [SECOND, FIRST], pinyins=sample_pinyin,
                warning_sensitive_article_ids=[OFF_LIST],
            )
            calls["Frozen"].assert_called_once_with(Path("synthetic-root"), "synthetic-commit")
            calls["dataset"].assert_called_once_with(frozen, checks, public_article_ids=[FIRST, SECOND])
            calls["project"].assert_called_once_with(frozen, mock.ANY, metadata, include_reader_links=False)

        self.assertEqual(set(payload), {"descriptor", "articles", "search"})
        self.assertEqual(payload["descriptor"]["sourceRevision"], frozen.commit)
        self.assertEqual(payload["descriptor"]["articleIds"], [FIRST, SECOND])
        self.assertEqual([d["id"] for d in payload["articles"]], [FIRST, SECOND])
        self.assertEqual([d["id"] for d in payload["search"]], [FIRST, SECOND])
        article, search = payload["articles"][0], payload["search"][0]
        self.assertEqual(article["title"], "校对过的标题？")
        self.assertEqual(article["py"], ["jiǎ", "yǐ de bǐng"])
        self.assertEqual((search["title"], search["text"]), (article["title"], "".join(article["paras"])))
        self.assertNotIn(PRIVATE, json.dumps(payload, ensure_ascii=False))
        self.assertNotIn(OFF_LIST, json.dumps(payload, ensure_ascii=False))

    def test_build_public_payload_rejects_unscoped_admission_or_unexpected_body_reads(self):
        for admission, pre_reads, post_reads, should_project in [
            ({FIRST, OFF_LIST}, set(), set(), False),
            ({FIRST}, {article_path(FIRST)}, set(), False),
            ({FIRST}, set(), set(), True),
            ({FIRST}, set(), {article_path(FIRST), article_path(OFF_LIST)}, True),
        ]:
            with self.subTest(admission=admission, pre_reads=pre_reads, post_reads=post_reads):
                frozen = SimpleNamespace(body_reads=set(pre_reads), commit="a" * 40)
                with mock.patch.multiple(
                    projection, Frozen=mock.DEFAULT, trusted_tools=mock.DEFAULT,
                    dataset=mock.DEFAULT, project=mock.DEFAULT, project_articles=mock.DEFAULT,
                ) as calls:
                    calls["Frozen"].return_value.__enter__.return_value = frozen
                    calls["trusted_tools"].return_value = (SimpleNamespace(CHECKS=("synthetic",)), None)
                    calls["dataset"].return_value = ([], admission, {}, set(), {})
                    calls["project"].side_effect = lambda *_, **_options: frozen.body_reads.update(post_reads)
                    with self.assertRaises(ValueError):
                        projection.build_public_payload(
                            "synthetic-root", "synthetic-commit", [FIRST], pinyins=sample_pinyin,
                            warning_sensitive_article_ids=[],
                        )
                    calls["dataset"].assert_called_once()
                    if should_project:
                        self.assertEqual(calls["project"].call_args.kwargs, {"include_reader_links": False})
                    else:
                        calls["project"].assert_not_called()
                    calls["project_articles"].assert_not_called()

    def test_release_descriptor_binds_exact_revision_and_deterministic_canonical_arrays(self):
        self.article(FIRST, "甲？", blocks=[("paragraph", "plain", "甲的乙。")])
        self.article(SECOND, "乙？")
        articles = self.project([SECOND, FIRST])
        search = projection.derive_search_documents(articles)
        revision = "a" * 40
        desc = projection.describe_public_payload(revision, [SECOND, FIRST], articles, search)
        reserve = dict(desc)

        def digest(value):
            canonical = json.dumps(
                value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False,
            ).encode("utf-8")
            return hashlib.sha256(canonical).hexdigest()

        release_digest = reserve.pop("releaseSha256")
        self.assertEqual(reserve, {
            "schemaVersion": projection.PUBLIC_PAYLOAD_SCHEMA_VERSION,
            "sourceRevision": revision,
            "articleIds": [FIRST, SECOND],
            "articleCount": 2,
            "searchCount": 2,
            "articlesSha256": digest(articles),
            "searchSha256": digest(search),
        })
        self.assertEqual(release_digest, digest(reserve))

        reverse_keys = lambda d: dict(reversed(list(d.items())))
        self.assertEqual(desc, projection.describe_public_payload(
            revision, [FIRST, SECOND], list(map(reverse_keys, articles)), list(map(reverse_keys, search)),
        ))
        changed_revision = projection.describe_public_payload("b" * 40, [FIRST, SECOND], articles, search)
        self.assertNotEqual(changed_revision["releaseSha256"], release_digest)
        self.assertEqual(changed_revision["articlesSha256"], reserve["articlesSha256"])
        self.assertEqual(changed_revision["searchSha256"], reserve["searchSha256"])

        changed = json.loads(json.dumps(articles, ensure_ascii=False))
        changed[0]["blocks"][0]["text"] = changed[0]["paras"][0] = "乙的甲。"
        changed[0]["py"][0] = "yǐ de jiǎ"
        changed_search = projection.derive_search_documents(changed)
        changed_payload = projection.describe_public_payload(revision, [FIRST, SECOND], changed, changed_search)
        self.assertNotEqual(changed_payload["releaseSha256"], release_digest)
        self.assertNotEqual(changed_payload["articlesSha256"], reserve["articlesSha256"])
        self.assertNotEqual(changed_payload["searchSha256"], reserve["searchSha256"])

    def test_release_descriptor_rejects_unbound_or_mismatched_inputs(self):
        self.article(FIRST, "甲？")
        self.article(SECOND, "乙？")
        articles = self.project([FIRST, SECOND])
        search = projection.derive_search_documents(articles)
        revision = "a" * 40
        for source, ids, records, docs in [
            ("main", [FIRST, SECOND], articles, search),
            ("abc1234", [FIRST, SECOND], articles, search),
            ("A" * 40, [FIRST, SECOND], articles, search),
            (revision, [FIRST, FIRST], articles, search),
            (revision, [FIRST], articles, search),
            (revision, [FIRST, SECOND], articles[::-1], search),
            (revision, [FIRST, SECOND], articles, search[::-1]),
            (revision, [FIRST, SECOND], articles, [{**search[0], "title": "别的标题"}, search[1]]),
            (revision, [FIRST, SECOND], articles, [{**search[0], "text": "别的正文"}, search[1]]),
            (revision, [FIRST, SECOND], articles, [{**search[0], "id": OFF_LIST}, search[1]]),
        ]:
            with self.subTest(source=source, ids=ids, search_ids=[d["id"] for d in docs]):
                with self.assertRaises(ValueError):
                    projection.describe_public_payload(source, ids, records, docs)


    def rich_fixture(self):
        self.article(FIRST, "校对甲？")
        self.article(SECOND, "同页乙？")
        seed = self.project([FIRST, SECOND])
        asset = "assets/illus/fixture.png"
        # Byte hashes are synthetic; this normalizer receives an approved inventory,
        # not files and not a request to decode the image.
        digest = hashlib.sha256(b"synthetic reviewed image payload").hexdigest()
        text = "丙丁。"
        seed[0]["blocks"] = [
            {"id": "p001", "kind": "paragraph", "text": "甲。"},
            {"id": "fig001", "kind": "illustration", "text": "", "asset": asset, "asset_sha256": digest},
            {"id": "p002", "kind": "paragraph", "text": text, "warningRequired": True},
            {"id": "p003", "kind": "paragraph", "text": "乙。"},
        ]
        seed[0]["paras"] = ["甲。", "", text, "乙。"]
        seed[0]["py"] = ["jiǎ", "", "bǐng dīng", "yǐ"]
        seed[1]["blocks"][0]["id"] = "p001"
        warnings = [{
            "articleId": FIRST, "blockId": "p002",
            "blockTextSha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "notice": "提示甲。", "noticePy": "tí shì jiǎ",
            "sources": [{"label": "提示的合成来源", "url": "https://example.test/notice"}],
            "excludeFromSearch": True,
        }]
        notes = [{
            "articleId": SECOND, "id": "fixture-note", "title": "另写的补注", "text": "这里只是合成补注。",
            "asOf": "2026-12-19", "sources": [{"label": "合成来源", "url": "https://science.nasa.gov/example"}],
        }]
        return seed, {
            "approved_warnings": warnings,
            "approved_assets": {asset: digest, "assets/restored/unused.png": "1" * 64},
            "approved_modern_notes": notes,
        }

    def test_rich_release_uses_one_ordered_canonical_record_for_all_approved_ids(self):
        articles, approvals = self.rich_fixture()
        original = json.dumps([articles, approvals], ensure_ascii=False, sort_keys=True)
        result = projection.normalize_public_articles(articles, [SECOND, FIRST], **approvals)
        self.assertEqual(set(result), {"articles", "search", "modernNotes", "assets"})
        self.assertEqual([a["id"] for a in result["articles"]], [FIRST, SECOND])
        self.assertEqual([s["id"] for s in result["search"]], [FIRST, SECOND])
        self.assertEqual([a["id"] for a in articles], [FIRST, SECOND])
        rich = result["articles"][0]
        blocks = rich["blocks"]
        self.assertEqual([b["kind"] for b in blocks], ["paragraph", "illustration", "paragraph", "paragraph"])
        self.assertEqual([b["id"] for b in blocks], ["p001", "fig001", "p002", "p003"])
        self.assertEqual([b["text"] for b in blocks], ["甲。", "", "丙丁。", "乙。"])
        self.assertEqual(rich["py"], ["jiǎ", "", "bǐng dīng", "yǐ"])
        self.assertEqual(blocks[1]["asset"], "assets/illus/fixture.png")
        self.assertEqual(set(blocks[2]["notice"]), {"text", "py", "sources", "excludeFromSearch"})
        self.assertEqual(blocks[2]["notice"]["text"], "提示甲。")
        self.assertEqual(blocks[2]["notice"]["py"], "tí shì jiǎ")
        self.assertTrue(blocks[2]["notice"]["excludeFromSearch"])
        self.assertNotIn("notice", blocks[0])
        self.assertEqual(result["search"][0]["title"], rich["title"])
        self.assertEqual(result["search"][0]["text"], "甲。\n乙。")
        self.assertEqual(result["search"][1]["title"], "同页乙？")

        output = json.dumps(result, ensure_ascii=False)
        asset = "assets/illus/fixture.png"
        self.assertEqual(result["assets"], {asset: approvals["approved_assets"][asset]})
        self.assertNotIn("assets/restored/unused.png", output)
        self.assertEqual(result["modernNotes"], approvals["approved_modern_notes"])
        self.assertNotIn("这里只是合成补注", json.dumps(result["articles"], ensure_ascii=False))
        self.assertNotIn("这里只是合成补注", json.dumps(result["search"], ensure_ascii=False))
        for forbidden in (PRIVATE, "records/", "review/", ".pdf", "verification", "editorialCase", "blockTextSha256"):
            self.assertNotIn(forbidden, output)
        self.assertEqual(json.dumps([articles, approvals], ensure_ascii=False, sort_keys=True), original)

    def test_rich_release_rejects_unapproved_or_drifted_assets_and_extra_private_fields(self):
        fixture = self.rich_fixture()
        for fault in ("missing image", "wrong digest", "invalid path", "unknown article field", "unknown block field",
                      "legacy PDF", "withheld ID"):
            with self.subTest(fault=fault):
                articles, approvals = deepcopy(fixture)
                allowed = [FIRST, SECOND]
                fig = articles[0]["blocks"][1]
                if fault == "missing image":
                    del approvals["approved_assets"][fig["asset"]]
                elif fault == "wrong digest":
                    approvals["approved_assets"][fig["asset"]] = "2" * 64
                elif fault == "invalid path":
                    fig["asset"] = "assets/illus/../fixture.png"
                    approvals["approved_assets"][fig["asset"]] = fig["asset_sha256"]
                elif fault == "unknown article field":
                    articles[0]["verification"] = {"records": [f"review/{PRIVATE}.json"]}
                elif fault == "unknown block field":
                    fig["editorialCase"] = PRIVATE
                elif fault == "legacy PDF":
                    fig["asset"] = "assets/illus/fixture.pdf"
                    approvals["approved_assets"][fig["asset"]] = fig["asset_sha256"]
                elif fault == "withheld ID":
                    allowed = [FIRST]
                with self.assertRaises(ValueError):
                    projection.normalize_public_articles(articles, allowed, **approvals)

    def test_rich_release_requires_exact_warning_and_safe_modern_source(self):
        fixture = self.rich_fixture()
        for fault in ("missing warning", "moved warning", "changed warning anchor", "warning pinyin", "body pinyin",
                      "duplicate warning", "warning transport", "modern transport", "modern credentials",
                      "modern private metadata", "modern off-list ID"):
            with self.subTest(fault=fault):
                articles, approvals = deepcopy(fixture)
                warnings = approvals["approved_warnings"]
                note = approvals["approved_modern_notes"][0]
                if fault == "missing warning":
                    warnings.clear()
                elif fault == "moved warning":
                    warnings[0]["blockId"] = "p003"
                elif fault == "changed warning anchor":
                    warnings[0]["blockTextSha256"] = "2" * 64
                elif fault == "warning pinyin":
                    warnings[0]["noticePy"] = "tí"
                elif fault == "body pinyin":
                    articles[0]["py"][2] = "bǐng"
                elif fault == "duplicate warning":
                    warnings.append(dict(warnings[0]))
                elif fault == "warning transport":
                    warnings[0]["sources"][0]["url"] = "http://example.test/notice"
                elif fault == "modern transport":
                    note["sources"][0]["url"] = "http://example.test/note"
                elif fault == "modern credentials":
                    note["sources"][0]["url"] = "https://user:secret@example.test/note"
                elif fault == "modern private metadata":
                    note["reviewRecord"] = f"review/{PRIVATE}.json"
                elif fault == "modern off-list ID":
                    note["articleId"] = OFF_LIST
                with self.assertRaises(ValueError):
                    projection.normalize_public_articles(articles, [FIRST, SECOND], **approvals)


    def decode_runtime_assignment(self, files, filename, target):
        raw = files[filename]
        prefix = f"window.{target}="
        self.assertTrue(raw.startswith(prefix))
        self.assertTrue(raw.endswith(";\n"))
        # Parse constrained JSON only, never execute emitted JavaScript.
        return json.loads(raw[len(prefix):-2])

    def test_rich_runtime_emits_only_admitted_articles_and_shared_reader_search_data(self):
        articles, approvals = self.rich_fixture()
        # A literal delimiter/special line breaks in prose must survive JSON parsing
        # without creating inline script syntax or moving pinyin indices.
        unusual = "甲。</script>\u2028\u2029"
        articles[0]["blocks"][0]["text"] = articles[0]["paras"][0] = unusual
        rich = projection.normalize_public_articles(articles, [FIRST, SECOND], **approvals)
        names = {VOL: "合成分册"}
        files = runtime.serialize_public_reader(rich["articles"][::-1], names)
        self.assertEqual(set(files), {
            "data/manifest.js", "data/catalog.js", "data/search.js", "data/concepts.js",
            "data/illus.js", f"data/vols/{VOL}.js",
        })
        stem = runtime.STEM_PREFIX + VOL
        target = f"SWHY_VOL[{json.dumps(stem, ensure_ascii=False)}]"
        volume = self.decode_runtime_assignment(files, f"data/vols/{VOL}.js", target)
        manifest = self.decode_runtime_assignment(files, "data/manifest.js", "SWHY_MANIFEST")
        search = self.decode_runtime_assignment(files, "data/search.js", "SWHY_SEARCH")
        catalog = self.decode_runtime_assignment(files, "data/catalog.js", "SWHY_CATALOG")
        self.assertEqual(manifest["sourceMode"], "public-verified-reader-v1")
        self.assertEqual(manifest["builtIds"], [stem])
        self.assertEqual(manifest["verification"], {
            "scanFilesIncluded": False, "verifiedArticles": 2,
            "renderedArticles": 2, "totalArticles": 2,
        })
        self.assertNotIn("modernNotesVersion", manifest)
        self.assertRegex(manifest["stamp"], r"^[0-9a-f]{16}$")
        self.assertIsNone(catalog[stem]["pdf"])
        self.assertFalse(catalog[stem]["scanFilesIncluded"])
        self.assertEqual(volume["toc"], [[1, "校对甲？", 12], [2, "同页乙？", 12]])
        self.assertEqual([row["sourceId"] for row in volume["articles"]], [FIRST, SECOND])
        self.assertEqual(set(volume["historicalRoutes"]["byId"]), {FIRST, SECOND})
        self.assertEqual(volume["historicalRoutes"]["byId"][FIRST],
                         {"n": 1, "page": 12, "historicalOrdinal": 2, "scanAllowed": False})
        self.assertEqual(volume["historicalRoutes"]["byOrdinal"][2], FIRST)
        self.assertIsNone(volume["historicalRoutes"]["byPage"][12])  # shared start: no ambiguous page alias
        self.assertEqual(volume["pageMap"][12], -1)
        self.assertEqual([row[5] for row in search], [FIRST, SECOND])
        self.assertEqual(search[0], [stem, 12, "校对甲？", unusual + "\n乙。", 1, FIRST, 2])

        # Screen and print consume this one ordered article, never a static export.
        article = volume["articles"][0]
        self.assertEqual(article["title"], rich["articles"][0]["title"])
        self.assertEqual(article["paras"], rich["articles"][0]["paras"])
        self.assertEqual(article["py"], rich["articles"][0]["py"])
        self.assertEqual([b["kind"] for b in article["blocks"]], ["paragraph", "illustration", "paragraph", "paragraph"])
        self.assertEqual(article["blocks"][0]["text"], unusual)
        self.assertEqual(article["blocks"][1]["asset"], "assets/illus/fixture.png")
        self.assertEqual(article["blocks"][2]["text"], "丙丁。")
        self.assertEqual(article["blocks"][2]["notice"], "提示甲。")
        self.assertEqual(article["blocks"][2]["noticePy"], "tí shì jiǎ")
        self.assertEqual(article["blocks"][2]["noticeSources"], approvals["approved_warnings"][0]["sources"])
        self.assertEqual(article["verification"], {"status": "verified"})
        self.assertNotIn("丙丁。", search[0][3])
        self.assertNotIn("提示甲。", search[0][3])

        raw = "".join(files.values())
        self.assertNotIn("</script>", raw)
        self.assertNotIn("\u2028", raw)
        self.assertNotIn("\u2029", raw)
        for forbidden in (OFF_LIST, PRIVATE, "record_ids", "review/", "editorialCase", ".pdf", "asset_sha256"):
            self.assertNotIn(forbidden, raw)
        self.assertEqual(files, runtime.serialize_public_reader(
            rich["articles"][::-1], names, modern_notes=[],
        ))

    def test_rich_runtime_modern_sidecar_exists_only_for_supplied_admitted_notes(self):
        articles, approvals = self.rich_fixture()
        rich = projection.normalize_public_articles(articles, [FIRST, SECOND], **approvals)
        names = {VOL: "合成分册"}
        files_without = runtime.serialize_public_reader(rich["articles"], names)
        files_with = runtime.serialize_public_reader(rich["articles"], names, modern_notes=rich["modernNotes"])
        self.assertEqual(set(files_with) - set(files_without), {"data/modern-notes.js"})
        self.assertEqual(files_with["data/search.js"], files_without["data/search.js"])
        self.assertEqual(files_with[f"data/vols/{VOL}.js"], files_without[f"data/vols/{VOL}.js"])
        manifest = self.decode_runtime_assignment(files_with, "data/manifest.js", "SWHY_MANIFEST")
        baseline = self.decode_runtime_assignment(files_without, "data/manifest.js", "SWHY_MANIFEST")
        sidecar = self.decode_runtime_assignment(files_with, "data/modern-notes.js", "SWHY_MODERN_NOTES")
        self.assertEqual(manifest["modernNotesVersion"], runtime.MODERN_NOTES_VERSION)
        self.assertEqual(sidecar, {"schemaVersion": runtime.MODERN_NOTES_VERSION,
                                   "notes": approvals["approved_modern_notes"]})
        self.assertNotEqual(manifest["stamp"], baseline["stamp"])
        for fault in ("old ID", "stored PDF", "review note"):
            with self.subTest(fault=fault):
                changed_articles = deepcopy(rich["articles"])
                changed_notes = deepcopy(rich["modernNotes"])
                if fault == "old ID":
                    changed_notes[0]["articleId"] = OFF_LIST
                elif fault == "stored PDF":
                    changed_articles[0]["pdf"] = "old.pdf"
                else:
                    changed_notes[0]["reviewRecord"] = PRIVATE
                with self.assertRaises(ValueError):
                    runtime.serialize_public_reader(changed_articles, names, modern_notes=changed_notes)


    def test_public_assembly_reports_exact_runtime_scope_and_requires_approved_image_bytes(self):
        articles, approvals = self.rich_fixture()
        asset = "assets/illus/fixture.png"
        image = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8"
            "/x8AAwMCAO+aTc0AAAAASUVORK5CYII="
        )
        approved_digest = hashlib.sha256(image).hexdigest()
        articles[0]["blocks"][1]["asset_sha256"] = approvals["approved_assets"][asset] = approved_digest
        names = {VOL: "合成分册"}
        files, report = projection.assemble_public_reader(
            articles, [SECOND, FIRST], names, **approvals,
        )
        manifest = self.decode_runtime_assignment(files, "data/manifest.js", "SWHY_MANIFEST")
        search = self.decode_runtime_assignment(files, "data/search.js", "SWHY_SEARCH")
        self.assertEqual(list(row[5] for row in search), [FIRST, SECOND])
        self.assertEqual(search[0][3], "甲。\n乙。")
        self.assertEqual(report["sourceMode"], manifest["sourceMode"])
        self.assertEqual(report["releaseStamp"], manifest["stamp"])
        self.assertRegex(report["releaseSha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(report["articleIds"], (FIRST, SECOND))
        self.assertEqual({k: report[k] for k in (
            "volumeCount", "articleCount", "searchCount", "figureCount", "inlineAssetCount",
            "noticeCount", "modernNoteCount", "dataScriptCount", "imageCount",
        )}, {
            "volumeCount": 1, "articleCount": 2, "searchCount": 2, "figureCount": 1,
            "inlineAssetCount": 1, "noticeCount": 1, "modernNoteCount": 1, "dataScriptCount": 7, "imageCount": 0,
        })
        self.assertEqual(report["missingImagePaths"], (asset,))
        self.assertFalse(report["allImageBytesProvided"])
        self.assertNotIn(asset, files)
        with self.assertRaises(TypeError):
            report["articleCount"] = 99

        complete, complete_report = projection.assemble_public_reader(
            articles, [FIRST, SECOND], names, image_bytes={asset: image}, **approvals,
        )
        self.assertEqual(complete, {**files, asset: image})
        self.assertEqual(complete_report["missingImagePaths"], ())
        self.assertEqual(complete_report["imageCount"], 1)
        self.assertTrue(complete_report["allImageBytesProvided"])
        self.assertEqual(complete_report["releaseSha256"], report["releaseSha256"])

        for fault, supplied in [
            ("digest", {asset: image + b"corrupt"}),
            ("unused approval", {"assets/restored/unused.png": image}),
        ]:
            with self.subTest(fault=fault):
                with self.assertRaises(ValueError):
                    projection.assemble_public_reader(articles, [FIRST, SECOND], names,
                                                      image_bytes=supplied, **approvals)

        bad_bytes = b"not actually a PNG"
        wrong_signature = hashlib.sha256(bad_bytes).hexdigest()
        articles[0]["blocks"][1]["asset_sha256"] = approvals["approved_assets"][asset] = wrong_signature
        with self.assertRaises(ValueError):
            projection.assemble_public_reader(articles, [FIRST, SECOND], names,
                                              image_bytes={asset: bad_bytes}, **approvals)

    def test_public_assembly_rejects_inconsistent_notice_search_scope(self):
        articles, approvals = self.rich_fixture()
        approvals["approved_warnings"][0]["excludeFromSearch"] = False
        # The normalizer can describe this request, but the runtime always
        # omits notice-bound source from snippets. Do not quietly ship a mismatch.
        with self.assertRaisesRegex(ValueError, "search"):
            projection.assemble_public_reader(articles, [FIRST, SECOND], {VOL: "合成分册"}, **approvals)

    def test_author_search_is_opt_in_and_uses_canonical_byline_and_utf16_notice_safe_ranges(self):
        articles, approvals = self.rich_fixture()
        author = "甲乙𠮷"
        first = "甲。😀"
        articles[0]["author"] = author
        articles[0]["blocks"][0]["text"] = articles[0]["paras"][0] = first
        rich = projection.normalize_public_articles(articles, [FIRST, SECOND], **approvals)
        names = {VOL: "合成分册"}
        baseline = runtime.serialize_public_reader(rich["articles"], names)
        files = runtime.serialize_public_reader(rich["articles"], names, author_search=True)
        plain_manifest = self.decode_runtime_assignment(baseline, "data/manifest.js", "SWHY_MANIFEST")
        manifest = self.decode_runtime_assignment(files, "data/manifest.js", "SWHY_MANIFEST")
        fields = self.decode_runtime_assignment(files, "data/search-fields.js", "SWHY_SEARCH_FIELDS")
        search = self.decode_runtime_assignment(files, "data/search.js", "SWHY_SEARCH")
        self.assertNotIn("searchFieldsVersion", plain_manifest)
        self.assertNotIn("data/search-fields.js", baseline)
        self.assertEqual(set(files) - set(baseline), {"data/search-fields.js"})
        self.assertEqual(manifest["searchFieldsVersion"], 1)
        self.assertNotEqual(manifest["stamp"], plain_manifest["stamp"])
        self.assertEqual(files["data/search.js"], baseline["data/search.js"])
        self.assertEqual(fields, {FIRST: {"author": author, "bodyEnds": [len(first.encode("utf-16-le")) // 2 + 1]},
                                  SECOND: {}})
        self.assertEqual(fields[FIRST]["bodyEnds"], [5])  # Python code-point length here is only 3
        self.assertEqual(search[0][3], first + "\n乙。")
        self.assertNotIn("丙丁。", json.dumps([fields, search], ensure_ascii=False))
        self.assertNotIn("提示甲。", json.dumps([fields, search], ensure_ascii=False))
        self.assertNotIn(OFF_LIST, json.dumps(fields, ensure_ascii=False))
        with self.assertRaises(ValueError):
            runtime.serialize_public_reader(rich["articles"], names, author_search=1)


if __name__ == "__main__":
    unittest.main()
