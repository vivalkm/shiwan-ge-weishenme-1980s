# Publishing editable sources (C3)

This is the historical C3 workflow. The current reader workflow is in the
[README](../../README.md). The pre-migration corrections and generated exports
are available in Git revision `813e8335`. To replay the frozen C1 baseline, use
its capture revision `ed794f19`.

## Normal workflow

From the repository root:

```powershell
python ebook/tools/swhy.py setup
python ebook/tools/swhy.py build
python ebook/tools/swhy.py export
python ebook/tools/swhy.py smoke
```

`setup` needs only Python and `pypinyin==0.55.0` for this workflow. The package is
installed under ignored `.work/vendor`; dependencies are recorded in
`ebook/requirements-publish.txt`. macOS Vision, Swift and Poppler are not
required to publish edited text. Original PDFs and illustration assets remain
required reference inputs; validation checks their identities/references.

Edit `ebook/source/articles/<volume>/<NNN>.json`, not generated files. Edit
figure captions in `source/context/illus.json`. Then build, export and smoke.
No legacy correction patches are reapplied and no OCR cleanup is performed.
The complete editable-source hashes are included in the generated manifest
fingerprint. Source files are only read, never rewritten by publishing.

The importer and C1 baseline remain historical migration evidence. Their exact
equality checks naturally fail after publishing code/output changes or intentional
proofreading edits. Do not refresh the frozen baseline or rerun import to erase
those differences. Use source-based consistency checks for ongoing work.

## Commands and responsibilities

- `swhy.py build` / `build.py`: validate all selected source volumes/articles and
  generate reader volume data, catalog, search, concepts, illustration index and
  manifest. `source_build.py build --output-app <directory>` provides isolated
  output for review/testing. The default no longer requires OCR caches.
- `source_build.py check` / `build.py check`: validate sources and compare every
  generated data object to the expected source-derived object. No publication
  files are changed. Invalid sources, stale output and missing assets fail.
- `swhy.py export` / `export_html.py`: require current generated data before
  replacing article HTML, directory HTML and volume HTML. Explicit UTF-8 encoding
  supports Windows. This does not produce combined PDFs.
- `swhy.py smoke`: source/data consistency plus parsed HTML paragraph/title/author
  equality and local references for every article; all volume-book bodies/titles
  are checked too. This is not a certificate of scan fidelity.
- `swhy.py next`: recommends build/export if stale, otherwise points to the scan
  review tracker. It does not request OCR or legacy proofreading tasks.
- `swhy.py status`: reports editable article and evidence-validated scan-review counts plus build
  consistency. `audit --vol <volume>` validates collection source/data consistency;
  `--preflight` reports page coverage and fails while mapping remains incomplete.

Legacy OCR/proof/annotation mutation commands are blocked through `swhy.py` in
source mode. For historical investigation, standalone extraction scripts remain
available and `build.py --legacy-ocr` explicitly invokes the old reconstruction
path. That path writes legacy generated data, never editable sources; review its
output as proposals and republish from sources afterwards. No legacy command was
run during C3.

## Text and derived information

Titles, authors, paragraph text and figure captions are rendered verbatim, with
HTML escaping. Rendering does not filter captions, append title punctuation or
collapse source paragraph whitespace. Unchanged paragraphs reuse imported pinyin;
edited paragraph lists regenerate pinyin with the pinned package. Pinyin counts
are validated against Chinese character counts. Derived summaries and frequency
indicators refresh for changed text; publication annotations are preserved.

Stable source IDs remain separate from display order. Output navigation, TOCs,
cross-reference titles, page map indices and illustration article keys derive
from volume order. Page map entries are rebuilt from source ranges, including
restored articles; mapping evidence is tracked separately from those ranges.

All sources are validated before any publishing output is written. Data files are
replaced atomically and the manifest is published last. An interrupted run can
be rerun; `check` detects mixed/stale outputs. HTML export can likewise be rerun
after an interruption. No reviewed source text is reconstructed during a rerun.

## Current limits and next work

The C5 pilot restored two article identities: missing physics opening `物理_1:121`
and split chemistry opening `化学_1:136`. There are now 1,830 source articles;
15 have current complete scan-review evidence. Existing stable IDs are retained,
while display article numbers follow volume order.

The publisher supports paragraph, heading, caption, plain equation/table and
illustration blocks. Equations/tables retain whitespace in escaped `pre` elements.
An equation/table/illustration can carry a scan `asset` with `asset_sha256`;
the exact scan is displayed with searchable/screen-reader text. This preserves
stroke shapes and formula layouts that Unicode approximates. Images are checked
before publishing. Illustration blocks require an asset; unsupported formats
such as LaTeX fail explicitly. Context figures remain supported; restored figures
have hashes too. Changes to captions/figures invalidate the associated review.

New scan transcriptions use provenance `origin: scan_transcription` and null
published-path/hash fields, rather than inventing a published-text origin.

C4 added evidence-record/hash validation for the `verified` state. A source flag
alone never counts: complete current transcription evidence and confirmed page
mapping are required. Stale/incomplete claims derive `needs_review` in published
data without rewriting sources. See `page-mapping-and-review.md` for the review
workflow. After C5, 77 page mappings have visual evidence and 35 pages have
complete derived article coverage. Forty pilot pages were viewed, including
five pages containing adjacent unreviewed article fragments. The legacy `last`/`end`
fields are preserved as recorded; do not infer verified exclusive page boundaries
from their names.

## Validation evidence

- `test_import_source.py`: four migration safety/fidelity tests.
- `test_source_build.py`: disposable full-source copy, with original PDFs/assets
  linked read-only; edited title and prose reach reader/search/escaped HTML;
  edited Chinese receives aligned pinyin; OCR-like strings remain unchanged;
  repeat builds are identical and never change sources; unsupported formats and
  changed structured assets are rejected before writes; changed source makes
  previous output stale. Checks cover restored page-map entries and escaped
  heading/equation/table/scan-text round trips.
- Full build/export/smoke checks cover all 14 volumes and 1,830 articles after C5.
- `publishing-report.json` records baseline preservation and source integrity
  independently of regenerated output changes.
- `pilot-report.json` and `pilot-report.md` record the C5 scope, repair measurements,
  preserved originals, limitations and next resumable batch.
