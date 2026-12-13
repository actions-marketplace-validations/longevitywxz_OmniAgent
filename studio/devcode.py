"""Portable, local examples bound to a serialized case. Studio never executes snippets."""
import base64
import json
from textwrap import indent

PREFIX = """import json
from base64 import b64decode
from omniagent.bridge import Bridge

case = json.loads(b64decode("__CASE__"))
bridge = Bridge(case["policy"])
request = {"records": case["final"]}
"""

HTTP = """
from omniagent.bridge_rest import Server
from threading import Thread
from contextlib import contextmanager

@contextmanager
def local_api():
    with Server(("127.0.0.1", 0), bridge) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}/v1/verify/report"
        finally:
            server.shutdown()
            thread.join()

body = json.dumps(request).encode()
"""
FINAL = """
print(code)
assert code == case["code"]
"""

RECIPES = {
    "Python": """
decision = bridge.dispatch("verify_report", request)
code = decision["code"]
print(decision["output"] if decision["allowed"] else None)
""",
    "LangChain": """
from langchain_core.tools import tool
from omniagent.integrations import make_tool

check = tool(make_tool(bridge.verifier))
preview = case["draft"] if case["draft"] is not None else request["records"]
print("Preview", check.invoke({"records_json": json.dumps(preview)}))
code = bridge.dispatch("verify_report", request)["code"]
""",
    "LangGraph": """
from pathlib import Path
from tempfile import TemporaryDirectory
from omniagent.integrations import make_gate

with TemporaryDirectory() as directory:
    graph = make_gate(bridge.verifier, str(Path(directory) / "ledger.db"), case["task"])
    result = graph.invoke({"text": json.dumps(request["records"])})
    code = result["code"]
""",
    "Deep Agents": """
from deepagents import create_deep_agent
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage
from omniagent.integrations import make_tool

class Offline(FakeMessagesListChatModel):
    def bind_tools(self, tools, **kwargs):
        return self

responses = []
if case["draft"] is not None:
    call = dict(name="verify_report", id="draft",
                args={"records_json": json.dumps(case["draft"])})
    responses.append(AIMessage(content="", tool_calls=[call]))
responses.append(AIMessage(content=json.dumps(request["records"])))
agent = create_deep_agent(model=Offline(responses=responses), tools=[make_tool(bridge.verifier)])
last = agent.invoke({"messages": [{"role": "user", "content": "Produce report"}]})["messages"][-1]
code = bridge.dispatch("verify_report", {"records": json.loads(last.content)})["code"]
""",
    "OpenAI SDK": """
from agents import Agent, Runner, RunConfig, output_guardrail
from agents import GuardrailFunctionOutput, OutputGuardrailTripwireTriggered
from omniagent.frameworks import offline_model

@output_guardrail
def verify(ctx, agent, output):
    decision = bridge.dispatch("verify_report", {"records": json.loads(output)})
    return GuardrailFunctionOutput(output_info=decision, tripwire_triggered=not decision["allowed"])

agent = Agent(name="Review", model=offline_model(request["records"]), output_guardrails=[verify])
try:
    response = Runner.run_sync(agent, "Report", run_config=RunConfig(tracing_disabled=True))
    code = response.output_guardrail_results[-1].output.output_info["code"]
except OutputGuardrailTripwireTriggered as exc:
    code = exc.guardrail_result.output.output_info["code"]
""",
    "MCP": """
import asyncio
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

async def verify():
    with TemporaryDirectory() as folder:
        config = Path(folder) / "policy.json"
        config.write_text(json.dumps(case["policy"]), encoding="utf8")
        server = StdioServerParameters(command=sys.executable,
            args=["-m", "omniagent.bridge_mcp", "--config", str(config)])
        async with stdio_client(server) as streams:
            async with ClientSession(*streams) as session:
                await session.initialize()
                result = await session.call_tool("verify_report", {"request": request})
                assert not result.isError
                return result.structuredContent["code"]

code = asyncio.run(verify())
""",
    "REST": HTTP + """
from urllib.request import Request, ProxyHandler, build_opener

with local_api() as url:
    post = Request(url, data=body, headers={"Content-Type": "application/json"})
    with build_opener(ProxyHandler({})).open(post, timeout=10) as response:
        code = json.load(response)["result"]["code"]
""",
    "cURL": HTTP + """
import subprocess

with local_api() as url:
    output = subprocess.check_output(["curl", "-q", "--noproxy", "*", "-fsS",
        "-H", "Content-Type: application/json", "--data-binary", "@-", url],
        input=body, timeout=10)
    code = json.loads(output)["result"]["code"]
""",
    "CLI": """
import sys
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory() as directory:
    config, payload = (Path(directory) / x for x in ("policy.json", "request.json"))
    config.write_text(json.dumps(case["policy"]), encoding="utf8")
    payload.write_text(json.dumps(request), encoding="utf8")
    process = subprocess.run([sys.executable, "-X", "utf8", "-m", "omniagent.bridge_cli",
        "call", "verify_report", "--config", str(config), "--request", str(payload)],
        capture_output=True, timeout=20)
    assert process.returncode in (0, 1), process.stderr
    code = json.loads(process.stdout)["code"]
""",
}


def templates():
    result = {name: PREFIX + script + FINAL for name, script in RECIPES.items()}
    result["GitHub Actions"] = """name: Check frozen report
on: [workflow_dispatch]
permissions:
  contents: read
jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/setup-python@v6
        with:
          python-version: '3.12'
      - run: python -m pip install omniagent-evidence==0.8.1
      - name: Reject any unverified report
        run: |
          python - <<'PY'
""" + indent(PREFIX + RECIPES["Python"] + 'print(code)\nraise SystemExit(0 if decision["allowed"] else 1)\n', ' '*10) + "          PY\n"
    return result


def payload(result):
    case = {k: result[k] for k in ('task','policy','draft','final')}
    case['code'] = result['decision']['code']
    return base64.b64encode(json.dumps(case, ensure_ascii=False).encode()).decode('ascii')


def generate(name, result):
    if name not in templates():
        raise ValueError('Unknown recipe')
    return templates()[name].replace('__CASE__', payload(result))
