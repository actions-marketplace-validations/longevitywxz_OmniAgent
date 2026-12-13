# OmniAgent 0.8.0 Gate、声明式策略与持久修正流程

核心模块只用标准库；YAML可选PyYAML，LangGraph与OpenAI Agents仅在调用对应适配器时导入。此轮不改旧核验规则、旧validators.py或既有接口。公开新入口：

```python
from omniagent.policy import Policy
from omniagent.gate import Gate, Decision
from omniagent.gate_validators import BaseValidator, ValidationResult
from omniagent.flow import run, Limits, Step, Store
from omniagent.frameworks import EvidenceGate, output_guardrail

policy = Policy.from_file('examples/agent_gate/policy.json')
gate = Gate(policy)
decision = gate.check([
    {'model':'Model A','version':'v1','dataset':'Test','hardware':'CPU','framework':'torch',
     'accuracy':'91','accuracy_unit':'%','latency':'72','latency_unit':'ms','ref':'1'}
])
assert decision.allowed
approved_records = decision.output
```

Gate.check接受记录列表或严格JSON列表文本，不接受候选指定来源、预期范围、验证规则或人工override。只有allowed为true才有output；默认单位、值、引用、完整覆盖及冲突规则不可被插件关闭。候选任何一项错误均阻断整份输出。

## Decision与宿主冻结

Decision有只读属性`allowed,code,status,reason,output,issues,checks,report_sha,policy_sha,source_sha,evidence,elapsed_ms`；`to_dict()`返回独立JSON副本。status为ALLOW或REVIEW，任何非ALLOW结果的output与report_sha均为null。output保留原记录行序、原字符串及引用，不改值、不补字段、不应用建议。重复读取output／issues／evidence得到独立副本，修改返回值不改变既有决定或后续检查。

Policy.from_file解析JSON或YAML，并读取、冻结所有声明的证据；相对路径以策略文件所在目录为基准。Policy.from_dict(config,base_dir='.')允许直接构造。Gate复制Policy及校验器配置，后续修改调用方列表／字典不会改变任务。

- policy_sha绑定声明式配置、全部原始证据字节摘要及插件spec／version。source_sha为命名源摘要集合的规范摘要。
- report_sha为原候选output的规范JSON SHA256（字段排序、紧凑分隔、UTF-8、禁止非有限数），不是语义去重；记录行序和十进制原写法会影响摘要。
- evidence按命名源保存文件、原始sha、列名和field_map一次，逐记录保存源ID、原始行、物理line或树pointer及values。原表、配置、日志的证据不被伪装成同一原始文件。
- issues包含code／reason及按需的metric、候选index、原引用／建议、来源locators。Gate.check_file(path=None)另外添加claim_locator，能定位README真实物理行和原文件sha；省略路径使用策略claims。

冻结是数据隔离，不是对宿主代码任意修改私有属性的访问控制。插件为可信宿主Python代码，默认规则永远先执行。

## 声明式JSON／YAML CI

纯标准库JSON例：

```text
python -B -m omniagent.policy check examples/agent_gate/policy.json
python -B -m omniagent.policy check examples/agent_gate/policy.json --records examples/agent_gate/good.json
```

第一条故意拒绝README第7行错引，退出1；第二条正确报告退出0。退出2表示配置／文件错误，输出POLICY_ERROR JSON。`-S`禁用site-packages时这两条JSON路径也可运行。`-m`入口显式使用规范模块Policy类，避免__main__与omniagent.policy的类身份不一致。

YAML例`examples/agent_gate/policy.yaml`表达同一任务，运行它需PyYAML。YAML拒绝重复字段、锚点、别名、映射合并及不安全标签；JSON拒绝重复字段和非有限字面值。YAML预期值必须为字符串，数字／日期身份应显式加引号，不能依赖隐式类型转换。

```yaml
schema: 1
name: multi-file-benchmark
sources:
  results: {path: results.csv}
  config: {path: config.yaml}
  environment: {path: environment.json}
  logs: {path: inference.log}
join:
  base: results
  keys: [run_id]
identity: [model, version, dataset, hardware, framework]
metrics:
  - {name: accuracy, value: accuracy, unit: accuracy_unit}
  - {name: latency, value: latency, unit: latency_unit}
expected:
  - {model: Model A, version: v1, dataset: Test, hardware: CPU, framework: torch}
citation: ref
claims: README.md
rules:
  require_citation: true
  require_complete_coverage: true
  reject_conflicting_evidence: true
on_failure: {action: block}
```

