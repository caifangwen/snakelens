<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/dark.svg">
    <img src="assets/logo.svg" width="280" alt="SnakeLens — Website Intelligence">
  </picture>
</p>

<h1 align="center">SnakeLens — Website Intelligence</h1>
<p align="center"><strong>See Deeper. Rank Smarter.</strong></p>
<p align="center">
  <a href="LICENSE"><img alt="GPL v3 only" src="https://img.shields.io/badge/license-GPLv3--only-C51F3A?style=flat-square"></a>
  <img alt="Windows x64" src="https://img.shields.io/badge/Windows-x64-242932?style=flat-square">
  <img alt="Python 3.13" src="https://img.shields.io/badge/Python-3.13-242932?style=flat-square&amp;logo=python&amp;logoColor=white">
  <a href="MCP_TOOLS.md"><img alt="MCP stdio" src="https://img.shields.io/badge/MCP-stdio-242932?style=flat-square"></a>
  <a href="https://github.com/caifangwen/snakelens/commits/main"><img alt="Latest commit" src="https://img.shields.io/github/last-commit/caifangwen/snakelens?style=flat-square&amp;color=C51F3A"></a>
</p>
<p align="center"><a href="README.md">简体中文</a> · <strong>English</strong></p>
<p align="center">
  <a href="https://github.com/caifangwen/snakelens/releases/latest/download/SnakeLens_Windows_x64.zip"><img src="https://img.shields.io/badge/SnakeLens%20v3.1.0-Windows%20x64%20ZIP-C51F3A?style=for-the-badge&amp;labelColor=242932" alt="Download SnakeLens v3.1.0 Windows x64 ZIP"></a>
  <br><a href="https://github.com/caifangwen/snakelens/releases/latest">Latest release</a>　·　<a href="https://github.com/caifangwen/snakelens/releases/latest/download/SHA256SUMS.txt">SHA256 checksums</a>
</p>

**SnakeLens is a local SEO audit tool for Windows.** Check whether a page answers its target query, trace how visitors can reach it from the homepage, and recheck it after an edit. Crawling and rule-based analysis work without an AI key.

