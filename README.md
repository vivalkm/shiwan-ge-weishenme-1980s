# 《十万个为什么》1980 年代版 · 彩图电子书

**[打开在线书架](https://vivalkm.github.io/shiwan-ge-weishenme-1980s/ebook/index.html)** · [读一篇《为什么农作物要适时种植？》](https://vivalkm.github.io/shiwan-ge-weishenme-1980s/ebook/index.html#v=《十万个为什么》植物_2&id=植物_2%3A001&n=1)

小时候读过的《十万个为什么》，现在可以在手机和电脑上翻阅了。书架上有 1980 年代版的 **14 册**，目前收录 **1,891 篇文章**。还记得封面，可以按封面挑一本读。只记得问题里的几个字，也能在全套书里搜到原文。

## 对照原书校对，重绘彩色插图

我们以原书扫描本为底本，逐篇对照 PDF 校对篇名、作者和正文，也核对图注、表格、公式和单位。插图放在对应的段落附近，读到书里讲的结构或现象，随手就能对照看图。

全套电子书的 2,961 幅插图中，**2,951 幅已彩色重绘**。下面两组图可以点开放大，看看插秧机上的秧苗和大坝上由近及远的支墩。

### 插秧图 · 《植物下册》PDF 第 16 页

| 原书黑白插图 | 电子版彩色重绘 |
| :---: | :---: |
| ![插秧图黑白原图](ebook/source/original-illustrations/plants_2/001-timely-rice-farming-7e0f13ee024f.png) | ![插秧图彩色重绘](ebook/assets/restored/plants_2/001-timely-rice-farming-7e0f13ee024f.png) |

### 佛子岭水库图 · 《地学》PDF 第 96 页

| 原书黑白插图 | 电子版彩色重绘 |
| :---: | :---: |
| ![佛子岭水库黑白原图](ebook/source/original-illustrations/earth-science_1/035-fuziling-reservoir-full-16cdd12740bf.png) | ![佛子岭水库彩色重绘](ebook/assets/restored/earth-science_1/035-fuziling-reservoir-full-16cdd12740bf.png) |

重绘时，我们对照原书核对图中的文字、数字、箭头和引线。每幅重绘图都保留了[对应的黑白原图](ebook/source/original-illustrations/)。另有 10 幅沿用原图，其中包括需要保留真实影像的显微照片和依靠黑白反差呈现效果的光渗错觉图。

## 从一个问题读到下一个

- **遇到生字，打开拼音。** 点击「拼音」就能看到逐字注音，再点一次即可隐藏。用「小」「大」调整正文字号。
- **想找一段记得的原文，试试跨册搜索。** 在书架和文章页都能搜标题、作者、正文和现代补注。结果可以按册筛选，点开正文或补注的匹配项就能跳到对应段落。
- **想知道今天怎么看，翻到篇末。** 原书出版已有四十多年。部分文章附有注明来源的现代补注，说明哪些认识有了变化、原来的解释在什么条件下成立。需要特别留意的安全提示放在相关段落或插图旁。
- **还有好奇的地方，看看「延伸阅读」。** 每条推荐都写明两篇文章的关联。比如读完[《太阳上的黑子是什么？》](https://vivalkm.github.io/shiwan-ge-weishenme-1980s/ebook/index.html#v=《十万个为什么》天文_1&id=天文_1%3A056&n=56)，可以接着看天文学家怎样测量太阳的温度，弄懂黑子为什么显得暗，也可以跳到《气象》，看看太阳活动与极光有什么关系。

## 项目由来

最初是在微博上看到有人尝试把这套书做成电子版，我从 [mazingyu 的原始项目](https://github.com/mazingyu/shiwan-ge-weishenme-1980s) fork 了这个仓库。感谢原作者的思路和整理的扫描本。阅读时发现早期电子版有不少错漏，我就从原始 PDF 重新校对，陆续加上了拼音、彩色插图、现代补注和跨册检索。

原书扫描件保存在仓库根目录。部分篇目尚未收录，详见[校对与收录进度](docs/ocr-verification-status.md)。

## 在本地阅读

下载仓库后，在仓库根目录运行以下命令，再用浏览器打开[本地书架](http://127.0.0.1:8000/ebook/)。

```powershell
python -m http.server 8000 --bind 127.0.0.1
```

参与校对或维护，请参阅[交接手册](docs/agent-handover.md)。
