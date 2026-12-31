# SnakeLens · 版权与第三方声明

Copyright © 2026 Frida and SnakeLens contributors

SnakeLens 自有代码按 [GNU GPL 第 3 版](LICENSE) 授权（SPDX `GPL-3.0-only`）。软件按原样提供，无任何担保。第三方组件、模型和网页快照归各自权利人所有。

## 引用代码

adv_extract.py 取自 Elias Dabbas 的 advertools 0.18.0 spider.py 中 _extract_content，完整 MIT 许可见 LICENSE-advertools.txt。上游 https://github.com/eliasdabbas/advertools 。通过 Parsel 使用相同的 XPath 接口，其他抓取代码独立实现。

## Windows 运行组件

- **Qt、PySide6 Essentials 和 Shiboken6** 使用独立动态库。随包提供 [LGPLv3](LGPL-3.0.txt) 和 [GPLv3](LICENSE) 文本。允许替换兼容库及为调试库修改而进行逆向工程。上游源码见 [Qt](https://download.qt.io/archive/qt/) 和 [Qt for Python](https://code.qt.io/cgit/pyside/pyside-setup.git/)。分发前应核对实际打包模块、插件与对应版本源码的提供方式，详见 [Qt 许可说明](https://doc.qt.io/qt-6/licensing.html)。
- **Python、Playwright 及其他依赖** 的版本见 [requirements.lock](requirements.lock)。Windows 包的 `docs/licenses` 收录 Python 许可和构建环境中可提取的许可、版权及通知文件。Edge 由用户独立安装。

## 可选模型

按需使用的语义模型分别来自 [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) 和 [paraphrase-multilingual-MiniLM-L12-v2](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2)，模型卡标注 Apache-2.0。固定的模型修订版本和 SHA-256 清单在 model_manager.py。用户选择安装时下载，不随源码和 ZIP 分发。
