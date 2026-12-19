# OmniAgent Team · 团队网页工作台

Run your own private CSV review service. The React client and FastAPI API share one origin. Accounts are provisioned by an operator. Each account has its own jobs, documents, feedback and cache scope.

![销售周报核验界面](../docs/team-review.png)

| 你在做什么 | 选哪个入口 | 能验证什么 |
|---|---|---|
| 周报发给领导前核数 | 新建核验 → 销售周报 | 找出把原表 68 万元写成 86 万元的报告行，改正后再核 |
| 检查论文或 README 实验结果 | 模型实验 | 相同分数是否引自正确模型、版本和随机种子 |
| 更新月报 | 运营月报 → 复制到新任务 | 换掉原表，保留待核表，在任务详情比较逐行结论 |
| 搜索制度和说明 | 知识库 | 导入 TXT / Markdown，查看命中片段与位置。无充分证据会提示补充 |
| 接入开发 | MCP 目录、评测中心 | 展开参数、资源和双语提示词，运行 4 个内置核验案例 |

## Team 0.15.0

- **终稿验收**。先用可信策略、数量表和费率表固定任务。分开提供策略原件和两份原表，点击「固定为新任务」。再交给 Agent 处理。返回时选择同一任务和同一份输入，提交 report.json、report.csv、report.md 进行独立复算。可先载入正确样例，检查通过后按「模拟终稿改值」，用原任务再次验收。错误应定位在 Markdown 第三行。
- 浏览器向当前服务器上传所选文件，策略 ≤64 KiB，其余每份 ≤1 MiB，每个账号最多 50 个绑定，数据库仅存绑定、检查计数和最新回执摘要。服务只检查所选三份文件。若要排除多余文件或生成经核验的 ZIP，使用 [目录核验与打包](../docs/delivery.md)。文件改变后请重新选择，浏览器读取的是选择时快照。用户自行选择的资料不能代替受保护的机构政策。
- [评分模式](scoring.md) 分开测精确文本、普通十进制、数值及单位、严格 JSON。查看 [288 份独立回归样例](../docs/delivery-suite.md) 的构造及复跑说明。

## Team 0.14.0

- [协作权限、Worker 与模型配置](operations.md) · [语义检索与图像识别](knowledge.md) · [离线反馈审核](feedback.md) · [自愿试用方案](trial.md)
- 科研复核接受原始 CSV 和一张 Markdown 表格，支持按版本查看同一模型的多次运行结果。先加载内置样例，观察为什么 v2 的标准差需要复核。
- 协作项目只分享主动发布的摘要。个人资料不因加入项目而共享。模型对比可以导入案例、逐条看失败、重放记录并统计用量。

## Run locally / 本机启动

Python 3.11+，源码构建另需 Node 22.12+。从仓库根目录执行。若已下载 Release 的 OmniAgent-Team 包，在解压目录执行即可，包内已有编译好的前端，跳过 npm 两行。安装 Python 依赖需要网络。Windows PowerShell 示例：

```powershell
python -m venv .team-env
.team-env/Scripts/python -m pip install -r team/requirements.txt
npm --prefix team/ui ci
npm --prefix team/ui run build
.team-env/Scripts/python -m team create analyst
.team-env/Scripts/python -m team serve
```

Linux/macOS 将 `.team-env/Scripts/python` 换为 `.team-env/bin/python`。打开 [团队工作台](http://127.0.0.1:8788/)，用刚才设置的密码登录。首次可直接提交销售周报，核对第 2 条差异。复制到新任务，改 86 为 68 并提交。使用 `python -m team reset analyst` 重置密码并撤销该账号全部会话。请始终使用同一工作目录。没有默认密码、公开注册或浏览器管理员入口。

## Deployment / 可选数据库

- 默认在 workspace-data/team.sqlite3 保存任务与账号。SQLite 模式适用于本机单进程。切换数据库不会自动迁移旧资料。
- `OA_DATABASE` 可指定绝对路径或 PostgreSQL 连接 URI。给服务独立空库与专用账户，首次运行自动建表。可在同一环境设置 `OA_REDIS` 指向私有 Redis。管理命令与服务必须使用同一数据库。不要把连接串写进 git。Redis 值仅为任务编号，读取后仍按本人、输入摘要、状态和时限查库。Redis 离线时回退查库，连接超时可能增加延迟。
- 服务默认只监听 127.0.0.1:8788。若通过反向代理提供给内网团队，在服务环境设置 `OA_ORIGIN=https://review.example.org`，替换为实际 HTTPS 源，不带路径或尾斜线。保留原 Host，代理限制请求体、连接和超时，使用独立域名，禁止其他站点跨域调用。HTTP 源只接受本机开发地址。只运行一个 API 进程。可另开核验 Worker。不要公开本地 Studio、调试服务、Redis 或数据库端口。
- 浏览器会将 CSV、文档与反馈发送到你部署的服务，账号隔离依靠应用层过滤。数据库、备份和导出的 JSON 含明文业务资料，管理员可以访问，主机权限、磁盘保护、备份与清理周期由部署者管理。导出内容包括输入原表。支持项目摘要共享。未提供 SSO、数据库行级策略、跨区容灾或审计合规认证。

## Limits / 边界

1. 密码长 12–128，Argon2id 存储。8 小时固定会话，最多 5 个。HttpOnly、SameSite=Strict，HTTPS 时使用 Secure 和 __Host- 前缀。POST 要求精确 Origin 与 JSON，登录后的业务请求验证会话令牌。退出、重置密码和更换账户会使旧会话或当前标签页失效。浏览器禁止缓存业务响应。
2. 每账号每分钟登录 8 次、业务请求 240 次、提交 20 次、检索 15 次。单进程固定分钟窗口，重启清空。最多 100 条历史、5 条排队或运行任务、30 份各 32,000 字的文档。单张 CSV 256 KiB、2,000 条、32 列。核验请求上限 1,100,000 字节，图片请求 1,450,000 字节。超限请分批。
3. 仅核所选键、值、可选单位与引用。没有提交的行不计，未选择的条件不检查。结论仅表示与输入一致，不能确认来源真实。用户负责把版本、期间、主体等必要字段加入匹配条件。对照统计只计算相同待核表逐行判定代码的变化，不能推断正确率。
4. 默认由单个内置消费者顺序处理。取消会阻止运行中的结果写回，已开始的 CPU 运算可能继续完成。租约到期后未完成任务重新排队，第三次过期转失败。重试创建新任务。600 秒内复用本人同一版本、同一配置与内容的原始结果，命中不续期，不复制反馈。删除任务后其记录退出复用，单独复制产生的任务仍需分别删除。统计基于当前保存的已完成任务。
5. [检索原理](retrieval.md) 使用本地 BM25 和字符向量。文档会按用户筛选后重建索引。页面的 MCP 示例走本地同一核验函数，外部工具宿主请另按 [MCP 文档](../docs/mcp-catalog.md) 配置 stdio。反馈每任务只保留最后一次，未参与训练。
6. 适合小团队受控部署。网页处理 CSV 与文本，Word、Excel、PDF 文件工作流请继续使用 [Studio](../docs/studio-guide.md)。公开 Pages 不连接本服务。

## Tests

```bash
python -m pip install httpx
python -m unittest team.test_api team.test_workspace team.test_retrieval team.test_feedback team.test_semantic_index team.test_vision
```

测试默认使用临时 SQLite。只对专用、可以丢弃的测试库设置 OA_TEST_DB 和 OA_TEST_REDIS。运行会创建测试账号、任务并恢复排队任务，禁止使用业务库。
