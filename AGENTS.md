# OCR verification and editable-source migration

For work on OCR, proofreading, or the ebook build, read
`docs/ocr-verification-plan.md` and `docs/ocr-verification-status.md` first.
They record the agreed design, completed work, and the next resumable chunk.

For contextual review, follow [General guidance for reviewing context](docs/ocr-verification-plan.md#general-guidance-for-reviewing-context).

Before preparing a reader-facing article with risky historical wording or art,
follow [Editorial practice for risky historical wording](docs/ocr-verification-plan.md#editorial-practice-for-risky-historical-wording).

Update the status file after each chunk and before pausing. Record partial work,
validation, blockers, and an exact next action. Do not mark text as scan-verified
merely because it was imported or passed automated checks.

Keep source, code, and review checkpoints in Git. Keep one working offline
reader at `ebook/.work/verified-reader-current/index.html`; update that location
from the selected committed revision, not a sequence of permanent build folders.
A build may use temporary staging for validation. Do not delete older reader
copies as part of an ordinary update.

Editable article sources were initialized from the published text (C2). Publishing
now consumes those sources without reapplying legacy OCR cleanup or correction
patches (C3). Edit `ebook/source/articles/`, then use `swhy.py build`, `export`,
and `smoke`. See `docs/migration/publishing.md` for validation and limitations.
Never rerun the one-time importer to reset proofread sources, or invoke the
historical OCR builder as a normal publishing step. Read the status tracker for
the next chunk. C4 inventoried all PDF pages; C5 completed the 40-page pilot with
15 articles verified and 35 fully covered pages. Most text and mappings remain
pending; C6-B001 is prepared for animals articles 004-008. Before setting
any source verified, follow `docs/migration/page-mapping-and-review.md` and resolve
linked findings. F001/F002 were resolved during C5; retain their evidence.
See `docs/migration/pilot-report.md` for pilot limits and measurements.
Source-boundary changes require `review.py inventory --refresh` to
retain observations while reconciling page associations. For printed folios,
check that the saved tight crop actually shows the complete digits from the
original scan; a matching image hash alone does not establish what is visible.
If the digit is damaged, distinguish an inference from a direct reading and
require independently visible bracketing folios before inferring.
