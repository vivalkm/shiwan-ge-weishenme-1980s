# 《十万个为什么》1980 年代版 · 电子化项目

将 14 册扫描本整理为按篇阅读、检索的电子版。校对以原始 PDF 为准，核对正文、图表、公式、图注和原书注音。原书文字、原书勘误与有来源的现代补注分别保存。阅读器提供全文拼音开关和相关篇目链接。

- **在线阅读**可打开 [公开网页阅读器](https://vivalkm.github.io/shiwan-ge-weishenme-1980s/)。公开版只纳入已选定的阅读器更新。
- **本地校对预览**请打开 `电子版/.work/verified-reader-current/index.html`。同目录的 `review-index.html` 汇总待复核条目。
- **继续校对**请从 [状态与下一步](docs/ocr-verification-status.md) 开始。基础对照工作已完成一轮，待复核条目及原因仍有单独记录。

## 校对正文

1. 按 [对照校验流程](docs/migration/page-mapping-and-review.md) 打开原始 PDF，核对篇名、正文、图文及边界。PDF 页序与印刷页码分别记录。
2. 直接编辑 `电子版/source/articles/<册>/<篇号>.json`。普通插图的图注在 `电子版/source/context/illus.json`。保留已有篇目 ID，并把原书的独立注音记在校对证据中。
3. 将页码、证据和待解问题写入 `电子版/review/`。每个批次结束时，更新状态与下一条可继续的操作。

现行构建从可编辑 JSON 生成阅读器数据、拼音、搜索索引和静态 HTML。旧 `corrections/` 中的 `from` / `to` 规则用于迁移前的 OCR 流程，留作历史查证。构建和测试通过只说明数据与输出一致，逐篇核对以扫描件及证据记录为准。

## 构建与预览

在仓库根目录运行以下命令。Windows 可用 `py` 代替 `python`，macOS 和 Linux 可用 `python3`。

```powershell
python 电子版/tools/swhy.py setup
python 电子版/tools/swhy.py build
python 电子版/tools/swhy.py export
python 电子版/tools/swhy.py smoke
```

`setup` 会准备工作目录和构建所需的拼音依赖。以上命令生成当前工作树的 `电子版/data/` 和 `电子版/export/`。如需查看这些输出，可从仓库根目录运行 `python -m http.server 8765`，打开 <http://localhost:8765/>。

离线校对预览从指定的 Git 提交构建。提交校对更改后，从仓库根目录刷新同一个离线副本：

```powershell
python -B 电子版/tools/update_verified_reader.py --revision HEAD
```

构建所需依赖、只读一致性检查和静态导出见 [构建说明](docs/migration/publishing.md)。安装 PDF 渲染组件及生成校对用页图见 [对照校验流程](docs/migration/page-mapping-and-review.md#commands)。

## 代码与数据

| 路径 | 用途 |
| --- | --- |
| 根目录的 14 册 PDF | 原书扫描件，供校对引用 |
| `电子版/source/` | 可编辑篇目、册清单、图注及来源信息 |
| `电子版/review/` | 批次、页覆盖、证据及待解问题 |
| `电子版/knowledge/` | 现代补注、原书勘误及人工整理的相关篇目关系 |
| `电子版/index.html`、`电子版/assets/` | 浏览器阅读器与原书插图资源 |
| `电子版/data/`、`电子版/export/` | 生成的阅读器数据与打印用静态页面 |
| `电子版/tools/` | 构建、导出、校对、离线阅读器更新与回归测试 |
| `电子版/.work/` | 本地依赖、缓存和离线阅读器，Git 忽略 |

[校对计划](docs/ocr-verification-plan.md)记录各阶段的验收依据。[知识库路线图](docs/knowledge-library-plan.md)记录基于稳定篇目 ID 的主题、搜索和关联设计。现有阅读器使用静态数据。
