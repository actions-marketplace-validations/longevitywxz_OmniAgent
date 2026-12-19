# MCP · Tools, Resources and Prompts

OmniAgent runs as a local stdio process. Use it from a trusted MCP host with
support for the capabilities you need. A tools-only client can still call all
six tools. The Python catalogue itself uses only the standard library.

## Start from the repository

```sh
python -m pip install ".[mcp]"
python -m omniagent.bridge_mcp --config connectors/host-policy.json
```

The second command waits for an MCP client. For a client that launches
subprocesses, adapt the two absolute paths below to the installed Python
environment and the host's [example policy](../connectors/host-policy.json).

```json
{
  "mcpServers": {
    "omniagent": {
      "command": "/absolute/path/to/venv/bin/python",
      "args": ["-m", "omniagent.bridge_mcp", "--config", "/absolute/path/to/connectors/host-policy.json"]
    }
  }
}
```

Omit `--config` and its path for exploration. Without a host policy
`verify_report` returns `HOST_POLICY_REQUIRED`. The other five tools,
all resources and all prompts work without a configuration file.

## Walk through a wrong citation

1. Use `resources/list` and read `omniagent://examples/version-mismatch`
   via `resources/read`. In this synthetic CSV, v1 and v2 both scored 91.
2. Call `tools/call` with the example's `tool` as the name and its
   `arguments` unchanged. The first audit row reports
   `CITATION_KEY_MISMATCH`. The submitted citation R2 belongs to v2.
3. Review the suggested row index 0 (R1). Replace R2 with R1 **in the
   supplied example claim** and run the comparison again. The row matches.
4. Retrieve `review_report` with `prompts/get` to prepare a final check.
   For the separate sample host policy above, the following `tools/call`
   parameters pass. Changing only R1 to R2 blocks delivery.

```json
{
  "name": "verify_report",
  "arguments": {
    "request": {
      "records": [{"model": "Model A", "version": "v1", "accuracy": "91", "ref": "R1"}]
    }
  }
}
```

Only a successful host check on the final candidate permits consuming its
returned `output`. Recheck after every edit. Table comparison, single-claim
preview and advisory prompts grant no approval.

## Discovery

| Method | Items |
| --- | --- |
| `tools/list` | `verify_claim`, `verify_report`, `find_evidence`, `compare_tables`, `explain_mismatch`, `export_audit_report` |
| `resources/list` | `omniagent://guide/start` for tool selection and limits, `omniagent://examples/version-mismatch` for runnable data, `omniagent://guide/decisions` for row statuses |
| `resources/templates/list` | `omniagent://schemas/{tool}` expands only to a listed tool, e.g. `omniagent://schemas/compare_tables`. Its JSON matches the tool's input schema. |
| `prompts/list` | `review_claim` checks a citation, `review_tables` explains differences, `review_report` guides final verification |

Prompts accept only the optional `language` argument, either `en`
(default) or `zh`. For example, use `{"name":"review_tables","arguments":{"language":"zh"}}`.
No model is invoked by a prompt request.

## 中文接入与隔离说明

客户端通过标准输入输出启动本地服务。用 `resources/read` 读取上述错版本示例，
将返回的 `tool` 和 `arguments` 交给工具调用。两行分数一样，但 R2 对应错误版本。
更正原示例的引用后再次运行。请对最终交付内容单独使用 `verify_report`。

公开资源只包含固定说明、示例和六种工具的参数结构。未知资源返回 -32002，
未知提示词或无效参数返回 -32602。资源不会读取项目文件、会话、宿主策略或历史报告。
工具接收内联内容，单表最多 1 MiB、2,000 行，工具请求经 JSON 序列化后最多 8 MiB。
这些校验在应用层执行，宿主仍需限制输入流和进程资源。

每个受信任工作区使用独立的服务进程和宿主配置。配置了私有证据的核验工具会在
结果中返回相关证据，切勿把同一进程跨租户共享或直接作为公开网络服务。
接入外部模型前还需检查宿主会向模型传递哪些字段。

## Verify locally

```sh
python -B -m unittest discover -s tests -p test_mcp_catalog.py -v
python -B -m connectors.smoke_mcp
```

The stdio test requires the optional MCP SDK. It launches a real subprocess,
reads all public resources, checks all six input schemas, requests each prompt
in both languages, calls the example tool and checks refusals. The second
command exercises all six tools and a rejected policy change.
