# 代理交接手册

这份手册用于继续《十万个为什么》的校对、维护阅读器和交接现场。当前统计、待办和准确续接位置以 [校对状态表](ocr-verification-status.md) 为准。每次接手先读状态表和 [校对计划](ocr-verification-plan.md)。

## 接手前

在仓库根目录运行：

```powershell
git status --short --branch
git worktree list
git log -3 --oneline
```

- 在现有工作目录的 `master` 上接着做。只有确实需要同时开发不同功能时才开 worktree。普通校对、验证和构建都在当前目录完成。
- 从状态表的 `Next` 找到篇目 ID、PDF 页和待核的位置，再打开对应的批次、审校记录及未结问题。聊天记录可省略。
- 有其他代理留下的改动时，先辨认归属。只暂存本批明确修改的文件。碰到同一文件有人改动，先看差异，再继续互不冲突的工作。避免用 `git add -A`、`git clean` 或 `git reset --hard` 处理交接。

## 文件放在哪里

| 路径 | 内容与改法 |
| --- | --- |
| 根目录 `swhy-*.pdf` | 原始扫描件，供核对，保留原始字节 |
| `ebook/source/articles/` | 正文、篇名、作者、正文块和篇目来源，直接在这里校对 |
| `ebook/source/context/illus.json` | 旧版按篇归集的插图和图注 |
| `ebook/assets/restored/` | 从扫描页恢复的插图、公式等资源 |
| `ebook/review/` | 批次、页映射、原页证据、逐篇记录和未结问题 |
| `ebook/knowledge/` | 现代补注、原书勘误、安全提示和相关篇目关系 |
| `ebook/data/` | 网站使用的生成数据，由阅读器工具更新 |
| `ebook/.work/` | Git 忽略的本地材料，日常只使用 `verified-reader-current/` 这一份阅读器 |

新增文件和目录用 ASCII 名称。篇目 ID 如 `物理_2:084` 是稳定标识，继续使用原值。旧审校记录中的逻辑路径由 `ebook/tools/repo_paths.py` 转到实际文件。批量改写这些记录中的路径会改变证据所依赖的哈希。

已校对篇目的篇末补注统一写入 `ebook/knowledge/modern-notes.json`。每条的 `note` 保存正文和来源，可附 `safety`，注明警示文字和对应块 ID。`protectedBlocks` 用于继续限制历史风险段落进入搜索片段，即使该段不重复展示完整警示。编辑版正文仍在 `editorial-excerpts.json`，其 `note` 使用同样的正文和来源字段，原有就地警示留在编辑版正文块中。修改这些源文件后，从已提交的版本运行带 `--sync-site-data` 的阅读器更新命令，并一并提交有变化的网站生成数据。

## 一批校对怎么做

