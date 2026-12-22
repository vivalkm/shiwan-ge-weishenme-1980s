# 代理交接手册

先读 [校对状态表](ocr-verification-status.md)，了解尚未收录的篇目与准确续接位置。原始 PDF 在仓库根目录。正文以扫图为依据，历史记录可以用来定位，逐字核对应看原页。

## 在哪里编辑

| 路径 | 用途 |
| --- | --- |
| `ebook/data/library/index.json` | 书架的册名、顺序和卷册 JSON 文件名 |
| `ebook/data/library/<volume>.json` | 该册所有已收录文章。正文、拼音、图片、注释和延伸阅读都放在对应文章内 |
| `ebook/assets/` | 阅读器代码、书封与插图 |
| `ebook/source/articles/` | 尚未收录的历史底稿 |
| `ebook/review/` | 过去的审校资料和未结问题，供查阅 |

卷册 JSON 的 `articles` 数组按正文阅读顺序排列。增减普通篇目时只改这个数组。保留已有文章的 `sourceId`，同一册中 ID 不得重复。已分享的链接依赖这个 ID。`legacyOrdinals`、`legacyPages` 和 `legacyPageModes` 用于旧链接，日常增减篇目时无需同步维护。

每篇文章的 `blocks` 数组表示正文顺序。每块有唯一的 `id`、`kind` 和 `text`。插图的 `asset` 和篇末图集的 `src` 直接填写磁盘上的英文相对路径，例如 `assets/restored/earth-science_1/118-p283-satellite-data.png`。原书没有图注时无需补写。公式和表格保留原有块类型和换行。

- `pinyin` 是该块已存的拼音，与汉字逐个对应，以空格分隔。改字后如需更正读音，直接编辑该块的拼音；留空则该块只显示正文。
- `note` 是有来源的篇末补注。`context` 放需要随正文展示的提示，`blocks` 使用对应段落或图的 ID。
- `links` 存跨篇链接。保留目标的稳定 ID，以免增删篇目后指向别处。

## 怎么验收和提交

在现有 `master` 工作目录先检查 `git status --short --branch`，识别其他人留下的改动。对照原 PDF 修订正文后，用静态 HTTP 服务验收。

```powershell
python -m http.server 8000 --bind 127.0.0.1
```

打开 [本地书架](http://127.0.0.1:8000/ebook/)。改完 JSON 后刷新页面，检查正文、图的位置、拼音开关、补注以及搜索能否回到该篇。改动旧篇界或链接时，加查印刷页、旧序号和稳定 ID 三种入口。新增收录后更新进度表，写明篇目、PDF 页码和准确续接位置。按路径暂存本轮改动，检查差异后提交到 `master`。

当前阅读器没有构建步骤。旧扫描审校、发布和哈希校验流程是历史资料。
