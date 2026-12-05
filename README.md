# 天涯书架

在 Chrome 或 Safari 中打开本目录的 `index.html`。本地阅读无需安装依赖。`assets` 放网页正文和必要的原页图像；同级的 `e-book` 放原版 PDF，它的位置决定「原页」链接能否打开。

书架收录 `e-book` 按文件名排序的前 110 份 PDF，共 106 个书目。001、006、008 和 104 各保留两个文件，分别记录进度。编号 055、100、102 和 105 各有两份内容不同的 PDF，分别显示为独立书目。阅读进度、字号和主题仅保存在当前浏览器；更换浏览器或打开方式（文件、localhost、云端）时不共享进度。

如浏览器限制本地文件加载，在上一级目录运行 `python3 -m http.server 8756 --bind 127.0.0.1`，然后访问 `http://127.0.0.1:8756/天涯书架/`。

## 更新书库

`tools/build_books.py` 生成正文和页码定位数据。转换需要 Python 3.9+ 和 PyMuPDF（首批使用 1.26.5）。网页本身没有运行依赖。

```sh
python3 -m pip install PyMuPDF==1.26.5
python3 tools/build_books.py
```

只更新第 91–110 份时，运行 `python3 tools/build_books.py --from-file 91`，保留前 90 份的正文及定位数据。

遇到图文位置不明确或没有文字层的页面，正文显示原页图像；这类页面没有可提取文字时不参与书内搜索。目录优先使用 PDF 原有链接定位；部分书只有页段导航。
转换时会为 2,000 页及以上的书生成独立搜索索引；只有提交搜索时才加载它，打开正文仍按页段读取。

## GitHub Pages 部署

本项目无需构建或后端，仓库根目录直接放 `index.html`、`assets/` 和本 README，不再套一层「天涯书架」文件夹。

仓库 **Settings → Pages → Build and deployment → Source** 选择 **GitHub Actions**，推送至 `main` 或手动运行 **Actions → Deploy bookshelf to GitHub Pages**。发布工作流只打包网页入口、`assets/` 和 `.nojekyll`，不发布转换脚本、Git 元数据或原版 PDF。

原版 PDF 保留在本地，不包含在公开仓库中。公开网站上未配置 PDF 地址的「原页」入口会隐藏，并显示「网页版 · 原版 PDF 暂未公开」；正文、原页图像和图片放大不受影响。本地文件或 localhost 访问仍保留上一级 `e-book/` 链接。

后续可在读者脚本执行前定义 `window.TianyaOriginals` 映射：键为版本 ID，值为对应 PDF 的公开 HTTPS 地址；配置的版本将恢复原页入口。不要把本地路径、访问令牌或密钥放进公开页面。

阅读进度只保存于当前浏览器，不会自动同步到其他设备，也不会将原有本地进度迁移至 GitHub Pages。

发布者应确保拥有所发布正文与图像的必要权利，并避免上传个人隐私或其他不宜公开的信息。
