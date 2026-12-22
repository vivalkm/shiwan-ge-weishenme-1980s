# OCR verification status

**阅读器数据入口**：书架直接读取 `ebook/data/library/` 下每册的 JSON。切换时对照了现有 1,888 篇的正文、插图和搜索范围，待审清单不变。先以 10 篇在桌面和手机验证，再验收完整 14 册。更新文章后刷新本地 HTTP 阅读器即可。

The goal is a faithful digital edition of the 14 scanned books in the existing
reader. OCR verification, modern context, and publication are separate decisions.

## Current checkpoint

| Measure | Current |
| --- | ---: |
| Articles in the reader | 1,891 |
| Scan-verified original articles | 1,889 |
| Articles added by the maintainer, independent scan review pending | 2 |
| Searchable reader entries | 1,891 |
| Figures in the reader | 2,983 |
| Dated modern notes | 291 |
| Original errata shown alongside the text | 0 |
| Curated related-reading links | 46 |
| Historical entries without an available reader article | 36 |

Eight of these old IDs are complete splits whose originals are already readable.
One more, Medicine II 070, is intentionally archived by the owner’s decision;
the standard reader retains the verified Medicine I 105 version. This leaves
27 legacy rows remain outside the reader.

Progress against the original 277 unresolved records (checkpoint `8ede4e0b`):
241 now have a full-text route, including 2 added by the maintainer. For 8 more,
the independent originals are
available through verified splits, and 1 was intentionally archived by the
owner. The other 27 are still open (13 editorial holds and 14 earlier-batch
exceptions). These totals were reconciled by stable ID using the frozen
checkpoint and current review index; no later entries were added to the 277.
The review-index count tracks old IDs without a public route, not missing
independent articles. Old combined records can remain archived after their
verified component articles have been published; the index links those articles
without publishing the old record again. Where all native originals have a
verified reader link, the index labels the old row as complete rather than
placing it back in the queue.

The baseline scan pass is complete with documented exceptions. Keep open
findings distinct from reader availability: a route can show an explicitly
labeled, reviewed excerpt without admitting an archived full text.
Assign distinct unresolved originals in review-index order to parallel reviewers.
Admit each verified original as it clears review, then assign the next. If
the next article cannot be completed from the scans, record the exact page and
question for manual review rather than counting a partial fix as admission.

## 人工接手清单

当前阅读器已收录 1,891 篇。以下 27 条仍无独立阅读页，按册和稳定编号列出。已拆分并全部收录的 8 条旧记录，以及按决定仅存档的医学下册 070，不在此清单。

清单按当前阅读器核对。编辑保留 13 条、早期批次例外 14 条，为旧记录的归类。涉及正文的人工复核位置见下表。

### 化学上册（11）

- `007` 空气里有些什么东西？
- `033` 煤气是从哪里来的？
- `041` 金属都能跟酸反应吗？
- `061` 气体能溶解在固体里吗？
- `069` 照相用的闪光灯，为什么一亮就熄了？
- `081` 什么金属最轻？
- `108` 怎样人工合成金刚石？
- `125` 为什么平常总是把黄磷放在水里？
- `127` “鬼火”是怎么回事？
- `128` 鞭炮点燃后，为什么就噼噼啪啪地响？
- `129` 为什么焰火有各种各样的颜色？

### 化学下册（3）

- `036` 棉花为什么能制炸药？
- `061` 汽油、酒精能结冻吗？
- `073` 甘油为什么能润肤？

### 医学下册（3）

- `062` 为什么有的人头发会突然成片脱落？
- `099` 为什么要打预防针？
- `101` 为什么种牛痘后会发痒？

### 植物下册（5）

- `054` 为什么发霉或发芽的花生不宜吃？
- `060` 为什么蓖麻要分批收获？
- `061` 为什么蓖麻籽不能吃？
- `093` 枇杷、桃、杏的种仁为什么不宜生吃？
- `128` 为什么能以菌治虫？

### 物理上册（3）

- `059` 为什么薄壳型屋顶特别坚牢？
- `083` 火箭和导弹是一回事吗？
- `086` 为什么一般飞机希望飞得高，有的飞机却要飞得低？

### 物理下册（2）

- `126` 原子弹和氢弹有什么不同？
- `127` 什么是中子弹？

本轮用原 PDF 逐篇重核正文与图文，并在篇目实际进入阅读器后更新清单。旧审校结论不作为采信依据。化学上册 108 已独立查看 PDF 229–231，按读者指示跳过，仍留在清单。

**维护者手动收录。** 动物上册 049《为什么蟑螂爬过的食物上，有股难闻的气味？》和气象 132《气象与战争有什么关系？》已随 `f830b6c0` 进入书架。两篇计入收录总数，独立 PDF 复核状态保留。

**物理上册 045 已收录。** 对照 PDF 91–93（原书 77–79）核实七段正文与两端篇界，改正标题中的「炮简」，把误挂的上篇署名换回王燮山，并恢复 PDF 92 的原图。桌面和手机均验证了旧页码入口、作者检索、原图、原有拼音和篇末补注。

### 剩余篇目复核位置

下表是本轮筛查和此前直接看原页时定位的复核点。页码为各册 PDF 的一基页序。范围用于定位，部分篇目在确认需要人工复核后即停止比对。

| 册与篇号 | PDF 页 | 复核点 |
| --- | --- | --- |
| 化学上册 007、033、041、127 | 32–34、91、105–106、266–268 | 有害或可燃气体的产生、旧实验或处理做法 |
| 化学上册 061、069、108 | 138–139、155、231 | 爆炸实验、早期闪光配料或工业爆炸做法 |
| 化学上册 081 | 176–178 | 武器技术段 |
| 化学上册 125 | 263 | 旧书中的定量中毒叙述 |
| 化学上册 128、129 | 269–270、271–272 | 火药和焰火装置的成分或使用细节 |
| 化学下册 036、061、073 | 91、138–139、160 | 爆炸物或燃烧武器做法 |
| 医学下册 062 | 115–116 | 含有害成分的历史药方与用量 |
| 医学下册 099、101 | 174、177 | 历史病原体实验和接种细节 |
| 植物下册 054、128 | 118、256 | 产毒霉菌生长条件或微生物传播做法 |
| 植物下册 060、061、093 | 131–132、132–135、192–193 | 含毒材料的采收、处理或定量毒理内容。060 的作物正文止于 PDF 132 页上方，下面是独立的 061 |
| 物理上册 059、083、086 | 115–116、173、181 | 活体负重演示、历史武器构造或军事规避细节 |
| 物理下册 126、127 | 235、236 | 核武器内部结构与配图 |

**化学上册 125 待人工复核。** 已在 PDF 第 262 页（原书第 248 页）确认篇首位于上篇署名之后，并读到 PDF 第 263 页的跨页续文。篇首有关由红磷转成白磷的叙述是定性概述。第 263 页（原书第 249 页）中段另有关于白磷摄入致死量和旧式火柴的定量说法。人工复核从这一段开始；该篇仍在清单，未计入全文核对或收录数量。

**C8-B548：地学 118 全文收录。** 独立逐页比对 PDF 280–284（原书 267–271），分开误并的两段，恢复一张完整的卫星数据流程原图。通过桌面和手机阅读器验证，已进入目录和搜索数据。

**C8-B549：化学上册 024 全文收录。** 独立核对 PDF 71–73（原书 57–59），补三处漏字，将重复署名移出正文，并恢复两幅原图。历史进窖建议及相关图旁展示现代安全说明，相关正文可检索。桌面和手机均通过验收。

**C8-B550：气象 137 全文收录。** 独立核对 PDF 279–281（原书 264–266），补五处漏字，分开一处合并的段落，将两幅原图恢复到对应段落旁。桌面和手机均核实原图与行内提示，相关正文可检索。

**C8-B551：化学下册 048 全文收录。** 对照 PDF 113–114（原书 100–101）核实全篇五段和史山署名，修正四处文字或标点。保留两幅原图，将第二幅放回对应段落旁，删去旧图集中的重复图和误图注。桌面和手机均通过原图、拼音与补注验收，并核实目录与搜索索引。

化学下册 061（PDF 137–139）及 073（PDF 159–160）复核到可操作的武器或爆炸内容，暂留清单。

**原页复核（2026-12-21 晚，太平洋时间）**：这轮以正文和图的语境复核旧标签，不以题名或关键词定性。化学上册 081（PDF 176–178）确有具体武器技术段，紧接的钛篇已是独立收录；化学上册 024（PDF 71–73）的问题是末段与图直接示范危险入窖判断，不是缺氧原理。物理上册 059（PDF 115–117）的蛋壳和屋顶受力原理无碍，但篇首文字和原图明确邀请在活龟身上做负重演示，并非单纯观察。植物下册 054（PDF 117–119）整体是防霉科普，但中段额外给出足以用于产毒霉菌生长的定量条件；059–060（PDF 129–132）分别含具体的出苗预处理和成熟种子采收操作，**两篇没有教提取毒素**，PDF 132 的毒理正文属于相邻 061。另核对化学上册 061（PDF 138–139）：所指段落确为可照做的爆炸实验，并非事故回顾。医学上册 102（PDF 180–181）确实以历史叙述写成，并未直接要求读者模仿，但含可复做的活体实验；原篇止于印刷第 167 页叶永烈署名处，旧篇界多列了一页。以上未更改原文，不另造节选，也不计入收录进展。

**C8-B536：医学上册 102 全文收录。** PDF 180–181（原书166–167）核对十三段、署名及篇尾，补两处漏字；末段单独附现代反流和旧用药提示，保留全文。

**C8-B537：植物上册 060 全文收录。** PDF 142–144（原书127–129）独立恢复褚瑞芝的八段原文，补两处漏字。两篇已上线的相邻夜花文章不改，不把它们的插图错挂到本篇。

**C8-B538–539：植物上册 007、医学上册 117 全文收录。** 各保留一幅原图；原书「莽」的注音按拼音开关呈现。两篇的现代提醒均放在文末，不改原文。

**C8-B540–541：植物上册 055、物理上册 103 全文收录。** 复原五组原图和印刷篇界，现代提醒均放在文末。

**C8-B542–543：植物下册 124、医学下册 084 全文收录。** 正文按原 PDF 核对，三幅原图完整保留；传播原理与现代防护说明分开，后者放在文末。

