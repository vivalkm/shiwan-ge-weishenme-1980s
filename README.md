# 《十万个为什么》1980 年代版 · 电子化项目

将 14 册扫描本整理为按篇阅读、检索的电子版。校对以原始 PDF 为准，核对正文、图表、公式、图注和原书注音。原书文字、原书勘误与有来源的现代补注分别保存。阅读器提供全文拼音开关和相关篇目链接。

从仓库根目录打开 `index.html`，在书架上按原书封面选择书册。阅读时点击左上角书名可返回书架。本地网页和离线副本使用同一次生成流程提供正文、拼音、现代补注和安全提示。待复核条目见 `ebook/.work/verified-reader-current/review-index.html`。校对进度和下一步见 [状态追踪](docs/ocr-verification-status.md)。

接手校对或维护时，按 [代理交接手册](docs/agent-handover.md) 操作。

## 校对正文

1. 按 [对照校验流程](docs/migration/page-mapping-and-review.md) 打开原始 PDF，核对篇名、正文、图文及边界。PDF 页序与印刷页码分别记录。
2. 直接编辑 `ebook/source/articles/<volume>/<number>.json`。普通插图的图注在 `ebook/source/context/illus.json`。保留已有篇目 ID，并把原书的独立注音记在校对证据中。
3. 将页码、证据和待解问题写入 `ebook/review/`。每个批次结束时，更新状态与下一条可继续的操作。

现行构建从可编辑 JSON 生成阅读器数据、拼音和搜索索引。迁移前的 `from` / `to` 规则和旧静态导出可在 Git 提交 `813e8335` 查阅。构建和测试通过只说明数据与输出一致，逐篇核对以扫描件及证据记录为准。

## 更新阅读器

提交正文或代码改动后，在仓库根目录运行以下命令。首次使用先运行 `setup`，后续只需刷新阅读器。Windows 可用 `py`，macOS 和 Linux 可用 `python3`。

```powershell
python ebook/tools/swhy.py setup
python -B ebook/tools/update_verified_reader.py --revision HEAD --sync-site-data
```

阅读器从指定的 Git 提交生成。`--sync-site-data` 同时刷新仓库中网页使用的 `ebook/data/`，供检查及提交。PDF 渲染和校对见 [对照校验流程](docs/migration/page-mapping-and-review.md#commands)。

## 代码与数据

| 路径 | 用途 |
| --- | --- |
| 根目录的 14 册 PDF | 原书扫描件，供校对引用 |
| `ebook/source/` | 可编辑篇目、册清单、图注及来源信息 |
| `ebook/review/` | 批次、页覆盖、证据及待解问题 |
| `ebook/knowledge/` | 现代补注、原书勘误及人工整理的相关篇目关系 |
| `ebook/index.html`、`ebook/assets/` | 浏览器阅读器与原书插图资源 |
| `ebook/data/` | 生成的阅读器数据 |
| `ebook/tools/` | 构建、导出、校对、离线阅读器更新与回归测试 |
| `ebook/.work/` | 本地依赖、缓存和离线阅读器，Git 忽略 |

[校对计划](docs/ocr-verification-plan.md)记录各阶段的验收依据。[知识库路线图](docs/knowledge-library-plan.md)记录基于稳定篇目 ID 的主题、搜索和关联设计。现有阅读器使用静态数据。
