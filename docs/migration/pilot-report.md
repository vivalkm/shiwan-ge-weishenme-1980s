# C5 scan-verification pilot

All seven batches are complete: 40 unique PDF pages across physics, chemistry,
mathematics, animals and plants. Fifteen complete articles have current,
hash-bound transcription evidence. Thirty-five pages have complete derived
article coverage; five viewed pages also contain unreviewed neighboring text.
The rest of the collection remains unverified. References and batch records are
under `ebook/review/pilot/` and `ebook/review/batches/`.

The pilot repaired missing words and punctuation, digit/symbol confusion,
misassigned authors, lost formulas, flattened numbered data and tables, diagram
labels mixed into prose, incomplete figures, and incorrect article boundaries.
It restored the absent physics opening and split the merged chemistry opening,
resolving F001 and F002. Existing stable article IDs were preserved; two new IDs
bring the collection to 1,830 articles. Thirty-two scan assets preserve complete
figures or difficult stroke/formula/table layouts. Historical scientific claims
and spellings were retained.

## Measurements and limits

`pilot-report.json` contains reproducible field-level differences, batch elapsed
times, rejected suspicions and second-pass discoveries. Run
`python ebook/tools/pilot_report.py` to regenerate it from retained inputs.

| Field | Baseline characters | Reference characters | Changed spans | Removed | Added |
| --- | ---: | ---: | ---: | ---: | ---: |
| Titles | 204 | 204 | 6 | 8 | 8 |
| Authors | 22 | 42 | 9 | 9 | 29 |
| Body | 12,835 | 13,024 | 190 | 109 | 298 |

These are SequenceMatcher-aligned changes to whitespace-stripped, previously
published text. Chemistry's split articles are recombined for comparison. They
are not minimum edit distances or OCR character-error rates. The missing physics
article's 1,205 body characters are a separate pipeline omission, excluded from
these repair counts. References were prepared by the same reviewer; this is not
an independent double-transcription benchmark. Residual error rates and review
precision/recall cannot be inferred.

Batch elapsed times range from 1.23 to 7.37 minutes, approximately 32.55 minutes
combined. They include rendering, layout restoration, tooling and bookkeeping;
they are not continuous proofreading time or a collection-wide forecast. The
sample deliberately includes difficult openings and structural errors and is
not random. Ten rejected suspicions and six second-pass discovery entries were
recorded, including a manual 丙/两 misreading, missing words, author clarification,
and clipped figure edges. These observations support a mandatory second pass;
they do not measure an independent miss rate.

All 1,920 original PDF, correction and illustration files still match the frozen
baseline. Publishing uses editable sources and does not reapply legacy patches.
Restored layout is supported in the reader and HTML export through explicit
blocks and hashed scan assets. Unicode approximations remain searchable while
exact stroke/formula layout is displayed from the scan.

Validation passed: 17 unit/integration tests, Node JavaScript syntax check,
hash-aware review checks, and `swhy.py build`, `export`, `smoke`. Generated data,
search and parsed HTML match all 1,830 source articles and 14 volume books.
Tests exercise repeatable publishing, restored page-map entries, HTML escaping
and structured-text round trips, unsupported formats, asset tampering, stale
review evidence and source preservation. These checks do not establish scan
fidelity beyond the named reviewed articles.

## Scaling into C6

Start with `C6-B001`: animals articles `004`–`008`, candidate PDF pages `23`–`34`
(printed 9–20). The batch manifest is prepared with input hashes; no review has
been claimed. Confirm actual boundaries before editing, including article 003's
shared ending page and article 009's starting context. Use smaller subchunks for
tables or complex diagrams. Preserve original wording, check every author and
figure, then recheck changed passages and image edges before sealing an article.

After each batch, update its manifest and the root status file. Build/export/smoke
checks establish publishing fidelity only. Independent clean-page sampling and
collection-wide closure remain C7 work; no publication-wide scan certification
is claimed by this pilot.
