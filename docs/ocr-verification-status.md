# OCR verification status

**Last checked:** 2026-12-19 (Pacific). The installed reader’s exact source revision is in its build marker.

The goal is a faithful digital edition of the 14 scanned books in the existing
reader. OCR verification, modern context, and publication are separate decisions.

## Current checkpoint

| Measure | Current |
| --- | ---: |
| Scan-verified original articles | 1,635 |
| Searchable reader entries, including two separately annotated readings | 1,637 |
| Figures in the reader | 2,590 |
| Sourced modern notes | 166 |
| Original errata shown alongside the text | 7 |
| Curated related-reading links | 46 |
| Review-index entries without a standard article route | 277 |

The baseline scan pass is complete with documented exceptions. The 277 entries
are 166 with active findings and 111 earlier partial reviews, not unread pages
or routine OCR fixes. The latest recheck found no byline-only cases or clear
scan-only restorations. No owner decision is pending for routine work.

## Work queue

| Workstream | Next action |
| --- | --- |
| Source fidelity | Check remaining high-value text, figure, and pronunciation discrepancies against the scans. Record original glosses and exact page references in the evidence, and check the reader renders the same pronunciation. |
| Unresolved entries | Use the review index and live findings. Revisit specific, solvable scan or article-boundary gaps; do not clear a separate hold from a title, category, or metadata alone. |
| Modern notes and related reading | Add material, primary-source-backed updates and useful links between stable article IDs. Prefer direct follow-ups over a shared keyword. Distinguish printed references from editorial recommendations. Seven ambiguous editorial pointers stay inactive until their destinations are proven. Keep both separate from the original text. |
| Canonical public reader | Reuse the verified builder’s article admission checks and a public-only field serializer. Test routes, search, and the absence of private review data before switching the live site. No live cutover yet. Continue dry runs and local checks, but before replacing the live reader, show the owner the included and excluded titles or counts, feature changes, and changes to URLs or scan access, then wait for approval. |

GitHub Pages `master` at `eb04aaa1` still uses unchanged baseline generated data
(live manifest `550747a0abd4`). The verified local bundle (`e179ea01`, fingerprint
`d0145082d1a91baa`) is private and not a deployment input; UI-only commits are
not corpus releases. Next, build one public artifact from approved verified
sources and check manuscript, figure, pinyin, notice, and index parity, plus
coverage of all legacy routes. Do not ship single-article fixes or publish
automatically.

## Review rules

- Compare text, symbols, figures, captions, and boundaries with the PDF itself.
  A passing build does not verify OCR. Do not guess missing text or bylines.
  An unclear byline alone does not block an otherwise verified article.
- Preserve the printed wording and show original errors or outdated facts
  separately. Keep modern notes visible in one consistently styled section.
  Put prominent safety notes next to the relevant text and explain why.
  Reassess vague flags in the actual article context; keep distinct unresolved
  issues recorded rather than treating every old flag as an OCR error.
- In the standard reader, show related articles only when there are usable links.
  Do not recap the opening paragraph; show modern notes before related reading.
- Use non-overlapping batches and one integration pass. Store precise evidence
  and findings in the review records, not as a running narrative here.

## Working reader and records

The public site has one reader at its root, with navigation fix `f545abfc` live.
The public OCR parity patch is interim, not the canonical publishing pipeline.

One registered Git worktree remains. Retain older `.work` snapshots that carry
review evidence; use only the current reader for day-to-day work.
Edit tracked files in place and use Git for history; use isolated temporary
test files or profiles only as needed and remove them when done, rather than
creating permanent reader copies.

Open `电子版/.work/verified-reader-current/index.html`. The exceptions
overview is `review-index.html` in the same folder. After committing a change,
refresh that one copy from the repository root:

```powershell
python -B 电子版/tools/update_verified_reader.py --revision HEAD
```

- [OCR workflow](ocr-verification-plan.md) and [reader roadmap](knowledge-library-plan.md)
- [C7 validation](migration/c7-validation-report.md) and [historical exception snapshot](migration/c7-unresolved-articles.csv)
- [Live batches](../电子版/review/batches), [scan evidence](../电子版/review/records), [open findings](../电子版/review/findings), and [modern note registry](../电子版/knowledge/modern-notes.json)

Replace the checkpoint and queue as work advances. Keep detailed changes in
Git and review records; use `git log -- docs/ocr-verification-status.md` for
history. The last full chronological tracker is in `139662f2`.
