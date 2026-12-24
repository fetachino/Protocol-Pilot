# ProtocolPilot MCP tool server

ProtocolPilot ships a working **Model Context Protocol (MCP)** tool server. It
exposes read-only clinical trial protocol tools over stdio, so an MCP client
can list protocols, read cited rules, ask protocol questions, read the site
checklist, and read the evaluation summary.

All data is synthetic. The server is read-only and is not a medical device.

## Run the server

```bash
cd backend
python -m app.mcp_server
```

The server uses the same SQLite database and services as the API. If the
database has no protocols yet, `list_protocols` seeds the four synthetic demo
protocols first.

## Run the demo

From the repo root, with the backend virtual environment active:

```bash
python demo/mcp_demo.py
```

The demo starts the server over stdio, lists the five tools, calls
`list_protocols`, `get_protocol_rules`, `ask_protocol`, and
`get_evaluation_summary`, and prints the citations it receives.

## Tools

| Tool | What it returns |
| --- | --- |
| `list_protocols` | Synthetic protocols with active version and counts |
| `get_protocol_rules` | Cited rules, with optional `rule_type` filter |
| `ask_protocol` | A cited answer from the local RAG index |
| `get_checklist` | Site checklist for the active version |
| `get_evaluation_summary` | Accuracy, tests, latency, and cost summary |

## Client configuration

Example stdio config for an MCP client:

```json
{
  "mcpServers": {
    "protocolpilot": {
      "command": "python",
      "args": ["-m", "app.mcp_server"],
      "cwd": "/path/to/Protocol-Pilot/backend"
    }
  }
}
```

## Tests

`backend/tests/test_mcp.py` checks the tool outputs and registered MCP tool
surface. The server uses the official Python MCP SDK (`mcp` package, `FastMCP`).
