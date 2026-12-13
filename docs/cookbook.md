# Cookbook · Final checks from Python, CI and agents

Use Python 3.11 or later. All examples below assume the repository root. `python -m pip install .` installs the core. Check the interpreter and optional extras with `omniagent doctor`. [Run the notebook](../examples/evidence.ipynb) or open the [developer console](http://127.0.0.1:8765/console) after starting Studio.

## 1. Reject a changed final report

```python
from omniagent import Gate, Policy

policy = Policy.from_file("examples/agent_gate/policy.json")
gate = Gate(policy)
bad = gate.check_file()
assert not bad.allowed and bad.code == "CITATION_KEY_MISMATCH"
assert bad.output is None
print(bad.issues[0])
```

The CSV, experiment configuration, environment and inference log join on run_id. Content hashes and original locations remain attached. The README deliberately cites the other build. The host fixes the coverage list. A candidate cannot remove a required item by omitting it from the report.

## 2. Keep a business rule separate from evidence

```python
from omniagent import Gate, Policy, ToleranceValidator, UnitValidator, VersionValidator
import json
from pathlib import Path
p = Policy.from_file("examples/agent_gate/policy.json")
rows = json.loads(Path("examples/agent_gate/good.json").read_text(encoding="utf8"))
g = Gate(p, validators=[UnitValidator("latency_unit", ["ms"]), VersionValidator(),
                         ToleranceValidator("accuracy", "90", "1")])
decision = g.check(rows)
assert decision.allowed
assert not g.check([dict(rows[0], accuracy="90")]).allowed
print(decision.output)
```

An accuracy of 90 would be inside the business band. It still fails because the source says 91. Other restrictions include ISO calendar dates, coverage counts, strict reference syntax, regex patterns and metric ranges. See [custom validator](../examples/agent_gate/custom_validator.py) for an additive plugin and [file and rule contracts](gate.md) for source mappings. Only load plugins you control.

## 3. Put the gate after the agent

```python
from omniagent import EvidenceGate, Gate, Policy
policy = Policy.from_file("examples/agent_gate/policy.json")
node = EvidenceGate(Gate(policy), max_retries=2)
state = node({"records": policy.load_claims()})
assert state["route"] == "repair" and state["output"] is None
```

Run these commands separately. No model keys are required for the controlled examples.

```sh
python -m pip install ".[agents,openai,policy]"
python -m examples.agent_gate.langgraph_demo
python -m examples.agent_gate.openai_demo
python -m examples.agent_gate.runner_flow --help
python -m examples.agent_gate.flow_demo --store demo.sqlite
python -m examples.agent_gate.flow_demo --store demo.sqlite
```

The graph checks twice. The OpenAI SDK runs an offline model, a successful draft tool call and a changed final output that trips the output guardrail. The repeated flow displays ALREADY_DELIVERED for the same local task. Do not send a replay to a downstream service again.

## 4. Try a real local model

Start a local Ollama service with a text model you already own. The following command uses the model name on the test machine. Substitute your local model and port. It requests CPU inference. No cloud account is required.

```sh
python -m examples.local_agent --model course-qwen3:0.6b --constrained --out local-trial.jsonl
```

The second trial injects a changed reference only if the first generated report was valid. The model sees the rejection and original source when it retries. Distinguish this intervention from natural errors. The small local trial in [measurements](measurements.md) is not an accuracy estimate.

## 5. Connect MCP, REST or CLI

The bridge uses [a host-owned single-table JSON file](../connectors/host-policy.json). It has a different schema from the multi-source Gate policy. Install `python -m pip install ".[mcp]"` then create a client-specific config. The command refuses to overwrite files. Insert the generated server entry into your chosen client's existing configuration.

```sh
omniagent mcp-config codex --config connectors/host-policy.json --out omniagent.toml
python -m connectors.smoke_mcp
oa-rest --config connectors/host-policy.json --port 8787
```

Use `claude`, `cursor` or `vscode` instead of `codex` for JSON. The official client lists six tools, verifies R1 and rejects R2. If no tools appear, check the interpreter path, absolute policy path and optional MCP installation. Restart the client after a configuration change. [Complete platform guide](connectors.md).

In the local console, edit source records, host requirements and final records. Run the check, select Python, MCP, REST, CLI or LangGraph and download the corresponding policy and request. The copied Python snippet asserts the observed decision. Keep exported data private. The console is a simulation, never a publishing endpoint.
