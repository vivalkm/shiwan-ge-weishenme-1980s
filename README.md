# 《十万个为什么》1980 年代版 · 电子化项目

[在线阅读](https://vivalkm.github.io/shiwan-ge-weishenme-1980s/) · [网页阅读器](电子版/index.html) · [静态篇目目录](电子版/export/index.html)

项目将 14 册《十万个为什么》扫描本整理为可按篇阅读和搜索的电子版。主要工作是逐篇对照原始 PDF，修正 OCR 错漏，并核对篇名、正文、插图、图注和原书注音。网页阅读器提供全文拼音开关；有出处的现代科学补注独立于原书正文显示。

当前公开版在已有电子版基础上收录部分经原书核对的修正。完整的逐篇校对进度另有记录。网页阅读器可显示这些修正，静态导出、全库搜索索引和阅读器内的打印视图仍使用原有生成数据，个别篇名、正文或注音可能与网页正文有差异。

## 本地阅读

从完整检出的仓库根目录运行以下命令，再打开 <http://localhost:8765/>：

```bash
python -m http.server 8765
```

也可直接在浏览器打开仓库根目录的 `index.html`。本地阅读使用随仓库提供的静态文件，无需安装 OCR 工具。GitHub Pages 也从根目录的 `index.html` 进入。

## 维护公开阅读器

| 路径 | 用途 |
| --- | --- |
| `电子版/index.html`、`电子版/assets/app.js` | 阅读器入口、搜索、目录和渲染逻辑 |
| `电子版/assets/public-title-corrections.js` | 已对照扫描件的篇名修正 |
| `电子版/assets/public-text-corrections.js` | 已对照扫描件的正文和原书注音修正 |
| `电子版/assets/public-modern-notes.js` | 独立呈现的现代补注，每条附来源 |
| `电子版/data/`、`电子版/export/` | 已生成的阅读器数据、搜索索引及静态打印页 |
| `电子版/tools/`、`电子版/corrections/` | 历史 OCR、导出工具与校对记录 |

修正记录按册、篇目及原值精确匹配。新增正文或注音修正时，记录相应 PDF 页，并核对拼音与相邻文字的对齐。新增现代补注时，提供可核查的来源。阅读器回归测试使用合成数据，从仓库根目录运行：

```bash
node --test 电子版/tools/test_public_reader.cjs
```

如需查阅早期 OCR 工具用法，见 `电子版/swhy-digitize.skill`。初始电子版可参阅 [原项目演示](https://mazingyu.github.io/shiwan-ge-weishenme-1980s/)。
