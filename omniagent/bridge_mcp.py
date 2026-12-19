"""Official MCP SDK stdio adapter; optional dependency: mcp>=1.26,<2."""
import argparse
import asyncio
from pathlib import Path

from . import __version__
from .bridge import Bridge, loads, dumps
from .mcp_catalog import SCHEMA_TEMPLATE, catalog, input_schema, prompt_text, read_resource


def create_server(bridge):
    from mcp.server.lowlevel import Server
    from mcp import types
    from mcp.server.lowlevel.helper_types import ReadResourceContents
    from mcp.shared.exceptions import McpError
    server = Server('omniagent_evidence', version=__version__)

    @server.list_resources()
    async def list_resources():
        return [types.Resource(**entry, mimeType="application/json")
                for entry in catalog()["resources"]]

    @server.list_resource_templates()
    async def list_templates():
        return [types.ResourceTemplate(
            name="tool_input_schema", uriTemplate=SCHEMA_TEMPLATE,
            description="Replace {tool} with an exact tools/list name to read its input schema.",
            mimeType="application/json")]

    @server.read_resource()
    async def resolve(uri):
        try:
            data = read_resource(str(uri))
        except ValueError as exc:
            raise McpError(types.ErrorData(code=-32002, message=str(exc))) from exc
        return [ReadResourceContents(content=dumps(data), mime_type="application/json")]

    @server.list_prompts()
    async def list_prompts():
        return [types.Prompt(**entry, arguments=[types.PromptArgument(
            name="language", description="en (default) or zh", required=False)])
                for entry in catalog()["prompts"]]

    @server.get_prompt()
    async def get_prompt(name, arguments):
        try:
            text = prompt_text(name, arguments)
        except ValueError as exc:
            raise McpError(types.ErrorData(code=-32602, message=str(exc))) from exc
        return types.GetPromptResult(messages=[types.PromptMessage(
            role="user", content=types.TextContent(type="text", text=text))])

    @server.list_tools()
    async def list_tools():
        return [types.Tool(**entry, inputSchema=input_schema(entry["name"]),
                annotations=types.ToolAnnotations(readOnlyHint=True,destructiveHint=False,
                                                 idempotentHint=True,openWorldHint=False)) for entry in catalog()["tools"]]
    @server.call_tool()
    async def call_tool(name,arguments):
        try:
            if type(arguments) is not dict or set(arguments)!={'request'}:raise ValueError('必须且只能提供request。')
            result=bridge.dispatch(name,arguments['request'])
            return types.CallToolResult(content=[types.TextContent(type='text',text=dumps(result))],structuredContent=result)
        except (ValueError,TypeError,UnicodeError,ImportError,RecursionError) as exc:
            return types.CallToolResult(isError=True,content=[types.TextContent(type='text',text=str(exc)[:300])])
    return server


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--config')
    args=parser.parse_args(argv)
    policy=loads(Path(args.config).read_bytes()) if args.config else None
    try:
        import mcp
    except ImportError:
        parser.error('MCP is optional. From the checkout, run python -m pip install ".[mcp]" or run omniagent doctor.')
    async def run():
        from mcp.server.stdio import stdio_server
        server=create_server(Bridge(policy))
        async with stdio_server() as (reader,writer):
            await server.run(reader,writer,server.create_initialization_options())
    asyncio.run(run())


if __name__=='__main__':main()
