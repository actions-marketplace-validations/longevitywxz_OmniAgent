# Developer console · 开发者控制台

Start the local Studio and open `/console`. Choose **Standard workspace** to return to the ordinary file workspace. The developer sidebar separates Playground, session history, examples, integration tests, diagnostics and documentation. A narrow screen uses the menu beside the logo. Browser language selects English or Chinese, and the switch preserves current edits. The console keeps the latest 30 checks in memory for this page only. Save a case before closing it.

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
