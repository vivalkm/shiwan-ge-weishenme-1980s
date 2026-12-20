# OCR verification and editable-source migration

For work on OCR, proofreading, or the ebook build, read
`docs/ocr-verification-plan.md` and `docs/ocr-verification-status.md` first.
They record the agreed design, completed work, and the next resumable chunk.
Use [`docs/agent-handover.md`](docs/agent-handover.md) for the working-directory,
batch, validation, and handoff procedure.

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

Edit `ebook/source/articles/`, commit source and evidence, then use
`python -B ebook/tools/update_verified_reader.py --revision HEAD --sync-site-data`
when refreshing the tracked reader data. The historical C3 `swhy.py build`,
`export`, and `smoke` workflow is recorded in `docs/migration/publishing.md`.
The status tracker records the current next chunk. Before setting any source
verified, follow `docs/migration/page-mapping-and-review.md` and resolve linked
findings. Keep the C5 pilot evidence, including F001 and F002.
Never rerun the one-time importer to reset proofread sources, or invoke the
historical OCR builder as a normal publishing step.
Source-boundary changes require `review.py inventory --refresh` to
retain observations while reconciling page associations. For printed folios,
check that the saved tight crop actually shows the complete digits from the
original scan; a matching image hash alone does not establish what is visible.
If the digit is damaged, distinguish an inference from a direct reading and
require independently visible bracketing folios before inferring.
