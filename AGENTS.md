# Ebook maintenance

For work on OCR, proofreading, or the ebook reader, read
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

Edit the released articles directly in `ebook/data/library/<volume>.json`.
Preserve stable article and block IDs. Keep existing pinyin in the corresponding
block, and revise it if the reading changes. The browser reads the JSON directly
over HTTP and derives the table of contents and search data in memory.

Start `python -m http.server 8000 --bind 127.0.0.1` from the repository root
and refresh `/ebook/` to verify edits. Keep one editable record per article.
Article edits do not require hashes, generated data, or a separate errata record.
Files under `ebook/review/` and the Python migration and build tools are
historical. Retain original PDFs and review evidence.
