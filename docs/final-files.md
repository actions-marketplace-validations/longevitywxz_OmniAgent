# Verify the files readers see · 七份终稿一起验

Use the [delivery policy](delivery.md) to recompute the facts from the host's CSVs. Check the original three artifacts plus an Excel sheet, a Word document, a PDF page and a short summary. The companion profile suits controlled exports with predictable formatting. Arbitrary Office layouts, scanned documents and open-ended prose require separate review.

## Try a local delivery

Install the component with the `studio` extra. From the repository root, use a fresh path for the first command. It creates a demonstration with no approval.

```sh
python -m omniagent.final_files --policy examples/delivery/policy.json --create-example reader-files
python -m omniagent.final_files --policy examples/delivery/policy.json --bundle examples/delivery/bundle --final reader-files
```

Edit East's total in `reader-files/summary.txt` from 2.7 to 2.8 and rerun only the second command. It exits 1 with a claim mismatch even when the original three files remain correct.

## 交付规则

生产调用前用 [bind_task](delivery.md) 在受信任环境预先固定任务摘要。CLI 加 `--expected-task-sha PIN`。Python 调用 `omniagent.final_files.inspect_files(policy_path, bundle_dir, final_dir, expected_task_sha=pin)`。宿主分别控制源策略、原三份终稿目录和新增四份终稿目录。

- 必须读到精确的七份文件。先按原协议核验 JSON、CSV 和 Markdown，再从原始来源复算，逐件读取四份成品。允许前重读快照，仅交付与成功回执 `files_sha` 和 `final_sha` 一致的字节。未提供 PIN 时仅核对当前来源。摘要不提供签名或并发写入保证。
- 七件套最多 24 组，拼接后的组名、金额、单位各至多 22 个 ASCII 字符，无连续空格。组内多列用 ` / ` 连接。使用与示例相同的导出器与依赖版本。
- `report.xlsx` 每行写三列文本。核验单元格、顺序和工作簿 XML。 `report.docx` 每段一句，核验段落文字和文档 XML。Office 比对解压后的模板部件，忽略核心元数据。隐藏、公式、其他样式或重新保存带来的 XML 差异均可能转复核。未在 Word 或 Excel 中排版渲染。
- `report.pdf` 为单页等宽字的限定模板。PDFium 读取文本并以 1.5 倍渲染，和按来源生成的参照页比对 RGB 像素摘要，同时约束文件结构和字节。读对隐藏文字也无法代替显示检查。
- `summary.txt` 为 UTF-8，允许换序、等值小数尾零、中英文句式。每个组必须恰好出现一次。句式包括 East totaled 2.7 CNY、East recorded a total of 2.7 CNY、East came to 2.7 CNY、The total for East was 2.7 CNY 以及中文合计为、合计、总计、共计。可用句号、分号、中文逗号或换行分隔。否定、预测、额外断言和无法消解的子句全部转复核。回执的 `clauses` 将分句对应到原报告中从 1 开始的组号，可在通过核对的 JSON 中追溯原表行。
- 只消费退出码 0 且顶层 `allowed` 为真的结果。核验仅限声明的数据和导出模板，解析器需运行在受控、限资源的本地环境中。

## 单独核验中文短文

这一接口只核验摘要，支持 Unicode 组名和单位，限 100 组、64 KiB 输入、16,384 个正文字符。只需 Python 标准库。

```python
from pathlib import Path
from omniagent.final_files import inspect_summary

root = Path("examples/delivery")
source = {name: (root / f"{name}.csv").read_bytes() for name in ("orders", "rates")}
result = inspect_summary((root / "policy.json").read_bytes(), source,
                         "West 合计为 3.60 CNY，East 共计2.7CNY。".encode())
assert result["allowed"] and result["scope"] == "summary_only"
```

## Reproduce the paired checks

```sh
python -B -m unittest tests.test_final_files
python -B -m examples.final_files.evaluate --output reader-runs
```

The [fixture runner](../examples/final_files/evaluate.py) writes a unique directory with a prepared manifest, materialized inputs, per-case receipts and results. One synthetic order book supplies all 32 cases. Four valid exports include three paraphrases. The 28 negatives cover six changes per format, three presentation defects and one negation. Checking only the initial triple lets all 28 pass. An exact byte comparison against the first four-file example rejects the three valid paraphrases. The combined profile accepted 4/4 and rejected 28/28 locally. These targeted regressions do not estimate natural error rates or establish an advantage over an equally specified verifier.
