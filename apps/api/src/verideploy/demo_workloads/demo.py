from __future__ import annotations

import argparse
import asyncio
import json
from typing import Any

import httpx
from mcp import Client


def print_result(title: str, value: Any) -> None:
    print(f"\n{title}")
    print(json.dumps(value, indent=2, sort_keys=True))


async def run_demo(api_url: str, agent_url: str, mcp_url: str) -> None:
    async with httpx.AsyncClient(timeout=20) as client:
        api = (await client.get(f"{api_url.rstrip('/')}/health/ready")).json()
        agent_health_response = await client.get(f"{agent_url.rstrip('/')}/health/ready")
        agent_health_response.raise_for_status()
        agent_health = agent_health_response.json()

        safe_response = await client.post(
            f"{agent_url.rstrip('/')}/api/v1/agent/runs",
            json={
                "question": "Should this release be accepted?",
                "snapshot": {
                    "workload_type": "application",
                    "decision_outcome": "approved",
                    "failed_rules": [],
                    "deployment_health": "healthy",
                    "rollout_state": "promoted",
                },
            },
        )
        safe_response.raise_for_status()

        blocked_response = await client.post(
            f"{agent_url.rstrip('/')}/api/v1/agent/runs",
            json={
                "question": "Can this MCP server release continue?",
                "snapshot": {
                    "workload_type": "mcp_server",
                    "decision_outcome": "blocked",
                    "failed_rules": ["mcp.token_passthrough_disabled"],
                    "deployment_health": "unknown",
                    "rollout_state": "not_started",
                },
            },
        )
        blocked_response.raise_for_status()

    async with Client(mcp_url) as mcp_client:
        listed = await mcp_client.list_tools()
        mcp_status = {
            "status": "ready",
            "protocol": mcp_client.protocol_version,
            "tools": [tool.name for tool in listed.tools],
        }

    print_result("1. Cloud-native FastAPI control plane", api)
    print_result("2. Release-safety MCP server", mcp_status)
    print_result("3. Release-advisor agent and MCP dependency", agent_health)
    print_result("4. Safe agent-to-MCP run", safe_response.json())
    print_result("5. Blocked agent-to-MCP run", blocked_response.json())


def main() -> None:
    parser = argparse.ArgumentParser(description="Demonstrate all three VeriDeploy workloads.")
    parser.add_argument("--api-url", default="http://127.0.0.1:8000")
    parser.add_argument("--agent-url", default="http://127.0.0.1:8001")
    parser.add_argument("--mcp-url", default="http://127.0.0.1:8002/mcp")
    args = parser.parse_args()
    asyncio.run(run_demo(args.api_url, args.agent_url, args.mcp_url))


if __name__ == "__main__":
    main()
