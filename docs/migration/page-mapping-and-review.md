# C4: PDF coverage and durable scan-review records

## Checkpoint and findings

The inventory contains all **3,820 actual PDF pages** across 14 volumes. The
legacy manifest's 3,623 digitized pages is a body extent, not the PDF total.
There are 197 preceding pages whose edition inclusion/classification remains
unknown. None have been silently excluded.

The first, middle and last body pages of each volume were inspected as rendered
full-page contact views with enlarged footers. All 42 printed page numbers agree
with the stored offsets. Four additional opening pages were inspected, producing
46 unique confirmed page mappings. A sampled offset is not a proof of all
intervening page mappings. No article transcription is marked verified.

Initial article ranges covered only 3,619 body pages. Visual inspection established
that four additional pages are body text and should be included, bringing the
intended body scope to 3,623 pages. Two high-priority findings remain open:

- **F001 / 物理_1:** PDF pages 15-17 (printed 1-3) contain an opening article
  about additional states of matter. The imported first article starts at printed
  page 4; neither that opening title nor distinctive terms were found in the
  source article files. Restore the missing article during C5 without renumbering
  existing stable IDs.
- **F002 / 化学_1:** the first source article is labelled as starting on printed
  page 2, but begins with text from printed page 1. It also merges the molecules/
  atoms title with the separate elementary-particles article starting on page 2.
  Verify boundaries and repair/split sources during C5.

These are source-boundary/content findings, not disagreements with the sampled
PDF-to-printed-page offsets. No book text or article boundaries were changed in C4.
Evidence and exact next actions live in `ebook/review/findings/`.

## Durable layout

- `review/coverage/<volume>.json`: every PDF page, size, rotation, embedded-text
  count, candidate printed number, candidate article IDs, inclusion decision,
  observed mapping and evidence record IDs. The original PDF hash is mandatory.
- `review/records/*.json`: mapping observations and article transcription reviews.
  Machine-readable contract: `review-record.schema.json` in this directory.
- `review/evidence/mapping/*.png`: the 16 inspected contact sheets, retained with
  SHA-256 hashes in their records. Original PDFs are also durable evidence.
- `review/findings/*.json`: unresolved/resolved findings with source/page scope,
  evidence references and next actions. Resolution needs a recorded explanation.
- `review/batches/C4-mapping-anchors.json`: completed mapping-only batch checkpoint.
- `review/history/coverage/`: old inventories archived when source-boundary edits
  require an explicit association refresh.

All these paths are outside ignored `.work`. Rendering caches can be regenerated;
decisions and evidence references must survive. The inventory is not overwritten
by rerunning `inventory`. It checks PDF identity/count and source extents first.

## Commands

From the repository root, install the standalone renderer only when PDF reading
or rendering is needed (publishing itself does not import it):

```powershell
python -m pip install --target ebook/.work/pdf-vendor --no-deps -r ebook/requirements-review.txt
python ebook/tools/review.py inventory
python ebook/tools/review.py check
python ebook/tools/review.py render --vol 数学_1 --pages 15,16 --dpi 300
python ebook/tools/review.py draft --article 数学_1:001
```

The renderer is pinned to PyMuPDF 1.26.7. Poppler was unavailable in this Windows
checkout, so page enumeration/rendering uses this local renderer. Rendered page
indices are always 1-based PDF page indices, not printed book page numbers.

`draft` creates an incomplete record with all checks false. It never edits the
source, marks a record verified, or adds the record ID to a source automatically.
`render` writes to ignored `.work/review-pages/`; do not reference cache-only
images as durable evidence. Reference the original PDF hash and full page number.
Put standalone close-ups under `review/evidence/`. If the restored PNG itself is
the exact scan crop, reference that single `assets/restored/` file in the
article record's `images` with its SHA-256 and source PDF page. Don't duplicate
the file. The review check verifies bytes and page scope, not visual fidelity
to the scan; the latter still requires comparison with the original PDF.

After intentionally changing an article's page range, block page references, or
volume membership, reconcile associations explicitly:

```powershell
python ebook/tools/review.py inventory --refresh
```

The old coverage is archived, the new candidate article/page associations are
computed, and observed page numbers, decisions and record IDs are retained.
Offset disagreements become explicit `needs_review` exceptions. A changed PDF
identity/count is not automatically migrated, because its old evidence may no
longer apply. Ordinary wording corrections do not invalidate the page inventory.

## Unreadable folios between visible page numbers

A single unreadable or contradictory folio may be recorded as `inferred` only when the
immediately preceding and following PDF pages have independent visible
folio evidence, both match the same offset, and the original article and
page sequence has been checked. Record the exact anchor pages and the human
continuity rationale. Leave `observed_printed_page` null and do not add a
visual mapping record for the missing digit. If the mark is legible but
contradicts the consecutive numbering, retain the observed digit and its
own durable evidence while labeling the consecutive logical position as
inferred. Inferences cannot support another inference.