**C8-B544–545：医学下册 057、098 全文收录。** 恢复皮试篇两幅原图，并在两篇文末分别补充现代诊疗及急救提示。

**C8-B546：植物下册 059 全文收录。** 照原页保留五段及两幅原图，署名由误串的前篇作者改回陆时万；文末说明蓖麻籽不可食用。

**C8-B547：化学下册 043 全文收录。** 对照印刷第 90–91 页核实九段及原图，补两处漏字，篇末另附现代安全说明。另核对化学上册 007 和物理上册 059 原页，仍保留在待审清单，未改正文及原档。

## Work queue

| Workstream | Next action |
| --- | --- |
| Source fidelity | Check remaining high-value text, figure, and pronunciation discrepancies against the scans. Record original glosses and exact page references in the evidence, and check the reader renders the same pronunciation. |
| Unresolved entries | Prioritize getting the verified scientific text into the reader. Recheck the specific passage rather than inheriting a legacy label. Outdated claims and ordinarily unsafe examples are not grounds to exclude an otherwise verified article: keep the original and explain in a clearly labeled safety or modern note. Where actionable harmful instructions cannot be reproduced, keep the original in the archive; do not create or admit an excerpt without a separate editorial decision. |
| Modern notes and related reading | Add material, primary-source-backed updates and useful links between stable article IDs. Prefer direct follow-ups over a shared keyword. Distinguish printed references from editorial recommendations. Seven ambiguous editorial pointers stay inactive until their destinations are proven. Keep both separate from the original text. |
| Reader | Maintain one reader from the editable sources on local `master`. Refresh the existing build after a content change. |

## Article-by-article modern notes

Review every verified reader article's main claim and supporting evidence. Add
a dated, cited note when it makes a material correction, addresses significant
uncertainty, or contextualizes a historical practice that could mislead readers.
Record articles reviewed with no note needed. Keep existing safety annotations
and recheck prior dated notes against this standard as their articles come up.
Use the stable article ID and current verified fingerprint. Use the verified
transcription for this pass and leave scan review to the separate OCR workstream.

| Batch | Article IDs | Status |
| --- | --- | --- |
| MN-001 | `动物_1:001`–`动物_1:005` | Written and source-checked. |
| MN-002 | `动物_1:006`–`动物_1:009` | Written and source-checked. |
| MN-003 | `动物_1:010`–`动物_1:012` | Written and source-checked. |
| MN-004 | `动物_1:013`–`动物_1:019` | Seven new notes. The references cover respiration, feeding, locomotion, pearl formation, boring and ink defense. |
| MN-005 | `动物_1:020`–`动物_1:027` | Seven new notes. Rechecked `动物_1:023` against the original studies, retained its count and clarified the joint mechanism. |
| MN-006 | `动物_1:028`–`动物_1:033` | Six new dated notes. For `动物_1:029`, PDF 71 (printed 57), added a sourced warning before `p005` and excluded that block from search previews because it gives outdated wound care advice. |
| MN-007 | `动物_1:034`–`动物_1:040` | Six new notes. Rechecked and updated `动物_1:039` against the flight study and added evidence on color discrimination. |
| MN-008 | `动物_1:041`–`动物_1:048` | Eight new notes. After checking the scan, added contextual warnings and excluded unsafe historical advice from search previews for `动物_1:041` (`p006`, PDF 91 / printed 77) and `动物_1:045` (`p004`–`p005`, PDF 97–98 / printed 83–84). |
| MN-009 | `动物_1:049`–`动物_1:058` | Nine new notes for 050–058. The reader does not admit 049 while [F183](../ebook/review/findings/F183.json) remains open. After checking PDF 118 (printed 104), added a warning at `动物_1:058` `p005` and excluded the historical pesticide advice from search previews. |
| MN-010 | `动物_1:059`–`动物_1:066` | Seven new notes. `动物_1:061` reviewed with no note needed for its account of sumac, moss and gall formation. For `动物_1:066`, added a warning at `p001` and protected `p001`–`p003` from search previews because the historical text invites observation with a dead bird and describes handling animal carcasses. |
| MN-011 | `动物_1:067`–`动物_1:074` | Five new notes. `动物_1:070` and `动物_1:072` reviewed with no note needed for basking and adult butterfly diets. Rechecked `动物_1:071` against Giraldo et al.'s 16-species comparison and retained the note. |
| MN-012 | `动物_1:075`–`动物_1:082` | Five new notes. `动物_1:078`, `动物_1:080`, and `动物_1:081` reviewed with no note needed for larval reserves, adult feeding, and bag construction. Added adjacent safety context and protected the dated advice in `动物_1:077` `p008` and `动物_1:082` `p002`–`p003` from search previews. |
| MN-013 | `动物_1:083`–`动物_1:090` | Six new notes. `动物_1:086` and `动物_1:089` reviewed with no note needed for flesh fly larviposition and mosquito mating swarms. |
| MN-014 | `动物_1:091`–`动物_1:098` | Three new dated notes. Retained `动物_1:093` after checking the original dance study. Added a contextual warning before `动物_1:091` `p004` and protected that block from search previews. `动物_1:092`, `动物_1:096`, and `动物_1:098` reviewed with no note needed for honey bee stings, parasitoid wasps, and ant navigation. |
| MN-015 | `动物_1:099`–`动物_1:106` | Six dated notes. Retained the note in 104 after checking the coelacanth and pike studies. Reviewed 100 without adding a note: the account presents the use of ants and the measured effect as a historical field report. Edge verified all eight routes at desktop and mobile widths, including the retained card at 104 and the route without a note at 100. |
| MN-016 | `动物_1:107`–`动物_1:114` | Five new notes. Retained 108 after checking the evidence for chemical light production and luminous symbionts. Reviewed 107 and 113 without a new note: the original gives plausible fish entry routes and distinguishes different responses to lights. Edge verified all eight routes at desktop and mobile widths, including the retained card at 108 and the two routes without notes. |
| MN-017 | `动物_1:115`–`动物_1:122` | Eight dated notes on cave habitats, buoyancy, migration, fish passage, spawning, shark reproduction, stingray injuries, and electric organs. Added adjacent safety context in 121 `p001` and 122 `p006` and excluded those passages from search previews. Edge verified all eight reader routes at desktop and mobile widths, including warning placement, and checked that the protected passages are absent from search previews. |
| MN-018 | `动物_1:123`–`动物_1:130` | Five dated notes. Reviewed 124 (historical gear selection), 125 (several plausible reasons for jumping), and 128 (pond polyculture and stocking constraints) without adding notes. Added adjacent safety context to 129 `p004` and protected the historical chemical advice in search previews. Edge verified all eight routes at desktop and mobile widths, including the warning placement in 129 and the exclusion of its protected passage from search previews. |
| MN-019 | `动物_1:131`–`动物_1:137` | Seven dated notes on eel sex change, goldfish selection, flying fish takeoff, air breathing, barotrauma and live transport, otoliths, and flatfish metamorphosis. Edge verified all seven cards, displayed text, and citation links at desktop and mobile widths. |
| MN-020 | `动物_1:138`–`动物_1:144` | Four new dated notes. Rechecked 138 and clarified how the remora disc grips. Retained 144 after checking both butterfly studies. Reviewed 142 without a new note because the text already explains why cool conditions reduce the energy demand during fasting. Added safety context to 141 `p002` and `p005` and excluded the protected passages from search previews. Edge verified all seven reader routes at desktop and mobile widths. The pufferfish warning displays once, both protected passages retain adjacent context, and neither appears in search previews. |
| MN-021 | Starts at `动物_2:001` | Read the verified text of 《为什么说鱼类是两栖类的祖先？》 and review the claims about the origin of tetrapods. The Animals I follow-up for held 049 remains in F183. |

**Parallel modern-context review (MN-P01, 2026-12-21):** added six dated notes for 天文 I 003/007, 地学 I 002/008, and 气象 I 005/010. Rechecked the existing 地学 I 006 note against IERS and its cited paper; retained it without adding a duplicate. No original text or admission status changed.

**Parallel modern-context review (MN-P02, 2026-12-21):** added dated notes for 天文 I 008 (circumpolar stars) and 气象 I 001 (the age of Earth and the rise of atmospheric oxygen). No original text or admission status changed.

### Editorial re-review against Animals I 043

Use the revised Animals I 043 note as the model. Read the whole verified
article and check each claim that materially affects its answer. Explain the
mechanism or evidence in plain language. Give distinct corrections their own
paragraphs when useful. Remove notes that repeat an adequate explanation.

| Batch | Range | Status |
| --- | --- | --- |
| MN-R01 | Animals I 001–058 | Rechecked 44 dated notes. Clarified 007 (coral and symbiotic algae), 027 (how hermit crabs obtain shells), and 040 (cuticle hardening). Removed 047 (the original already explains the observed dipping) and 053 (the original explains the digging valves and soil selection). Retained the other 39, including the revised 043. Edge verified six edited, retained, or cleared routes at desktop and mobile widths. |
| MN-R02 | Animals I 059–098 | Rechecked 28 dated notes. Revised 085 (carriage versus infection), 093 (how the dance encodes location), 094 (queen longevity and worker reproduction), and 095 (self-pollination, fruit set, and the field comparison). Removed 075 because the original already describes local nerve function and identifies the long survival time as a single observation. Retained the other 23 and the contextual safety rows. Resume MN-015 at 099. Edge verified the four revised cards and the cleared 075 route at desktop and mobile widths. |

The dated registry started this pass with 169 of 1,862 reader articles covered.
The reader now has 1,888 articles and 290 dated notes. The first twenty
batches have 100 retained additions after the re-review, with eighteen further
articles reviewed with no note needed. The parallel reviews added eight notes
outside Animals I. Eight of the 169 earlier notes have been reviewed in the
Animals I pass, leaving 161 on that checklist.

Re-review of Animals I 001–058: checked all 57 dated notes against the
corresponding verified text. Retained 44 that correct a substantive point,
supply important evidence, or address an outdated practice. Removed 13 whose
main purpose was to repeat or expand on explanations the book already gives.

