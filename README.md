<p align="center"><img src="docs/cover.svg" width="100%" alt="OmniAgent Evidence · Verify reports against source data"></p>

<p align="center"><b><a href="https://longevitywxz.github.io/OmniAgent/">Live demo</a>　·　<a href="https://github.com/longevitywxz/OmniAgent/releases/latest">Download</a>　·　<a href="team/README.md">Team Web</a>　·　<a href="#quick-start">SDK</a>　·　<a href="docs/mcp-catalog.md">MCP</a>　·　<a href="README.zh-CN.md">中文</a></b></p>

<p align="center">
<a href="https://github.com/longevitywxz/OmniAgent/actions/workflows/evidence.yml"><img src="https://github.com/longevitywxz/OmniAgent/actions/workflows/evidence.yml/badge.svg" alt="Tests"></a>
<a href="https://pypi.org/project/omniagent-evidence/"><img src="https://img.shields.io/pypi/v/omniagent-evidence" alt="PyPI"></a>
<a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-4f46e5" alt="Apache 2.0"></a>
<img src="https://img.shields.io/badge/python-3.11%2B-34628b" alt="Python 3.11+">
</p>

**A correct draft can still ship with the wrong figure.** Compare what the recipient will open with the source data. Get a decision and a trace back to the values that support it.

