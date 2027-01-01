<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/dark.svg">
    <img src="assets/logo.svg" width="280" alt="SnakeLens — Website Intelligence">
  </picture>
</p>

<h1 align="center">SnakeLens — Website Intelligence</h1>
<p align="center"><strong>See Deeper. Rank Smarter.</strong><br>看得更深，优化更智能。</p>
<p align="center">
  <a href="LICENSE"><img alt="GPL v3 only" src="https://img.shields.io/badge/license-GPLv3--only-C51F3A?style=flat-square"></a>
  <img alt="Windows x64" src="https://img.shields.io/badge/Windows-x64-242932?style=flat-square">
  <img alt="Python 3.13" src="https://img.shields.io/badge/Python-3.13-242932?style=flat-square&amp;logo=python&amp;logoColor=white">
  <a href="MCP_TOOLS.md"><img alt="MCP stdio" src="https://img.shields.io/badge/MCP-stdio-242932?style=flat-square"></a>
  <a href="https://github.com/caifangwen/snakelens/commits/main"><img alt="最近提交" src="https://img.shields.io/github/last-commit/caifangwen/snakelens?style=flat-square&amp;color=C51F3A"></a>
</p>
<p align="center"><strong>简体中文</strong> · <a href="README.en.md">English</a></p>
<p align="center">
  <a href="https://github.com/caifangwen/snakelens/releases/latest/download/SnakeLens_Windows_x64.zip"><img src="https://img.shields.io/badge/SnakeLens%20v3.1.0-Windows%20x64%20ZIP-C51F3A?style=for-the-badge&amp;labelColor=242932" alt="下载 SnakeLens v3.1.0 Windows x64 ZIP"></a>
  <br><a href="https://github.com/caifangwen/snakelens/releases/latest">最新发行版</a>　·　<a href="https://github.com/caifangwen/snakelens/releases/latest/download/SHA256SUMS.txt">SHA256 校验文件</a>
</p>

**SnakeLens 是一款在 Windows 本地运行的网站 SEO 审计工具。** 输入网站地址，抓取页面后，你可以对照网页原文检查关键词、追踪从首页到产品页的路径，并在改版后只复检改过的页面。常规抓取和分析无需 AI 密钥。