An accepted inferred location can support a fully scan-compared article.
The local reader labels the inferred number. The visual mapping count
and the whole-page transcription completeness rule still require a
directly observed location that agrees with the expected position.

## Completing an article review

1. Resolve relevant open findings and confirm mappings for every page in the
   article's full range. Inspect full-resolution pages, including the article
   boundaries and adjacent content. Mapping-only contact sheets do not count as
   transcription review.
2. Edit the authoritative article and caption source files. Preserve historical
   wording. Record changed locations with before/after text and reasons.
3. Create/finalize an article record for the final content hash. Include reviewer,
   timezone-aware timestamp, method, all reviewed PDF pages and one `full_page`
   evidence entry per required page. All six checks must be true: title/author,
   body, formulas/tables, figures/captions, omissions/duplicates, and boundaries.
   A check can be true when a category is absent only after confirming that
   absence against the scan. Preserve unresolved readings rather than guessing.
4. Once complete, set record `result` to `verified`, with no unresolved items;
   set the source `verification.status` to `verified` and reference the active
   article record ID. Keep superseded records as historical evidence.
5. Run build/export/smoke. Publishing computes the effective state from evidence;
   it never trusts the source's requested flag alone or rewrites the source flag.

The reviewed-content hash includes article identity, title, author, all blocks
(including their explicit page references), source mapping fields and associated
figure/caption entries. Workflow flags, derived pinyin and modern publication
annotations are excluded. The record separately binds the original PDF hash.

Changing reviewed text, a caption, PDF identity or required evidence stops that
review from counting. A stale/incomplete requested `verified` flag produces
effective `needs_review`; bad structural evidence, changed PDFs or damaged
evidence files fail validation. Open findings linked to an article also prevent
it from counting as verified. A complete mapping record alone never verifies text.

`swhy.py status` and the generated manifest report effective counts, not merely
source flags. Page transcription counts are derived from associated articles;
the raw inventory's `transcription_status` stays `unreviewed` to prevent manual
assertions from being mistaken for validated evidence. `audit --preflight`
continues to fail while page mapping/coverage is incomplete; the 77 confirmed
anchors do not change that.

## Resume and remaining scope

C5 completed the 40-page pilot. F001/F002 are resolved, 15 articles have complete
review records, and 35 pages have derived full-article coverage. Sources now
include two restored/split article identities (1,830 total); the remaining 1,815
articles are pending. Structured plain blocks and hashed scan assets are supported
by publishing. See `pilot-report.md` for measurements and limitations.

Resume from the root status tracker and `review/batches/C6-B001.json`, not from
the original C4 findings queue. Its candidate animal pages require fresh boundary
confirmation before transcription claims. Existing C5 references are retained
under `review/pilot/`; never overwrite them by rerunning the importer.

For every later batch, retain exact article IDs, unique PDF page IDs, input hashes,
completed/remaining items, unresolved findings, validation and an exact next action.
Never turn unknown front matter into exclusions merely to improve completion
statistics. End-to-end completeness remains a C6/C7 requirement.

## Whole-page checks and resumable batches

From the repository root, run:

```powershell
python ebook/tools/review_batch.py resume C6-B001
python ebook/tools/review_batch.py compare C6-B001
```

Open the printed HTML path for a page-by-page comparison. A dot flags an open
finding. Click a scan to open it at its rendered size. Unassigned paragraph
pages appear as candidate text for comparison. Use `create` with a new batch
ID and `--articles` to prepare later batches from current ranges. Use
`checkpoint --note "exact next action"` after reviewing intended edits to accept
their current hashes and preserve the list of articles with current evidence.
Keep findings, blockers, and the root checkpoint current when pausing.

On each scan, identify every article fragment and figure before consulting the
candidate list. If there is an omission, record a finding and reconcile the
inventory. Once the scan and inventory agree and mapping is confirmed, save
the independent page decision with `account --page`, `--articles` (all observed
IDs) and `--note` (what appears on the page and any exclusions). Page completion
also requires current article evidence and no open findings on the page.
The historical count of 35 measured coverage by known articles. Whole-page
decisions are a separate measure and begin with the newly inspected page 23.

For new article seals, pass six explicit review decisions with reasons, one
observation per PDF page, and the list of changes. Use an empty change list
for a no-change review. Preserve uncertainties as open findings.

The scan-first sample in `pilot-sample.json` contains eight cropped passages.
Six matched after whitespace normalization. Mathematics PDF 16 differed only
in the Unicode encoding of the printed minus sign. Animals PDF 18 had one
wording mismatch, recorded as F003. The reviewer had prior pilot context, and
the sample tests excerpts. Independent full-page sampling remains C7 work.
