# Delivery Pairs 1 · 最终文件独立回放

每个输入包含一份固定任务、两张 CSV 数据源和一份待核交付目录的 UTF-8 文本快照。判断这份目录能否交付。运行环境只需 Python 3.11+，所有操作在本机执行。测试数据和参考判定公开可复现，适合工程回归。

## 复跑

在仓库根目录执行。每次输出到一个尚不存在的目录。生成器、评分和三个对照均不导入核验器，只有完整回放的组件路径才加载产品。

```bash
python -B -m bench.delivery_suite freeze --out runs/frozen1
python -B -m bench.delivery_suite run --suite runs/frozen1 --out runs/baselines --baselines-only
python -B -m bench.delivery_suite run --suite runs/frozen1 --out runs/full
python -B -m unittest tests.test_delivery_suite
```

先冻结输入与答案，复跑会核对两份文件的摘要和生成内容。任务以数据摘要排序。按任务序号取模无法直接确定判定。每次命令保留 prepared.json 和 manifest.json。命令成功表示评分流程完成，具体误差查看 summary.json。组件或对照逐题异常存入 errors，详情在各方法的 -details.jsonl 文件。

## 第三方提交

只分发 frozen1/tasks.jsonl。每行 JSON 包含版本 version、任务摘要 id、宿主 policy、按 orders 和 rates 别名索引的 sources、按文件名索引的 files。将文本直接编码为 UTF-8，不重写换行，源文件摘要对字节敏感。参考标签和错误类型只存于单独的 reference.jsonl。此设计没有提供保密或访问控制，使用外部系统时应由评测方保管参考文件。

第三方预测每行只能含原始 id 和 allowed。判定可用 true 或 false，执行失败用 null。每个 ID 恰好一次，顺序随意。缺题、重复、未知 ID、多余字段及整数代替布尔值均拒绝评分。可直接用已生成的对照提交验证协议。

```bash
python -B -m bench.delivery_suite score --suite runs/frozen1 --predictions runs/baselines/numeric.jsonl --out runs/external
```

## 样本与结果含义

六种构造场景覆盖零售、运输、能源、制造、计算和实验室，各有 24 组配对。每组使用一个合格交付和一个定向改动，共 144 组、288 个目录。每张表 6 行，联合键含版本，记录乱序，包含数值相同的不同版本，3 个分组覆盖正、负、零合计。分组字段为一列或两列。使用中、日、拉丁及希腊字符、LF 和 CRLF。24 类改动覆盖漏行、错序、符号、非规范数值、错误单位、引用、过期原表、源表不合法、格式之间不一致、缺件与多余内容等。

参考答案由成对构造决定，先按成分编号用高精度十进制构造各组结果，再独立排列两表，标注行号。严格对照从已排列的表格重新做联合键连接，用有理数重算并对照三件文件及来源摘要。严格对照仅面向当前生成输入，未覆盖通用文件解析边界。

| 对照 | 判断范围 | 自动正确 / 288 | 误放 / 144 | 误拦 / 144 |
|---|---|---:|---:|---:|
| last_tool | 假定上次工具成功，全部放行 | 144 | 144 | 0 |
| numeric | 联合键复算后只比较 JSON 总量多重集合 | 192 | 96 | 0 |
| strict | 严格连接、证据绑定、三件回读 | 288 | 0 | 0 |

总表 all 与 domain/、fault/ 各层分别统计 total、positive、negative、correct、false_allow、false_block、errors。正确率分母为 total，错误率分母分别为 negative 和 positive，分母为零时该比率无定义。运行异常留在原分母，不计判对。每个故障层只有 6 个反例，正例统一列在 clean 层。

输入摘要 SHA-256 为 `256e484927438d63f92bf1aca5af3756ffde887377e1a9949201f9c289da57b8`。六个场景复用了生成结构，配对样本相关。即使产品达到全对，也只能说明这些构造条件下能复现严格对照，无法据此证明独立方法优势、自然业务误放率、真实 Agent 完成率或人工节时。
