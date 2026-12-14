# Developer console · 开发者控制台

Start the local Studio and open `/console`. Choose **Standard workspace** to return to the ordinary file workspace. Five tabs cover quick start, debugging, regression tests, evaluation and feedback. Open the sidebar for tools related to the active task, including SDKs under Quick start and traces under Debug. A narrow screen uses the menu beside the logo. Browser language selects English or Chinese, and the switch preserves current edits. The console keeps the latest 30 checks in memory for this page only. Save a case before closing it.

## Verify the submitted report

1. Start with the two 91% records. The tool preview of R1 passes. The final candidate cites R2, a different version. Inspect the differing field and the source rows. Click the suggestion to modify the reference and run a fresh check.
2. Replace the evidence with CSV or an array of JSON objects using string values. Choose **Form** to inspect column names and configure identity, value, optional unit, reference field and the records that must appear. Editing the source closes the form. Reopen it and explicitly review column choices. Changing identity columns clears required records. Select the intended records again.
3. The **JSON editor** exposes Bridge host settings. Set both draft and final candidates independently, using `null` for a skipped draft. Each candidate must supply the chosen identity, value, optional unit and reference with exact spelling. A record outside the required set is rejected. The data must use the units assigned by the host. Omitting the unit column leaves unit semantics unchecked.
4. Choose **Block** or **Review** separately for source conflicts and other failures. If multiple errors include a source conflict, the conflict route wins. Both routes withhold the output. Review marks a local route for the host to implement. It never grants delivery or sends an external request.
5. Inspect the timeline. Run and step IDs are available in the raw trace. Durations are measured in milliseconds on the local host. The console checks supplied drafts and final reports. It does not invent generation time. Running **Agent flow** in the integration tests produces a separate example of a real callback sequence with generation, lookup, repair and recheck. A dash means a duration is unavailable.

## Copy or replay

The code picker builds a standalone regression example with the exact host settings, draft, final records and expected decision. **The base64 data is reversible. Keep private data out of shared workflows and public issue reports.** Save examples as Python 3.11+ scripts and use the pip command beside the code. CLI, MCP, REST and cURL samples run real local adapters. cURL also needs a `curl` executable. The HTTP examples bind an ephemeral loopback port and shut down after the request. The generated Actions YAML manually runs a small frozen report with the published 0.8.1 Bridge SDK. It intentionally fails on rejection. Use the [reusable Action](action.md) to check changing files on a PR.

The local regression scripts assert the expected decision even for a rejected report. Success means reproduction. A live host must always check `allowed` and publish only `output` when allowed. The host retains custody of its policy and required scope. The downloaded Bridge policy is separate from [multi-source Gate policies](gate.md). The downloaded repro JSON can be loaded in Traces, which runs the verifier again.

## Health checks

Installed package versions come from the running interpreter. The SDK check executes a pair of evidence probes. The MCP test starts a short-lived local stdio server and checks a good and a bad report. A detected workflow file does not confirm a hosted run. Dify and remote model providers are disconnected from this local page. No API credentials or account settings are inspected. See [the recorded integration lab](connection-lab.md) for setup, runnable tests, error cases and measured boundaries.

## 中文速查

在本机打开 `/console`，选择「可视化配置」勾选身份列和必须覆盖的记录，设置数值、单位与引用字段。修改原始数据后请重新打开表单检查列名。更换身份字段会清空覆盖选择，须重新勾选。未选单位列时只核验所选字段。草稿可填写 `null` 跳过。提交任何改动后，先前结果失效。

来源冲突和其他失败都可选择拦截或转人工。两者均不交付内容，转人工仅标记本机模拟路由。进入「集成测试」可运行真实 MCP 客户端、离线 Runner 和自动修正示例。时间线采用本机实测耗时，预置案例的缺失耗时不会补造。历史仅保留当前页面最近 30 次。可在离开前导出复现文件。

生成代码包含完整数据，Base64 可逆。请先脱敏再分享。除 GitHub 工作流外，按代码提示安装依赖并保存为 Python 脚本执行。拒绝样例被正确复现时，回归脚本退出 0，实际交付须由宿主检查 `allowed`。生成的 GitHub 工作流在拒绝时退出 1。下载的 `policy.json` 专供 Bridge，不能直接传给 Gate。多文件请使用[独立策略说明](gate.md)。

## 0.10.0 · Reproduce and compare

Use the playground before delivery. The three modes preview logging, review and blocking. A completed run, an accepted final answer and an external delivery are three different states. No message is sent by this preview.

