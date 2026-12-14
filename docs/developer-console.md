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

### Evaluation and feedback

Use the arrow keys to inspect matched cases. Compare false passes among ineligible cases and among all accepted cases separately. The 20 sentence cases share one family. The 48 controlled reports share two. Version improvements and independently checked document repairs have separate denominators. Only rows with the three optional repair flags count for repair quality.

Use the blank local context template to associate sentences and evidence without adding them to evaluation downloads. The downloaded metadata still contains your original aliases. Switching datasets clears local context. Synthetic trace and preference downloads remove duplicates. Authorized real traces stay in a separate memory-only review panel. See the review protocol below.
## 0.12.0 · 两人独立审阅

本轮分发入口为 [GitHub Releases](https://github.com/longevitywxz/OmniAgent/releases)。请在同一版 Studio 的三个独立本机会话中操作。进入 `/console#feedback`，选择「独立双审」。可以直接点「体验两题虚构示例」，不需要上传文件、账户或模型。

### 先练习一次

1. 第一位审阅人打开虚构示例。填写代号 R1，依据每道题的证据选择 A、B、均差、等价或待补依据，逐条确认。第一票锁定代号，每题确认后不能覆盖。结束前请勿刷新。全部可审任务完成后，确认已获许可，再点「导出个人票据」。
2. 第二位审阅人在独立页面打开相同示例，用不同代号 R2 评阅。不要交换选择。可以点「交换顺序」，选择按**当前显示位置**记录。真实输入默认逐题随机排列，演示默认保持原顺序。
3. 汇总人员在第三个页面打开相同示例，点「汇总两票」，可分两次导入或同时选择两个票据。核对代号和经独立渠道取得的票据指纹。两票齐全前不显示任何选择。汇总还原为输入中的候选顺序后再比较。两人即便交换了显示位置，也能对同一内容达成一致。
4. 两票不同会标为「冲突 · 待复核」。两票都选「待补依据」仍待补，不计入一致。两票都选「均差」或都选「等价」只表示对这类结论一致，不能推导出某个候选胜出。页面不生成训练金标。实际分歧应交给独立裁决人员，在宿主侧留存复核理由。

### 准备受控材料

勾选本机审阅许可后导入 `kind` 为 `real-traces` 的 JSON。每份最多 500 个任务、2 MiB，以下用虚构内容说明结构。真实任务必须由宿主取得授权，使用不带身份信息的代号，去除候选和证据内的来源身份与裁决提示。两位评阅人和汇总人应分别取得**同一份**原始文件。票据不包含原文件。

~~~json
{
  "kind": "real-traces",
  "rows": [{
    "task": "job-1", "family": "set-1", "author": "writer-1",
    "version": "run-1", "purpose": "feedback", "permission": "local-only",
    "code": "VALUE_MISMATCH", "evidence": "Q1 120 元",
    "a": "Q1 120 元", "b": "Q1 125 元", "reviews": []
  }]
}
~~~

- 评阅人和作者代号只使用 1 至 32 个英文字母、数字、下划线或短横线，大小写不区分。使用代号，不要填写真实姓名、邮箱或客户标识。不得使用本批任何作者或已有评阅人的代号。旧版缺少作者的任务隔离，补齐作者后再发起。兼容旧版 `reviews`，每条只有 `reviewer` 与 `choice`。模型错误码与历史评阅意见不显示，已有意见不会算作新票。
- `purpose` 取 `feedback` 或 `evaluation`，许可 `permission` 取 `local-only` 或 `redistribution`。评测用途、与本页评测任务号或家族重叠、同一家族内许可不同的任务均隔离。三人本页接触的评测材料不同，可能产生不同的可审范围，届时拒绝合并。请统一受控环境和分组。只有本机许可时，票据也应留在相同授权边界内。
- 先确认输入权限，再确认票据处理权限。不存在自动下载。所有输入、选择与临时私钥只在本页内存中，刷新或清空后不能恢复。浏览器不会将票据送往服务器。已下载的文件由使用者保管，摘要可能被猜测或关联，应按敏感元数据处理。

### 票据范围与验证

`oa-blind-review/v1` 对任务字段按固定顺序编码，使用 UTF-8 JSON 数组与 SHA-256。单题摘要包含任务、家族、用途、许可、版本、作者、错误码、证据、原始 A/B 及历史评阅。整批摘要绑定协议、Studio 版本、演示或真实入口、所有单题摘要的原始顺序与可审掩码。无需保持 JSON 缩进或对象属性顺序，任务行与候选顺序必须保持。

票据只含协议、Studio 版本、入口类别、用途、整批摘要、审阅代号、逐题摘要及显示顺序和选择、临时签名公钥和签名。选择码为 `a`、`b`、`both_bad`、`equal`、`unsure`。每票使用浏览器 Web Crypto 的临时 ECDSA P-256 密钥与 SHA-256，私钥不导出。汇总前逐份校验范围、顺序、票数、代号、签名。任何文件无效则该次选择的全部文件不计入，之前已接收的有效票保留。重复代号、同一公钥或多于两份票均拒绝。已投票的会话不能同时汇总，已开始收票的会话不能切回个人审阅。

**信任边界**　临时签名可发现签发后的内容变化，不能证明签发人身份。替换整份票据并使用另一对自签密钥仍需通过独立渠道核验指纹和审核员身份才能识别。浏览器不能确认同一人是否换了别名，不能阻止查看原文件、另开会话或伪报用途和许可。宿主负责身份、盲审材料准备、跨会话隔离、真实性与最终仲裁。未做身份认证、模型训练、线上外发或真人一致性研究。

### Independent review

Open Feedback → Blind review in three separate local sessions of the same Studio version. Each reviewer loads the same authorized input or the built-in fictional demo. Read the evidence, optionally swap the two candidates and choose by display position. Lock one decision per task and explicitly authorize the text-free ballot download. The coordinator reloads the same material, selects Reconcile and imports both ballots. Verify signer aliases and ballot fingerprints independently. Voting and reconciliation are separate roles.

The coordinator normalizes swapped positions. Disagreements and missing evidence require human follow-up. Model decisions and prior votes remain hidden while voting. The browser checks signed task digests, order, version, use, eligibility, reviewer aliases and duplicate keys. Ephemeral signatures do not prove identity or independence. Hosts must enforce permissions, separation and adjudication. No source text is included in the ballot. Keep metadata within its authorized scope. No training labels are created.

### 验证记录

使用独立的临时回环服务和无头 Edge，执行下列脚本。三个脚本的参数均为新的本地证据目录。

~~~text
python -B scripts/console_ballots_smoke.py <ballot-output>
python -B scripts/console_insights_smoke.py <evaluation-output>
python -B scripts/console_lab_smoke.py <regression-output>
~~~

跨会话烟测使用两个虚构演示题与四个构造输入，检查中英文 1366、390、320 像素、顺序还原、冲突、均差、等价、待补、历史评阅人与作者拒绝、不同版本与内容拒绝、重复票拒绝、已签选择改动拒绝和票据无原文。混合许可家族隔离、20 句与 48 例评测、合成偏好去重及旧回归均通过。只有自动化浏览器验证，没有使用真人投票或真实业务材料。
