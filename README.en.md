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
  <a href="https://github.com/caifangwen/snakelens/releases/latest/download/SnakeLens_Windows_x64.zip"><img src="https://img.shields.io/badge/SnakeLens%20v2.5.0-Windows%20x64%20ZIP-C51F3A?style=for-the-badge&amp;labelColor=242932" alt="Download SnakeLens v2.5.0 Windows x64 ZIP"></a>
  <br><a href="https://github.com/caifangwen/snakelens/releases/latest">Release notes and dependency sources</a>　·　<a href="https://github.com/caifangwen/snakelens/releases/latest/download/SHA256SUMS.txt">SHA256 checksums</a>
</p>

[Quick start](#start) · [Keyword research SOP](#sop) · [CSV example](examples/keyword-research.csv) · [Detailed guide in Chinese](GUIDE.zh-CN.md) · [Workflows](WORKFLOWS.md)

SnakeLens is a Windows application for auditing websites locally. It brings search queries, target URLs and page excerpts together so you can decide **which page should answer a query, what is missing, and whether a change helped**. Crawling, rule-based scoring, reporting and local recommendations require no AI key.

![SnakeLens desktop workspace](assets/workbench.png)

<a id="start"></a>
## Quick start

1. **Back up your projects before upgrading.** Some snapshots written since v2.1 use compression that older versions cannot read. Extract the entire ZIP into a new folder, keep `_internal` alongside the executables and open `SnakeLens.exe`.
2. Create a project and enter a full URL you have permission to crawl. Start with one page. Check its title, main text and page type before increasing crawl depth, interval and page limits under **Project → Crawl and scoring settings** (项目 → 抓取与评分配置).
3. If static HTML omits essential content, try dynamic rendering. Edge is the default. To use an installed copy of Chrome, set `$env:SNAKELENS_BROWSER="chrome"` in PowerShell and launch the app from that terminal.
4. In **Page layout** (页面布局), select a page to inspect keyword evidence and score deductions. Export a baseline before editing your site.

Run this command in the download folder and compare its output with the matching entry in `SHA256SUMS.txt`.

```powershell
Get-FileHash .\SnakeLens_Windows_x64.zip -Algorithm SHA256
```

<a id="sop"></a>
## Keyword research SOP

**Deliverables:** a sourced keyword list, a query-to-URL map, a prioritized task list and a record of changes. This example uses a fictional industrial pump supplier targeting English-speaking buyers in the US. The terms and weights are illustrative.

| Step | Procedure | Decision or deliverable |
| --- | --- | --- |
| 1. Define the market | Record country, language, device, date range and a conversion such as a quote request. List product lines, models, materials, applications and customer questions. | Keep each research set within a consistent market segment. |
| 2. Collect candidates | Combine catalog names, sales inquiries, internal searches and **Keyword candidates** (候选关键词). Import page-query rows from Search Console with clicks, impressions, position, date, country and device. | Record the source for each term. GSC impressions measure your site's visibility. Leave missing data blank and use a separate source for market-wide volume. |
| 3. Check intent | Review the first ten organic results for the target market or import an authorized SERP export. Count category pages, product pages, guides and comparisons. | Identify the dominant task and page type. Flag mixed results for review. |
| 4. Clean and cluster | Normalize whitespace and case while preserving model numbers, units and negations. Group terms by buyer task. Review topic clusters and potential cannibalization. | Group equivalents. Check search evidence before consolidating URLs that appear to compete for the same intent. |
| 5. Map queries | Assign one primary URL per intent cluster. Choose primary and supporting terms, target regions and matching modes. Log a content gap if no suitable page exists. | Explain each assignment. Avoid adding buying terms to an unrelated article just to improve coverage. |
| 6. Prioritize | Review commercially relevant pages in positions 4–20 and high-impression queries with low CTR. Use the local assistant's potential score gain alongside business judgment. Assign an owner. | Record a baseline, target region and acceptance check. Internal scores cannot predict ranking gains. |
| 7. Recheck | Publish the change, crawl again and compare excerpts and snapshots. Once enough data is available, compare two 28-day windows using the same country, device and query dimensions. Track clicks, impressions, CTR, position and leads. | Record technical fixes separately from business outcomes. Note seasonality, concurrent changes and small samples. |

### Worked example

| Query | Target URL path | What to check |
| --- | --- | --- |
| industrial water pump | `/pumps/` | Category title, H1 and introduction. Allow common noun plurals. |
| AB-120 | `/pumps/ab-120/` | Product name and model field. Verify that AB-1200 does not match. |
| stainless steel pump | Same product page | Verify the material before adding it to specifications or body copy. Use a supporting term. |
| how to size a water pump | `/guides/pump-sizing/` | Guide title, introduction and actionable sizing steps. |

Download the [UTF-8 mapping example](examples/keyword-research.csv) and replace the fictional URLs. Open **Import → Keyword mapping** (导入 → 关键词映射), select the URL and keyword columns, and choose **Read by row** (按行读取). Keep the Chinese field names and mode values for compatibility. The weights 3, 2 and 1 are relative priorities.

| CSV field | Meaning | Example values |
| --- | --- | --- |
| 关键词 / 类别 | Query / type | 型号 = model, 属性 = attribute, 问题 = question |
| 角色 / 权重 | Role / weight | 核心 = primary, 辅助 = supporting |
| 意图 / 目标区域 | Intent / target regions | 交易 = transactional, 正文 = body, 规格 = specifications |
| 模式 / 变体 / 来源 | Mode / variants / source | 精确 = exact, 词形 = noun forms, 短语 = phrase, 型号 = model code |

**Check the evidence.** Start with exact matching. Enable noun forms, separator variants, model codes, units or project synonyms only when appropriate. Use reordered matching only when word order preserves meaning. Exact matches in a target region earn 100 points, variants 80 and manually confirmed semantic matches up to 60. Misplaced terms earn at most 30. Template-only and other-page-only hits earn zero. Report failed fetches separately.

## Features and data handling

- **Resources and storage.** The status bar shows process CPU, memory, project size and HTTP bytes read. Browser subprocesses are excluded. Save a compact copy to choose how many snapshots to keep per URL.
- **Site insights.** Explore coverage heatmaps, score distributions, historical scores and GSC click trends. Historical scores are recalculated with the current keyword plan.
- **Workflows.** Reorder steps, preview actions, save YAML and schedule local reports. Run trusted files only. Live Google sync requires explicit foreground authorization.
- **Local assistant.** Priorities reflect potential score gains and impressions. External model requests require authorization. Daily and project budget checks use configured price estimates. Use provider controls for hard limits.
- **Privacy.** Projects default to `%LOCALAPPDATA%\SnakeLens`. Set `SEO_HOME` to change the location. Databases and reports may contain plaintext business information. Keep them private.

## CLI and development

Run these commands from the extracted folder. Replace `shop` with an existing project name.

```powershell
.\snakelens-cli.exe project list
.\snakelens-cli.exe coverage show --project shop
.\snakelens-cli.exe history drops --project shop
.\snakelens-cli.exe report export --project shop --output audit.xlsx
```

Add `bin` to PATH for the `snakelens` command. Use `snakelens-mcp.exe --read-only` for read-only MCP access. For source development use Windows x64 and Python 3.13. In the repository root run `python -m pip install .`, then `python main.py` or `python -m unittest -v`. Run `build.bat` to build the Windows package.

[CLI reference](CLI_REFERENCE.md) · [MCP tools](MCP_TOOLS.md) · [Workflows](WORKFLOWS.md) · [Examples](EXAMPLES.md) · [Schema](API_SCHEMA.json)

## License

Copyright © 2026 Frida and SnakeLens contributors · [GPL-3.0-only](LICENSE) · [Third-party notices and corresponding Qt source](THIRD_PARTY.md)
