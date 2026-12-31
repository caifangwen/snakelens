# SnakeLens · 版权与第三方声明

Copyright © 2026 Frida and SnakeLens contributors

SnakeLens 自有代码按 [GNU GPL 第 3 版](LICENSE) 授权（SPDX `GPL-3.0-only`）。软件按原样提供，无任何担保。第三方组件、模型和网页快照归各自权利人所有。

## 引用代码

adv_extract.py 取自 Elias Dabbas 的 advertools 0.18.0 spider.py 中 _extract_content，完整 MIT 许可见 LICENSE-advertools.txt。上游 https://github.com/eliasdabbas/advertools 。通过 Parsel 使用相同的 XPath 接口，其他抓取代码独立实现。

## Windows 运行组件

- **Qt、PySide6 Essentials 和 Shiboken6** 使用独立动态库。随包提供 [LGPLv3](LGPL-3.0.txt) 和 [GPLv3](LICENSE) 文本。允许替换兼容库及为调试库修改而进行逆向工程。上游源码见 [Qt](https://download.qt.io/archive/qt/) 和 [Qt for Python](https://code.qt.io/cgit/pyside/pyside-setup.git/)。详见 [Qt 许可说明](https://doc.qt.io/qt-6/licensing.html)。
- **Python、Playwright 及其他依赖** 的版本见 [requirements.lock](requirements.lock)。Windows 包的 `docs/licenses` 收录 Python 许可和构建环境中可提取的许可、版权及通知文件。Edge 由用户独立安装。

## 可选模型

按需使用的语义模型分别来自 [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) 和 [paraphrase-multilingual-MiniLM-L12-v2](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2)，模型卡标注 Apache-2.0。固定的模型修订版本和 SHA-256 清单在 model_manager.py。用户选择安装时下载，不随源码和 ZIP 分发。

## Windows v1.0.0、v2.0.0 与 v2.5.0 对应源码

[下载 Qt 与 Qt for Python 6.12.1 对应源码](https://github.com/caifangwen/snakelens/releases/download/v1.0.0/Qt-6.12.1-source.zip) · [Qt 官方源文件](https://download.qt.io/archive/qt/6.12/6.12.1/submodules/) · [Qt for Python 官方源文件](https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.12.1-src/)

本版使用未改动的 Qt 6.12.1、PySide6 Essentials 6.12.1 和 Shiboken6 6.12.1，按 LGPLv3 使用。Qt 及其贡献者保留各自版权。Qt Base 提供 Core、Gui、Widgets、Network 以及平台、样式和 TLS 插件。Qt SVG 和 Qt Image Formats 提供 SVG 和其他图像支持。pyside-setup 包含 PySide 和 Shiboken。源码包保留原始许可、构建脚本和模块声明。原始归档 SHA-256 如下。

```text
0aa1cc6fccad1a3d326c01a793597d2c7cc9c81a9da2c2dd37e5d0bab04f2300  pyside-setup-everywhere-src-6.12.1.tar.xz
cd837bb9fd631e20439a04eaa0c2f252f19ad92fdf5adf10229d0fbc2fab2d53  qtbase-everywhere-src-6.12.1.tar.xz
20a40732228cf0734c5b2335d4a816c1cab97dcdcc6d13073c0b1065e1c6c608  qtimageformats-everywhere-src-6.12.1.tar.xz
6a7157a9a0556a129ae6582c7fbe57a0d6c0b83083cfcbd38d5d4a93b30c46e1  qtsvg-everywhere-src-6.12.1.tar.xz
```

如需替换库，退出 SnakeLens，备份安装目录，使用 Windows x64、Python 3.13 及兼容 ABI 构建相应模块。将库和配套插件按原目录结构放回 `_internal/PySide6` 与 `_internal/shiboken6`，再运行 `SnakeLens.exe --smoke` 验证。更换库后仍可运行程序，无需重新签名。

- Windows ZIP 的 `docs/SnakeLens-source.zip` 提供本版项目源码。主程序按 GPLv3 授权，许可全文见 `docs/LICENSE`，Qt 相关条款见 `docs/LGPL-3.0.txt`。
- `docs/licenses/supplemental` 包含 Qt 许可与归属声明、Node.js 26.15.1 及内置组件声明、OpenSSL 3.5.10、libffi、jieba 等声明。Playwright 的驱动声明也保留在 `_internal/playwright/driver/package`。ONNX Runtime 的第三方声明见 `docs/licenses/onnxruntime`。
- 再分发本版时，请一并提供许可、归属声明和对应源码，并确保用户可获得与所发二进制匹配的版本。