| I want to… | Start here |
|---|---|
| Review a brief or compare two CSVs locally | [Try the browser demo](https://longevitywxz.github.io/OmniAgent/#local) |
| Verify a delivery package | [JSON, CSV and Markdown](docs/delivery.md) · [Excel, Word, PDF and short summaries](docs/final-files.md) |
| Evaluate the checks | [External TabFact evaluation](docs/external60.md) · [288 generated cases](docs/delivery-suite.md) |
| Connect an agent | [Integrations](docs/connectors.md) · [Standalone Runtime](https://github.com/longevitywxz/OmniAgent-Runtime) |

<details><summary>Rechecking reports from 0.10.0</summary>

**Reviewing older reports?** If a report checked with 0.10.0 contained a negated annual change such as “同比没有增长20%”, reopen it in 0.11.0 and recheck before delivery. [Compare 20 statements and 48 fixed reports](https://longevitywxz.github.io/OmniAgent/benchmark.html) · [Reproduce the checks](docs/measurements.md)

</details>

[![A draft passes. The final citation changes. OmniAgent blocks delivery until the citation matches.](docs/clips/preview.gif)](https://longevitywxz.github.io/OmniAgent/guide.html)

| Task | Start here |
|---|---|
| Check a weekly report | [Review an Excel source and a Word draft](docs/workspace.md), apply individual edits, export the outstanding questions. |
| Maintain an evaluation table | [Inspect a failing PR](https://github.com/longevitywxz/OmniAgent-Action-Example/pull/1) and compare version and split. |
| Connect an agent | [Run a passing draft and a changed final answer](examples/report_gate.py). Turn a failure into a replayable test in the [console](docs/developer-console.md). |

## Try in 30 seconds

[Run the browser demo](https://longevitywxz.github.io/OmniAgent/) or run this offline workflow with Python 3.11 or newer.

```sh
python -m pip install omniagent-evidence
omniagent doctor
omniagent demo
```

A model scores 91% on two datasets. A draft cites the requested record R1. Its final output cites R2 with the same number. The final check catches the changed reference.

## Three ways to use OmniAgent

| I want to… | Start here |
|---|---|
| Check a generated report | [Windows x64 setup](https://github.com/longevitywxz/OmniAgent/releases/latest) or [Studio and Docker](docs/installation.md). Drop an Excel file and a Word report. |
| Protect an existing agent's final output | [Python SDK](docs/report-sdk.md) · [Agent adapters](docs/connection-lab.md) · [Developer console](docs/developer-console.md) |
| Check benchmark claims on a pull request | [GitHub Marketplace](https://github.com/marketplace/actions/omniagent-evidence-check) · [Workflow](docs/action.md) · [Example PR](https://github.com/longevitywxz/OmniAgent-Action-Example/pull/1) |

## Quick start

**[Get 0.16.0 on GitHub](https://github.com/longevitywxz/OmniAgent/releases/tag/v0.16.0)** · [Cross-domain results](https://longevitywxz.github.io/OmniAgent/benchmark.html#cross) · [Compare your system locally](https://longevitywxz.github.io/OmniAgent/benchmark.html#compare)

The PyPI quick start installs the version on that channel. For 0.16.0, use the Windows installer or install the downloaded GitHub wheel from its directory.

```sh
python -m pip install "./omniagent_evidence-0.16.0-py3-none-any.whl[studio]"
omniagent studio
```

### Studio

```sh
python -m pip install "omniagent-evidence[studio]"
omniagent studio
```

Review the field mapping, inspect individual statements and download the original and revised Word documents, evidence workbook, change log and JSON record. Unresolved statements remain visible. [Workspace guide](docs/workspace.md)

### Python

```python
from omniagent import EvidenceVerifier, Table

source = Table(b"model,version,accuracy\nA,v1,91\nA,v2,91\n", "results.csv")
gate = EvidenceVerifier(source, keys=["model", "version"], value="accuracy",
                        unit=None, expected=[{"model": "A", "version": "v1"}])
decision = gate.verify([{"model":"A","version":"v1","accuracy":"91","ref":"R2"}])
assert decision["code"] == "CITATION_KEY_MISMATCH"
assert decision["output"] is None
print(decision["code"])
```

For an existing agent, use `EvidenceGuard.from_file(...)` and `guard.run(agent, task, max_retries=2)`. Deliver only an allowed result. [Integration sources](integrations/) · [Multi-source policy](docs/gate.md) · [Notebook](examples/evidence.ipynb)

## Why OmniAgent?

Schema checks catch malformed data. A report with a valid shape can still cite the wrong build, omit a required metric or change after a tool approves the draft. A host-owned scope lets the application check the actual final report. [Architecture and comparison](docs/architecture.md)

## Real-world workflows

The examples use synthetic data. The CI example runs on an actual pull request.

- [Excel and Word](docs/clips/sales.mp4) — correct a quarterly reference and amount, then export the revised document.
- [Agent submission](docs/clips/agent.mp4) — see a controlled Deep Agents run and replay the changed citation.
- [PR diagnostics](docs/clips/pr.mp4) — inspect a reconstructed annotation and local check. [Original public PR](https://github.com/longevitywxz/OmniAgent-Action-Example/pull/1)

## Integrations

[Six recorded runs](https://longevitywxz.github.io/OmniAgent/clips/) · [All platforms and verification status](docs/connectors.md)

| Path | Coverage |
|---|---|
| Deep Agents, LangChain, LangGraph, OpenAI Agents SDK | Actual SDK runs with controlled responses |
| MCP, REST, CLI | Local stdio client, HTTP and command tests |
| Dify | Plugin package and local SDK tests. Verify deployment in your instance. |
| Office, VS Code, browser, n8n, JS/TS | [Integration builds and instructions](integrations/). Host installation and trust settings vary. |
| GitHub Actions | Cross-repository workflow with line-level diagnostics |

## How it works

```mermaid
flowchart LR
  S[Source and required records] --> G{Check final report}
  D[Agent draft] --> F[Actual submission] --> G
  G -->|Verified| O[Deliver]
  G -->|Mismatch| R[Bounded repair] --> F
  G -->|Unresolved| H[Human review]
```

## Evaluation

Across 48 constructed reports, the last tool result alone admitted two wrong reports and rejected two correct ones. A strict handwritten join, the SDK and final host checks each made zero decision errors. The handwritten join was faster. [Run the comparison](docs/host-integration.md) · [CPU measurements](docs/measurements.md)

## Limitations

Coverage depends on the selected evidence and keys. Unsupported prose, ambiguous units and conflicting sources require review. File extraction can miss statements. Human evidence stays distinct from automatic checks. [Scope and retention](docs/workspace.md)

## FAQ

1. **What is OmniAgent?** A report checker, local workspace and embeddable evidence verifier.
2. **Can I use my current agent?** Yes. The host can check final structured output and enforce a delivery decision.
3. **Do I need an API key?** Core checks and local examples run without a model account.
4. **Does data leave my machine?** The CSV tool runs in your browser. Local Studio sends inputs to its loopback server. Review what you share or connect externally.
5. **What can it verify?** Selected records, references, units and explicit calculations. It cannot establish the truth of a source or arbitrary prose.

## Documentation

[Full FAQ](docs/faq.md) · [Developer guide](https://longevitywxz.github.io/OmniAgent/guide.html) · [Cookbook](docs/cookbook.md) · [Examples](examples/README.md) · [Calculations](docs/calculations.md) · [Batch and schedules](docs/schedule.md)

## Roadmap

[Goals and adoption criteria](docs/roadmap.md) · [Release notes](CHANGELOG.md)

## Community & contributing

[Awesome OmniAgent](docs/awesome.md) · [Contribute](CONTRIBUTING.md) · [First issue](https://github.com/longevitywxz/OmniAgent/issues/1)

## License

[Apache-2.0](LICENSE) covers the code and original materials. External publications and datasets retain their original terms.
