# OCR verification status

Last checkpoint: 2026-12-15 (America/Los_Angeles).

## Resume here

The user approved the editable-source direction and requested durable planning
and chunk tracking. C1-C4 are complete: sources/publishing are migrated, all 3,820
PDF pages are inventoried, durable review validation exists, and 46 page-number
mappings initially had visual evidence. C5 is complete: P01-P07 are done
(40 unique viewed pages; 15 complete articles verified). F001 and F002 are
resolved. Current validated totals: 1,830 sources, 77 page mappings with
visual evidence, 35 pages with complete derived transcription coverage. Viewed
context pages are not automatically transcription-verified.

**Exact next action** — confirm F003 at higher zoom on animals PDF 18 and
resolve it, then run `review_batch.py resume C6-B001` and start the complete
comparison of article 004. The shared PDF page 23 now has an explicit content
inventory covering articles 003 and 004. At C5 close, all 17 tests, JavaScript
syntax checks and full build/export/smoke passed;
pilot measurements are saved in
`migration/pilot-report.json` and explained in `migration/pilot-report.md`.
`C6-B001` is prepared and pending (animals 004-008, candidate PDF 23-34). Batch manifests
under `电子版/review/batches/` and references under `电子版/review/pilot/` record
individual progress. No OCR rerun or combined-PDF generation was performed.
Use `review.py inventory --refresh` after source boundary changes.

## Chunk tracker

| ID | Status | Progress / evidence | Next action |
| --- | --- | --- | --- |
| C0 | done | Reviewed OCR, builder, correction flow, audit and published data; agreed design is in `ocr-verification-plan.md`. | None. |
| C1 | done | `migration/baseline.json`: 3,816 file hashes, 14 PDFs, 1,828 article hashes, 1,382,356 paragraph characters and 16,361 proof entries. Format/schema and import checks saved. Baseline recheck passed. | None. |
| C2 | done | 1,847 source files: 1,828 articles, 14 volume manifests and 5 context snapshots. Full article hash reconstruction, schema checks, illustration references and unchanged frozen-input checks pass; evidence in `migration/import-report.json`. | None. |
| C3 | done | Default build reads sources; reader/search/HTML rebuilt. Four migration tests, isolated edit/publish integration test, and full 1,828-article/14-book smoke checks pass. Evidence: `migration/publishing-report.json`. | None. |
| C4 | done | 3,820 pages inventoried; 46 mappings visually checked across 14 volumes; 16 evidence sheets, hash-aware review records, 11 safety tests and full publishing checks pass. 197 front pages remain unknown; unsampled mappings/text remain unverified. Findings F001/F002 open. Report: `migration/page-mapping-report.json`. | C5 must resolve/prioritize findings and continue actual page/text review. |
| C5 | done | P01-P07 done: 40 viewed pages, 15 verified articles, 35 fully covered pages. F001/F002 resolved. References, measurements and 32 restored assets retained; 17 tests and full build/export/smoke pass. | Continue C6-B001. |
| C5.5 | done | Page completeness and resume checks, comparison HTML, scan-first excerpts from eight pilot pages. F003 open. 14 verified articles, 31 pages covered by known articles, zero complete pages under the new rule. | Resolve F003 and resume C6-B001. |
| C6 | pending | C6-B001 prepared with input hashes: animals 004-008, PDF 23-34. No C6 text reviewed yet. | Confirm scan boundaries, then review complete articles in small subchunks. |
| C7 | pending | No final validation performed. | Rebuild and validate after review. |

## Volume queue

All rows below refer to scan verification, not whether published text exists.
Create individual batch records before starting a volume; record exact IDs and
page coverage rather than treating a whole volume as one indivisible task.

| Volume | Articles in current output | Status | Batch checkpoint |
| --- | ---: | --- | --- |
| 动物_1 | 141 | in_progress | P04: 001-003 verified. C6-B001 (004-008) pending. |
| 动物_2 | 141 | pending | 3 mapping anchors checked; no transcription batches yet. |
| 化学_1 | 136 | in_progress | P02/P06: 001, 136, 002, 003 verified; F002 resolved. |
| 化学_2 | 120 | pending | 3 mapping anchors checked; no transcription batches yet. |
| 医学_1 | 132 | pending | 3 mapping anchors checked; no transcription batches yet. |
| 医学_2 | 120 | pending | 3 mapping anchors checked; no transcription batches yet. |
| 地学_1 | 119 | pending | 3 mapping anchors checked; no transcription batches yet. |
| 天文_1 | 136 | pending | 3 mapping anchors checked; no transcription batches yet. |
| 数学_1 | 119 | in_progress | P03: 001-002 verified. |
| 植物_1 | 136 | in_progress | P07: 001-002 verified. |
| 植物_2 | 144 | pending | 3 mapping anchors checked; no transcription batches yet. |
| 气象_1 | 137 | pending | 3 mapping anchors checked; no transcription batches yet. |
| 物理_1 | 121 | in_progress | P01/P05: 121, 001-003 verified; F001 resolved. |
| 物理_2 | 128 | pending | 3 mapping anchors checked; no transcription batches yet. |
| Total | 1,830 | in_progress | 15 articles verified in pilot; remaining 1,815 pending. |

## Checkpoint template

Append or link one record per implementation chunk or review batch:

```text
ID:
Status: pending | in_progress | blocked | done
Scope: exact article IDs and PDF page IDs, or implementation deliverables
Input revision/hashes:
Completed:
Remaining:
Changed files / evidence:
Validation performed and result:
Unresolved findings / blockers:
Exact next action:
```

## Checkpoint history