| Removed article IDs in Animals I | Reason |
| --- | --- |
| 004, 011, 012, 015 | Sponge feeding, development in the mother snail, and locomotion of snails and mussels were already explained. |
| 021, 022, 025 | The old notes mainly restated shrimp development, crab foaming, and mitten crab migration. |
| 035, 037, 038 | The added detail did not change how the original distinguishes spiders from insects or explains insect senses and sound. |
| 046, 048, 051 | The original already distinguishes the dragonfly's two movements, covers the mayfly stages, and explains termite dispersal. |

Validation for MN-001 through MN-003: the reader build emitted 181 dated notes.
Edge displayed the correct article, note and citation links on all 12 routes
at desktop and mobile widths. The 169 pre-existing generated notes matched
their previous records. Python and JavaScript regression tests passed.

Validation for MN-004: the reader build emitted 188 dated notes, and Edge
verified the seven article routes, note text, and reference links at desktop
and mobile widths.

Validation for MN-005: the reader build emitted 195 dated notes. Edge verified
all eight routes, including the updated crab locomotion note, at both widths.

Validation for MN-006: the reader build emitted 201 dated notes. Edge verified
all six note routes at both widths. The single warning precedes the historical
passage in Animals I 029, and the passage is excluded from generated search data.

Validation for MN-007: the reader build emitted 207 dated notes. Edge verified
all seven routes and reference links at desktop and mobile widths.

Validation for MN-008: the reader build emitted 215 dated notes. Edge verified
all eight routes at desktop and mobile widths, including one complete warning
per affected article and the reminder link in Animals I 045. The historical
advice blocks are absent from generated search data.

Validation for MN-009: the reader build emitted 224 dated notes. Edge verified
all nine updated routes and citations at both widths. Animals I 058 has one
warning before the historical advice, which is absent from search data. Animals
I 049 still resolves only to a held identity.

Validation for MN-010: Edge verified all seven note routes and citations at
both widths. Animals I 066 has one warning beside the historical invitation;
the protected text is absent from the generated search data.

Validation for the 001-058 re-review: the generated registry dropped from 231
to 218 as expected. Edge verified the 13 article routes without dated notes
and that retained notes still display at desktop and mobile widths.

Validation for MN-011: Edge verified five new notes and the retained
Morpho note with their citations at desktop and mobile widths. The two
reviewed articles marked no note needed have no dated registry row.

Validation for MN-012: Edge verified the five note routes and citations at
both widths. The silkworm and caterpillar warnings display before the affected
blocks, and their historical advice is excluded from generated search data.

Validation for MN-013: Edge verified the six note routes and citations at
desktop and mobile widths. The two reviewed routes without notes opened
their expected articles.

Validation for MN-014: Edge verified the three new notes and the retained
honey bee note with citations at desktop and mobile widths. The wasp warning
was displayed once before the historical advice, which is absent from search
data.

## Scan follow-up checkpoint

- [C8-B535](../ebook/review/batches/C8-B535.json) — 植物 II 051《赤豆、绿豆生了虫怎么办？》，对照 PDF 111–113（原书 96–98）核对全文、署名与原图；历史专业熏蒸说明前加现代安全提示，关闭 F037。

- [C8-B534](../ebook/review/batches/C8-B534.json) — 植物 II 122《为什么“隔夜愁”的番茄能变成“百日鲜”？》，对照 PDF 241–243（原书 226–228）核对全文和原图；区分现代果实贮藏原理与旧工业处理，在原文相关位置加醒目安全提示，关闭 F051。

- [C8-B532](../ebook/review/batches/C8-B532.json) — 物理下册 124《原子能可以控制吗？》对照 PDF 230–232（原书 216–218），核对全文及原图。核对五段、署名和反应堆原理图；公开版保留民用原理说明。

- [C8-B531](../ebook/review/batches/C8-B531.json) — 化学上册 134《夜光表为什么会发光？》对照 PDF 281–282（原书 267–268），核对全文及原图。保留历史说明，校正同位素上标与正文，并在末段加旧表安全提示。

- [C8-B533](../ebook/review/batches/C8-B533.json) — 化学上册 130《氯气、高锰酸钾和食盐为什么有杀菌能力？》对照 PDF 273–275（原书 259–261），核对全文及原图。恢复两幅原图；旧清洗建议前加现代食品卫生提示。

- [C8-B530](../ebook/review/batches/C8-B530.json) — 植物 II 133《庄稼田里为什么要点“黑光灯”？》对照 PDF 265–266（原书 250–251）核完四段，补回末句和一幅原图、去掉误挂上篇图；旧农药段加提示，关闭 F056。

- [C8-B529](../ebook/review/batches/C8-B529.json) — 物理 I 050《杂技演员为什么能用头顶住从高处落下的坛子？》对照 PDF 99–100（原书85–86），核完六段，恢复两幅原图；随文说明勿模仿与平均力不是撞击安全判据，关闭 F073。

- [C8-B528](../ebook/review/batches/C8-B528.json) — 植物 I 099《洋金花为什么能麻醉？》对照 PDF 241–243（原书226–228），恢复独立原文六段、朱承伟署名、原书图及莨菪注音；另加曼陀罗中毒与现代用药补注，关闭 F024。

- [C8-B527](../ebook/review/batches/C8-B527.json) — 植物 II 123《为什么大蒜有抑菌作用？》对照 PDF 244–245（原书229–230），独立校对五段、卞咏梅署名和鱼与大蒜原图；旧健康说法另加现代补注，关闭 F052。

- [C8-B526](../ebook/review/batches/C8-B526.json) — 医学 II 118《为什么断手可以再植？》，PDF 213–216／印刷 199–202。逐段校订，核实鲍约瑟署名及邻篇篇界，恢复三组原图，关闭 F171。按本次编辑决定正常收录历史原文和原图。

- [C8-B525](../ebook/review/batches/C8-B525.json) — 医学 II 112《什么叫针刺麻醉？》，对照 PDF 199–202（印刷185–188）校订十段、恢复两幅原图及图注，全文收录；历史临床叙述旁另加现代麻醉提示，关闭 F169。

