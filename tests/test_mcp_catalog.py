"""Catalogue parity and official SDK stdio checks. No network or model."""
import asyncio
import importlib.util
import json
from pathlib import Path
import sys
import unittest

from omniagent import __version__
from omniagent.bridge import TOOLS, Bridge
from omniagent.mcp_catalog import SCHEMA_TEMPLATE, catalog, prompt_text, read_resource


class CatalogueTests(unittest.TestCase):
    def test_public_metadata_is_independent(self):
        data = catalog()
        self.assertEqual({k: len(v) for k, v in data.items()},
                         {"tools": 6, "resources": 3, "prompts": 3})
        self.assertEqual(tuple(t["name"] for t in data["tools"]), TOOLS)
        data["tools"][0]["name"] = "modified"
        self.assertNotIn("modified", json.dumps(catalog()))
        for tool in TOOLS:
            schema = read_resource(SCHEMA_TEMPLATE.format(tool=tool))
            self.assertFalse(schema["additionalProperties"])
            self.assertEqual(schema["required"], ["request"])

    def test_runnable_example_and_corrected_citation(self):
        example = read_resource("omniagent://examples/version-mismatch")
        request = example["arguments"]["request"]
        check = Bridge()
        result = check.dispatch(example["tool"], request)
        self.assertFalse(result["allowed"])
        self.assertEqual(result["rows"][0]["code"], "CITATION_KEY_MISMATCH")
        self.assertEqual(result["rows"][0]["suggestion"], 0)
        request["claims"]["text"] = request["claims"]["text"].replace("R2", "R1")
        self.assertTrue(check.dispatch(example["tool"], request)["allowed"])

    def test_exact_resource_names(self):
        for uri in (None, "", "file:///tmp/a", "https://example.org", "omniagent://host/policy",
                    "omniagent://guide/start#x", "omniagent://guide/start?project=2",
                    "omniagent://schemas/", "omniagent://schemas/unknown", "a" * 512):
            with self.subTest(uri=uri), self.assertRaises(ValueError):
                read_resource(uri)

    def test_prompt_arguments(self):
        for p in catalog()["prompts"]:
            name = p["name"]
            self.assertEqual(prompt_text(name), prompt_text(name, {"language": "en"}))
            self.assertIn("待核数据", prompt_text(name, {"language": "zh"}))
            for args in ([], {"text": "arbitrary"}, {"language": "unknown"},
                         {"language": 1}, {"language": "en", "policy": "custom"}):
                with self.subTest(name=name, args=args), self.assertRaises(ValueError):
                    prompt_text(name, args)
        with self.assertRaises(ValueError):
            prompt_text("unknown")

    @unittest.skipUnless(importlib.util.find_spec("mcp"), "Install .[mcp] to run stdio")
    def test_stdio_catalogue(self):
        asyncio.run(asyncio.wait_for(self._client(), timeout=60))

    async def _client(self):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
        from mcp.shared.exceptions import McpError
        from pydantic import AnyUrl

        root = Path(__file__).resolve().parents[1]
        params = StdioServerParameters(command=sys.executable, cwd=root, args=[
            "-B", "-m", "omniagent.bridge_mcp", "--config", str(root / "connectors/host-policy.json")])
        async with stdio_client(params) as (reader, writer), ClientSession(reader, writer) as client:
            info = await client.initialize()
            self.assertEqual(info.serverInfo.version, __version__)
            for cap in ("tools", "resources", "prompts"):
                self.assertIsNotNone(getattr(info.capabilities, cap))
            tools = (await client.list_tools()).tools
            self.assertEqual({t.name for t in tools}, set(TOOLS))
            resources = (await client.list_resources()).resources
            self.assertEqual({str(r.uri) for r in resources},
                             {r["uri"] for r in catalog()["resources"]})
            for resource in resources:
                content, = (await client.read_resource(resource.uri)).contents
                self.assertEqual(content.mimeType, "application/json")
                self.assertEqual(json.loads(content.text), read_resource(str(resource.uri)))
                self.assertNotIn("Model A", content.text)
            template, = (await client.list_resource_templates()).resourceTemplates
            self.assertEqual(template.uriTemplate, SCHEMA_TEMPLATE)
            for tool in tools:
                uri = AnyUrl(template.uriTemplate.format(tool=tool.name))
                payload, = (await client.read_resource(uri)).contents
                self.assertEqual(json.loads(payload.text), tool.inputSchema)
            example_uri = AnyUrl("omniagent://examples/version-mismatch")
            example = json.loads((await client.read_resource(example_uri)).contents[0].text)
            result = await client.call_tool(example["tool"], example["arguments"])
            self.assertFalse(result.isError)
            self.assertEqual(result.structuredContent["rows"][0]["code"], example["expected_code"])
            prompts = (await client.list_prompts()).prompts
            self.assertEqual({p.name for p in prompts}, {p["name"] for p in catalog()["prompts"]})
            for prompt in prompts:
                for lang in ("en", "zh"):
                    args = {"language": lang}
                    message, = (await client.get_prompt(prompt.name, args)).messages
                    self.assertEqual(message.role, "user")
                    self.assertEqual(message.content.text, prompt_text(prompt.name, args))
            for uri in ("omniagent://schemas/unknown", "omniagent://host/policy",
                        "omniagent://guide/start?user=other"):
                with self.assertRaises(McpError) as err:
                    await client.read_resource(AnyUrl(uri))
                self.assertEqual(err.exception.error.code, -32002)
            for name, args in (("unknown", {}), ("review_report", {"policy": "custom"}),
                               ("review_claim", {"language": "de"})):
                with self.assertRaises(McpError) as err:
                    await client.get_prompt(name, args)
                self.assertEqual(err.exception.error.code, -32602)