[首次抓取](#start) · [规划关键词](#sop) · [检查内链](#links) · [复检与备份](#review) · [命令行](#cli)

![SnakeLens 桌面工作台](assets/workbench.png)

<a id="start"></a>
## 第一次使用

1. 下载 [Windows x64 压缩包](https://github.com/caifangwen/snakelens/releases/latest/download/SnakeLens_Windows_x64.zip)，完整解压到新目录，保留 `_internal`，运行 `SnakeLens.exe`。使用发行包无需另装 Python。升级前请先备份工程。
2. 打开 **项目 → 新建**，为网站建立独立工程。只抓取你有权访问和审计的公开页面。
3. 确认「项目 → 抓取与评分配置」中的深度为 0，在顶部网址栏粘贴一个代表性的产品页地址，点击「单页」。打开「页面布局」，检查页面类型、Title、H1、规格和正文。确认产品信息能读到，再扩大范围。
4. 打开 **项目 → 抓取与评分配置**，设置页数上限、深度、请求间隔和并发数。首次全站抓取前，按计划采集的页面数调整上限。

**已有工程？** 直接选择 **项目 → 恢复为新项目**，打开可信的 `.db` 文件。想先查看保存的内容，在「启动审计」中选择「本地快照」，无需重新访问网站。

### 选择抓取方式

| 手头有什么 | 怎么操作 |
| --- | --- |
| 网站有 Sitemap | 在网址栏填入站点地图的完整地址，选择 **抓取 → 解析 Sitemap 并抓取**。 |
| 只有网站首页 | 在配置中将深度设为大于 0，确认工程站点为首页地址，选择 **启动审计 → 全站审计**。 |
| 已整理好一批 URL | 选择 **抓取 → 从文件抓取**，导入网址列表。 |
| 上次抓取中断 | 打开原工程，选择 **抓取 → 继续未完成队列**。新建批量抓取会替换原队列。 |

**页面抓到了，重要字段却是空的？** 先对比浏览器中的内容与提取原文。若规格要等脚本加载才出现，切换到自动或动态模式，先复检一个样页。动态渲染默认使用 Edge。若抓错了页面类型，先用 **抓取 → 修正选中页面类型**，再检查「模板与抓取评分」中的区域选择器。

<a id="sop"></a>
## 把关键词分配给合适的页面

以 [水泵关键词示例 CSV](examples/keyword-research.csv) 为例。把示例网址换成自己站内的真实地址，保留表头，通过 **导入 → 关键词映射** 导入。在「页面布局」中选中页面，点击区域命中次数，查看匹配到的原文。

| 搜索词 | 主要承接页面 | 检查重点 |
| --- | --- | --- |
| industrial water pump | 水泵分类页 | 标题和分类介绍是否能帮助买家选择产品 |
| AB-120 | 具体型号详情页 | Title、H1 和型号字段是否一致 |
| stainless steel pump | 符合材质的多款产品 | 作为辅助词，核对规格和正文中的材质描述 |
| how to size a water pump | 选型指南 | 导言是否回答选型问题，能否找到适合的产品 |

区域矩阵中，绿色表示命中目标位置，橙色表示只在其他位置出现，红色表示目标缺失。空白表示未知，横线表示不适用。不同区域可能包含同一段文字，统计总次数请看全页词频。

### 不想手填系列词时

1. 选中已抓取的产品分类页或详情页，打开 **操作 → 内链结构与明细 → 系列用词**。看「覆盖」和「当前页」，找出同系列常见、当前产品尚未检出的表达。
2. 候选词来自 H1、材料、规格、属性、短描述和特点。至少两页出现且覆盖系列三分之一才会进入候选筛选。覆盖半数及以上标为「广泛使用」。若还匹配对应分类页的 Title 或 H1，会提示「分类主攻，详情辅助」。
3. 需要持续观察时，在页面清单中选中分类页，或多选同语言的系列产品。打开 **关键词 → 批量配置词组 → 从产品页推荐系列词**，勾选词后点「加入新观察组」。保留「辅助」和「只看分布」，核对网址后点「保存全部并重算」。

例如，10 款泵中有 7 款写了不锈钢，先确认其余型号的实际材质。铸铁型号无需补词。共用属性本身不足以判定关键词蚕食。若要判断多个页面是否争抢同一查询，可通过 **导入 → GSC** 导入搜索数据，对照不同页面的曝光和点击变化。

<a id="links"></a>
## 从首页追踪到产品详情页

打开 **操作 → 内链结构与明细**。从首页逐级展开分类和产品，或搜索 URL 直接定位。紫色表示首页，蓝色表示产品分类或列表，绿色表示产品详情，棕橙色表示博客，灰色表示其他页面。

- **产品是否容易找到？** 层级 00 是首页，每向右一列多一次点击。切换「全部链接路径」与「仅正文路径」。若某款产品只在前者出现，检查分类介绍或选型指南中是否有自然的链接位置。
- **究竟是哪条链接？** 层级图为每页展示一条最短路径。「本页入链」「本页出链」和「全站内链」保留具体来源、目标、锚文本、区域和重复位置。双击网址定位页面，Ctrl+C 复制选中行。
- **哪些页面值得互链？** 选中产品，在「系列内链」中查看来源、目标和共同表达。建议会排除已有的链接方向。确认上下文有用后再到网站后台编辑，SnakeLens 不会自动改站。

看到「样本无入链」或未连通提示时，先确认首页、分类页和中间页面都已抓取。部分样本无法证明全站都没有入链。

<a id="review"></a>
## 改完一页，怎样确认效果？

1. 修改网站前先「导出」报告，保留对照。修改上线后，在页面清单只选中该页，打开 **启动审计 → 选中 URL**。
2. 打开 **操作 → 快照变化**，对照最近两版。单页复检保留全站队列，桌面端仍会刷新全站报告。
3. 在 **操作 → 我的待办** 中复核任务。页面文案已更新可以通过快照确认，排名和点击变化还需要后续搜索数据。

### 备份与迁移

用 **项目 → 备份 / 复制** 保存独立的 `.db` 文件，换电脑后通过 **项目 → 恢复为新项目** 打开。默认数据目录为 `%LOCALAPPDATA%\SnakeLens`，可用 `SEO_HOME` 更改。工程、摘要缓存和报告可能含有业务数据，请勿上传到公开仓库。

<a id="cli"></a>
## 命令行与自动化

在解压目录打开 PowerShell。将 `shop` 和示例 URL 替换为已有工程名和真实页面地址。第二条命令读取本地数据，第三条会联网复检一页。

```powershell
.\snakelens-cli.exe project list
.\snakelens-cli.exe keywords series --project shop --url https://example.org/pumps/
.\snakelens-cli.exe page recheck --project shop --url https://example.org/pumps/ab-120/
.\snakelens-cli.exe report export --project shop --output audit.xlsx
```

需要只读 MCP 服务时运行 `.\snakelens-mcp.exe --read-only`。从源码运行请使用 Windows x64 和 Python 3.13，在仓库根目录执行 `python -m pip install .` 和 `python main.py`。运行 `python -m unittest -v` 测试，使用 `build.bat` 打包。

[完整操作指南](GUIDE.zh-CN.md) · [CLI 参考](CLI_REFERENCE.md) · [MCP 工具](MCP_TOOLS.md) · [工作流](WORKFLOWS.md) · [审计示例](EXAMPLES.md) · [数据结构](API_SCHEMA.json)

## 版权与许可

Copyright © 2026 Frida and SnakeLens contributors · [GPL-3.0-only](LICENSE) · [第三方声明及 Qt 对应源码](THIRD_PARTY.md)