- Open `/console#regression` to generate a synthetic case for the observed failure class. Download the JSON or a Python assertion. Recheck the real final payload in your host too. Substitution preserves the category and can omit conditions specific to the original.
- Open `/console#metrics` for local experiment comparison and paired failure details. Use the sample format, keep family IDs and distinguish missing cost and time from zero.
- Open `/console#feedback` to review synthetic correction pairs and trace categories. Confirm the intended use before export. Keep held-out materials separate in your data pipeline. The page cannot enforce isolation across applications.

## 0.11.0 · 逐句分析与反馈质量

在 `/console#metrics` 选择两版核验器，按左右方向键切换题目。点击「对照这一条」比较相近表达。内置中文 20 句来自一个收入表家族，核对自动通过与预期是否一致。对否定或预测要求不自动通过，留审满足这个边界，不代表理解了全部语义。另有两个家族的 48 个固定报告回放。两组都是定向回归材料。多个版本共享同一批任务，不能把各列相加作为样本量。参见[公开评测中心](https://longevitywxz.github.io/OmniAgent/benchmark.html)。

- **错误放行**分别除以不应放行数和自动通过数。**应放未放**包括拦截与待审，运行异常另列。自动通过覆盖按全部输入计算。无分母显示不可估。
- **版本修复**统计同题从不符合预期变为符合预期。**有效修订**另需独立记录正文发生改变、原问题解决且其他正确内容保留。只有提供 `repair` 的行参与后者。未实测时请省略该字段。
- **本地依据**从「关联本地原句和依据」下载空白格式。可只保留需补原文的行。保持 `id`、`family`、`scope`，填写 `sentence` 与 `evidence`，可将 `related` 设为相近题号或空字符串。导入后仅在当前页面显示。切换或重新导入数据集会清除关联。下载当前评测 JSON 不附带这些字段，评测文件自身的标识和元数据仍会保留，请预先使用代号。

~~~json
{"kind":"evaluation","rows":[{"model":"demo","version":"v1","id":"q1","family":"f1","scope":"report","expected":false,"actual":false,"code":"RELATION_REVIEW","calls":0,"cost_usd":null,"human_minutes":null,"repair":{"changed":true,"resolved":true,"preserved":true}}]}
~~~

以上仅展示格式。每个系统每个题号只能有一条记录，跨版本的家族、范围和预期必须一致。运行异常填 `actual: null` 和 `code: "RUN_ERROR"`。导入上限 2 MiB、5,000 行和 100 个系统。

在 `/console#feedback` 中，合成回归保留确认事件数，导出时按完整模板、版本和偏好方向去重。完全相同的脱敏轨迹也只导出一次。重复点击或多次重跑不会增加独立任务数。

「受控真实轨迹」另收 `kind` 为 `real-traces` 的 JSON，每个任务一行，最多 500 行、2 MiB。先获得本地审阅许可并勾选声明。填写任务代号 `task`、家族 `family`、版本 `version`、失败码 `code`、依据 `evidence`、同一任务的两个候选 `a` 和 `b`。分发许可 `permission` 可为 `local-only` 或 `redistribution`。用途 `purpose` 可为 `evaluation` 或 `feedback`。人工判断 `reviews` 初始可填空数组。每条判断包含唯一的审核员代号 `reviewer` 和选择 `choice`，可选 `a`、`b` 或 `unsure`。

评测任务和本页检测到的同号或同家族重叠任务只读。偏好一致性以至少两个明确选择的任务为分母，存在不确定意见或不同方向即不计一致。所有身份与许可都是声明，浏览器不能核实审阅独立性、任务独立性或跨会话隔离。真实轨迹只在当前页面内存中审阅，重新导入会替换旧记录。不上传、不导出、不训练。独立裁决和隔离须由宿主另行完成，页面可训练量始终为零。

### Evaluation and feedback

Use the arrow keys to inspect matched cases. Compare false passes among ineligible cases and among all accepted cases separately. The 20 sentence cases share one family. The 48 controlled reports share two. Version improvements and independently checked document repairs have separate denominators. Only rows with the three optional repair flags count for repair quality.

Use the blank local context template to associate sentences and evidence without adding them to evaluation downloads. The downloaded metadata still contains your original aliases. Switching datasets clears local context. Synthetic trace and preference downloads remove duplicates. Authorized real traces stay in a separate memory-only review panel. Evaluation and overlapping tasks are read-only. Reviewer names, permissions and independence require external verification. No training or export of real records occurs here.
