# Website SEO Auditor · Windows x64
当前实现范围和测试环境见 TEST_REPORT.md。运行版在 dist/WebsiteSEOAuditor，分发时只需一个 ZIP。完整解压到可写目录后双击 WebsiteSEOAuditor.exe，保留同级 _internal。命令行示例见 EXAMPLES.md。离线使用已抓取数据不需要 API Key。

## 第一次审计
1. 选择项目菜单新建项目。上方输入完整网址，点开始抓取。默认只抓输入页。在「项目 → 抓取与评分配置」内改深度为 2 可跟踪同主机内链。用上限控制规模。站点地图由抓取菜单导入，单独一次只解析输入框第一个地址。暂停与停止在当前页面处理结束后生效，继续未完成队列前不要新开另一批。
2. 选中页面行自动填入地址，点映射关键词，每行一个。也可在导入菜单选择 UTF-8 CSV 或 XLSX 第一张表。运行包 templates（源码中为 模板）提供空白表及真实报告。多列映射每列是一类词，逗号、分号或换行分隔。单词单行格式的变体用 | 分隔。目标区域如 Title,H1,正文，命中任一视为覆盖。类别可用核心、辅助、规格、问题、应用、服务、分类。模式留空默认精确，也可填词形（英文复数启发式）、短语（连字符）、单位（带属性名的长度、质量或功率）、正则、模糊、语义。意图标签可填导航、信息、交易、商业调研。审核填忽略或不适用会排除。
3. 关键词分布中正文单独计数，子区域不可相加。右侧展开证据。数字列点击排序，可在表格搜索。检查抓取队列错误、内容区域及识别依据，再看覆盖率和审计评分。缺正文、空模板、折叠和动态内容请结合原网页核实。按语言使用正文 TF-IDF 特征和余弦相似度聚类，蚕食是多 URL 重叠线索。
4. 项目菜单手工分类示例 {"https://example.com/":{"类型":"产品","意图":"交易","主题":"泵"}}。项目配置中「分类」为类型到路径正则，「区域」示例 {"产品":{"规格":"table.spec","型号":"xpath://span[@class='sku']"}}。「必需」示例 {"产品":"H1 规格 价格"}。「权重」可用类型或 URL 作键，八项数字依次为核心、辅助、意图、完整度、结构、技术、内链、信任。无适用权重时留空。更改规则后重新解析已保存的最近快照。模板见 weights.json、required.json、areas.json。
5. 竞品模板的 URL 填竞争页面，本站填自己的对应 URL。两个页面都须实际抓取。GSC 导入按 URL 和查询组合的明细表，曝光与点击填数字，缺失留空。请避免混入重复汇总行。SERP 使用自行获得的排名表。无查询不表示零曝光。Google 实际索引检查结果在 Google索引 表中查看，需先完成授权。
6. 选中问题后用操作菜单转为任务。切到优化任务后通过编辑当前数据表修改状态及备注，先备份。导出 Excel、HTML、JSON 为项目报告，CSV 为当前筛选结果。Excel 每个单元格最多 32767 字符，长文本请保留 JSON。重新抓取后，可在历史记录中按 Ctrl 选择同一网址两行，用操作菜单比较两个版本。
7. 动态模式需要本机安装 Edge，自动模式仅依据静态文本长度判断。默认只允许公网 HTTP(S)，仅 GUI 可设置允许本机访问回环测试服务。渲染限制同源 GET，页面可能依赖未加载的资源。请只测试有授权的网站，尤其注意动态网页脚本、导入文件、报告和本地数据库的可信性。
8. 可选 AI 地址填可信的 HTTPS OpenAI 兼容 chat/completions 完整端点，配置模型和提示。操作菜单会提示输入本次密钥，确认后发送当前页面节选、规划及评分，可能收费。不要把凭据填入其他字段或 URL。不会自动发布。可选语义推理需要手动在数据目录 model 下放置可信 tokenizer.json、model.onnx（BERT 类输入，首输出为 token 向量或句向量），按 CPU 均值池化。未随包分发权重。相似度仅供复核。

