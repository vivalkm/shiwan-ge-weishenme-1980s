# Ebook maintenance

For OCR, proofreading, or reader work, start with
[`docs/agent-handover.md`](docs/agent-handover.md) for the current workflow and
[`docs/ocr-verification-status.md`](docs/ocr-verification-status.md) for
unresolved articles and original PDF page references.

Check the original PDF for wording, figure placement, and article boundaries.
Use a sourced modern note for scientific context that readers need, and attach
any necessary safety reminder to the relevant paragraph or illustration.

Update the status file after each chunk and before pausing. Record partial work,
validation, blockers, and an exact next action. Do not mark text as scan-verified
merely because it was imported or passed automated checks.

Edit the released articles directly in `ebook/data/library/<volume>.json`.
Preserve stable article and block IDs. Keep existing pinyin in the corresponding
block, and revise it if the reading changes. The browser reads the JSON directly
over HTTP and derives the table of contents and search data in memory.
Use the actual English asset path in each image reference. Check the live JSON
references before moving or removing files under `ebook/assets/illus/` or
`ebook/assets/restored/`.

Start `python -m http.server 8000 --bind 127.0.0.1` from the repository root
and refresh `/ebook/` to verify edits. Keep one editable record per article.
Article edits do not require hashes, generated data, or a separate errata record.
Files under `ebook/review/` and the Python migration and build tools are
historical. Retain original PDFs and review evidence.