- 2026-12-15, C5.5 done. Added batch creation, resume, checkpoint and scan/text
  comparison commands. Whole-page decisions now require scan observations
  and agreement with source ranges. Tested a missing neighbor on animals
  PDF 23, then saved the actual two-article observation. It remains incomplete
  while 004 is pending. A scan-first sample of eight excerpts found one
  wording mismatch, F003, and a minus-sign encoding difference. F003
  temporarily invalidates the review of animals 001. All 18 tests passed.
  Explicit stale input and stale evidence checks also rejected bad checkpoints.

- 2026-12-15, process review only. Source/build and review checks passed.
  All five C6-B001 article input hashes matched. Spot-checked math PDF 17-18
  and chemistry PDF 23. In memory, dropping 004 from animal PDF 23's candidate
  list made the existing coverage predicate count the page as complete.
  The saved association is correct. The 35-page count measures coverage of
  known articles. Recommend a separate whole-page omissions check, validation
  of batch inputs and decisions on resume, and a blind second reading of a
  small sample before scaling. No article, evidence or batch status changed.

- 2026-12-15, C5 done: Completed seven pilot batches covering 40 unique PDF
  pages across five volumes. Fifteen complete articles have current evidence;
  35 pages have complete derived article coverage. Restored missing physics
  opening 121, split chemistry 136, repaired missing words, authors, symbols,
  formulas, numbered data, footnote/table structure and figures. F001/F002 are
  resolved. There are now 1,830 authoritative sources and 32 restored assets;
  existing stable IDs were preserved. Added structured-block rendering, explicit
  scan provenance and asset-hash checks. Seventeen tests, Node syntax check,
  review validation and full build/export/smoke passed, including all 1,830
  article and 14 volume-book HTML texts. All 1,920 original PDFs/corrections/
  illustrations still match baseline hashes. Report: `migration/pilot-report.md`
  and `.json`; retained references/baselines and individual records are under
  `电子版/review/`. Metrics describe repairs to published text, not OCR CER or
  independent residual-error estimates. Same-reviewer second passes found errors
  and crop issues; independent sampling remains C7 work. C6-B001 is prepared
  pending: animals 004-008, candidate PDF 23-34. No blockers; remaining 1,815
  articles, unsampled page mappings and 197 unknown front pages remain pending.

- 2026-12-14: Saved the agreed migration/verification plan, phase tracker,
  volume queue, batch sizing and resume protocol. Added root `AGENTS.md` so
  future OCR/build sessions discover these records. Only documentation changed.
- 2026-12-14, C1 done: Added standard-library-only `电子版/tools/baseline.py`,
  captured `docs/migration/baseline.json`, and saved `source-format.md` plus
  `article.schema.json` in the same directory. Baseline capture and independent
  check agree on all 3,816 files and per-article inventories. Schema JSON parsed
  and required-field contract checked. In-memory negative checks confirmed
  changed-file detection and refusal to overwrite the baseline. Existing PDFs, published text, assets,
  corrections and exports were only read. No blockers for C2; raw OCR remains
  unavailable but is not required for importing published text. Exact next action
  is recorded above. No articles have been verified against scans.
- 2026-12-14, C2 done: Added `电子版/tools/import_source.py` and four safety
  tests in `test_import_source.py`. Imported all 14 volumes / 1,828 articles /
  1,382,356 paragraph characters and retained 1,892 illustration references.
  Independent `check` validated all 1,847 source files; a second `import` created
  zero files and validated all existing files. All frozen inputs stayed identical.
  `docs/migration/import-report.json` records canonical per-source hashes.
  Every article remains unverified with no invented paragraph page coordinates.
  New tool files are intentional additions relative to C1; original baseline
  hashes were not refreshed. C3 is pending, so existing publishing commands do
  not yet read the editable sources. Exact next action is recorded above.
- 2026-12-14, C3 done: Added `source_build.py`, `source_checks.py`, publishing
  integration tests and pinned pypinyin dependency. Default `build.py` and
  `swhy.py build` publish sources; HTML export no longer imports the OCR builder.
  Updated next/status/setup/audit/smoke and blocked legacy correction/extraction
  commands through the source-mode entry point. Historical reconstruction remains
  explicit via `build.py --legacy-ocr` and was not run. Reader captions and title
  punctuation are no longer filtered/added; paragraph whitespace is preserved.
  Full build/export/smoke passed; all 1,828 article paragraphs/titles/authors and
  all 14 volume-book paragraphs/titles were checked. The isolated edit test
  passed with new pinyin, exact reader/search/HTML text, repeatable outputs,
  unchanged sources, invalid-input refusal and stale-output detection. All 1,847
  source hashes and 1,920 original PDF/correction/illustration hashes still match
  migration evidence. No scan verification claimed. See
  `migration/publishing-report.json` and `migration/publishing.md`.
- 2026-12-15, C4 done: Added `review.py`, review-record schema, pinned standalone
  PDF renderer and 11 evidence/invalidation tests. Inventoried all 3,820 actual
  PDF pages (zero embedded text characters), preserving 197 unknown preceding
  pages. Source extents initially associated 3,619 body pages; four unassociated
  pages were visually confirmed as body material. 46 page mappings were checked
  in total; all agree with sampled offsets. Retained 14 mapping records and 16
  evidence images outside `.work`, plus a completed mapping-only batch checkpoint.
  Recorded F001 (missing physics opening article) and F002 (chemistry opening
  mapping/merged articles), both open for C5. No book text/source fields changed.
  All 1,847 source hashes still match import evidence. Publishing now derives
  verification counts from current evidence; stale or mapping-only claims cannot
  count as verified. Added safe association refresh retaining observations and
  archiving old coverage. Updated publishing integration tests, full build/export/
  smoke and resume checks passed. Mapping preflight still correctly fails for
  incomplete overall coverage. Full report and next actions are in
  `migration/page-mapping-report.json` and `migration/page-mapping-and-review.md`.
