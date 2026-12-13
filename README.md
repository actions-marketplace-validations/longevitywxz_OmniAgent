# OmniAgent · Evidence Verification and Final-Output Guardrails for AI Agents

**Catch wrong citations before your AI agent ships a report.**

[Live demo](https://longevitywxz.github.io/OmniAgent/) · [Quick start](#quick-start) · [Documentation](https://longevitywxz.github.io/OmniAgent/guide.html) · [Examples](examples/README.md) · [MCP](docs/cookbook.md) · [GitHub Action](docs/action.md) · [Python SDK](docs/report-sdk.md) · [Integrations](docs/connectors.md) · [中文](README.zh-CN.md)

[![Same accuracy, different version](docs/preview-en.png)](https://longevitywxz.github.io/OmniAgent/)

## See it in 30 seconds

[Watch the actual Studio check with English captions](https://longevitywxz.github.io/OmniAgent/guide.html) · [Download MP4](docs/final-check.mp4) · [Inspect a real PR annotation](https://github.com/longevitywxz/OmniAgent-Action-Example/pull/1)

### The draft passed. The final answer changed.

```diff
+ Draft check     Model A v1   91% [R1]   MATCH
- Final rewrite   Model A v1   91% [R2]   CITATION_KEY_MISMATCH
- Delivery blocked. The host releases no output.
```

### Same number. Wrong evidence.

An agent reports **91% for Model A v1** and cites R2. Both rows have the same score. Which row supports the claim?

| Source | Model | Version | Accuracy |
|---|---|---|---:|
| R1 | Model A | v1 | 91% |
| R2 | Model A | v2 | 91% |

```diff
  Accuracy   91% = 91%
- Cited      v2  [R2]
+ Required   v1  [R1]
```

[Try the correction](https://longevitywxz.github.io/OmniAgent/) on the sample page, or [download the standalone HTML](https://raw.githubusercontent.com/longevitywxz/OmniAgent/main/docs/index.html) and open it locally. The demo uses built-in records only. Studio handles your files on your machine.

## Why OmniAgent?

Check a claim against the right object, build, dataset and unit. Inspect the original row, compare conflicting evidence and keep a record of manual corrections. In an agent workflow, freeze the source and required items outside the model, then verify the **actual final report**. A draft can pass before its citation changes.

### How it compares

| Question | Schema validation alone | SQL or Pandas join | OmniAgent |
|---|---|---|---|
| Valid shape and types? | Yes | Add checks | Strict report contract |
| Correct version, unit and citation? | Add business logic | Join on all required keys | Built-in evidence checks |
| Missing rows or conflicting records? | Add scope | Implement coverage and conflict queries | Host policy and explicit decisions |
| Reproducible review and delivery? | Host code | Host code | Source locations, Studio, replay and optional local ledger |

LangGraph handles orchestration. MCP exposes tools. RAG can supply a reference. The gate verifies the reference and actual final output with a host-owned task. General guardrail libraries can also host these rules. [Architecture and core concepts](docs/architecture.md) · [Rules](docs/gate.md).

## Quick start

### Install the SDK without cloning

Use Python 3.11 or newer. [PyPI package](https://pypi.org/project/omniagent-evidence/) · [Offline wheel for 0.8.1](https://github.com/longevitywxz/OmniAgent/releases/download/v0.8.1/omniagent_evidence-0.8.1-py3-none-any.whl)

```sh
python -m pip install omniagent-evidence
omniagent doctor
```

The core has no third-party dependencies. [Upgrade notes](CHANGELOG.md) · [Runnable notebook](examples/evidence.ipynb).

### For users

Use Python 3.11+ in a virtual environment. The developer console at `/console` supports English and Chinese. The file workspace uses Chinese.

```sh
git clone https://github.com/longevitywxz/OmniAgent.git
cd OmniAgent
python -m pip install ".[studio]"
python -m studio --open
```

Choose **导入文件**, select a source and paste a report. Review the proposed fields, then select **提取声明并核验**. Click any claim to inspect the evidence. Save the HTML report or export JSON. [Windows launcher](docs/启动说明.md) · [Local data and limits](docs/studio-guide.md).

### For developers

| Task | Start here | Input |
|---|---|---|
| Verify one table in Python | [EvidenceVerifier](docs/report-sdk.md) | Table and expected keys |
| Replay a Studio export | [Bridge](docs/connectors.md) | Single-source Bridge configuration from the exported `policy` field |
| Check a multi-source report before delivery | [Gate and Policy](docs/gate.md) | [Dedicated policy and runnable examples](examples/agent_gate/) |

The two policy formats are distinct. To try the OpenAI Agents example in the console, install `python -m pip install ".[openai]"` in the Studio environment. The example uses a controlled offline model.

From the checkout, run `python -m pip install .` and `python examples/report_gate.py`. The core wheel works without Studio or API keys.

```python
from omniagent import EvidenceVerifier, Table

source = Table(b"model,version,accuracy\nA,v1,91\nA,v2,91\n", "results.csv")
gate = EvidenceVerifier(source, keys=["model", "version"], value="accuracy",
                        unit=None, expected=[{"model": "A", "version": "v1"}])
decision = gate.verify([{"model":"A","version":"v1","accuracy":"91","ref":"R2"}])
assert decision["code"] == "CITATION_KEY_MISMATCH"
assert decision["output"] is None
```

Only send the returned output after `allowed` is true. Keep the publishing channel under host control. [Final-report example](examples/report_gate.py) · [MCP, REST and CI](docs/connectors.md).

### MCP, LangGraph and GitHub Actions

[OmniAgent Evidence Check on GitHub Marketplace](https://github.com/marketplace/actions/omniagent-evidence-check)

From the checkout, run `python -m pip install ".[mcp,agents,policy]"`. Use separate shells for long-running servers.

```sh
omniagent mcp-config codex --config connectors/host-policy.json
python -m connectors.smoke_mcp
python -m examples.agent_gate.langgraph_demo
```

[Install the Action in a workflow](docs/action.md) · [Try the standalone repository](https://github.com/longevitywxz/OmniAgent-Action-Example) · [Copy a final gate](docs/cookbook.md). Use `/console` in local Studio to replay a task and copy its Python reproducer.

## Use cases and features

| Task | Workflow |
|---|---|
| Model evaluations and software latency | Match versions, datasets, environments and metrics in [six guided cases](examples/README.md) |
| AI analysis and finance reports | Read workbook sheets and text, edit candidate claims, compare project versions and export evidence |
| GitHub benchmarks | Check structured README tables in [CI](action.yml) with source-row suggestions |
| Two tables | Review column mappings, filter anomalies and correct references in [batch mode](docs/workflows.md) |
| Scientific evidence | Locate a [published example](docs/research-cli.md) and inspect the paper and supplement in the [PDF reader](docs/演示指南.md) |

[![Developer playground](docs/console.png)](docs/cookbook.md)

## Integrations

| Path | Status | Guide |
|---|---|---|
| Python, Studio, CLI | 🟢 Local implementation | [SDK](docs/report-sdk.md) · [Studio](docs/studio-guide.md) |
| Deep Agents, LangGraph | 🟢 Scripted model, real framework execution | [Reproduction](docs/host-integration.md) |
| MCP stdio, REST, OpenAPI | 🟢 Tool and HTTP tests | [Host policy](connectors/host-policy.json) |
| OpenAI Agents, AutoGen, AG2, LlamaIndex | 🟢 Offline SDK tool calls | [Adapters](connectors/sdk_tools.py) |
| Dify | 🟡 Local plugin tool, no hosted deployment | [Plugin](connectors/dify) |
| CrewAI, LangChain | 🟢 Offline SDK tool calls | [Setup and scope](docs/connectors.md) |
| GitHub Actions | [![Evidence checks](https://github.com/longevitywxz/OmniAgent/actions/workflows/evidence.yml/badge.svg)](https://github.com/longevitywxz/OmniAgent/actions/workflows/evidence.yml) | [Workflow](.github/workflows/evidence.yml) |
| Codex, Claude, Cursor, VS Code, low-code tools | 🟡 Client configurations and workflows | [Platform matrix](docs/connectors.md) |

## How it works and limitations

Extraction proposes editable fields. Deterministic checks compare those fields against selected rows. Explicit citations and support searches are shown separately. The host can additionally require complete, unique coverage of an expected list. [Report contract](docs/report-sdk.md) · [Audit API](docs/batch-api.md).

In **48 constructed reports**, relying on the last tool decision admitted two wrong submissions and rejected two correct ones. A strict handwritten join with coverage checks, the SDK and the final framework check each made zero decision errors. The strict join was faster. At 2,000 valid records, one local run measured 15.21 ms median for that join and 82.51 ms for the SDK. [Reproduce the comparison](docs/host-integration.md). These controlled inputs cannot establish natural hallucination rates or developer time savings.

[27 data examples and licenses](docs/scenarios.md) · [Scientific CLI and replay](docs/research-cli.md) · [Historical evaluations](docs/verification.md) · [Release notes](CHANGELOG.md).

## FAQ

1. **What is OmniAgent?** A local evidence checker and Python component for structured claims.
2. **Does it plan and execute tasks?** Your agent retains planning and execution.
3. **Do I need a key?** Core verification and local rules require none.
4. **Where does data go?** Local Studio uses loopback and browser storage. Optional model calls, exports and external hosts have their own data boundaries.
5. **Why use it alongside SQL or Pandas?** A strict join can be enough. The SDK packages coverage, conflict handling, citation checks and explanations.
6. **How does it relate to Guardrails?** Use it where validation requires a specific source record and a host-owned scope.
7. **Can it verify every sentence?** It checks extracted fields. Inspect skipped passages and the original wording.
8. **What if citations are missing?** A search can find support. The final verifier requires explicit valid references.
9. **Can it read PDFs automatically?** Text, selected tables and optional OCR yield candidates. Confirm the source and units.
10. **Can I keep my agent?** Yes. Register a tool and enforce an independent check at submission.
11. **Does this prevent every hallucination?** No. Source truth, omissions outside the expected scope and arbitrary reasoning remain open.
12. **Before deployment?** Validate the mapping and trusted sources. Review [limits and data retention](docs/studio-guide.md). Local services assume a single operator.

[CPU profile, strict baseline and local model trial](docs/measurements.md) · [Real SDK examples](examples/README.md)

## Roadmap and contributing

[Adoption goals](docs/roadmap.md) · [Contributing](CONTRIBUTING.md) · [Good first issue](https://github.com/longevitywxz/OmniAgent/issues/1)

Open validation questions include onboarding time, independent user testing and real deployment error rates. Please include a minimal redistributable example, expected decision and regression test when contributing. Run `python -m unittest discover -v`.

[Apache-2.0](LICENSE) covers code and original materials. Publications and third-party datasets retain their respective terms. Paper PDFs are excluded.