- [C8-B001](../ebook/review/batches/C8-B001.json) — 物理 II 083，PDF 151，把篇名的「乌儿」改为「鸟儿」，恢复第一段后的无图注插图。F092 保持待审。
- [C8-B002](../ebook/review/batches/C8-B002.json) — 植物 II 066，PDF 141，修正两处「英」为「荚」，并核对无图注插图。F042 保持待审。
- [C8-B003](../ebook/review/batches/C8-B003.json) — 植物 I 007，PDF 29–30，恢复图注「萝芙木」，记录原书注音 mǎng。F009 保持待审。
- [C8-B004](../ebook/review/batches/C8-B004.json) — 物理 II 084，PDF 153／印刷第 139 页：核实 p002 的原书注音「铋〔bì〕」并保留原页证据。正文里的独立 OCR 注音尚未移除；F093 仍待审，本篇不升格为全文已核对。
- [C8-B005](../ebook/review/batches/C8-B005.json) — 植物 I 001（PDF 16）与 002（PDF 19）：按原页位置各把一张图移到 p002 和 p003 之间，并移除篇末重复项。002 的振动图仍留在篇末，未改其位置；原有全文核对结论保留。
- [C8-B006](../ebook/review/batches/C8-B006.json) — 地学 I 092（PDF 226／印刷 213）：还原 p001 中原书的「一幅幅」；地学 I 101（PDF 246／印刷 233）：把已有插图放回 p003 之前。两篇沿用既有全文核对证据。
- [C8-B007](../ebook/review/batches/C8-B007.json) — 植物 I 053，PDF 128／印刷 113：按原页从左到右修正图注为「石榴 · 梨花 · 迎春花」。只核对图注，F011 和原有待审状态保留。
- [C8-B008](../ebook/review/batches/C8-B008.json) — 植物 II 123，PDF 243／印刷 228：在 p001 的「黑暗的地方，」和「新的叶绿素」处补回两个「的」和一个逗号。只核对这段，F052 保留，不改篇目边界或相邻内容。
- [C8-B009](../ebook/review/batches/C8-B009.json) — 气象 I 136，PDF 277／印刷 262：正本篇名「消薯」改为「消雾」，只核对篇名；F064 仍开放，正文和收录状态不变。
- Plant II 123 follow-up: the verified split article Plants II 153 already has the uncaptained seedling drawing immediately after p001 and has both 的 and the comma. Do not duplicate the drawing in the combined archive; F052 remains open.
- [C8-B010](../ebook/review/batches/C8-B010.json) — 地学 I 118，PDF 283／印刷 270：遥感数据处理图的三处标注改为「视频磁带」「数据处理系统」「已曝光的胶片」。不改正文、相邻插图或收录状态。
- [C8-B011](../ebook/review/batches/C8-B011.json) — 植物 I 080，PDF 193／印刷 178：按原书篇名在问号前补回右引号。F016 保留，正文和收录状态不变。
- [C8-B012](../ebook/review/batches/C8-B012.json) — 植物 I 069，PDF 166／印刷 151：恢复完整蒸腾对照图（太阳、阔叶植物和仙人掌），去掉误当图注的正文 OCR。原图没有图注；F015 保留，正文和收录状态不变。
- [C8-B013](../ebook/review/batches/C8-B013.json) — 物理 II 095，PDF 172／印刷 158：p004「效应相互抵消、因此，物在」改回「效应相互抵消。因此，物质在」。F095 保留。
- [C8-B014](../ebook/review/batches/C8-B014.json) — 化学 I 007，PDF 32–33／印刷 18–19：p001 开篇按原书还原「在瑞典的一个药房里」和「瓶瓶罐罐」。只核对开头一句，暂不收录。
- [C8-B015](../ebook/review/batches/C8-B015.json) — 物理 II 086，PDF 156／印刷 142：p001「荧光灯而发光效率高」改回「荧光灯的发光效率高」。F094 保留。
- [C8-B016](../ebook/review/batches/C8-B016.json) — 植物 I 124，PDF 290／印刷 275：p001「生长的环境条件」与「植物最丰富的地区」各补一个「的」。F028 保留。
- [C8-B017](../ebook/review/batches/C8-B017.json) — 化学 II 022，PDF 61／印刷 48：橡胶制品图没有原书图注，清空误收的正文片段，插图和收录状态不变。
- [C8-B018](../ebook/review/batches/C8-B018.json) — 植物 II 042，PDF 96／印刷 81：清空甘薯田垄图误收的正文片段；原图无独立图注，F035 保留。
- [C8-B019](../ebook/review/batches/C8-B019.json) — 气象 I 137，PDF 279／印刷 264：在 p001「航海、灌溉、发电」中补回顿号。F065 保留。
- [C8-B020](../ebook/review/batches/C8-B020.json) — 化学 II 049，PDF 116／印刷 103：铅笔图无独立图注，清空误收的正文和署名；正文与署名原位保留。
- [C8-B021](../ebook/review/batches/C8-B021.json) — 化学 II 082，PDF 174／印刷 161：去掉误收的正文，按原图录入瓶身标签「糖」「木糖醇」。
- [C8-B022](../ebook/review/batches/C8-B022.json) — 植物 II 108，PDF 218／印刷 203：两张瓠瓜图均无独立图注，清空误收的 p001、p003 正文片段；F049 保留。
- [C8-B023](../ebook/review/batches/C8-B023.json) — 化学 II 018，PDF 52／印刷 39：发光塑料图没有独立图注，「39」是页码，已清空误录。
- [C8-B024](../ebook/review/batches/C8-B024.json) — 化学 II 104，PDF 212／印刷 199：蛋壳放大图无独立图注，清空误收的正文「洞！」。
- [C8-B025](../ebook/review/batches/C8-B025.json) — 物理 II 004，PDF 19／印刷 5：在 p001 后恢复原书无图注的热水瓶插图；不改正文，F084 保留。
- [C8-B026](../ebook/review/batches/C8-B026.json) — 植物 II 122，PDF 241／印刷 226：篇名「陽夜愁」改回「隔夜愁」，并补上「百日鲜」之后的右引号；F051 保留。
- [C8-B027](../ebook/review/batches/C8-B027.json) — 物理 I 119，PDF 242／印刷 228：按两块图牌还原声速、光速算式及 ✓／×，去掉误收的正文；F083 保留。
- [C8-B028](../ebook/review/batches/C8-B028.json) — 化学 I 036，PDF 96／印刷 82：在 p002 与 p003 之间恢复左上角葡萄糖插图；保留图内标签，不另造图注。正文、下方独立插图和收录状态不变。
- [C8-B029](../ebook/review/batches/C8-B029.json) — 物理 I 103，PDF 208／印刷 194：上方插图图注「超声波清选器」改回「超声波清洗器」。另对照化学 I 036 的 PDF 95–96，p002 跨页正文与原书一致，无需改动。
- [C8-B030](../ebook/review/batches/C8-B030.json) — 物理 II 119，PDF 219／印刷 205：p001 补回「多的可达」里的「的」。
- [C8-B031](../ebook/review/batches/C8-B031.json) — 化学 II 008，PDF 30／印刷 17：补录图内「腈纶」标签。
- [C8-B032](../ebook/review/batches/C8-B032.json) — 化学 II 069，PDF 151／印刷 138：按瓶身标签将「厉樟醇」改回「芳樟醇」。
- [C8-B033](../ebook/review/batches/C8-B033.json) — 植物 II 030，PDF 73／印刷 58：篇名「脱缄」改回「脱绒」。
- [C8-B034](../ebook/review/batches/C8-B034.json) — 植物 II 054，PDF 117／印刷 102：篇名「发篝」改回「发霉」。
- [C8-B035](../ebook/review/batches/C8-B035.json) — 植物 II 133，PDF 265／印刷 250：篇名「黑光灯」后的右引号按原书补回。
- [C8-B036](../ebook/review/batches/C8-B036.json) — 化学 II 098，PDF 205／印刷 192：插图只标「乙烯」；清除误收进图注的作者署名，正文及署名不变。
- [C8-B037](../ebook/review/batches/C8-B037.json) — 化学 I 134／135，PDF 281–282／印刷 267–268：将错挂在激光篇的夜光表插图归还 134，去掉误收正文的图注；两篇仍待审。
- [C8-B038](../ebook/review/batches/C8-B038.json) — 物理 I 034，PDF 71／印刷 57：按原书篇名将「潜水無」改回「潜水艇」，只修篇名，F072 保留。
- [C8-B039](../ebook/review/batches/C8-B039.json) — 物理 I 035，PDF 74／印刷 60：潜水员图没有图注，清空误收的 p002 正文片段；原文保留，F068 不变。
- [C8-B040](../ebook/review/batches/C8-B040.json) — 植物 I 119，PDF 284／印刷 269：椰果插图没有独立图注，清空误收的正文；插图、正文和 F027 不变。
- [C8-B041](../ebook/review/batches/C8-B041.json) — 植物 I 090，PDF 218／印刷 203：花瓶插图无图注，清空误收的两段正文片段；相邻图、正文及 F018 保留。
- [C8-B042](../ebook/review/batches/C8-B042.json) — 化学 II 068，PDF 148／印刷 135：恢复被裁掉的完整动物插图，按原图从左到右录入「灵猫、麝、抹香鲸」。下一页插图和收录不变。
- [C8-B043](../ebook/review/batches/C8-B043.json) — 化学 II 105，PDF 214／印刷 201：蛋剖面图的「沈巴」和「蛋売」改回「泥巴」「蛋壳」；相邻图不改。
- [C8-B044](../ebook/review/batches/C8-B044.json) — 物理 I 059，PDF 116／印刷 102：补回小孩踩壳图，恢复穹顶顶部和云。两幅都无图注；出处未明的线稿和 F074 原样保留。
- [C8-B045](../ebook/review/batches/C8-B045.json) — 化学 II 024，PDF 65／印刷 52：将图中「茨粒」改回「橡胶颗粒」，不改其余文字。
- [C8-B046](../ebook/review/batches/C8-B046.json) — 化学 II 101，PDF 209／印刷 196：恢复完整厨房插图，图注仅录图内「盐」字。前页两幅番茄图留待单独核实归属。
- [C8-B047](../ebook/review/batches/C8-B047.json) — 植物 I 063，PDF 155／印刷 140：图注只保留「春化」，不再把相邻「摘蕾」并入。
- [C8-B048](../ebook/review/batches/C8-B048.json) — 植物 I 092，PDF 222／印刷 207：图中只保留「花苞」「花茎」两项标注，去掉误收正文。
- [C8-B049](../ebook/review/batches/C8-B049.json) — 化学 I 075，PDF 166／印刷 152：补回铁桶和卷材图，无图注，不猜段落位置；同页车前草图留原样。
- [C8-B050](../ebook/review/batches/C8-B050.json) — 化学 II 101，PDF 208／印刷 195：两幅番茄图都在该篇标题之前，且已正确收录于 100。取消 101 的重复挂载，保留真正的厨房图。
- [C8-B051](../ebook/review/batches/C8-B051.json) — 植物 II 108，PDF 218／印刷 203：以完整原图替换被截掉下半截的长瓠瓜图，保留空图注和同页另一图。
- [C8-B052](../ebook/review/batches/C8-B052.json) — 物理 I 046，PDF 93／印刷 79：在 p001 后补回两个孩子看不倒翁的原图，无图注，F071 保留。
- [C8-B053](../ebook/review/batches/C8-B053.json) — 化学 II 012，PDF 38／印刷 25：恢复完整农用薄膜原图，包括两位工人和前景薄膜卷。原图没有图注。
- [C8-B054](../ebook/review/batches/C8-B054.json) — 物理 I 012，PDF 37／印刷 23：用完整原页裁图恢复并排两幅车图，保留图内标注，不新增图注。F067 不变。
- [C8-B055](../ebook/review/batches/C8-B055.json) — 植物 I 007，PDF 29／印刷 14：补全萝芙木枝叶和原书图名，保留 F009 原有证据及待审状态。
- [C8-B056](../ebook/review/batches/C8-B056.json) — 气象 I 128，PDF 263／印刷 248：补回建筑图下方独立的无图注仪器图。原有两图、正文和 F059 不变。
- [C8-B057](../ebook/review/batches/C8-B057.json) — 化学 II 037，PDF 93／印刷 80：补全棉花图下半部，按原图录入「一般棉花」「医用棉」。
- [C8-B058](../ebook/review/batches/C8-B058.json) — 植物 I 093，PDF 228／印刷 213：还原艾草的全株和「艾」字；相邻菖蒲图不改，F020 保留。
- [C8-B059](../ebook/review/batches/C8-B059.json) — 物理 I 107，PDF 216／印刷 202：补回孩子手持气球的原书插图，无图注，不改正文或 F081。
- [C8-B060](../ebook/review/batches/C8-B060.json) — 植物 I 098，PDF 240／印刷 225：恢复甘草原图漏裁的上部花序和下部根茎；原书无图注，F023 保留。
- [C8-B061](../ebook/review/batches/C8-B061.json) — 化学 I 083，PDF 180／印刷 166：补全铝和氧化铝原图，保留原书元素方格与标注；下一页插图不改。
- [C8-B062](../ebook/review/batches/C8-B062.json) — 植物 I 095，PDF 233／印刷 218：补全人参图的顶芽和须根，不添加图注；待审状态不变。
- [C8-B063](../ebook/review/batches/C8-B063.json) — 物理 I 059，PDF 116／印刷 102：确认线稿原页就是 102，恢复此前被截的肋条及箭头；不移动、不另加图注。
- [C8-B064](../ebook/review/batches/C8-B064.json) — 物理 II 046，PDF 82／印刷 68：按原书人工确认将「也，跳下去」改为「也想跳下去」。褪字原页和人工确认分开登记，F090 保留。
- [C8-B065](../ebook/review/batches/C8-B065.json) — 植物 II 066，PDF 141／印刷 126：补全皂荚树下部树干与树基，保留空白图注和 F042。
- [C8-B066](../ebook/review/batches/C8-B066.json) — 化学 I 023／024，PDF 71／印刷 57：电影院插图在下一篇标题之前，移回 023 并去掉误收正文的图注。024 的另一幅图及两篇正文不改。
- [C8-B067](../ebook/review/batches/C8-B067.json) — 物理 II 046，PDF 82–84／印刷 68–70：全文、署名及两幅插图对照原页核实；按原文语境撤销 F090 误标。普通阅读器、目录和搜索用全文替代旧节选，沿用原文章链接。
- [C8-B068](../ebook/review/batches/C8-B068.json) — 化学 I 007，PDF 34：补回原书空气成分图及缺字「的」。PDF 33 另有具体危险操作，原档未删改；正文未全文收录。
- [C8-B069](../ebook/review/batches/C8-B069.json) — 化学 I 008，PDF 34–37：氧气发现史全文核对，修复漏字并复原《平龙认》题字图。
- [C8-B070](../ebook/review/batches/C8-B070.json) — 化学 I 013，PDF 47–49：把串到后一篇的原段归回霓虹灯篇，核对三幅图、署名及全文，撤销旧搁置，汞暴露说明另作行内补注。
- [C8-B071](../ebook/review/batches/C8-B071.json) — 化学 I 014，PDF 49：清理误接的上一篇篇尾，按原书拆分标题和正文。后文的具体危险操作留在原档，本次不全文收录。
- [C8-B072](../ebook/review/batches/C8-B072.json) — 化学 I 015，PDF 52–54：核对全文、署名、「氘 dāo」及两幅原图；修正 OCR 后全文收录。
- [C8-B073](../ebook/review/batches/C8-B073.json) — 化学 I 016，PDF 55–57：水与氢燃料一篇全文核实，复原两幅随文图，保留原书的历史展望。
- [C8-B074](../ebook/review/batches/C8-B074.json) — 化学 I 017，PDF 57–59：按原页恢复正确篇名、两幅原图和原书的能源展望。
- [C8-B075](../ebook/review/batches/C8-B075.json) — 化学 I 021，PDF 65–67：正文和石膏图核实，保留原书实验叙述，氯化钴的接触风险另加补注。
- [C8-B076](../ebook/review/batches/C8-B076.json) — 化学 I 023，PDF 69–71：校正篇名和正文 OCR，保留两幅原图，去掉重复篇末图；臭氧的健康影响另作补注。
- [C8-B077](../ebook/review/batches/C8-B077.json) — 化学 I 024，PDF 71–73：修正安全段落及边界；末尾含主动让动物进入缺氧环境的具体做法，保持原档及待审状态。
- [C8-B078](../ebook/review/batches/C8-B078.json) — 化学 I 027，PDF 77–79：全文、署名及两幅随文图均与原页核对，另附课堂演示安全补注。
- C8-B079/B081/B083/B084/B086 — 化学 I 032／034／036／040／042：全文、插图及边界核实；旧灭火器、燃气泄漏、实验和强酸风险在相关段落另加有出处的现代补注，不改原文。
- [C8-B080](../ebook/review/batches/C8-B080.json) — 化学 I 033，PDF 89–92：修正普通工业说明的六段 OCR；PDF 91–92 具体制取有毒、易燃气体的段落未改，保留待审。
- C8-B089/B090 — 化学 I 057／060，PDF 131–133／136–137：全文核实，修正段落边界及 OCR，原图依原页放置。受热和工业处理的风险另作补注。
- [C8-B088](../ebook/review/batches/C8-B088.json) — 化学 I 044，PDF 110–112：核对正文与三幅原图，纠正插图文字串入原文；历史实验和现行处置分开说明。
- [C8-B094](../ebook/review/batches/C8-B094.json) — 化学 I 064，PDF 143–145：补足原书结尾和 OCR 漏字，核实两幅原图；现代补注分别说明食品冷藏和银制剂不可自行使用。
- [C8-B087](../ebook/review/batches/C8-B087.json) — 化学 I 043，PDF 108–110：核实全文，恢复原书图组三幅，旧实验和搬运说法前加现代风险提示。
- C8-B092/B095 — 化学 I 062／065：修正非操作性文字，分别在 PDF 140–142／145–148 确认另有可复做的危险操作；原档相关段落未改，仍不全文收录。
- C8-B093/B096 — 化学 I 063／069：核对安全的科普文字和原图；涉及强腐蚀性配制或闪光粉操作的原段保持不动，未全文收录。
- C8-B097/B098 — 化学 I 073／074，PDF 161–164：两篇全文及四幅原图核实。秦剑表面铬的新研究和铅暴露风险分别作为现代补注，不改原书。
- C8-B100/B103 — 化学 I 079／083，PDF 173–174、180–182：全文核对并恢复六幅原图。铯接触潮气的风险和铝表面保护膜另作补注。
- C8-B091/B104 — 化学 I 061 的「钯 bǎ」原书注音、087 的「铱的化学稳定性」均有原页证据；两篇尚未全文收录。
- C8-B099/B107 — 化学 I 075／093，PDF 165–167、198–200：全文核对并保留七幅原图。高温加工锌及家用去污的历史风险另作补注。
- C8-B105/B109/B112 — 化学 I 088／103／110：核实全文、署名和五幅原图。打火石原理及宝石处理另作现代补注；玻璃钢原文保持完整。
- [C8-B102](../ebook/review/batches/C8-B102.json) — 化学 I 081，PDF 176–178：只修正轻金属、民用润滑剂和陶瓷等普通科普段落。独立技术段和收录状态未改。
- [C8-B082](../ebook/review/batches/C8-B082.json) — 化学 I 035，PDF 94–95：核实正文及原图，历史取暖说法保留，并加现行一氧化碳报警与撤离提醒。
- C8-B111/B113/B115/B116 — 化学 I 109／114／119／121 已核对全文及原图，分别加铍、石棉、含氯漂白剂和生石灰的现代说明。089、099、108、118 只校对独立的普通科普段落。
- 化学 I 080（PDF 175）只补回已确认的两个「的」，原有 CRLF 和收录状态未改。
- C8-B117/B124 — 化学 I 124／131 全文核实并恢复四组原图；蓄电池拆修及原书碘酒用途分别补充现代说明。
- C8-B118/B120/B122 — 化学 I 125／127／129 只修正确认的独立 OCR；有关具体危险操作的原段和原图仍原样留档，不作节选。
- C8-B125/B126/B128 — 化学 I 132／133／135，紫药水、放射性与激光三篇全文核实；原图、断段和漏字按原页恢复，现代医学安全与飞秒光谱另作补注。128 只修正确认的安全段落，具体危险操作原样留档，不作节选。
- C8-B129/B133/B134 — 化学 II 008／020／021，化纤、电镀、合成橡胶三篇全文核对，四幅原图依原页放置。现代补注分别说明防蛀丸、工业电镀与高压工艺风险。化学 I 130、134 仅修正已确认的独立普通段落。
- C8-B130/B131/B136 — 化学 II 012／017／024 全文核实，恢复五幅原图的正文位置；工业乙烯、聚四氟乙烯和煤油实验的说明独立附后。
- C8-B138/B140/B141 — 化学 II 034／037／038 全文校对，核实褪色篇篇名、恢复三幅图在正文中的位置；原书强碱脱脂和含汞绝缘涂料另加现代安全补注。
- [C8-B142](../ebook/review/batches/C8-B142.json) — 化学 II 039 全文及两幅原图核实，船底防污漆的环境影响和现行公约另作补注。026 只修正无关危险工艺的独立段落并恢复吊车原图。
- 最近全文收录：植物 II 065（松香）。九死还魂草、高山苔原和小黑麦三篇恢复原图顺序，物理 II 039 移除属于邻篇的旧图。
- 最近全文收录：植物 II 150（梅子独立篇）。校正棉花、骆驼、雪豹和胶鞋篇的配图次序；另以现代资料说明原书雪豹体重数字。
- 最近图文校订：把六幅物态图、珠峰考察、灵芝、麦芽糖和绿毛龟篇的原图归回对应正文；本批全文总数不变。
- 最近图文校订：调整原书重量、绿洲、叶片、牛皮纸和棉稻轮种五篇图序。原图和正文保留，全文总数不变。
- 最近图文校订：自由落体、大洋底和生活用纸篇恢复原图位置；种子篇补回原书漏字，仍保留待审状态。全文总数不变。
- 最近图文校订：空气和真空中的秤图、煤田图、报纸图和番木瓜花按原页定位；水果糖篇补回漏字。全文总数不变。
- 最近图文校订：珠峰全景、鸟的飞翔、牛奶示意三篇按原页归图，牛奶图补入原有无障碍标签。甘薯、黑光灯两篇补回可独立确认的漏字，仍待审。
- 最近文字校订：补回天鹅、冬季气候、寒暑记录、花香、石花篇漏字或标点，校正三角洲篇的原书字形，照录混纺图的无障碍标签。已收录篇数不变。
- 最近文字校订：河岸、豪猪、暴雨篇按原书核对字词；气孔和棉花杂交图补全原标注供无障碍阅读。全文总数不变。
- 最近文字校订：白鳍豚篇恢复原书术语「孑遗动物」，竹笋图补录四个原标签；校正邵沅、卞咏梅两条署名，正文和收录状态不变。
- 最近署名校订：植物 II 075 确认为「湜介」；人工降雨篇补齐两位原署名，正文及待审状态不动。全文数不变。
- 最近局部校订：植物 I 051 与物理 I 081 更正原书标题，医学 II 070 更正原书署名；三篇继续待审，不计入全文。
- 最近全文收录：医学 II 105。原书正文、署名和插图对照 PDF 183–185；易误读为当代建议的地方另加行内补注。
- 收录决定：同题《为什么受了凉会泻肚子？》只在阅读器保留医学 I 105；医学 II 070 保留原文存档，不另收录。
- 最近全文收录：医学 II 109。原书正文、署名和两幅插图对照 PDF 192–195；按已确认方案在旧病例前附就医提示。
- 最近全文收录：医学 II 113 与植物 I 152。阑尾炎篇按确认方案保留全文、两幅原图和行内现代提示；蟹爪水仙独立篇对照 PDF 221–226，新旧篇界以原书署名为准。
- 最近全文收录：医学 II 048 与 127。白斑篇按确认方案在两处加提示；《肌肉可以搬家吗？》按原书篇界独立，后接两篇仍存档。
- 最近全文收录：植物 I 153。原书薄荷篇对照 PDF 238–239，恢复两幅原图，现代提示置于历史外用说法前。
- 最近全文收录：医学 I 112。海水篇全文对照 PDF 195–196，保留原图，在过时求生说法前附安全提示。
- 最近全文收录：医学 II 082。正文、实际署名和食盐类比图对照 PDF 146–148；原书试验前提示勿在家照做。
- 最近全文收录：植物 II 154。甘薯储藏独立篇对照 PDF 97，恢复原窖图及图注，旧地窖前加安全说明。
- 最近全文收录：医学 I 036。原书正文、署名和血型图对照 PDF 76–79；早期简化配血说法以前置现代提示与原文区分。
- 最近全文收录：植物 II 108。原书 PDF 218–219 正文、原署名和三幅图逐项核对；旧试尝说法前加食用安全提示。
- 最近全文收录：物理 I 012。正文、署名、原图对照 PDF 37–38；在开头及篇末标明旧后轮刹车说法不能套用于现代车辆。
- 最近全文收录：医学 II 045。全文和署名对照 PDF 85–87；婴儿饮食和历史牛痘说法前各有现代提示或回链。
- 最近全文收录：医学 II 043。正文及两幅原图对照 PDF 82–83；末段前区分旧工具说法与现代牙缝清洁建议。
- 最近全文收录：医学 II 095。原书正文、刘胜泉署名和原图对照 PDF 167–169；旧限盐和蛋白质段落前加个体化营养提示。
- 最近全文收录：植物 I 154。水仙变色独立篇全文与原书注音据 PDF 226–227 核对；末段之前加观赏水仙的安全提示。
- 最近全文收录：医学 II 107。原书正文、署名与临床插图对照 PDF 189–190；旧限值前加现代提示，并避免脱离上下文进入搜索。
- 两篇旧标「节选」的天文上册 056、062 已对照 PDF 核实全篇、原图与注音，改为全文；原有观测风险提示与引用继续保留。
- 最近全文收录：医学 I 082。对照 PDF 148–149 核实全文、杨敬文署名及原插图；在旧用药段前加醒目的现代提示，旧建议不进入独立搜索片段。
- 最近全文收录：物理 II 006。对照 PDF 21–22 核实俞乐署名、全文与两组原图；恢复原段落，旧压力设备说明前加现代安全提示。
- 最近全文收录：化学 I 087。对照 PDF 188–190 确认叶永烈署名与两幅原图，补回一处「的」；强腐蚀性例子前加现代安全提示，不进入独立搜索片段。
- 最近全文收录：医学 II 093。对照 PDF 163–164 核实原文、徐新民署名及两幅原图；历史加碘和口服补碘两段前均标注风险，另列现代来源。
- 最近全文收录：医学 II 050。对照 PDF 93–95 核实荨麻疹篇全文、李长恒署名及原图；在旧药物段前添加现代用药与急症提示。
- 最近全文收录：化学 II 095。对照 PDF 197–199 核实张镇芝署名、全文及三幅原图；明火、石棉、旧工业阻燃处理依原文位置加编者提示。
- 最近全文收录：气象 I 144。邬正明的台风方位篇据 PDF 193–195 单独恢复，保留原地图；开头注明旧经验不能替代官方预报和航行警报。
- 最近全文收录：数学 I 136。对照 PDF 193–195 独立恢复张莫宙的开关逻辑篇，保留图、式及真值表；旧接线段和电路图旁加现代提示。
- 最近全文收录：医学 I 138。对照 PDF 62–63 核实《为什么人要不停地呼吸？》独立篇及湜介署名、原图；保留原文句号和文意，开篇提醒不要模仿，旧时间不作安全界限。
- 最近全文收录：医学 II 017。对照 PDF 40–42 核实杨敬文署名、正文与原图，移除归属上一原篇的错图；旧洗眼用药段前及原图旁增加现代提示。
- 最近全文收录：物理 II 086。对照 PDF 155–157 核实林哲夫署名和两幅原图；两幅图旁均注明原理图不能用于接线或改装。
- 最近全文收录：医学 II 097。对照 PDF 170–171 核实曹凤岗署名、全文和两原图；当年针筒处理与旧风险比较前均加现代提示。
- 最近全文收录：医学 II 015。对照 PDF 37–38 核实杨敬文署名、全文与两幅原图，修正篇末页；旧自行处置段及两幅图旁加现代提示。
- 最近全文收录：医学 II 016。对照 PDF 39–40 核实杨敬文署名、全文及本篇原图。篇首说明化学品入眼应立即冲洗、不自行中和，旧处置段及原图旁加回链。
- 最近全文收录：[C8-B438](../ebook/review/batches/C8-B438.json) — 医学 II 023《为什么挖耳是种坏习惯？》，PDF 48–49／原书 34–35。保留完整原图、署名和「耵聍」原注音；末段旧建议前加提示。
- 最近全文收录：[C8-B437](../ebook/review/batches/C8-B437.json) — 医学 II 031《鲠了鱼刺怎么办？》，PDF 60–61／原书 46–47。还原两组原图和「鲠」原注音证据，旧处理段前放提示，后一处旧说法附回链。
- 最近全文收录：[C8-B439](../ebook/review/batches/C8-B439.json) — 医学 II 052《桑毛虫皮炎是怎么回事？》，PDF 96–98／原书 82–84，恢复完整原图和原书篇界；旧防治与旧护理段前加提示及回链。
- 最近全文收录：[C8-B440](../ebook/review/batches/C8-B440.json) — 医学 II 103《为什么服药时最好不要喝茶？》，PDF 179–181／原书 165–167。恢复无图注原图与缺漏，旧试尝和用药推论前各加现代提示。
- 最近全文收录：[C8-B441](../ebook/review/batches/C8-B441.json) — 医学 I 125《为什么吃杨梅前要先用盐水洗一洗？》，PDF 213–214／原书 199–200。恢复原图、原段界及漏字，署名模糊处不猜；末段前加现代清洗提示。
- 最近全文收录：[C8-B442](../ebook/review/batches/C8-B442.json) — 医学 I 062《为什么青年人脸上常生出一粒粒小疙瘩？》，PDF 119–120／原书 105–106。恢复毛囊原图、原段界及署名；末段旧处方前加现代提示。
- 最近全文收录：[C8-B443](../ebook/review/batches/C8-B443.json) — 医学 II 044《为什么有的人会口臭？》，PDF 84–85／原书 70–71。恢复两组无图注原图、署名和原段界；旧儿童口腔处理段前加现代提示。
- 最近全文收录：[C8-B444](../ebook/review/batches/C8-B444.json) — 医学 II 111《小儿腹泻怎样用推拿疗法治疗？》，PDF 197–198／原书 183–184。核实原书篇界、署名与整组四幅原图；篇首放完整提示，操作段和原图前加回链。
- 最近全文收录：[C8-B445](../ebook/review/batches/C8-B445.json) — 化学 II 067《火太大了，油锅里为什么会跑出股怪味？》，PDF 147／原书 134。恢复两组原图和原段界，在历史用途段前加油烟安全提示。
- 最近全文收录：[C8-B447](../ebook/review/batches/C8-B447.json) — 医学 II 新编号 128《为什么烫伤后不可以乱涂红药水或紫药水？》，PDF 220–221／原书 206–207。按原书篇界独立收录；两段旧急救前加提示，旧合并底稿不动。
- 最近全文收录：[C8-B446](../ebook/review/batches/C8-B446.json) — 化学 II 018《发光塑料为什么能发光？》，PDF 51–53／原书 38–40。恢复原图、原段及印刷细节；旧材料段前加提示，历史用途保留原文。
- 最近全文收录：[C8-B448](../ebook/review/batches/C8-B448.json) — 医学 II 新编号 129《为什么人烫伤后，有的要包扎，有的不要包扎？》，PDF 222–223／原书 208–209。按原书独立收录；早期旧护理概括前加提示，后两段加回链。
- 署名校正：[C8-B452](../ebook/review/batches/C8-B452.json) — 医学 II 098，按 PDF 173／原书 159 的署名更正为李树荣；正文、图片及公开状态不变。
- 最近全文收录：[C8-B450](../ebook/review/batches/C8-B450.json) — 植物 I 119《世界上最大的和最小的种子是什么种子？》，PDF 283–285／原书 268–270。恢复三段及两幅原图，旧医疗说法前加提示。
- 最近全文收录：[C8-B454](../ebook/review/batches/C8-B454.json) — 气象 I 133《为什么人工可以消雹？》，PDF 271–273／原书 256–258。原文、原图及篇界全核；原书已说明研究不确定性，无额外提示。
- 最近全文收录：[C8-B451](../ebook/review/batches/C8-B451.json) — 植物 I 098《甘草为什么这样甜？》，PDF 239–241／原书 224–226。恢复本篇原图和印刷注音，医学旧说法和病例前加提示。
- 最近全文收录：[C8-B449](../ebook/review/batches/C8-B449.json) — 化学 I 118《为什么金属陶瓷能耐高温？》，PDF 250–251／原书 236–237。按原页恢复正文和民用材料应用原图，无额外提示。
- 最近全文收录：[C8-B453](../ebook/review/batches/C8-B453.json) — 医学 II 067《什么叫细菌，什么叫病毒？》，PDF 123–126／原书 109–112。原文及两组原图全核；补注区分旧细胞术语和当代用药知识。
- 最近全文收录：[C8-B456](../ebook/review/batches/C8-B456.json) — 气象 I 136《为什么人工可以消雾？》，PDF 277–279／原书 262–264。恢复署名、七段原文和两组原图；专业研究说明照录，无额外提示。
- 最近全文收录：[C8-B455](../ebook/review/batches/C8-B455.json) — 植物 I 095《为什么人参有滋补作用？》，PDF 233–234／原书 218–219。恢复两幅原图及双署名，旧急症用途段前加现代提示。
- 最近全文收录：[C8-B457](../ebook/review/batches/C8-B457.json) — 气象 I 134《为什么人工可以降雨？》，PDF 273–275／原书 258–260。恢复两组原图及双署名；民用增雨原理和历史研究按原文收录，无额外提示。
- 最近全文收录：[C8-B458](../ebook/review/batches/C8-B458.json) — 植物 I 051《为什么植物的叶子也能吸收肥料？》，PDF 122–123／原书 107–108。恢复三组原图；专业示踪研究历史说明前加安全提示。
- 最近全文收录：[C8-B459](../ebook/review/batches/C8-B459.json) — 植物 I 新编号 155《地黄与洋地黄有什么不同？》，PDF 243–245／原书 228–230。按原书篇界独立收录，恢复两组原图；补注现代分类与洋地黄误食风险。旧合并底稿及前篇状态不变。
- 最近全文收录：[C8-B461](../ebook/review/batches/C8-B461.json) — 气象 I 135《人工能影响台风吗？》，PDF 275–276／原书 260–261。恢复两幅原图，现代补注区分当年试验与后来证据，不加通用警示。
- 最近全文收录：[C8-B462](../ebook/review/batches/C8-B462.json) — 物理 II 119《为什么能在一小块硅片上制作成千上万个元件？》，PDF 219–223／原书 205–209。确认张柏泉署名并恢复三组原图；普通工业科普照录，不加提示。
- 最近全文收录：[C8-B463](../ebook/review/batches/C8-B463.json) — 植物 II 132《为什么年年打药治虫还年年有虫害？》，PDF 263–265／原书 248–250。恢复原段界和两组昆虫图；历史施用量前加提示，不作为当代用量。
- 归档元数据更正：[C8-B464](../ebook/review/batches/C8-B464.json) 核实医学 II 110 篇名中的「筋骨」；[C8-B466](../ebook/review/batches/C8-B466.json) 补医学 II 112 原署名徐明光。两篇正文与收录状态不变。
- 最近全文收录：[C8-B465](../ebook/review/batches/C8-B465.json) — 物理 I 081《为什么机场附近的飞鸟，会成为喷气式飞机的“敌人”？》，PDF 168–171／原书 154–157。恢复两幅原图、注音证据和原段界，撤销不符合原文的旧标记。
- 最近全文收录：[C8-B467](../ebook/review/batches/C8-B467.json) — 植物 II 126《除草剂为什么能杀死杂草？》，PDF 250–253／原书 235–238。恢复柳可久署名、两幅原图和两处原注音；旧田间例子前加提示，不作现行用药指南。
- 最近全文收录：[C8-B468](../ebook/review/batches/C8-B468.json) — 植物 II 011《为什么花粉培养也能育种？》，PDF 36–39／原书 21–24。核实赵庆华署名、恢复整幅组合图；历史实验段前加提示。
- 正文插图归位：[C8-B469](../ebook/review/batches/C8-B469.json) — 气象 I 004《为什么天空是蔚蓝色的？》，PDF 22–23／原书 7–8；两幅原图按原页位置插回正文，原文和文末补注不变。
- 归档篇名和署名更正：医学 II 100，[C8-B470](../ebook/review/batches/C8-B470.json) 在 PDF 175／原书 161 将「牛症」校正为「牛痘」；[C8-B474](../ebook/review/batches/C8-B474.json) 在 PDF 176／原书 162 补回蒋君遐署名。正文与收录状态不变。
- 正文插图归位：[C8-B471](../ebook/review/batches/C8-B471.json) — 化学 I 001，PDF 15–16／原书 1–2；三幅原图按原页的相对顺序移入对应段落附近，移除重复显示的图内文字。
- 正文插图归位：[C8-B472](../ebook/review/batches/C8-B472.json) — 植物 I 011，PDF 38–39／原书 23–24；银杏树与雌雄枝条两图依原页相邻展示，保留原段界。
- 正文插图归位：[C8-B473](../ebook/review/batches/C8-B473.json) — 气象 I 098，PDF 208／原书 193；完整的海陆风组图移至 p003 与 p004 之间，原文与图像不变。
- 正文插图归位：[C8-B475](../ebook/review/batches/C8-B475.json) — 化学 I 002，PDF 20／原书 6；成分对照图移至对应举例后的段落间，不拆原段，不另造图注。
- 待审索引采用已有原页证据中的确切篇名修正，不改变收录状态，也不开放待审正文。
- 全文核对：[C8-B476](../ebook/review/batches/C8-B476.json) — 化学 I 126《火柴为什么一擦就着火？》，PDF 264–266／原书 250–252；核实叶永烈署名、原篇界与正文，恢复完整原图。
- 全文核对：[C8-B477](../ebook/review/batches/C8-B477.json) — 医学 II 100《为什么人一生要种几次牛痘？》，PDF 175–176／原书 161–162；核实蒋君遐署名和原文，旧接种安排前加现代提示并在末段前设回链。
- 全文核对：[C8-B478](../ebook/review/batches/C8-B478.json) — 物理 I 082《火箭是怎样飞上天的？》，PDF 171–173／原书 157–159；核实徐青山署名、原篇界与正文，恢复火箭发射与作用力示意两幅原图。
- 全文核对：[C8-B479](../ebook/review/batches/C8-B479.json) — 化学 I 080《为什么有些金属一遇水就会燃烧或爆炸？》，PDF 175–176／原书 161–162；确认刘有常署名、恢复三幅原图。课堂演示原文照录，另加现代实验室提示。
- 全文核对：[C8-B480](../ebook/review/batches/C8-B480.json) — 气象 I 128《气压为什么时刻在变化？》，PDF 262–263／原书 247–248；核实束家欣署名、恢复三幅原图。托里拆利的历史实验原文照录，附汞蒸气风险和无汞气压计补注。
- 全文核对：[C8-B481](../ebook/review/batches/C8-B481.json) — 植物 I 156《茯苓是植物的块根吗？》，PDF 246–248／原书 231–233；按原篇界独立收录顺庆生原文，恢复两组原图。旧合并条目 100 中的两篇均已分别收录。
- 全文核对：[C8-B482](../ebook/review/batches/C8-B482.json) — 植物 II 009《为什么辐射能育种？》，PDF 32–33／原书 17–18；核实李文安署名和篇界，恢复小麦幼苗原图。历史数字照录，另注明不可作自行照射或人体安全依据。
- 待审目录篇名复核：植物 II 059「播种前」（PDF 129）、化学 I 062「金属的溶剂」（PDF 140）、化学 II 048「防霉」（PDF 113），见 [C8-B483](../ebook/review/batches/C8-B483.json)、[C8-B484](../ebook/review/batches/C8-B484.json)、[C8-B485](../ebook/review/batches/C8-B485.json)。仅更正题名，不改三篇的收录状态。
- 全文核对：[C8-B486](../ebook/review/batches/C8-B486.json) — 物理 II 125《原子弹爆炸后，为什么会形成蘑菇状烟云？》，PDF 232–233／原书 218–219；核实吴桂刚署名、恢复烟云原图，末尾核试验观察另加史实与环境背景补注。
- 全文核对：[C8-B487](../ebook/review/batches/C8-B487.json) — 物理 I 043《掷铁饼时，为什么运动员要旋转身体？》，PDF 88–89／原书 74–75；张秉德、五段正文、两幅原图、田径语境均核实，撤销 F069。
- 全文核对：[C8-B488](../ebook/review/batches/C8-B488.json) — 植物 II 066《皂荚树的荚果为什么能洗衣服？》，PDF 141–142／原书 126–127；核实陈曾逸、六段正文及两幅原图，旧除虫段前加现代提示。
- 全文核对：[C8-B489](../ebook/review/batches/C8-B489.json) — 物理 I 084 多级火箭，PDF 175–177／原书 161–163；恢复正确篇名、全和钧署名与原图。另注近地轨道速度、逃逸速度及功率和能量的区别。
- 全文核对：[C8-B490](../ebook/review/batches/C8-B490.json) — 化学 I 065 镜背镀层，PDF145–148；历史镀层和银镜实验另加现代提示。
- 全文核对：[C8-B491](../ebook/review/batches/C8-B491.json) — 物理 II 083 鸟停电线，PDF151–152；旧电气说法前加醒目防触电提示。
- 全文核对：[C8-B492](../ebook/review/batches/C8-B492.json) — 化学 II 052 红印泥，PDF121–122；恢复完整原图，旧颜料段前加材料风险提示。
- 全文核对：[C8-B493](../ebook/review/batches/C8-B493.json) — 植物 II 121 单性结实，恢复三幅原图，旧试验旁加现代提示。
- 全文核对：[C8-B494](../ebook/review/batches/C8-B494.json) — 植物 I 136 单倍体与多倍体，核实八段原文及署名，另注现代遗传知识。
- 全文核对：[C8-B495](../ebook/review/batches/C8-B495.json) — 化学 II 045 湖中气泡，恢复跨页段界和原图，旧明火演示前加安全提示。
- 全文核对：[C8-B496](../ebook/review/batches/C8-B496.json) — 化学 I 063 金银与生锈，恢复段界和漏字，旧强酸说法前加安全提示。
- 全文核对：[C8-B497](../ebook/review/batches/C8-B497.json) — 植物 I 135，PDF313–316；核对九段正文，旧烟气与药剂试验旁加独立提示。
- 全文核对：[C8-B498](../ebook/review/batches/C8-B498.json) — 物理 I 110，PDF221–222；恢复八段原文和一幅插图，另注声速与运动比较的适用条件。
- 全文核对：[C8-B499](../ebook/review/batches/C8-B499.json) — 化学 II 026 钢铁胶接，PDF67–70；核实十一段原文和原图，另注旧工艺与承重注意事项。
- 全文核对：[C8-B500](../ebook/review/batches/C8-B500.json) — 医学 II 090 钉螺与血吸虫病，PDF158–159／原书144–145；核对全文与一幅原图，文末另注现代预防信息。
- 全文核对：[C8-B501](../ebook/review/batches/C8-B501.json) — 化学 I 062 水银与汞齐，PDF140–142；核实九段原文，补全原图，旧演示和泄漏处置旁加提示。
- 全文核对：[C8-B502](../ebook/review/batches/C8-B502.json) — 医学 II 110 推拿，PDF195–197／原书181–183；恢复完整原图与印刷页证据，篇首说明急性伤不能按旧病例自行推拿。
- 全文核对：[C8-B503](../ebook/review/batches/C8-B503.json) — 植物 II 072 除虫菊，PDF154–155／原书139–140；恢复十段、两幅原图及原书注音，另注旧安全说法。
- 全文核对：[C8-B504](../ebook/review/batches/C8-B504.json) — 医学 II 119 小腿抽筋，PDF217–218／原书203–204；补回两条开篇问句并恢复原图，确认离体组织语境，旧处理段另加现代提示。
- 全文核对：[C8-B507](../ebook/review/batches/C8-B507.json) — 天文 I 096 陨石鉴定，PDF229–231／原书215–217；核对十二段、署名和原图，实验室鉴定方法旁加现代提示。
- 全文核对：[C8-B509](../ebook/review/batches/C8-B509.json) — 植物 II 008 棉花育种，PDF30–31／原书15–16；核对五段、署名与两幅原图，恢复同位素标记并补注安全语境。
- 全文核对：[C8-B506](../ebook/review/batches/C8-B506.json) — 化学 I 014 水的组成，PDF49–52／原书35–38；恢复原书分段、署名和完整实验图，旧演示旁加现代提示。
- 全文核对：[C8-B510](../ebook/review/batches/C8-B510.json) — 植物 II 030 棉籽脱绒，PDF73–75／原书58–60；恢复杨春珍署名及完整原图，补记录印刷第59页，专业加工段另加提示。
- 全文核对：[C8-B511](../ebook/review/batches/C8-B511.json) — 化学 I 089 煤气灯纱罩，PDF192–193／原书178–179；核对八段、署名和两幅原图，说明旧式纱罩的材料风险。
- 全文核对：[C8-B513](../ebook/review/batches/C8-B513.json) — 植物 II 095 无籽西瓜，PDF194–196／原书179–181；核对六段及谢云桂署名，恢复完整对照图，历史试剂段加补注。
- 全文核对：[C8-B515](../ebook/review/batches/C8-B515.json) — 植物 I 093 艾与菖蒲，PDF228–229／原书213–214；核对五段、署名和两幅原图，旧熏烟段另加现代说明。
- 全文核对：[C8-B516](../ebook/review/batches/C8-B516.json) — 化学 II 041 火箭外壳涂料，PDF99–101／原书86–88；还原七段与分段位置，署名末字没有把握，留空不猜；另加航天器防热补注。
- 全文核对：[C8-B517](../ebook/review/batches/C8-B517.json) — 化学 I 099 玻璃蚀刻，PDF209–211／原书195–197；核对篇界、署名和原图，旧式储存及蚀刻旁加醒目现代提示。
- 全文核对：[C8-B518](../ebook/review/batches/C8-B518.json) — 医学 I 042 历史复苏，PDF88–90／原书74–76；核对四段、龚汉石署名与完整原图，补两页页码证据和现代急救提示。
- 目录核对：[C8-B519](../ebook/review/batches/C8-B519.json) — 植物 II 124，PDF 246／原书 231，独立篇名为「为什么青菜会得病毒病？」。去掉旧索引误拼的大蒜篇名；大蒜篇仍属 II 123 的待审范围（F052）。
- 目录核对：[C8-B520](../ebook/review/batches/C8-B520.json) — 医学 II 057，PDF 106／原书 92，索引改用独立篇名「为什么有的人会生灰指甲？」，并补已收录热疮篇 II 123 的直达链接。F147、F180 和收录计数不变。
- 页码核对：[C8-B521](../ebook/review/batches/C8-B521.json) — 气象 I 137，PDF 280 页脚直接核实为原书 265 页。只新增页码证据；正文、F065 和收录状态不变。
- 目录核对：[C8-B522](../ebook/review/batches/C8-B522.json) — 物理 I 086 待审项改用原书独立航行篇名「为什么一般飞机希望飞得高，有的飞机却要飞得低？」（PDF 179／印刷 165）；已上线的飞船返地篇 I 129 保留链接。
- 目录核对：[C8-B523](../ebook/review/batches/C8-B523.json) — 植物 II 123 待审项改用原书独立篇名「为什么大蒜有抑菌作用？」（PDF 244／印刷 229）；已上线的菜叶篇 II 153 保留链接。
- 篇界核对：[C8-B524](../ebook/review/batches/C8-B524.json) — 物理 I 050 止于 PDF 100／印刷 86，PDF 101／印刷 87 只属于已收录的下一篇剪刀原文。只修正范围与页码覆盖，不改正文或收录状态。
- Next: 优先复核未收录条目。标准课堂演示并非排除依据；按原页判断具体内容，将实验室安全说明放在相关段落旁，不改原文。疑点仍按篇名、原页和具体问题提交 Lincoln。
- **源文件与阅读器状态分开记录。** C8-B044–B056 的插图已对照原 PDF 修复并保存到源文件。后续全文审校已收录 B045（化学 II 024）、B049（化学 I 075）和 B053（化学 II 012）对应的篇目。其余篇目仍按各自的审校状态处理。
- **校验范围。** `review.py status` 校验结构化裁图文件及其 SHA-256 和 PDF 页码范围，不代替原页比对。

