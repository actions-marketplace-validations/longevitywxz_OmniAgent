# 报告关系检查 · Report insights

Studio separately reports recomputed claims from selected rows and potential disagreements in the document. A consistent document alone cannot establish that its claims are true. Arithmetic checks use the primary structured table. Inspect any additional sources separately before approval.

## 查看三个数字背后的计算关系

```python
from studio.insights import analyze

report = analyze({
    "text": "2025年收入达到120万元，同比增长30%。",
    "source": {"columns": ["年份", "收入"], "rows": [["2024","100 万元"], ["2025","120 万元"]]},
})
check = report["calculations"][0]
assert check["point"]["status"] == "MATCH"
assert check["status"] == "MISMATCH" and check["result"] == "20"
print(check["formula"])
```

`analyze(data)` 与工作台共用 `text`、`source` 和 `rule`。每条计算结果含原句、行号、指标、操作名、状态、声明值、实际复算值、单位、公式、理由和原始行证据。`refs` 用 R1 标识首条数据行，`evidence` 附原始字段、条件和行号。有当前值和变化率的组合句另列 `point`。任一数值不符时保留不一致提示。

| 关系 | 可识别的中文表达 | 限制 |
|---|---|---|
| 求和、平均、最大、最小 | 销售额合计200万元。销售额平均值100万元。销售额最大值120万元。销售额最小值80万元。 | 按所选范围，须先剔除重复总计及无关项目 |
| 同比、环比 | 2025年第一季度华东销售额同比增长20%。2025年第一季度华东销售额环比下降10%。 | 明确年份、季度或月份。同比用上年同期，环比用相邻季度或月份，跨年要指定年份，非正基期转人工 |
| 占比 | 华东销售额占比为60%。 | 一项与所选范围内合计之比，分母须为正 |
| 百分点 | 2025年准确率同比提升3个百分点。 | 前后须有 % 单位，计算当前减基准，区别于增长率 |
| 加权平均 | 销售额加权平均值为110万元。 | `权重` 或 `weight` 数值列，非负，权重和大于零 |
| 排名 | 华东销售额排名第一。 | 降序，同分并列，后一名跳号 |
| 差值或相对比较 | 华东比华南高出40万元。华东比华南高出50%。 | 两个对象的其他条件须一致。金额取有方向的差，百分比以第二个对象作基准 |

规则中的 `keys`、`values`、`unit`、`weight` 使用 0 基索引，单指标也可指定 `value`。多指标时须明确名称。单位可来自“收入（万元）”列名、独立单位列或“120万元”单元格，不自动换算。使用精确有理数，不按近似值判定。`MATCH` 和 `MISMATCH` 仅针对选定范围及本句计算，`REVIEW` 需要检查条件、单位或语义。输入范围由用户负责，缺失的表外数据无法推知。自动发现限于列出的明确句式，遇到长句建议拆分。无法识别的表述可能没有计算记录，因此空列表不表示全文通过。

## 仅检查文档内部

只传 `text`，或将 `source` 设为空。`calculations` 保持为空；`conflicts` 按同一上下文、指标和单位汇集不同数值，返回原文、行号和待确认原因。例如“摘要写准确率为92.3%；正文写准确率为93.2%；表格写准确率为92.3%”会提示三个位置出现两个值。“准确率从90%提高至93%，提升了5个百分点”也会提示算术差异。该路径不决定真实值，不修改原文，不代替外部证据。

主体、期间或单位有差异时可能无法归并。该功能面向中文短句与简单表格文本，不自动恢复排版上下文、合并同义词或裁决证据冲突。每次至多 10 万字符、500 个片段，每段不超过 2,000 字符。用 `python -m unittest tests.test_insights -v` 运行专项用例。
