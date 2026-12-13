# Batch checks and recurring reports · 批量与定期核验

Point a trusted [Gate policy](gate.md) at a directory of structured reports. Every file must satisfy the complete expected set on its own. The command writes local results and exits. Use `--watch` for foreground polling only. No system job, service or remote publication is created.

## Try the offline fixture

Run from the root of a checkout with Python 3.11+. This JSON policy needs no third-party modules. Put results in a dedicated directory outside your reports, and keep working data out of source control.

```sh
python -m omniagent.schedule --policy examples/agent_gate/policy.json --input examples/scheduled/reports --output ../oa-results --period weekly
```

The [CSV report](../examples/scheduled/reports/benchmark.csv) uses R1. The [JSON report](../examples/scheduled/reports/wrong.json) cites R2, a different build with identical values. Expect exit **1**. The first run checks two files. A repeat in the same ISO week reuses both decisions, including the rejection. `--pattern "*.csv"` selects only the passing report. To try two foreground polls without leaving a process behind, run

```sh
python -m omniagent.schedule --policy examples/agent_gate/policy.json --input examples/scheduled/reports --output ../oa-results --pattern "*.csv" --period daily --watch --interval 1 --cycles 2
```

## 运行语义

- `--input` 为报告目录。每轮读取一份可信策略与证据快照，用于检查同轮的所有报告。目录内的报告逐一独立核验，策略中原有的 `claims` 路径由当前报告覆盖，其他策略保持不变。
- `--pattern` 默认 `*`。大小写敏感，只匹配当前层文件名，最多 2,000 份文件。支持 CSV、TSV、Markdown 首个结构化表、JSON、JSONL、YAML 和 JSONL 形式的 `.log`，详细格式见 [Gate 输入契约](gate.md)。每份文件须非空且至多 1 MiB。YAML 需 PyYAML。禁止链接文件。未支持的文件默认记为错误。要处理 Word 或 Excel，请先在 Studio 选取字段、复核并整理成结构化报告。
- `--output` 请使用独立、可信、可写的本地目录。输入与输出目录不能相同或相互包含。策略文件应位于输出目录之外。所有证据文件都由策略指定，生产使用请与待检报告分开保存。
- `--period` 默认 `changes`，只在新报告、报告内容、证据、策略或 SDK 版本变化时重新计算。`daily` 每个 UTC 自然日、`weekly` 每个 UTC ISO 周（周一开始）、`monthly` 每个 UTC 自然月，首次扫描会重新计算，**同周期内的变化也会立即触发核验**。周期只控制重复检查，不筛选报告的数据日期。
- 默认执行一次。如果需要前台持续核验，加 `--watch --interval 60`。启动立即扫描一次，每轮完成后等待指定秒数（1–86400），然后重新扫描。`--cycles N` 可限定轮数，按 Ctrl+C 退出。关闭进程期间不补跑已错过的周期。没有精确定点唤醒或后台常驻行为。
- 每轮 stdout 输出一行 JSON。退出码 0 表示匹配到报告且全部通过，1 表示至少一份进入复核，2 表示参数、策略、输入或文件错误，也包括空目录和无匹配文件。定长轮询结束时返回各轮中最大的退出码，手动中断返回 130。输入错误不产生通过记录，其他正常文件继续检查。策略加载或输出写入失败时不要沿用旧清单作为本轮结果，先检查退出码及当前标准输出。

## 版本和回溯

| 文件 | 用法 |
|---|---|
| `latest.json` | 最近一次完成扫描的摘要。`checked` 和 `reused` 区分实际执行与复用。`errors` 单列输入失败。`allowed` 和 `blocked` 包括复用的决定。 |
| `history/*.json` | 每个版本的 `summary` 与完整 `decision`。`previous_result` 可回到上一版本。`changes` 标出报告、来源、策略、周期、版本或核验码变化，策略摘要包含来源摘要。拒绝时 `decision.output` 为 null。 |
| `runs.sqlite3` | 本机工作记录。按策略路径、报告路径、周期类型区分历史链。在同一个输出目录串行作出决定。最近一次结果相同则复用，丢失的当前 JSON 可在复用时恢复。 |

同一个文件从 A 改为 B 再改回 A 会保存为三个版本。路径变化按新任务处理。只保留结果与引用的证据摘要，需要完整追溯时请另行归档输入快照。建议报告生成方先写临时文件，再原子改名为最终文件，配合明确的 `--pattern` 排除临时文件。SQLite 和 JSON 文件之间没有跨文件事务，主机应根据**本轮**输出与退出码判断。输出可能含本机路径、原始数据和报告内容，请限制访问。多机调度、外部投递、清理历史和自动安装系统任务不在此命令范围内。
