# Verify a delivered bundle · 独立终稿核验

Use the host's own policy and source files. The verifier reconstructs a keyed join and totals from raw CSVs, reads all three final artifacts and ignores producer status or intermediate checks. It has no runtime or model dependency.

```sh
python -m omniagent.delivery --policy examples/delivery/policy.json --bundle examples/delivery/bundle
python -B -m unittest tests.test_delivery
```

The [example](../examples/delivery/policy.json) joins two book versions at different prices and a pen. East is 2 × 1.1 + 1 × 0.5 = 2.7. The CLI prints one JSON receipt and exits 0 for MATCH, 1 for REVIEW. Missing files, disagreements and malformed inputs never produce an approved output.

## 先绑定任务，再读回成品

```python
from pathlib import Path
from omniagent.delivery import bind_task, inspect_delivery

base = Path("examples/delivery")
policy = base / "policy.json"
sources = {k:(base/f"{k}.csv").read_bytes() for k in ("orders","rates")}
pin = bind_task(policy.read_bytes(), sources)
# After the producer finishes, verify the host inputs again.
decision = inspect_delivery(policy, base/"bundle", expected_task_sha=pin)
assert decision["allowed"] and decision["records"] == 3
```

宿主独立保存任务摘要，CLI 对应 `--expected-task-sha`。未提供摘要时按当前宿主材料核验，不追溯旧任务。绑定函数遇无效来源抛 ValueError。使用 `inspect_bytes(policy, sources, files, expected_task_sha=pin)` 可直接核验内存中的终稿，files 以三个文件名为键、原始 bytes 为值。policy 可传 dict 或 UTF-8 JSON bytes。要检测重复字段请保留原始 JSON。

## oa-delivery/1

- policy 严格按示例定义。sources 的 orders 和 rates 指向宿主策略同目录的不同 CSV 文件名。按 join 各字段原字符串精确匹配。两表必须非空、唯一、完整匹配，选择列在各自表内互斥，表头忽略大小写不可重复。缺失标记或含首尾空白的身份拒绝。未选择列不参与计算，但原字节仍绑定任务。
- 使用 orders 的 group、left 和 rates 的 right、unit。组及单位最多 64 个字符，以 Unicode 字母数字开头，可含字母数字、空格、点、下划线及连字符。每组单位唯一。普通有符号十进制输入最多 18 位整数与 8 位小数。以整数固定尺度累加乘积，输出规范十进制字符串。
- 交付目录仅含 [report.json](../examples/delivery/bundle/report.json)、[report.csv](../examples/delivery/bundle/report.csv)、[report.md](../examples/delivery/bundle/report.md)。按组元组升序，引用为不计表头的两表 1 基记录号，按 orders 顺序排列。CSV 和 Markdown 的组按 ` / ` 连接，引用按 `1:3;3:1` 形式渲染。两者须符合示例格式并以一个换行结束，支持 LF 和 CRLF。JSON 允许布局变化，禁止重复键、多余字段或错误类型。来源 SHA-256 按原始字节计算，包含换行。
- 策略最多 64 KiB，每张表 1 MiB、2000 行、32 列，每个终稿文件 4 MiB。来源 CSV 接受 UTF-8 BOM。目录核验拒绝终稿目录及输入文件本身为链接，宿主须控制上层目录和策略。检查通过前重读一次，不能保证并发写入原子性。只交付与回执 files_sha 对应的字节，发生变更需重新核验。摘要没有签名能力。通过表示所选数据和三份内容一致，来源真实性、业务规则与交付权限须由宿主另行确认。

## 绑定后的 ZIP 交付

由宿主在启动 Agent **之前**调用 bind_task 保存 task_sha。下面用固定示例演示；使用来自受信任环境的原始输入，运行过程分开保存摘要。

```python
from pathlib import Path
from omniagent.delivery import bind_task
host = Path("examples/delivery")
pin = bind_task((host/"policy.json").read_bytes(),
                {k:(host/(k+".csv")).read_bytes() for k in ("orders","rates")})
print(pin)
```

将下方 PIN 替换为预先保存的摘要，输出指定到交付目录之外的受控新路径。

```sh
python -m omniagent.verified_zip --policy examples/delivery/policy.json --bundle examples/delivery/bundle --expected-task-sha PIN --out verified.zip
```

命令只写入文件摘要与判定相符的三份字节并重读 ZIP，已有文件不会覆盖。只消费退出码 0、allowed 为 true 且与 archive_sha 一致的包。写入失败可能留有未完成文件，拒绝交付。摘要不是数字签名。命令不代发文件。