## 已确认有独立阅读版的归档条目

这些旧条目是合并底稿。上面的未收录数字按目录 ID 计，不等于同样数量的独立原文缺失；不要再把已上线篇目从底稿复制一次。

| 归档条目 | 已收录的独立条目 | 仍未收录的内容 |
| --- | --- | --- |
| 数学 I 067 | 134 纸圈、135 逻辑加法、136 电灯开关 | 三篇各按原书篇界上线，合并底稿不重复收录 |
| 医学 I 029 | 137 蒙头睡觉、138 人为什么要不停呼吸 | 两篇各按原书篇界上线，合并底稿不重复收录 |
| 物理 I 086 | 129 飞船返回地面 | 相邻归档内容 |
| 植物 II 061 | 151 葵花向日 | 相邻归档内容 |
| 气象 I 091 | 143 台风眼、144 台风中心方位 | 两篇各按原书篇界上线，合并底稿不重复收录 |
| 植物 I 060 | 060 植物乳汁、148 夜花香、149 夜花颜色 | 三篇均按原书独立篇界收录 |
| 植物 II 042 | 152 甘薯作垄、154 甘薯储藏 | 两篇各按原书篇界上线，合并底稿不重复收录 |
| 植物 II 123 | 153 阴暗处的菜叶 | 后接的大蒜篇 |
| 医学 II 057 | 123 生热疮、057 灰指甲 | 两篇均已按原书篇界独立收录 |
| 植物 I 097 | 151 黄连、153 薄荷 | 两篇均按其原书篇界独立收录；旧合并档不重复收录 |
| 医学 II 120 | 127 肌肉可以搬家吗、128 为什么烫伤后不可以乱涂红药水或紫药水？、129 为什么人烫伤后，有的要包扎，有的不要包扎？ | 三篇各按原书篇界上线，合并底稿不重复收录 |
| 植物 I 092 | 152 蟹爪水仙、154 水仙变色 | 两篇按原书篇界独立收录，旧合并档不重复收录 |
| 植物 I 100 | 150 杜仲树皮、156 茯苓 | 两篇各按原书篇界收录，合并底稿不重复展示 |