## 本轮新增功能
- 首次启动会将 SQLite 库迁移到版本 2，增加分析缓存表。请先用旧版备份，升级后旧版不再打开新版数据库。抓取配置将「增量」设为 true 后，符合条件的静态站点可按 ETag 或 Last-Modified 验证。响应状态 304 表示服务器确认未修改，沿用上次成功正文。更改分类、提取、手工覆盖、映射或匹配阈值会重新计算。语义推理结果不写入此缓存。
- 评分明细列出每项权重、证据、分值、规则与建议。权重文件覆盖多种页面类型。未知、搜索、筛选、分页及购物车等无默认模板的页面不打总分。主题分析取每页最多 128 个 TF-IDF 特征，每个词最多比较最近 150 个候选页面。默认主题阈值 0.35，可在配置修改。近似正文候选需同时通过主题阈值和 0.88 相似度门槛。手工主题优先。此方法不保证找全所有相似页面。
- 选中问题后通过操作菜单转为任务，在优化任务中选择多行批量设置状态。完成网站修改并重新抓取后，选中任务复检。成功复检保存原始及新证据；需人工判断的问题不会自动标为已验证。后台任务菜单管理 CLI 和 MCP 独立任务，顶栏暂停及停止控制当前桌面端抓取。
- Search Console 菜单使用 Google Cloud 的桌面应用 OAuth JSON。先为 Google 项目启用 Search Console API，再选择只读授权，浏览器通过本机临时回环地址完成回调。客户端信息和刷新令牌保存在 Windows 凭据管理器。不要将 JSON 放入项目目录。可在 Google 账户撤销授权，并在凭据管理器删除 WebsiteSEOAuditor/GSC 项。
- 同步时输入 sc-domain:example.com 或准确网址前缀以及起止日期，确认后才向 Google 发请求。每个日期范围为闭区间。完整同步返回非空结果后，更新同一资源该范围的 API 明细，空响应保留旧数据。刷新后在搜索接口数据查看。项目配置中 GSC资源 设成对应资源才将 API 数据用于概览和机会分析，清空切回外部导入表，两者不会相加。比较 GSC 时段使用有效日期，缺少数据时保留空值。URL 检查由当前网址单独触发，需消耗配额。当前仅对 Web 最终数据按日期、页面、查询、国家、设备维度读取。
- 调用与授权说明参见 [Search Analytics](https://developers.google.com/webmaster-tools/v1/searchanalytics/query)、[URL Inspection](https://developers.google.com/webmaster-tools/v1/urlInspection.index/inspect) 与 [Google OAuth](https://developers.google.com/identity/protocols/oauth2/native-app)。

## 数据与开发
默认 %LOCALAPPDATA%\WebsiteSEOAuditor，每项目一个 .db，jobs.sqlite 保存后台任务。SEO_HOME 环境变量可改目录，所有入口需保持一致。请用菜单备份至新 .db，恢复时选可信副本和新项目名。数据库和报告含明文网页内容，不要公开上传。更新时只替换程序目录。

源码使用 64 位 Python 3.13 和 Windows。全新环境在项目根目录运行 build.bat，创建 env、安装锁定依赖、运行测试、构建两入口、执行 MCP 及 GUI 冒烟测试并打包。打包工具 -y 重建 dist 下的同名产物。CI 手动触发 .github/workflows/windows.yml。real.db 是自动化测试使用的公开网页快照，须随源码保留，运行版不导入示例。结构和依赖见设计.md、schema.sql、requirements.lock、WebsiteSEOAuditor.spec。开发命令 env\Scripts\python main.py、env\Scripts\python -m unittest -v、env\Scripts\python test_agent.py、env\Scripts\python verify_jobs.py。