1. 选页码明确且能直接核实的正文、图注或注音问题。普通批次最多 10 篇或约 20 个 PDF 页，先到哪个限额就按哪个。遇到复杂版面、模糊字或公式时缩小批次。记录真实 PDF 页序和印刷页码。
2. 渲染并看原页。仅核对一个字、一个图注或一个读音时，可保存对应的局部证据。遇到插图，先确认它属于哪篇和在原页的位置。只有位置可证实，才把图作为正文 `illustration` 块放在相应段落间，避免在篇末再显示一次。原书没有图注时，保持图注为空，必要时另写无障碍描述。
3. 直接修改可编辑源，按原书字形和措辞处理。原书单独印出的注音写入审校记录，记录原词、音节、块 ID 和 PDF 页。用拼音开关验证对应读音。现代解释和安全提示写在单独的编辑记录里。
4. 在 `ebook/review/records/` 保存核对范围、原页证据、改前改后和原因。只核对了局部就留作局部记录，关联的独立待审问题保持打开。只有全文、作者、图文、公式和篇目边界都核过，页映射和相关问题均满足 [完成标准](migration/page-mapping-and-review.md#completing-an-article-review)，才将篇目标为 `verified`。涉及篇目边界变更时运行 `review.py inventory --refresh`。
5. 在 `ebook/review/batches/` 更新本批的篇目、页码、完成项、剩余项、问题、验证和下一步。再更新 [校对状态表](ocr-verification-status.md)，写清下一位代理先打开哪个文件、读哪一页、核哪一段。这个批次在中途暂停时也这样做。

历史安全题材按 [编辑规则](ocr-verification-plan.md#editorial-practice-for-risky-historical-wording)处理。一个错别字、图注或注音改对后，全文是否可展示仍由该篇的审校结论决定。

## 验证和提交

恢复的 PNG 如果就是原页裁图，直接在审校记录的 `images` 引用同一个
`assets/restored/` 文件，登记 SHA-256 和 PDF 页码，不另存一份。
待审篇目的源图修复不是阅读器收录，进度表分开记录。校验通过只表示文件和记录一致，
原图是否完整、归属是否正确仍靠对照扫描件。

在仓库根目录运行。渲染示例对应当前续接队列中的 `物理_2:084`：

```powershell
python -B ebook/tools/review.py render --vol 物理_2 --pages 152,153,154 --dpi 265
python -B ebook/tools/review.py status
git -c core.whitespace=cr-at-eol diff --check
```

先看审校状态和本批差异，再按路径暂存。检查 `git diff --cached` 后直接提交到本地 `master`，每批一个审校提交。只提交本批的正文、资源、审校证据、批次和状态表。校验计数只有在实际新增有效记录时才更新。

有影响阅读器的更改时，从刚提交的源码生成并检查阅读器。首次安装可运行 `python ebook/tools/swhy.py setup`。

```powershell
python -B ebook/tools/update_verified_reader.py --revision HEAD --sync-site-data
```

这会在原位置更新 `ebook/.work/verified-reader-current/index.html`，并刷新网站使用的 `ebook/data/`。打开目标篇目检查改动，必要时补查拼音、插图顺序、搜索和安全提示。只为本地审阅刷新时可省略 `--sync-site-data`。如果已跟踪的 `ebook/data/` 有需要发布的变化，将它作为明确的生成数据提交。文档改动可以直接提交。

旧 `swhy.py build/export/smoke` 流程和 `corrections/` 属于 C3 历史资料。当前阅读器使用上述 `update_verified_reader.py`，扫描材料、校对记录和正文都留在各自的原路径。启用构建校验和测试的结果属于技术验证，全文是否对过扫描件以审校记录为准。

提交到 `master` 和推送到 GitHub 是两步。任务明确包含上线时，推送后等 Pages 部署到目标提交，再验收 `ebook/index.html`、旧文章链接跳转和本批变动。

复核目录标为「早期批次例外」的篇目，完成全文证据后，还要在新批次的 `sealed_articles` 填入「篇目 ID → 全文审校记录 ID」，并从该批 `remaining` 移出。不要删除历史例外台账。已有审校问题经原页复核证实误标或修复后，从活动待审中撤掉。构建后逐篇确认已进入目录、正文与搜索；`review.py status` 显示已核对不等于阅读器已收录。

全文记录中的 `images` 只引用 `review/evidence/` 内的审校证据。正文插图在对应段落间以逻辑卷名和 SHA-256 记录，文件仍放在物理目录。不要把 `assets/restored/` 直接当作全文记录的证据路径；否则冻结版构建会拒绝，尽管本地审校状态已通过。

编辑既有 JSON 时保留各文件在 Git 中原有的换行（LF 或 CRLF）。这些路径采用 `-text`，Git 不会替写入器转换。若工作副本已漂移，应先确认没有并行正文改动，并以 `HEAD` 跟踪版本的字节为准。提交前运行普通 `git diff --check`，并看目标篇目的 `git diff --numstat`；如果只改一行却显示全文件删加，先恢复原换行，再审实质差异。不要把只改换行的整块差异和正文校订混进同一提交。

## 交班时留四行

```text
本批：<批次 ID>、<篇目 ID>、<PDF 页>
完成：<已核实的内容>；<验证结果>；<提交 ID>
未完：<剩余问题 ID 或具体位置>
续接：<下一篇>、<PDF 页>、<先核哪里>
```

交班以状态表和 Git 为准。临时页图和测试目录留在忽略区，需要清理时先确认它们的用途。旧预览和审校证据的清理另行处理，普通构建只更新当前阅读器。