[First crawl](#start) · [Keyword planning](#sop) · [Internal links](#links) · [Rechecks and backups](#review) · [CLI](#cli)

![SnakeLens desktop workspace](assets/workbench.png)

<a id="start"></a>
## Run your first crawl

The menu labels below match the Chinese desktop interface.

1. Download the [Windows x64 ZIP](https://github.com/caifangwen/snakelens/releases/latest/download/SnakeLens_Windows_x64.zip). Extract the entire archive into a new folder, keep `_internal` in place and run `SnakeLens.exe`. The download includes the Python runtime. Back up existing projects before upgrading.
2. Choose **项目 → 新建** to create a project for one site. Only crawl public pages you are authorized to audit.
3. Set depth to 0 in **项目 → 抓取与评分配置**. Paste a representative product URL into the top bar and click **单页**. Check the page type, title, H1, specifications and body in **页面布局** before scaling up.
4. Set the page limit, depth, request interval and concurrency in **项目 → 抓取与评分配置**. Make sure the limit accommodates the pages you plan to crawl.

**Already have a project?** Choose **项目 → 恢复为新项目** and open a trusted `.db` file. Select **启动审计 → 本地快照** to analyze saved pages offline.

| Starting point | Action |
| --- | --- |
| Sitemap | Paste the sitemap URL into the top bar and select **抓取 → 解析 Sitemap 并抓取**. |
| Homepage | Set the project site to the homepage, increase depth above 0 and choose **启动审计 → 全站审计**. |
| URL list | Choose **抓取 → 从文件抓取** and select the list. |
| Interrupted crawl | Open the original project and select **抓取 → 继续未完成队列**. Starting a new bulk crawl replaces the queue. |

If specifications appear only after scripts load, try automatic or dynamic rendering on one page first. Dynamic rendering uses Edge by default. If the page type is wrong, choose **抓取 → 修正选中页面类型** before adjusting selectors under **模板与抓取评分**.

<a id="sop"></a>
## Assign keywords to pages

Open the [sample pump catalog CSV](examples/keyword-research.csv), replace the example URLs with your own, keep the original headers and import it via **导入 → 关键词映射**. Select a page in **页面布局** and click a match count to inspect the text.

| Query | Page | What to check |
| --- | --- | --- |
| industrial water pump | Category | Do the title and introduction help buyers choose a pump? |
| AB-120 | Product | Do the title, H1 and model field agree? |
| stainless steel pump | Applicable products | Is the material accurate in the specifications and body? |
| how to size a water pump | Buying guide | Does the introduction answer the question and lead to suitable products? |

Green indicates a match in a target area, orange a match elsewhere and red a missing target. Blank means unknown and a dash means not applicable. Use the page-wide frequency for totals because areas can overlap.

### Find shared product terms

1. Select a crawled category or product and open **操作 → 内链结构与明细 → 系列用词**. Compare family coverage with the current page.
2. Candidates come from H1, materials, specifications, attributes, short descriptions and features. A term must appear on at least two pages and at least one third of the family to qualify. At half or more it is marked widespread. A matching category title or H1 can also prompt a recommendation to target the term on the category and support it on product pages.
3. To track terms over time, select a category or several products in the same language. Choose **关键词 → 批量配置词组 → 从产品页推荐系列词**. Select terms, click **加入新观察组**, keep **辅助** and **只看分布**, verify the URLs and click **保存全部并重算**.

If seven of ten pumps mention stainless steel, check the other three models before editing. A cast-iron pump does not need that phrase. Shared attributes alone do not establish keyword cannibalization. Import Search Console data through **导入 → GSC** to compare clicks and impressions for the same query across pages.

<a id="links"></a>
## Trace a path from the homepage

Open **操作 → 内链结构与明细**. Expand branches or search for a URL. Purple marks the homepage, blue product categories and lists, green products, orange blog pages and gray other pages.

- **Can visitors find the product?** Each column after level 00 adds one click. Compare **全部链接路径** with **仅正文路径**. If a product disappears in the second view, look for a suitable link from a category introduction or buying guide.
- **Which link led here?** The tree shows one shortest path per page. **本页入链**, **本页出链** and **全站内链** retain individual placements, source and target URLs, anchor text and regions. Double-click a URL to locate it or press Ctrl+C to copy selected rows.
- **Which links could help?** Select a product and open **系列内链**. Review the proposed direction and shared phrases. Existing directions are excluded. Review the context before editing your site manually.

Before treating a page as an orphan, check whether the sample includes the homepage, categories and intermediate pages.

<a id="review"></a>
## Verify edits and back up your project

1. Click **导出** to save a baseline. After publishing an edit, select only the changed page and choose **启动审计 → 选中 URL**. The desktop refreshes the site report while preserving the bulk crawl queue.
2. Compare the two latest snapshots under **操作 → 快照变化**. Review tasks under **操作 → 我的待办**. Use subsequent search data to evaluate traffic changes.
3. Save a standalone `.db` with **项目 → 备份 / 复制**. On another computer, open it with **项目 → 恢复为新项目**. The default folder is `%LOCALAPPDATA%\SnakeLens`. Set `SEO_HOME` to change it. Keep databases, summary caches and reports out of public repositories.

<a id="cli"></a>
## CLI and automation

Open PowerShell in the extracted folder. Replace `shop` and the sample URLs with your project and pages. The second command reads local data. The third fetches one page.

```powershell
.\snakelens-cli.exe project list
.\snakelens-cli.exe keywords series --project shop --url https://example.org/pumps/
.\snakelens-cli.exe page recheck --project shop --url https://example.org/pumps/ab-120/
.\snakelens-cli.exe report export --project shop --output audit.xlsx
```

Run `.\snakelens-mcp.exe --read-only` for a read-only MCP server. For development on Windows x64 with Python 3.13, run `python -m pip install .` and `python main.py` from the repository root. Run tests with `python -m unittest -v` and build the Windows package with `build.bat`.

[Chinese guide](GUIDE.zh-CN.md) · [CLI reference](CLI_REFERENCE.md) · [MCP tools](MCP_TOOLS.md) · [Workflows](WORKFLOWS.md) · [Examples](EXAMPLES.md) · [API schema](API_SCHEMA.json)

## License

Copyright © 2026 Frida and SnakeLens contributors · [GPL-3.0-only](LICENSE) · [Third-party notices and corresponding Qt source](THIRD_PARTY.md)