只有schema、sources、identity、metrics、expected为必需，其余字段如上；未知字段拒绝。1至8个来源、1至8个指标；所选字段连同引用总计最多32列；每源最多1MiB和2000条记录，策略最多1MiB。expected完整且唯一，只含所有identity字段。rules可省略，写出时只能为true；不能配置放行失败。

关联后投影的Table及每个指标的候选Table也受1MiB限制；多文件不扩大现有核验核心的单表上限。

每个sources元素选择path或内联`{name,text}`之一，可加format、fields、table：

- CSV／TSV／Markdown默认table解析，Markdown只接受带分隔行的结构化表；table为0基表索引。
- JSON／YAML为单个对象或对象列表，禁止跨记录补齐字段；fields可显式选择嵌套路径，例如`{run_id: run, hardware: env.gpu}`。
- JSONL／默认.log每个非空行为对象，保留真实行号。普通键值日志可显式写format: kvlog，内容如`run_id=r1 hardware="CPU A" precision=fp32`；不猜测任意自由文本日志。
- 证据JSON数值先保留字面字符串，避免浮点折叠；科学计数仍由严格核心拒绝。候选JSON记录则必须本来就是字符串，不能因文件导入而把未加引号的数值悄悄变成合规提交。
- JSON／YAML定位使用记录树路径，可能没有物理line；CSV、Markdown、JSONL、kvlog提供物理line。field_map保留新列名与原字段／嵌套路径的关系。

## 跨文件关联与多指标

多来源必须明确声明join.base和完整join.keys。按联合键精确关联，所有命名源的联合键必须完整唯一；禁止按位置配对、单例广播、模糊匹配或笛卡尔积。其他源顺序变化不会改变结果。任一记录联合键缺失、重复、base记录在其他源无匹配或同键重叠字段不一致时保守阻断，保留原文件定位。

对应拒绝码为JOIN_KEY_MISSING、JOIN_AMBIGUOUS、JOIN_NOT_FOUND、JOIN_FIELD_CONFLICT。重复同值联合键也拒绝，因为不能证明应选哪条关联记录。当前策略对每个源整体实施唯一／完整约束；无关但无法归属的坏联合键也会阻断，不静默忽略。可通过fields明确限定参与关联的列，但identity所需字段必须仍存在。

所有指标都来自同一条关联记录，共用一个显式引用。accuracy来自实验A而latency来自实验B的拼接，只要不存在一条完整关联记录支持全部字段，就不能通过。每个指标独立复用EvidenceVerifier的精确值／单位／引用／覆盖检查，任一拒绝即整份拒绝。没有近似换算、容差、科学计数拆分或自动更正。

R1表示base顺序中的第1条成功关联记录；有任何关联问题时整个Policy已被阻断，不允许引用压缩后的部分结果。source／suggestion在issue中均为0基关联行，locators指向各原文件的真实记录，便于核查。

## 可扩展校验器

已有omniagent.validators.py是旧数值归一模块，本轮不覆盖。新协议在gate_validators.py：

```python
from omniagent.gate_validators import BaseValidator, ValidationResult

class BusinessRule(BaseValidator):
    version = '1'
    def __init__(self, required):
        self.required = required
    def validate(self, records, evidence):
        # records与evidence均为独立副本，不可改变宿主任务。
        allowed = all(row['hardware'] == self.required for row in records)
        return ValidationResult(allowed, 'MATCH' if allowed else 'HARDWARE_POLICY',
                                '业务硬件规则通过。' if allowed else '不符合宿主硬件要求。')
```

Gate(policy,validators=[...])先运行全部默认证据规则，再运行扩展；扩展只能追加拒绝，不能让默认失败通过。异常、无效返回类型或矛盾结果保守返回VALIDATOR_ERROR。内置扩展示例PatternValidator、MetricRangeValidator及`examples/agent_gate/custom_validator.py`展示业务格式／精确范围／延迟上限。插件spec必须表示所有规则参数和版本，默认spec使用类名、version、实例字段；规则应纯函数、可深复制、可JSON描述。不会从候选YAML动态导入任意代码。