## Review rules

本轮已按原页复核但仍不全文收录（并行队列可继续，不重复只读核验）：

| 篇目 | 原页与剩余问题 |
| --- | --- |
| 动物 I 049 | PDF 103：末段含具体自制毒饵操作；前四段、原图和署名已核。 |
| 化学 I 007、024 | PDF 33、72–73：各有可照做的动物暴露/危害操作。正文原档保留。 |
| 化学 I 014、033 | PDF 49–52、91–92：有超出科学原理的可复做制气及点燃/有毒气体操作。 |
| 化学 I 041、061、063 | PDF 105–106、138–139、142–143：有危险腐蚀性配制或爆炸触发步骤；其余已核查不代表全文可收录。 |
| 化学 I 062、065、069 | PDF 140–142、146–147、154–155：分别涉及有毒汞蒸气、可生成爆炸物的实验、闪光材料配制。均保留原档，不做未获同意的节选。 |
| 化学 I 130、134 | PDF 274–275、281–282：分别有将强氧化剂用于餐具或生果的可复做操作、及含放射性材料的旧式发光涂层配制。原档保留，不作节选。 |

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

Continue in the existing Git worktree on `master`. The root entry opens the bookshelf at `ebook/index.html`. Each volume opens at its first available article, and existing article links still open the reader directly. The site and offline reader use the same verified data. Historical preview and browser-test folders are local artifacts. Leave evidence and unknown folders in place until an inventory identifies their purpose.

