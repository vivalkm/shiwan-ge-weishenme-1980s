# 《十万个为什么》1980 年代版 · 电子化项目

[在线阅读](https://vivalkm.github.io/shiwan-ge-weishenme-1980s/) · [网页阅读器](电子版/index.html)

项目将 14 册《十万个为什么》扫描本整理为可按篇阅读和搜索的电子版。校对时逐篇对照原始 PDF，核对篇名、正文、图注和原书注音。有出处的现代补注与原书正文分开显示。

仓库首页进入同一个网页阅读器。在那里可以切换分册、搜索全文、开关拼音、查看现代补注、对照原书扫描页或使用「打印本篇」。旧的逐篇静态导出页已停用；请在阅读器内打开所需篇目，再用「分享」复制链接。

## 本地阅读

在完整检出的仓库根目录运行以下命令，再打开 <http://localhost:8765/>：

```bash
python -m http.server 8765
```

也可直接用浏览器打开仓库根目录的 `index.html`。本地阅读不需要安装 OCR 工具。

## 维护公开阅读器

| 路径 | 用途 |
| --- | --- |
| `index.html`、`电子版/index.html`、`电子版/assets/app.js` | 站点入口与阅读器 |
| `电子版/assets/public-title-corrections.js` | 已对照扫描件的篇名修正 |
| `电子版/assets/public-text-corrections.js` | 已对照扫描件的正文和原书注音修正 |
| `电子版/assets/public-modern-notes.js` | 有出处的现代补注 |
| `电子版/data/` | 随仓库保留的生成数据和搜索索引，供阅读器加载，不是校对编辑入口 |

修正记录按册、篇目及原值精确匹配；正文或注音修正须记录对应 PDF 页，现代补注须附可核查来源。打印使用与阅读页面相同的已修正篇名、正文和注音。全库搜索仍使用已有索引，在检索时对通过精确匹配的条目应用已核准的篇名和正文修正，不重建整份索引；未匹配的条目保持不变。

从完整检出的仓库根目录运行测试。第一项使用合成数据检查阅读器行为；第二项用现有公开索引逐条核对已登记的修正，确认搜索结果与阅读正文一致：

```bash
node --test 电子版/tools/test_public_reader.cjs
node --test 电子版/tools/test_public_search_guards.cjs
```

更新修正记录后，运行 `node 电子版/tools/test_public_search_guards.cjs --emit`，将输出保存到 `电子版/assets/public-search-guards.js`；无需重建全库索引。

在完整检出的仓库中，从根目录运行以下命令，检查公开阅读器所需的文件和数据：

```bash
python 电子版/tools/swhy.py smoke
```