## 持久化修正循环

```python
import asyncio
from omniagent.flow import run, Step, Limits
from examples.agent_gate.common import gate as example_gate, records

class MyAgent:
    controlled = True  # 此例实际使用受控返回，不能称为真实模型实验
    version = 'fixture-1'
    async def generate(self, context):
        return Step(records('2'), cost=1)
    async def retrieve(self, context):
        return Step(context['host_evidence'], cost=1)
    async def repair(self, context):
        return Step(records('1'), cost=1)

async def main():
    result = await run(example_gate(), MyAgent(), store='run.sqlite', task_id='benchmark-1',
                       limits=Limits(max_attempts=3,max_steps=9,max_cost=9,
                                     timeout_seconds=60,same_error_limit=2))
    print(result['status'])

asyncio.run(main())
```

真实可跑的受控示例：

```text
python -B -m examples.agent_gate.flow_demo --store run.sqlite --task-id fixture-1
```

状态顺序为generate→check→retrieve→repair→check→final_verify→本地原子交付；不发送外部消息、不调用发布API。retrieve返回的材料只是修正上下文，不能改变宿主来源或预期清单。

| 限制／拒绝码 | 行为 |
| --- | --- |
| max_attempts／MAX_ATTEMPTS | 限制自动候选核验次数，默认3。 |
| max_steps／MAX_STEPS | 限制generate／retrieve／repair调用总数，默认9，可为0。 |
| max_cost／MAX_COST | 受控成本单位预算，默认9，可为0；调用前预留step_cost（默认1），返回报告更高成本则如实记账并阻断超限交付。 |
| timeout_seconds／TIMEOUT | 自动执行累计活跃时间，含回调和核验，不包含暂停／等人审的空闲时段。 |
| same_error_limit／REPEATED_ERROR | 相同结构化错误指纹出现达到上限即停止，默认2。 |
| UNREPAIRABLE_EVIDENCE | 联合键问题、源冲突、格式未决或校验器错误，进入人审，不循环猜测。 |
| AGENT_ERROR／ASYNC_AGENT_REQUIRED | 回调须为async并返回合法Step；bool／负成本等拒绝。 |

成本是适配器声明的工作单位，不是银行／服务商的硬额度控制；不可信回调可能实际花费超过报告数，接真实服务时宿主必须另外实施费用限制。asyncio超时是合作式取消，不能强杀阻塞Python／原生扩展代码；即使回调迟到，超时结果也不能交付。此轮只有受控离线回调，无模型、付费或GPU调用。

## 恢复、人审、幂等与轨迹

- SQLite保存gate_runs、gate_events、gate_deliveries；store父目录须已存在。单独Store(':memory:')可用于测试。
- `run_id`用于恢复，task_id／policy_sha／Limits必须与原检查点一致，否则RESUME_CONFIG_MISMATCH。恢复不重置成本、步骤或累计活跃时间。agent版本变动进入agent_history，不改变策略。
- `pause_after`为宿主调试检查点；恢复时省略它。崩溃／取消发生在回调返回前，已预留成本与pending动作保留，恢复为INTERRUPTED_STEP_UNCERTAIN，不静默重放未知是否完成的外部工作。回调收到稳定idempotency_key，可由宿主实现自己的幂等工具。
- REVIEW状态不会自己重新运行。宿主传同run_id及review_records可提交人工修正，仍必须通过相同Gate与最终复核；错误人工记录返回HUMAN_REVIEW_REJECTED。人工核验不重新启动自动模型预算。
- 进程租约阻止同run_id并发执行，返回RUN_BUSY。租约过期后才可从崩溃检查点继续；取消会释放租约，但保留未知回调状态。
- 按task_id＋policy_sha原子保存首份交付，后续同任务返回ALREADY_DELIVERED；读取前再次核验已存记录和摘要。不同合法内容也不覆盖首份记录，出现DELIVERY_CONFLICT需宿主使用新任务ID。并发相同结果仅一条delivery_committed事件。
- 本地交付记录、DELIVERED状态和delivery_committed轨迹在同一事务提交；崩溃不会产生一半交付。可观测性通知不是外部发送保证。

