# Calculation checks and revision bundles · 计算核验与修订包

Use explicit operations on values selected by the host. The calculator verifies arithmetic for that selection. It cannot establish that the selected rows represent the correct metric, year, group or source. Verify those conditions before accepting a result.

```python
from omniagent import calculate

check = calculate({
    "op": "yoy",
    "values": ["100", "120"],
    "unit": "万元",
    "refs": ["sales-2025.csv#R1", "sales-2026.csv#R1"],
    "claim": "25",
    "claim_unit": "%",
})
assert (check["status"], check["result"]) == ("MISMATCH", "20")
print(check["formula"])
# (120 - 100) / 100 × 100 = 20%
```

## 操作与输入顺序

| op | values | 计算或附加参数 |
|---|---|---|
| `sum`、`mean`、`max`、`min`、`count` | 同单位序列 | 求和、平均、最大、最小、计数 |
| `yoy`、`mom` | 基期、当前期 | （当前值 − 基期值）÷ 基期值 × 100。输出单位 %，沿用基期正负号。需由调用方选取可比年份或相邻周期。 |
| `percent` | 分子、分母 | 分子 ÷ 分母 × 100。输出单位 %。 |
| `diff` | 旧值、新值 | 新值 − 旧值。 |
| `group` | 同单位序列 | `groups` 为逐项分组名称。`aggregate` 可用 sum（默认）、mean、min、max、count。按首次出现顺序返回结果字典。 |
| `rank` | 同单位序列 | `order` 为 desc（默认降序）或 asc（升序）。按输入顺序返回名次列表，标准竞争排名，同分并列并跳号。 |
| `convert` | 单个数值 | 显式提供 `unit` 和 `to_unit`，只按下表固定比例换算。 |

```python
from omniagent import calculate

assert calculate(dict(op="group", values=[2, 5, 4], groups=["East", "South", "East"],
                      aggregate="sum", claim={"East": 6, "South": 5}))["status"] == "MATCH"
assert calculate(dict(op="rank", values=[42, 42, 17]))["result"] == ["1", "1", "3"]
assert calculate(dict(op="convert", values=["0.4"], unit="s", to_unit="ms"))["result"] == "400"
```

- 一次 1–2,000 条数据。原值只接受整数或普通十进制字符串，整数和小数部分各至多 128 位，保留符号。不得包含二进制浮点数、布尔值、千分位分隔符、科学计数法、缺失值或可执行表达式。
- 所有运算采用精确有理数。能以有限小数表示时返回十进制字符串，否则返回约分后的分数字符串，如 `1/3`。声明 `claim` 可使用普通十进制、整数或明确的分数（正整数分母）。分组和排名分别传完整字典和名次数组，不隐式容差或四舍五入。
- `unit` 指明选中值的共同单位，未提供时按无单位计算。若提供 `units`，每个值须有同名单位，混用或空缺时拒绝。`refs` 为可选的逐值引用，原样回显，不自动访问外部文件。调用方须负责核对引用和单位依据。标签至多 256 字符。
- 省略 `claim` 时结果为 `CALCULATED`。提供后返回 `MATCH` 或 `MISMATCH`。`claim_unit` 缺省时按计算输出单位解读，显式不符则拒绝。返回 `result`、`unit`、`formula`、`reason`、`reason_en`、输入值和来源标签。校验失败、零分母、未知换算规则等抛出 `ValueError`，不得当作匹配。

## 固定单位表

大小写敏感。每行只可在同一行内换算，不推断货币汇率或跨维度关系。

| 量 | 单位 |
|---|---|
| 人民币金额 | 元、万元、亿元 |
| 质量 | μg、ug、mg、g、kg、t |
| 长度 | mm、cm、m、km |
| 时长 | μs、us、ms、s、min、h |
| 能量 | J、kJ、Wh、kWh |
| 功率 | mW、W、kW |
| 字节 | B、KB、MB、GB（十进制），KiB、MiB、GiB（二进制） |
| 比例 | 比值、ratio、% |

## 修订报告

Studio 在用户选定校验方式后重新核验最终正文，再生成 ZIP。选择只检查时保持原文。若仍有待确认或未覆盖内容，打开修改记录检查后再使用修订稿。

| 文件 | 内容 |
|---|---|
| 原始报告.docx | 若提供 Word 原件，按原始字节归档。粘贴文本按换行生成文档。 |
| 修订后报告.docx | 优先保留原段落、标题、表格及文本样式。修改后读取正文并比对目标文本，不一致时阻止导出。 |
| 修改记录.html | 可离线打开，包含前后文本、状态、复核人、单位、重查及未覆盖片段。 |
| 证据明细.xlsx | 含逐项核验、字段对照、来源关系、未覆盖和导出说明。原文作为文本写入，超长单元格分段存入长字段表。 |
| 核验结果.json | `entries` 为声明明细，`metadata` 为调用方复核信息，`export` 记录导出方式、提示、正文读回和两份 DOCX 摘要。 |

`read_docx` 使用文档顺序，主文档中每个段落（包括表格单元格内段落）以换行分隔。页眉页脚、图表、文本框、图片文字和修订历史不属于核验范围。`preserved` 表示沿用原文结构，不保证 Word 渲染像素一致。段落数量或特殊结构改变时采用 `rebuilt`，修订稿按纯文本重建并显示提示。`plain` 表示没有原始 DOCX。导出时的 `text_verified` 仅表示修订后正文与指定文本一致。完整性需查看 `metadata.complete` 和逐项重查记录。DOCX 文件至多 32 MiB，解压后至多 96 MiB。
