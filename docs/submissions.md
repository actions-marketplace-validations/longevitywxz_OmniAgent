# 用自己的系统参加本地对比

[Benchmark 中心](benchmark.html#compare)和命令行使用同一套 `oa-cross-1` 任务与提交格式。可以导出任务，离线跑自己的程序，再在本地比较一份或两份提交。无需注册，命令不会联网、上传或发布排名。

从 [GitHub 源码](https://github.com/longevitywxz/OmniAgent) 根目录运行，使用 Python 3.11 或更高版本。评测脚本只用标准库，随源码提供。公开样例的原始统计值和程序构造表分开标记，所有报告句子均为构造文本。同一来源的改写相互关联，结果只描述这批已知案例。

## 跑通一个例子

```sh
python -B -m bench.submissions export --out run
python -B -m bench.submissions baseline run/tasks.json --out run/numbers.json
python -B -m bench.submissions score run/numbers.json --out run/single.json
```

第一步创建两个文件。只把 `tasks.json` 和 `template.json` 交给待评系统。

- `tasks.json` 包含 `schema`、`dataset` 和 `tasks`。每题只有 `id`、`family`、`source`、`rule`、`text`。表格提供名称、列名和原始字符串行。规则里的身份列 `keys`、数值列 `value` 和可选单位列 `unit` 采用从 0 开始的列号。正文中的 R1 是第一条数据行。
- `template.json` 已填全部题号，系统名和判断为空。保存为新文件 `run/mine.json`，填写系统代号和每条判断。不要把参考数据文件交给待评系统。

第二步给出一种很弱的普通基线。它移除形如 [R1] 的行号，在句中寻找完整的普通数字字符串。只要有一个与任一原表数值格完全相同，就选 `allow`，否则选 `block`。它忽略主体、期间、单位、错引、否定和增长方向，可能误放含正确数字的错误句子。不要用它决定真实交付。

第三步只在本地评分。要比较两份提交，按 A、B 顺序提供两个文件。

```sh
python -B -m bench.submissions score run/numbers.json run/mine.json --out run/compare.json
```

`export` 和 `score` 默认读仓库的 [参考快照](cross-domain.json)，也可用 `--data PATH` 指定同结构的冻结副本。导出和评分须使用同一份快照。提交只绑定数据集名和任务 ID，没有独立的内容签名。请保留使用的快照以便复查。公开快照含参考答案，不能证明参评程序从未接触答案。输出文件已存在会报错，请使用新路径。省略 `baseline` 或 `score` 的 `--out` 会向标准输出写 UTF-8 JSON。

## 提交契约

下面仅展示一条记录的写法。实际提交必须包含模板中的全部题号。

```json
{
  "schema": 1,
  "dataset": "oa-cross-1",
  "system": "local-check-v1",
  "predictions": [
    {"id": "原样复制模板题号", "decision": "review"}
  ]
}
```

| decision | 含义 |
| --- | --- |
| `allow` | 系统判断可自动放行 |
| `block` | 系统判断应自动拦截 |
| `review` | 证据不足或系统选择转人工 |
| `error` | 运行失败，例如超时或无法解析 |

提交为 UTF-8 JSON，每份最多 8 MiB。系统名去首尾空白后须非空，原始长度最多 80 个 UTF-16 码元，不含 U+0000 至 U+001F 或 U+007F。schema 写作整数 1。预测顺序任意，题号必须逐字匹配且恰好出现一次。缺题、加题、重复键、字段增减、非法类型或空判断均导致整次评分失败，命令退出码为 2。运行失败必须显式填 `error`。不要从结果中删除失败任务。

## 接入 Python 程序

只读导出的任务文件即可产生提交。可将以下示例中的 `baseline` 换成接收相同任务包并返回相同提交结构的函数。

```python
from pathlib import Path
import json
from bench.submissions import baseline, read

tasks = read(Path("run/tasks.json"))
submission = baseline(tasks)
with Path("run/api-example.json").open("x", encoding="utf-8") as f:
    json.dump(submission, f, ensure_ascii=False, allow_nan=False)
```

用 `score` 子命令检查文件。也可在独立的评分进程调用 `score(snapshot, a, b)`。使用自定义快照时传入 `source="custom"`。计分结果包含预期、原句与逐题判断，只供复核，不应回传给仍在运行的系统。

## 阅读分数

`systems[].overall` 给出全量计数，`systems[].families[]` 按来源家族使用同一算法。网页与 CLI 共用计数字段。命令行另给出以下 0 到 1 的比率，分母为零时为 JSON 的 `null`。

| 比率 | 分子 | 分母 |
| --- | --- | --- |
| `false_pass_rate` | 不该通过却选择 allow | 所有不应通过的题 |
| `false_hold_rate` | 应通过却选择 block | 所有应通过的题 |
| `coverage` | allow 与 block 的合计 | 全部题 |
| `correct_rate` | 应通过且 allow，或应拦截且 block | 全部题 |

`correct + false_pass + false_hold + review + error = total`。待审和运行错误分别保留，不计为自动判对。待审还按预期拆分为 `review_expected_allow` 和 `review_expected_block`。因此只看误放或误拒会高估大量转人工的系统。

两份提交按 ID 对齐，`paired` 汇总从 A 到 B 的变化，`tasks[].change` 记录逐题类别。同一判断为 `same`，从未自动判对到自动判对为 `fixed`，反向为 `regressed`，其余判断变化为 `changed`。单份提交的变化字段为 `null`。这些变化描述判定差异，不表明已实际改稿或向外发送。