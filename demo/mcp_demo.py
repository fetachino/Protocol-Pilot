"""Small end-to-end demo of the ProtocolPilot MCP tool server over stdio.

Run after the backend has been started once (or from the backend folder):

    python demo/mcp_demo.py

The script starts the MCP server, lists its tools, calls three tools, and
prints a short summary with citations. All data is synthetic.
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

REPO = Path(__file__).resolve().parent.parent
BACKEND = REPO / "backend"


def _payload(result) -> dict:
    """Read the JSON text returned by a FastMCP tool."""
    if getattr(result, "structuredContent", None):
        return result.structuredContent
    text = "".join(getattr(item, "text", "") for item in (result.content or []))
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {"text": text}


async def run_demo() -> int:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(BACKEND)
    env["PYTHONIOENCODING"] = "utf-8"
    env.setdefault("DATABASE_URL", "sqlite:///./storage/protocolpilot.db")
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "app.mcp_server"],
        cwd=str(BACKEND),
        env=env,
    )
    async with stdio_client(params) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            init = await session.initialize()
            tools = await session.list_tools()
            tool_names = [tool.name for tool in tools.tools]
            print("ProtocolPilot MCP demo")
            print(f"Server: {init.serverInfo.name} {init.serverInfo.version or ''}".strip())
            print(f"Tools ({len(tool_names)}): {', '.join(tool_names)}")

            listed = _payload(await session.call_tool("list_protocols", {}))
            protocols = listed.get("protocols", [])
            print(f"list_protocols -> {len(protocols)} protocols")
            if not protocols:
                print("No protocols were returned.")
                return 1
            protocol = protocols[0]
            protocol_id = protocol["id"]
            print(f"  first: #{protocol_id} {protocol['protocol_number']} {protocol['version_label']} ({protocol['counts']['rules_total']} rules)")

            rules = _payload(await session.call_tool("get_protocol_rules", {"protocol_id": protocol_id, "rule_type": "inclusion"}))
            rule_rows = rules.get("rules", [])
            print(f"get_protocol_rules(inclusion) -> {len(rule_rows)} rules")
            if rule_rows:
                top = rule_rows[0]
                print(f"  {top['code']} page {top['page']}: {top['text']}")

            asked = _payload(
                await session.call_tool(
                    "ask_protocol",
                    {"protocol_id": protocol_id, "question": "What is the age limit?"},
                )
            )
            print(f"ask_protocol -> {asked.get('answer', asked.get('message', 'no answer'))[:180]}")
            citations = asked.get("citations") or []
            if citations:
                first = citations[0]
                print(f"  citation: page {first.get('page')} - {first.get('quote', '')[:90]}")

            evaluation = _payload(await session.call_tool("get_evaluation_summary", {}))
            summary = evaluation.get("summary") or {}
            if summary:
                print(
                    "get_evaluation_summary -> "
                    f"eligibility {round((summary.get('eligibility_accuracy') or 0) * 100, 1)}%, "
                    f"tests {round((summary.get('test_pass_rate') or 0) * 100, 1)}%, "
                    f"median {summary.get('median_latency_ms')} ms"
                )
            return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(run_demo()))
