# From verified books to a searchable library

Decision recorded 2026-12-15 during C6-B004. Keep article schema v1 through
proofreading. Preserve the original reading order and printed wording while
making every article independently addressable, searchable and discoverable
across volumes. Build the library from the verified sources after C7.

## Schema review

This snapshot covers all 1,830 sources in 14 volume manifests. It measures
structure and link resolution only. See the [OCR tracker](ocr-verification-status.md)
for actual scan coverage.

| Need | Available now | Decision |
| --- | --- | --- |
| Identity and order | Article `id`, volume `article_ids`, reader `sourceId` | Keep IDs immutable. Derive position from the manifest. Physics 121 already reads first. |
| Text and attribution | Title, verbatim author, ordered typed blocks with local IDs and PDF pages | Address a passage by article ID and block ID. Keep the credit verbatim. 513 blank credits are unknown until checked. Add normalized contributor identities separately. |
| Figures | 1,919 references in `source/context/illus.json` keyed by volume stem and legacy number, plus support for asset-bearing blocks | Join via source identity before sorting. Preserve captions, page references and available hashes. Give figures independent IDs when annotations need them. |
| Provenance | PDF identity and ranges, import or scan origin, review records and hashes | Use evidence-based effective review state from `review.py`. Keep Git and review history. A source status flag alone is insufficient. |
| Discovery | `publication` includes concepts, notes and suggested links. All article `cids` resolve among 26 concepts. `legacy_generated` contains imported derivatives. | Reuse these as candidates. Check relevance and currency separately from transcription. |
| Search and navigation | `source_build.py` emits article IDs but search rows and related links use volume and printed page. `assets/app.js` resolves pages via a single article index. | Carry the stable ID through hits, routes, recommendations and bookmarks. Retain pages for scan navigation. |

### Evidence for changing link handling

Grouping the current sources by PDF stem and printed start gives 1,830 unique
keys. All 5,484 imported links resolve by that key. Comparing stored link titles
with current targets gives 21 differences. Fourteen point to corrected Animals
titles (004, 005 and 017). The builder refreshes displayed titles automatically.
The other seven expose a more important problem.

The frozen baseline placed the merged Chemistry 001 on printed page 2.
After the split, `化学_1:001` begins on page 1 and `化学_1:136` begins on page 2.
A page-only lookup would send all seven legacy links to 136. The verified
reader keeps them inactive until their targets are confirmed. For example, the link from
`化学_2:028` about polymers and the one from `物理_1:115` about elementary
particles may need different destinations. A successful lookup cannot
establish the intended topic.

Pending editorial review before promoting these links to the new graph:
`动物_2:106`, `化学_2:028`, `医学_1:087`, `物理_1:115`, `物理_1:116`,
`物理_2:123`, `物理_2:124`. For each, choose 001, 136, both or neither
based on content. Preserve the original suggestion and record the decision.
This is a discovery issue outside the OCR findings queue.

During C6-B012, the bedbug article was restored as `动物_1:142`, starting at
printed page 111. Its body had been appended to the stink bug article
(`动物_1:062`, starts at 110), and its heading had been joined to the flea
article (`动物_1:063`, starts at 112). Three existing suggestions target that
flea page from `动物_2:016`, `物理_1:050` and `物理_2:074`. All three carry
the motion concept and retain the flea destination. No existing links targeted
the restored bedbug start. Two introductory paragraphs moved from the gall
aphid article (`动物_1:061`, starts at 108) to the stink bug article. Both
links to page 108 still resolve to gall aphids.

C6-B016 restored corn borer article `动物_1:143` from the appendix to
`动物_1:080` and flight sound article `动物_1:144` from the appendix to
`动物_1:082`. Existing starts were preserved. Six existing links to printed
page 140 name the silkworm moth article, which begins before 143 on the same
page. The builder and reader now resolve a shared start page to the first
article, while a search result opens its exact article by display position.
The seven links to printed page 144 continue to point to 082. No existing
page link targeted the newly restored flight sound start on page 145.

## During C6 and C7

Astronomy I C6-B156 split the legacy combined item `天文_1:110`, whose
printed start was 245. ID `天文_1:110` now starts on printed page 244
with the Altair and Vega article. The nebula article starts on printed
page 245 under the new stable ID `天文_1:137`. The existing incoming link
from `动物_2:128` still uses the combined title and targets page 245.
That page now opens the nebula article. The intended destination of the
old link remains ambiguous for the C7 link audit. Static HTML filenames
follow print order, so the new nebula article is exported as `111.html`
and subsequent filenames in this volume advance by one. Editable IDs
for those articles are preserved.

- Continue the [scan review workflow](migration/page-mapping-and-review.md).
  Preserve existing article and surviving block IDs. Assign fresh IDs to
  recovered material. Keep the manifest in print order.
