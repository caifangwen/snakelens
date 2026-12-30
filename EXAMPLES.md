# 调用案例
以下在已添加 PATH 的终端执行，PowerShell 当前目录可替换 seo 为 .\seo.exe。示例网址请改为自己的页面。
```
seo project create --project demo --url https://example.com/
seo audit page --project demo --url https://example.com/ --keywords "example,example domain"
seo mapping add --project demo --url https://example.com/ --keywords "example domain"
seo crawl website --project demo --max-pages 30 --depth 2 --async
seo jobs list --project demo
seo coverage show --project demo
seo keywords analyze --project demo --page-type 产品分类
seo quality analyze --project demo --page-type 博客
seo content audit --project demo --page-type 服务
seo cannibalization analyze --project demo
seo content-gap analyze --project demo
seo clusters list --project demo
seo recommend list --project demo
seo gsc import --project demo --file search.xlsx
seo opportunities list --project demo
seo crawl page --project demo --url https://example.com/ --force-refresh
seo history compare --project demo --url https://example.com/
seo report export --project demo --output report.xlsx
```
后台抓取后先等任务完成。查服务页时先看缺口，再复核流程与案例是否存在。博客长句和重复句仅提示人工检查。分类页应核对产品卡片和筛选器。GSC 表见 templates。

## 增量抓取与复检

在已有项目中执行以下命令。用实际任务 ID 替换 TASKID。只有在自己完成修改后再重新抓取。
```powershell
.\seo.exe crawl page --project demo --url https://example.com/ --render static --incremental
.\seo.exe breakdown list --project demo --url https://example.com/
.\seo.exe tasks create --project demo --url https://example.com/
.\seo.exe tasks list --project demo --fields 任务ID,URL,问题,状态
.\seo.exe tasks update --project demo --task-ids TASKID --task-status 已完成
.\seo.exe crawl page --project demo --url https://example.com/ --force-refresh
.\seo.exe tasks verify --project demo --task-ids TASKID
.\seo.exe history list --project demo --url https://example.com/
.\seo.exe history compare --project demo --url https://example.com/ --before 1 --after 2
```
版本号来自 history list。GSC 对比建议先检查导入表的国家、设备值及日期完整性。
```powershell
.\seo.exe gsc compare --project demo --split-date 2026-10-01 --days 28 --country usa --device MOBILE
.\seo.exe related list --project demo
.\seo.exe near list --project demo
.\seo.exe workflow run --file examples/conditional.yaml --dry-run
```
