# C7 verification and validation checkpoint

- Working source fingerprint: `dcb7ae6330b290fafe3ee02d829eefbbbbc79e1700f57af43f6c3ec4b7e9d42d`.
- **1,617 of 1,902 articles are fully scan-verified.** 285 are not sealed, each with an existing recorded exception; no reason was invented to mark one verified.
- **2,843 of 3,820 original PDF pages** meet the whole-page transcription rule. 3,370 page-to-folio mappings have visual evidence. The 197 pages with unresolved inclusion are not counted as adjudicated.
- Source validation and reader build passed all 14 volumes; searchable rows: 1,902. In-memory HTML render/parse passed for all 1,617 verified articles. HTML was not rendered for held articles; no published files rebuilt in place. All 18 tests passed.
- No push, site deployment, or rights determination was performed.

## Independent rechecks

- Mathematics I: six previously sealed articles and 19 scan pages spot-checked. Restored two omitted Chinese characters in 004 and corrected four previously clipped or incomplete illustration crops in 019, 045 and 064.
- Plant II: six sealed articles sampled. Two imperfect figure crops in 001 and 127 were replaced with source-only crops preserving the complete art.
- Astronomy I: six dispersed sealed articles and 13 figure assets checked. Removed a misleading added caption on the original uncaptained drawing in 075. Preserved the unusual original wording in 052, recording it as historical rather than silently changing it.
- Physics II: four independently spot-checked sealed articles, nine figure hashes matched, no sampled discrepancies.
- Approved link cleanup replaced 12 Math I source labels while retaining volume/page destinations. The combined historic Astronomy link from 动物_2:128 still opens 天文_1:137 at printed 245. Whether its historic author intended 110, 137, or both remains ambiguous; no semantic retargeting was made.

## By volume

| Volume | Fully verified | Current stable articles | Visually mapped scan pages | Included scan pages | Unknown inclusion |
| --- | ---: | ---: | ---: | ---: | ---: |
| 动物_1 | 144 | 144 | 248 | 248 | 14 |
| 动物_2 | 145 | 145 | 235 | 235 | 14 |
| 化学_1 | 75 | 136 | 270 | 270 | 14 |
| 化学_2 | 72 | 121 | 234 | 234 | 13 |
| 医学_1 | 114 | 136 | 187 | 212 | 14 |
| 医学_2 | 74 | 125 | 131 | 209 | 14 |
| 地学_1 | 121 | 125 | 274 | 274 | 13 |
| 天文_1 | 132 | 137 | 308 | 308 | 14 |
| 数学_1 | 130 | 133 | 323 | 330 | 14 |
| 植物_1 | 125 | 147 | 257 | 303 | 15 |
| 植物_2 | 126 | 150 | 239 | 274 | 15 |
| 气象_1 | 133 | 142 | 248 | 266 | 15 |
| 物理_1 | 110 | 128 | 210 | 233 | 14 |
| 物理_2 | 116 | 133 | 206 | 227 | 14 |

## Follow-up

- See [unresolved articles](c7-unresolved-articles.csv) for the 285 open or explicitly deferred article records. Printed candidate pages in the file are not an assertion that those articles are verified. The review index currently contains 167 open findings.
- Archive holdings and unsafe or misleading historical procedures remain unchanged. Editorial decisions about a reader-facing treatment, the unadjudicated front matter and any publication rights must be handled separately before public release.
- A clean build or authoritative source file alone never means its text was compared with the scan. The figures above distinguish the two.