- For splits, merges or changed starts, record old and new IDs and printed
  starts in the batch notes. Identify incoming `publication.links` by old
  volume and page, and flag uncertain destinations here. Check figure ownership
  and refresh inventory for changed boundaries. Resolve publishing errors before
  closing a batch. A changed final page alone needs no link audit.
- Capture original credits, caption text and block pages while viewing scans.
  Leave classification, interpretation and scientific updates for later.
  No metadata backfill, schema migration or re-verification is needed now.

## Proposed data model after verification

Keep editable JSON, figure assets and review evidence authoritative. Put
curated knowledge records and accepted suggestions in versioned files outside
`ebook/source/` and `ebook/review/`. Both trees participate in today's
publishing fingerprint. Make the database and indexes disposable build outputs.
Keep user data in a separate store that survives rebuilding the collection.

| Derived records | Keys and relationships |
| --- | --- |
| Volumes, articles, blocks, figures | Article ID as primary key, volume ID and display order, ordered blocks keyed by (article ID, block ID), source references and effective review status |
| Concepts and aliases | Stable concept ID, type (topic, entity or term), preferred label, aliases, optional broader concept |
| Article concepts | Article ID, concept ID, optional block anchor, relevance and evidence |
| Related articles | Source ID, target ID, relationship type, rationale, optional score and review decision |
| Enrichment and annotations | Article or block anchor, kind, text, provenance and revision. Modern scientific notes also need dated references. |
| Reader state | Local bookmarks, history and progress keyed by stable ID, with optional block anchor |

Track origin (legacy, human, model), generation time, method/model and version,
input digest, and decision (pending, accepted, rejected) per suggestion. Preserve
human edits across regeneration. Compute digests over the inputs each task
uses, including both endpoints for pairwise recommendations and vocabulary
version for tagging. A changed input makes affected suggestions stale. Keep
review history and suppress stale suggestions until refreshed or rechecked.
Use a separate digest for enrichment so a review timestamp cannot trigger
re-embedding and a topic edit cannot invalidate scan evidence.

## Handoff after C7

Read the final C7 report linked from the [verification tracker](ocr-verification-status.md).
Record the verified source revision, coverage totals and any unresolved exceptions
before starting the prototype. Recount articles, concepts and incoming links from
that revision. The figures above describe the C6 snapshot and may have changed.
Include any additional link decisions recorded during proofreading.

Start with stage 1 below. Track each stage here with its status, validation
results, open decisions and exact next action so the work can resume independently
of the OCR tracker.

## Delivery sequence

**Current delivery.** The private, article-only offline reader uses stable
article IDs, an in-memory SQLite build projection, and static search. It has
local bookmarks, a limited concept and related-reading pilot, and sourced
modern notes that stay visible and separate from the original text. See the
[verification tracker](ocr-verification-status.md) for live counts and issues.
Seven ambiguous legacy pointers remain inactive. The broader search comparison,
discovery features, navigation redesign, and publication are not complete.

The original sequence below records planned scope, including proposals superseded
by the current delivery decisions above. Regression cases include the split
Chemistry pair, restored Physics opening, and an illustrated Animals article.

1. **Identity and database.** Generate a read-only SQLite prototype from
   manifests, articles, figures and effective review records. Translate legacy
   links into candidates, flag ambiguous or missing targets, and resolve the
   seven cases above. Check counts against current manifests, foreign keys,
   exact Unicode, order and repeatable builds. Test a title change, insertion,
   shared page and split. Preserve old routes where unambiguous.
2. **Search and reader.** Return stable IDs for title, body, author, caption
   and keyword matches. Compare Chinese segmentation with substring search
   on short terms, phrases and scientific symbols. Evaluate SQLite FTS5 and
   prebuilt static indexes for accuracy, download size and offline use.
   Keep volume browsing, scan jumps and existing exports working.
3. **Knowledge enrichment.** Pilot a controlled vocabulary, aliases,
   summaries, reading difficulty and typed cross-volume links. Review a sample
   for relevance and missed connections before scaling. Display the reason for
   each suggestion and distinguish inferred from approved relationships.
4. **Discovery and personal features.** Add topic pages, clickable concepts,
   reading paths and local bookmarks. Evaluate semantic search and embeddings
   against a fixed set of reader questions before adopting them. Consider a
   graph view if it improves exploration.
5. **Optional modern annotations.** Show dated, sourced updates separately
   from the historical text. Verify that hiding them reproduces the original.

SQLite, the browser delivery format, AI providers and a server are open
implementation choices. Try static offline delivery first. Add a service only
if measured search, deployment or synchronization needs justify one.

### Mathematics I C6-B163–178 link checks

- Restored eight independently headed entries as stable Math I IDs 120–127 in scan order. Existing IDs and link destinations were not renumbered.
- Checked source links to corrected Math I titles. C7 should normalize legacy link text for 022 (printed 51), 030 (65), 049 (124), 052 (129), and 056 (139); the target page and stable ID are unchanged. The reader build derives visible link titles from the destination.
- Keep the distinct Astronomy I 110/137 legacy link disposition noted above.