The article toolbar offers pinyin, text size and related reading. On phones, the previous and next article buttons share one row with the article number. The sidebar offers search and keyboard-accessible contents links. Escape closes the directory and returns focus to its toggle when the search field is empty or focus is on a contents link. The older `kids` URL option is ignored while its article link remains valid.

The pre-migration replacement patches and generated static exports were retired from the working tree. Their last complete Git snapshot is `813e8335`.

The active checkout uses ASCII filenames under `ebook/` and for all 14 PDF files. Stable article IDs and the logical pointers in existing evidence remain unchanged. The physical path mapping keeps their proof hashes valid.

Modern and contextual notes now share `ebook/knowledge/modern-notes.json`. Editorial excerpts keep their own text and use the same annotation structure. Inline safety warnings are optional. When a warning applies to several blocks in one verified article, the first block shows the full warning and later blocks link back to it. The OCR verification queue above continues from the same checkpoint.

Safety note review retained footer notes and citations for Medicine I 137, Chemistry II 083 and Physics II 071 and removed their inline boxes. Earth Science I 113 keeps its warning at `p003` and Medicine II 074 keeps its warning at `p005`. The previously filtered blocks remain excluded from search excerpts.

The pinyin renderer keeps closing punctuation with the preceding text, including in warnings and in passages with recognized printed glosses. On phones, safety notices use a compact type scale that follows the reader's text size.

Open `ebook/.work/verified-reader-current/index.html`. The exceptions
overview is `review-index.html` in the same folder. After committing a change,
refresh that one copy from the repository root:

```powershell
python -B ebook/tools/update_verified_reader.py --revision HEAD --sync-site-data
```

- [Agent handover](agent-handover.md), [OCR workflow](ocr-verification-plan.md), and [reader roadmap](knowledge-library-plan.md)
- [C7 validation](migration/c7-validation-report.md) and [historical exception snapshot](migration/c7-unresolved-articles.csv)
- [Live batches](../ebook/review/batches), [scan evidence](../ebook/review/records), [open findings](../ebook/review/findings), and [modern note registry](../ebook/knowledge/modern-notes.json)

Replace the checkpoint and queue as work advances. Keep detailed changes in
Git and review records; use `git log -- docs/ocr-verification-status.md` for
history. The last full chronological tracker is in `139662f2`.
