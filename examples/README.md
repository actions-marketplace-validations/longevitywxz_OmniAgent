# Runnable examples

![Draft passes but the submitted reference changes](../docs/preview-en.png)

Commands below run from the repository root. [Try the demo](https://longevitywxz.github.io/OmniAgent/) · [Watch the 30-second Studio run](../docs/final-check.mp4) · [Open notebook](evidence.ipynb).

| Goal | Material | Run | Expected |
|---|---|---|---|
| Verify before delivery | [Python](report_gate.py) | `python examples/report_gate.py` after installing the wheel | Draft passes, final edit and omission stop, valid output records once |
| Multi-file policy | [Inputs](agent_gate/policy.json) · [Claim](agent_gate/README.md) | `python -m omniagent.policy check examples/agent_gate/policy.json` | Deliberate exit 1, wrong citation |
| Positive control | [Corrected fields](agent_gate/good.json) | Add `--records examples/agent_gate/good.json` to that command | MATCH |
| Repair and persist | [Agent callbacks](agent_gate/flow_demo.py) | `python -m examples.agent_gate.flow_demo --store trial.sqlite` | MATCH, then ALREADY_DELIVERED on repeat |
| Route by decision | [LangGraph](agent_gate/langgraph_demo.py) | `python -m examples.agent_gate.langgraph_demo` | Two checks before delivery |
| Stop post-tool changes | [OpenAI Agents SDK](agent_gate/openai_demo.py) | `python -m examples.agent_gate.openai_demo` | Real Runner, controlled model, changed final blocked |
| Observe repair in memory | [OpenTelemetry](agent_gate/local_trace.py) | `python -m examples.agent_gate.local_trace` with `opentelemetry-sdk==1.46.1` | Inspect spans through final verification and local delivery without a hosted collector |
| Discover tools | [MCP client](../connectors/smoke_mcp.py) | `python -m connectors.smoke_mcp` | Six tools, wrong version rejected |
| Annotate a PR | [Original CSV](https://github.com/longevitywxz/OmniAgent-Action-Example/blob/main/results.csv) | [Open the PR](https://github.com/longevitywxz/OmniAgent-Action-Example/pull/1) | Line 7 points to R2 instead of R1 |
| Check report inputs | [Six cases](../studio/static/templates.json) | `python -m studio --open` | Find the mismatched build, metric or condition and export evidence |

The JSON policy requires only Python. Install `.[policy]` for YAML, `.[agents,policy]` for LangGraph, `.[openai,policy]` for OpenAI Agents and `.[mcp]` for the stdio client. [Cookbook](../docs/cookbook.md) · [Local CPU model example](local_agent.py).
