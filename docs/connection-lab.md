# Integration lab · 六条接入实录

[Replay all six terminal sessions](https://longevitywxz.github.io/OmniAgent/clips/) · [Developer console](developer-console.md) · [Platform matrix](connectors.md)

Run these exercises from the repository root with Python 3.11+ in a fresh virtual environment per route. The examples include test fixtures from the checkout. The six [local recordings](clips/index.html) capture commands, observed stdout, exit status and elapsed offsets on Python 3.12.14. Open the HTML file locally or follow the hosted player links. The player displays normalized shell commands, omitting interpreter flags for bytecode, UTF-8 and buffering. It never executes recorded text.

每条路线在隔离的 Python 环境中运行。录制的是实际终端命令、输出和退出状态，可以暂停或拖动进度。所有例子使用构造输入，模型响应受控，不调用付费服务。真实线上 PR 另附链接。

## Deep Agents

[Play recording](https://longevitywxz.github.io/OmniAgent/clips/#deep-agents) · [Full tool loop](../bench/run_reports.py) · [Frozen report controls](measurements.md)

Install `python -m pip install ".[agents]"`. Tested with Deep Agents 0.7.49, LangChain 1.6.0 and LangGraph 1.3.3. The minimal executable test runs a real agent with scripted responses.

```python
import json
from bench.run_reports import generate, make_tool
from connectors.sdk_demo import POLICY, GOOD, BAD, Bridge

bridge = Bridge(POLICY)
tool = make_tool(bridge.verifier)
changed, draft = generate(tool, GOOD, BAD)
final = bridge.dispatch("verify_report", {"records": json.loads(changed)})
assert draft["allowed"] and final["code"] == "CITATION_KEY_MISMATCH"
fixed, _ = generate(tool, BAD, GOOD)
assert bridge.dispatch("verify_report", {"records": json.loads(fixed)})["allowed"]
```

If your tool passes but the final output is blocked, inspect the model's last response. Never grant delivery based on the earlier tool result. This exercise supplies the correction explicitly. For live integrations, connect your own model and check parsed records immediately before delivery.

## LangChain and LangGraph

[Play recording](https://longevitywxz.github.io/OmniAgent/clips/#langchain) · [LangChain adapter](../connectors/sdk_tools.py) · [StateGraph project](../examples/agent_gate/langgraph_demo.py)

```sh
python -m pip install ".[agents,policy]"
python -m connectors.sdk_demo langchain
python -m examples.agent_gate.langgraph_demo
python -m unittest tests.test_bridge_sdk.SDKChecks.test_langchain tests.test_gate_frameworks
```

LangChain 1.6.0 gives `[true, false]` for the tool checks. LangGraph 1.3.3 reaches a simulated delivery after two checks. A missing module often means the shell points to a different interpreter. Check `python -m pip show langchain langgraph`. A graph route alone cannot protect a write performed outside the graph.

## OpenAI Agents SDK

[Play recording](https://longevitywxz.github.io/OmniAgent/clips/#openai) · [Runner and native guardrail](../examples/agent_gate/openai_demo.py) · [Durable correction exercise](../examples/agent_gate/runner_flow.py)

```sh
python -m pip install ".[openai,policy]"
python -m examples.agent_gate.openai_demo
python -m unittest tests.test_gate_frameworks
```

Tested with openai-agents 0.27.0. The offline Runner invokes a draft tool and later triggers the final guardrail. `changed_final_blocked` must be true. Catch `OutputGuardrailTripwireTriggered` in the host and withhold output. A standard OpenAI API client alone does not supply this Runner. Confirm that `python -m pip show openai-agents` succeeds.

## MCP stdio

[Play recording](https://longevitywxz.github.io/OmniAgent/clips/#mcp) · [Complete client and assertions](../connectors/smoke_mcp.py) · [Policy](../connectors/host-policy.json)

```sh
python -m pip install ".[mcp]"
python -m connectors.smoke_mcp
omniagent mcp-config codex --config connectors/host-policy.json
```

MCP 1.30.0 starts an independent local server and discovers six tools. This smoke test expects `good=true`, `bad=false` and a rejected policy override. If `HOST_POLICY_REQUIRED` appears, configure the server's `--config` path before startup. Copying a client configuration does not enforce final submission control. Keep write authority with the host.

## Dify

[Play recording](https://longevitywxz.github.io/OmniAgent/clips/#dify) · [Plugin project](../connectors/dify/README.md) · [SDK invocation and assertions](../connectors/smoke_dify.py)

```sh
python -m pip install . "dify-plugin==0.11.1"
python -m connectors.smoke_dify
```

The actual Dify plugin SDK 0.11.1 runs `VerifyTool.invoke` offline. Its accepted and rejected examples must produce `[true, false]`. Check the provider's `policy_json` if the tool cannot find its configuration. Only the candidate `records_json` belongs in the model-facing tool parameters. The recording covers local SDK execution. Deployment in a Dify instance requires packaging and loading the plugin there.

## GitHub Actions

[Play recording](https://longevitywxz.github.io/OmniAgent/clips/#github) · [Workflow](../.github/workflows/evidence.yml) · [Install the Action](action.md) · [Public example PR](https://github.com/longevitywxz/OmniAgent-Action-Example/pull/1)

```sh
python -m pip install .
python -m omniagent.bridge_cli check --source connectors/results.csv --claims connectors/README.md --keys model:model,version:version --value accuracy:accuracy --citation ref --format github
```

The recording captures the local command executed by the sample CI test. Exit 1 is intentional. Expect `CITATION_KEY_MISMATCH` on line 7 and the suggested source row 1. Exit 2 indicates an input or command error. Check both column names and the citation header. The column check alone cannot detect an omitted report item. Use a frozen list of required items for this stronger contract.

The project-maintained public example pins version 0.8.1. Compare the [successful run](https://github.com/longevitywxz/OmniAgent-Action-Example/actions/runs/49077936433) with the [failed PR check](https://github.com/longevitywxz/OmniAgent-Action-Example/actions/runs/49077940351). These hosted runs are independent of the local terminal recording.
