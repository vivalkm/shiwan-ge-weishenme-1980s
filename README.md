# 《十万个为什么》1980 年代版 · 可检索电子版

这是以 1980 年代版《十万个为什么》14 册扫描本为底本制作的电子版。按原书封面选册，按篇阅读经过扫描页校对的正文、图表和公式。阅读器支持全文拼音、跨册检索和相关篇目跳转，并为部分条目提供有出处的现代补注。

本项目最初由上游仓库 fork 而来。复核早期版本时，我发现多处校对错漏，原有构建流程和数据结构也增加了逐篇校对和维护的难度。因此，我重新对照原始 PDF 校对，并重整了按篇管理底稿、注释和审校记录的数据结构。[原始项目](https://github.com/mazingyu/shiwan-ge-weishenme-1980s)

**[打开在线书架](https://vivalkm.github.io/shiwan-ge-weishenme-1980s/ebook/index.html)** · [查看校对与收录进度](docs/ocr-verification-status.md)

## 阅读与检索

- **选册阅读。** 书架展示 14 册的原书封面。选中书册后从首篇已收录文章开始，可以用目录选篇，也可以点击左上角书名回到书架。
- **调整字号和拼音。** 用「小」「大」调整正文字号，点击「拼音」开启或关闭逐字注音。原书单独印出的注音随校对证据留存。
- **跨册搜索。** 在阅读器的搜索框输入标题、作者或原文关键词，可直接跳到匹配篇目；相关篇目链接集中在「延伸阅读」。

离线阅读时，下载仓库并在浏览器打开根目录的 `index.html`。随仓库提供的阅读器数据可以直接使用。

## 原书、补注与收录

校对以原始 PDF 为准，逐篇核对篇名、作者、正文、图表、公式、图注和篇目边界。原书自身的错误以勘误另列。部分篇目末尾附有注明出处的现代补注，解释科学认识的变化或补充背景。有关历史风险的提醒置于对应段落或插图附近，并明确标为后加的安全提示。

标准阅读器收录已完成全文校对的原文，以及少量明确标注的编辑版节选。部分篇目仍待复核，具体范围和进度见 [校对状态表](docs/ocr-verification-status.md)。

## 校对与维护

接手校对或维护时，请先阅读 [代理交接手册](docs/agent-handover.md)。

1. 按 [对照校验流程](docs/migration/page-mapping-and-review.md) 核对原始 PDF，分别记录 PDF 页序与印刷页码。
2. 直接编辑 `ebook/source/articles/<volume>/<number>.json`。普通插图的图注在 `ebook/source/context/illus.json`。保留已有篇目 ID，并把原书的独立注音记在校对证据中。
3. 将页码、证据和待解问题写入 `ebook/review/`。每个批次结束时，更新状态与下一条可继续的操作。

现行构建从可编辑 JSON 生成阅读器数据、拼音和搜索索引。迁移前的 `from` / `to` 规则和旧静态导出可在 Git 提交 `813e8335` 查阅。构建和测试通过只说明数据与输出一致，逐篇核对以扫描件及证据记录为准。

### 更新阅读器

提交正文或代码改动后，在仓库根目录运行以下命令。首次使用先运行 `setup`，后续只需刷新阅读器。Windows 可用 `py`，macOS 和 Linux 可用 `python3`。

```powershell
python ebook/tools/swhy.py setup
python -B ebook/tools/update_verified_reader.py --revision HEAD --sync-site-data
```

阅读器从指定的 Git 提交生成，离线副本位于 `ebook/.work/verified-reader-current/index.html`，同目录的 `review-index.html` 汇总待审条目。`--sync-site-data` 同时刷新仓库网页使用的 `ebook/data/`，供检查及提交。PDF 渲染和校对见 [对照校验流程](docs/migration/page-mapping-and-review.md#commands)。

## 代码与数据

| 路径 | 用途 |
| --- | --- |
| 根目录的 14 册 PDF | 原书扫描件，供校对引用 |
| `ebook/source/` | 可编辑篇目、册清单、图注及来源信息 |
| `ebook/review/` | 批次、页覆盖、证据及待解问题 |
| `ebook/knowledge/` | 现代补注、原书勘误及人工整理的相关篇目关系 |
| `ebook/index.html`、`ebook/assets/` | 书架和阅读界面、原书封面与插图 |
| `ebook/data/` | 生成的篇目、拼音、索引和阅读数据 |
| `ebook/tools/` | 构建、导出、校对、离线阅读器更新与回归测试 |
| `ebook/.work/` | 本地依赖、缓存和离线阅读器，Git 忽略 |

[校对计划](docs/ocr-verification-plan.md)记录各阶段的验收依据。[知识库路线图](docs/knowledge-library-plan.md)记录基于稳定篇目 ID 的主题、搜索和关联设计。现有阅读器使用静态数据。
