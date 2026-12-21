# Editable text and scan verification plan

## Agreed direction

Initialize authoritative, editable article files from the currently published
text in `ebook/data/vols/*.js`. Preserve the existing published wording and
already-applied corrections during this import. Proofread those source files
against the original PDFs. Future builds generate reader data, pinyin, search,
and HTML from the editable sources without changing their wording.

Raw OCR and layout extraction become import tools. Rerunning them should produce
proposed changes for review, never overwrite reviewed sources.

This file and `ocr-verification-status.md` are the persistent project memory.
Read both on resume; conversation history is not required.

The [knowledge library roadmap](knowledge-library-plan.md) records the schema
review and future webapp plan. During C6, follow its link checks when an
article splits, merges or changes its printed start.

## Known baseline

- 14 original scanned PDFs are present at the repository root.
- Published data contains 1,828 articles and 1,382,356 paragraph characters.
- The manifest reports 3,623 digitized pages; this is not independently verified
  PDF coverage or a count of all PDF pages.
- All 14 volumes have `proof.json` correction files.
- Raw OCR cache belongs under ignored `ebook/.work/ocr/` and is absent here.
- Historical OCR uses macOS Vision. The initial Windows checkout lacked the
  PDF/Python dependencies checked during review. C3 installed project-local
  pypinyin for publishing; PDF comparison dependencies remain future work.
- Published article data includes title, paragraphs, author, and article page
  ranges. It lacks original OCR line coordinates and cannot restore omitted text.
- The current builder combines reconstruction, automatic substitutions, layout
  filtering, correction patches, and publishing. Structural audit success does
  not establish scan fidelity.
- The first mathematics article has suspect symbols and apparent sentence gaps;
  these are candidates for comparison, not scan-confirmed corrections.

## Work chunks and completion criteria

| ID | Chunk | Completion evidence |
| --- | --- | --- |
| C0 | Review repository and agree on architecture | Findings and agreed design recorded here. |
| C1 | Define source schema and freeze baseline | Hashes of PDFs, published inputs and correction files; counts; schema; stable volume/article IDs; explicit provenance and unverified initial status. |
| C2 | Implement one-time source import | All 1,828 articles imported; titles, paragraphs, authors and relevant existing metadata preserved; exact text/count comparison against baseline. No legacy patches applied a second time. |
| C3 | Separate publishing from extraction | Build consumes editable sources without raw OCR; preserves source wording; generates required reader, pinyin, search and HTML outputs; legacy reconstruction remains an explicit import path. |
| C4 | Establish page coverage and review records | All PDF pages inventoried; article/page mapping checked with explicit exceptions; source text, captions, equations, tables and intentionally excluded material accounted for. Review records survive outside `.work`. |
| C5 | Complete a representative pilot | About 40 unique scan pages, including prose, illustrations, formulas, weak scans and article boundaries; reference transcription, evidence-backed fixes, false alarms, missed errors and review time recorded. |
| C5.5 | Validate the review workflow before scaling | Whole-page decisions, explicit article evidence, batch resume checks, scan/text comparison and a scan-first sample. |
| C6 | Verify the collection in small batches | Every volume has batch records covering all included pages/articles; discrepancies resolved or explicitly left open; corrected text saved in authoritative sources. |
| C7 | Validate and close the verification pass | Rebuilt output checked against corrected sources; changed passages rechecked against scans; clean-page sample independently checked; coverage and unresolved issues reported. |

C1 precedes C2, which precedes C3. C4 and C5 establish the review method before
scaling C6. C7 follows completion of the review batches. Do not recreate an
editable baseline from regenerated output after proofreading begins.

## Source and correction requirements

- Use stable article IDs independent of titles, which may need correction.
- Preserve article source page ranges and PDF identity; add paragraph/block page
  references when verified. Never invent precise provenance from coarse ranges.
- Store editable text separately from generated pinyin, summaries and indexes.
  Preserve existing illustrations, links and notes through migration.
- Keep historical spelling and scientific claims. Corrections restore the scan;
  modern scientific commentary stays separate.
- Omit standalone pronunciation glosses from reader body text. Record each
  scan-confirmed original gloss with its word, block and PDF page in the review
  evidence. The reader's pinyin option supplies reading assistance. Preserve
  romanization that belongs to prose, names, formulas or figure labels.
  During C7, reconcile inline pronunciation glosses retained by earlier batches
  and refresh the affected verification records before the final rebuild.
- Support titles, paragraphs, captions, equations, tables and missing blocks,
  rather than relying exclusively on short `from`/`to` replacements.
- The legacy correction files are preserved in Git revision `813e8335`. The
  editable text already incorporates the corrections applied at import.
- Persist review decisions with PDF page/crop reference, before/after text,
  reason, reviewer/method, timestamp and source revision/hash. Retain no-change
  reviews and unresolved readings too.
- Invalidate only affected review records when text or source PDF changes.
- Avoid the current build during baseline capture: missing OCR inputs prevent
  reconstruction, and a partial legacy build can remove other generated volumes.
- Keep the existing pause on generating combined PDFs unless explicitly requested.

## General guidance for reviewing context

**Start from inclusion.** This project is a faithful digital edition of a
historical elementary-school science series, written for roughly ages 8–12.
Preserve each independently titled article, its scientific question, historical
examples, wording, and figures where they can be included responsibly. Do not
silently rewrite the book into a modern textbook.

