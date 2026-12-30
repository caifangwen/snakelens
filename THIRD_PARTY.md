# 第三方声明
adv_extract.py 取自 Elias Dabbas 的 advertools 0.18.0 spider.py 中 _extract_content，完整 MIT 许可见 LICENSE-advertools.txt。上游 https://github.com/eliasdabbas/advertools 。通过 Parsel 使用相同的 XPath 接口，其他抓取代码独立实现。
运行包的 docs/licenses 复制构建环境中能从 Python 包元数据找到的许可和声明，依赖版本见 requirements.lock。PySide6 / Qt 使用动态库，适用 LGPLv3 等条款，源码及许可信息见 https://code.qt.io/ 和 https://www.qt.io/licensing/open-source-lgpl-obligations 。Playwright 及其驱动保留随包声明。Edge 为操作系统独立应用。软件仅限本地个人使用，未完成对外再分发的许可审查。

按需使用的语义模型分别来自 [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) 和 [paraphrase-multilingual-MiniLM-L12-v2](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2)，模型卡标注 Apache-2.0。固定的模型修订版本和 SHA-256 清单在 model_manager.py。用户选择安装时下载，不随源码和 ZIP 分发。
