# OA-44 · 离线反馈审核与校准准备

运行者应是已核实数据使用范围的资料管理员。此命令只读取指定的 UTF-8 JSONL 快照，不接入用户账户、网页反馈、在线模型或自动审批。网页的“同意”按钮没有授予审计或训练权。程序只能检查字段和记录间的一致性，无法验证身份、授权文件真伪、审阅独立性和实际脱敏质量。

## 准备快照

一行一条完整记录。下列全部是构造的格式示例。各行分属不同家族。不要将真实数据、回执或导出文件放在公共仓库中。

```jsonl
{"family":"demo-a","at":"2026-01-01T00:00:00Z","prompt":"2+3?","candidate":"5","score_bp":9500,"reviews":{"r1":true,"r2":true},"grant":"fixture-a","audit_ok":true,"train_ok":true,"redacted":true}
{"family":"demo-b","at":"2026-01-10T00:00:00Z","prompt":"2+4?","candidate":"9","score_bp":7000,"reviews":{"r1":false,"r2":false},"grant":"fixture-b","audit_ok":true,"train_ok":false,"redacted":true}
{"family":"demo-c","at":"2026-01-20T00:00:00Z","prompt":"3+4?","candidate":"7","score_bp":9900,"reviews":{"r1":true,"r2":true},"grant":"fixture-c","audit_ok":true,"train_ok":false,"redacted":true}
```

- `family` 由管理员给同源数据、模板及其修订版本分配同一代号。`at` 是样本进入该数据版本的 UTC 时间，精确到秒。
- `prompt` 与 `candidate` 是脱敏的任务和候选回答，各最多 16,000 字符。`score_bp` 必须是审阅前已冻结的 0–10,000 整数分，分数越高代表系统越有信心。不同打分口径分别运行。
- `reviews` 是最多 20 个独立审阅代号到布尔结论的映射。至少两个代号且全体结论一致时才计入统计。反例保留在风险统计中。不能把多个单人记录相加充当双审。
- `grant` 对应外部许可台账的代号，缺失可填 null，此时整组排除。家族、许可及审阅代号限 1–64 位小写英文字母、数字、下划线或短横线。`audit_ok`、`train_ok` 与 `redacted` 分别表示允许审核、允许训练准备及已脱敏，必须显式填布尔值。
- 单行最多 64 KiB，最多 20,000 行且文件最多 32 MiB。空文件、字段不齐、重复 JSON 键、无效类型等均中止整次导入。

## 运行与解释

从仓库根目录执行。把以上三行样例另存为私有目录下的文件，替换命令中的路径。

```sh
python -m team.feedback private/batch.jsonl --calibration 2026-01-10T00:00:00Z --evaluation 2026-01-20T00:00:00Z
python -m team.feedback private/batch.jsonl --calibration 2026-01-10T00:00:00Z --evaluation 2026-01-20T00:00:00Z --export private/new-candidates.jsonl
python -m unittest team.test_feedback -v
```

1. 在观察结果前冻结两个时间点。校准开始前属于训练候选期，两个时间点之间属于校准期，评测起点及之后属于评测期。两个起点都包含自身。按整个快照检查家族，跨期的家族全部隔离。
2. 任务和候选回答先去首尾空白、统一 CRLF 和 Unicode NFC，再以 SHA-256 指纹去重。近义改写仍需管理员归为同一家族。任一副本缺失审核授权或脱敏标记，整组排除。其余依次排除分歧、复核不足、同内容跨家族或变分、家族跨期。每组只计一个排除原因。
3. 默认仅输出聚合 JSON、输入摘要和切分日期。对校准和评测分别计算 7 个固定阈值的覆盖率与观察错误率。分数达到阈值的条目数除以该期所有合格条目数即覆盖率。覆盖条目中被一致否决的比例即观察错误率。分母为零时输出 null。程序不自动选择阈值。快照中新增的重复或跨期家族可能改变统计样本，不能视为前瞻性验证。没有足够独立样本时不能据此推断生产风险。
4. 仅显式指定 `--export` 时才会新建私有 JSONL，每条包含指纹 id、prompt 和 completion。只导出训练期、审核通过、所有副本允许训练的正例。示例应只有第一条。文件已存在时拒绝覆盖。导出内容仍需受控保管，撤回授权后须停止使用旧材料并重建。没有训练、部署或自动授信操作。