1. **Verify facts about the source, not reactions to the subject.** Compare the
   whole article, including surrounding sentences and figures, with the PDF.
   Ask what the author actually says, whether it is a claim, illustration,
   description, or instruction, and whether OCR changed its meaning. A topic
   being uncomfortable, controversial, or sensitive is not a transcription
   defect or a reason to withhold it.
2. **Separate source fidelity from today's science.** A statement can be
   faithfully transcribed and scientifically outdated. Keep it as historical
   wording; use a clearly labeled, sourced modern note to explain what is
   wrong or uncertain and why. Place a meaningful correction adjacent to the
   claim if readers might otherwise act on it. Do not add a precautionary
   callout where the scan shows only ordinary facts or a historical example.
3. **Require evidence for a continuing hold.** Recheck the actual passage rather
   than inheriting a title-based or category-level flag. Note the stable
   identity, page and block, reason, and review evidence; distinguish a
   faithfully described application from an actionable procedure. A legacy
   hold without supporting evidence is a recheck task, not a new verdict.
   Clear mistaken flags and restore the full text once the scan comparison
   supports it. When material genuinely cannot be shown responsibly, preserve
   the archive and record the narrow exception without hiding the reason.

## Editorial practice for risky historical wording

Default to an accurate digital edition, not a silently modernized one. Preserve
scan-checked historical wording, context, and illustrations when they can be
shown responsibly. Outdated terminology or a superseded explanation alone is
not a reason to omit an article. Record transcription fidelity separately from
whether advice is safe, current, or suitable for display. Discomfort,
controversy, or the mere mention of a sensitive subject is not a reason to
change the transcription or withhold an article. Ask what the passage
actually says and whether it enables harm, not how readers might feel
about the subject. Keep historical examples that name an application
without teaching a harmful method.

- **Distinguish ordinary classroom demonstrations from harmful instructions.**
  A standard school demonstration is not excluded merely because it can be
  repeated or needs supervision. Check the actual scale, purpose and context
  in the scan. Preserve the original when appropriate; where home imitation
  presents a risk, explain it beside the text and identify the supervised
  classroom or laboratory setting.
- **Make the issue visible at the point of reading.** Keep the article in its
  normal contents and reader route. Place a conspicuous, always-visible
  `安全提示 · 非原书内容` immediately before the statement or illustration a
  reader might copy. If it affects the whole reading, add a brief note near
  the top as well. A bottom note alone is not enough. Label editorial text
  separately from the original, and do not rely on color alone.
- **Explain why, not just what to avoid.** Identify the specific claim or
  historical method, say what makes it risky or misleading in plain language,
  and give a useful safer alternative or a link to current guidance where
  applicable. Distinguish a genuine historical observation from a safe method
  to repeat. Cite a reliable primary or authoritative source; distinguish
  established facts from uncertainties. Use ordinary modern notes for scientific
  updates that do not need a safety callout.
- **Keep context attached.** The warning must travel with the historical
  material in reader and print views. Don't show a passage or image that
  depends on its warning as an unqualified search snippet, preview, or export.
- **Be explicit about exceptions.** Where a warning cannot make actionable
  harmful details suitable for the reader, leave the archival original intact,
  record the affected passage or image and why it is withheld, and expose only
  appropriate non-procedural context. Keep that disposition in the review index;
  don't silently trim the original or mark an excerpt as the complete article.
- **Record and verify.** Log the stable article ID, PDF page and block or figure,
  warning rationale, citations, and reader disposition. Confirm the reader's
  actual output separates original from editorial text and shows the warning
  before the passage or image it applies to. For example, the sunspot article
  retains the historical reference but the adjacent note explains why apparent
  dimness is not proof that the eye is protected.

## Efficient comparison method

Render scans once at about 300 DPI and cache them; zoom/crop ambiguous material.
Compare the current editable text with scan images using an independent OCR or
image-reading pass to identify candidates. Align blocks while allowing paragraph
reflow; retain meaningful numerical, punctuation and symbol differences.

Prioritize omissions, duplicate lines, reading order, equations, quantities,
captions, article boundaries and text touched by broad legacy substitutions.
Recognizer agreement lowers priority but does not establish accuracy. Every
included page receives a comparison pass, including checks for material missing
from the article files entirely. Calibrate tooling on C5 before choosing a
collection-wide engine or estimating total effort.

Use a side-by-side scan/text view with discrepancy navigation and durable review
decisions. Image caches may live in `.work`; canonical text, coverage, decisions
and unresolved issues must not exist only there.

## Batch size and pause/resume rules

For C6, start with at most 10 articles or approximately 20 unique scan pages per
batch, whichever limit is reached first. Reduce size for equations or damaged
pages. Freeze exact article IDs and PDF page IDs in each batch record; neighboring
articles can share a page, so deduplicate page coverage across batches.

Each batch records: ID, volume, article IDs, PDF page IDs, input hashes, status,
completed items, remaining items, findings, changed files, verification evidence,
unresolved issues and exact next action. Use statuses `pending`, `in_progress`,
`blocked`, `done`. Import completion is distinct from scan verification.

Before stopping, save all durable artifacts and update the status tracker. On
resume, inspect the working tree and referenced artifacts, validate the recorded
input hashes, then continue from the first incomplete item. Do not repeat
completed work unless its inputs changed or new evidence warrants review.

Continue routine verification batches without waiting for another user prompt.
Save an exact checkpoint after each batch and ask only for decisions that
require the user's input.