每条轨迹含task_id、run_id、step_id、seq、policy_sha、source_sha、累计耗时、成本、尝试／步骤及agent版本信息。动作请求和完成共享action_id；完成事件和verify／final_verify含duration_ms，核验事件含证据摘要及错误码。callback收到独立副本；可传兼容OpenTelemetry的tracer生成事件span，不配置任何外部exporter。异步观察回调有界等待，观察失败不授权输出或重放工作。外部观察端的可靠投递不是此本地事务的保证。

所有观察之后、实际Agent方法开始之前、核验之后和SQLite提交之前均重新检查截止时间。观察耗尽剩余窗口时不再启动generate／retrieve／repair或新观察；未启动动作的预留成本释放。异步超时不会无限等待取消清理；不合作的Python／原生阻塞代码仍不可能被本地协程强制终止。人工复核有新的有界核验窗口，保留自动执行累计时间／成本，不重新启动模型预算。

## LangGraph与OpenAI原生输出Guardrail

```python
from langgraph.graph import StateGraph, START, END
from omniagent.frameworks import EvidenceGate, GateState
from examples.agent_gate.common import gate, records

graph = StateGraph(GateState)
graph.add_node('verify', EvidenceGate(gate(), max_retries=2))
graph.add_edge(START, 'verify')
graph.add_edge('verify', END)
state = graph.compile().invoke({'records': records()})
assert state['decision']['allowed'] is True
```

节点读取records和宿主管理的gate_attempts，返回decision／route／output。成功走deliver；缺失走retrieve、错引走repair、源冲突或重试耗尽走review。最终交付节点必须再检查实际records。`make_graph`提供真实StateGraph，示例运行：

```text
python -B -m examples.agent_gate.langgraph_demo
python -B -m examples.agent_gate.openai_demo
```

OpenAI适配器`output_guardrail(gate)`返回SDK原生OutputGuardrail；实际最终文本由Gate解析核验，失败触发OutputGuardrailTripwireTriggered。offline_model是明确标注的受控Model，不连接服务商、非自然生成模型实验。示例通过真实Runner先调用check_draft工具得到允许，再产生改引用最终答案，原生guardrail仍拦截；另验证正确最终报告通过。

StateGraph与Runner示例不等于持久flow；需本地恢复／预算／人工状态时使用flow.run，或在宿主框架中接入其等价持久状态控制。此轮实测版本来自旧隔离环境：OpenAI Agents0.27.0、LangGraph1.3.3、PyYAML6.0.4。未安装或修改系统环境。

`python -B -m examples.agent_gate.runner_flow --store sdk-run.sqlite`额外把真实Runner放进持久修正循环：generate以受控Model生成错引草稿，retrieve重新读取冻结证据，repair经真实Runner及原生输出guardrail产生正确候选，最后再经flow的最终Gate复核和SQLite原子交付。该示例仍是受控离线Model，不是自然语言模型效果实验。

## 验证与界限

新增tests/test_gate*.py覆盖多指标、多文件顺序变化、联合键缺失／重复／冲突、禁止跨运行拼指标、精确值和未知标记、范围覆盖、插件只增拒绝、CLI子进程及纯标准库JSON路径、持久恢复、取消、成本／超时／同错／人审、并发单交付、数据库记录再次核验、真实StateGraph与Runner guardrail。可选依赖缺失时相应测试明确skip。

没有验证真实模型自然错误率、任意自由文本日志解析、无限规模／并行调度或外部系统恰好一次发送。SQLite是本地持久层，长期运行需宿主制定保留策略。没有将普通结构化关联无法实现的能力归为本项目独有方法；交付价值是统一约束、定位、流程、错误码与可复用框架边界。

2026-12-13实际验证：新增40项测试在既有可选依赖环境全部通过；主环境全量272项OK（含13项明确skip，实际通过259项）。包括Reviewer反馈后的观察截止边界：原创回归先红2项，修复后generate／retrieve／repair均不在截止后启动，final_verify观察超时不交付，取消清理不拖住前台。`-S`纯标准库JSON CLI分别返回正确的1／0；YAML就绪时正常拒绝错引；真实Runner原生guardrail、工具先通过后最终改引用的拦截、Runner参与SQLite修正流程及真实StateGraph均已本地验证。日志和检查点交OA-09 Worker交付目录，尚待Reviewer独立验收。
