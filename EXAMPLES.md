# 调用案例
以下在已添加 PATH 的终端执行，PowerShell 当前目录可替换 snakelens 为 .\snakelens-cli.exe。示例网址请改为自己的页面。
```
snakelens project create --project demo --url https://example.com/
snakelens audit page --project demo --url https://example.com/ --keywords "example,example domain"
snakelens mapping add --project demo --url https://example.com/ --keywords "example domain"
snakelens crawl website --project demo --max-pages 30 --depth 2 --async
snakelens jobs list --project demo
snakelens coverage show --project demo
snakelens keywords analyze --project demo --page-type 产品分类
snakelens quality analyze --project demo --page-type 博客
snakelens content audit --project demo --page-type 服务
snakelens cannibalization analyze --project demo
snakelens content-gap analyze --project demo
snakelens clusters list --project demo
snakelens recommend list --project demo
snakelens gsc import --project demo --file search.xlsx
snakelens opportunities list --project demo
snakelens crawl page --project demo --url https://example.com/ --force-refresh
snakelens history compare --project demo --url https://example.com/
snakelens report export --project demo --output report.xlsx
```
后台抓取后先等任务完成。查服务页时先看缺口，再复核流程与案例是否存在。博客长句和重复句仅提示人工检查。分类页应核对产品卡片和筛选器。GSC 表见 templates。

## 增量抓取与复检

在已有项目中执行以下命令。用实际任务 ID 替换 TASKID。只有在自己完成修改后再重新抓取。
```powershell
.\snakelens-cli.exe crawl page --project demo --url https://example.com/ --render static --incremental
.\snakelens-cli.exe breakdown list --project demo --url https://example.com/
.\snakelens-cli.exe tasks create --project demo --url https://example.com/
.\snakelens-cli.exe tasks list --project demo --fields 任务ID,URL,问题,状态
.\snakelens-cli.exe tasks update --project demo --task-ids TASKID --task-status 已完成
.\snakelens-cli.exe crawl page --project demo --url https://example.com/ --force-refresh
.\snakelens-cli.exe tasks verify --project demo --task-ids TASKID
.\snakelens-cli.exe history list --project demo --url https://example.com/
.\snakelens-cli.exe history compare --project demo --url https://example.com/ --before 1 --after 2
```
版本号来自 history list。GSC 对比建议先检查导入表的国家、设备值及日期完整性。
```powershell
.\snakelens-cli.exe gsc compare --project demo --split-date 2026-10-01 --days 28 --country usa --device MOBILE
.\snakelens-cli.exe related list --project demo
.\snakelens-cli.exe near list --project demo
.\snakelens-cli.exe workflow run --file examples/conditional.yaml --dry-run
```
