#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"

for command_name in docker; do
  command -v "${command_name}" >/dev/null || {
    echo "${command_name} is required for the three-workload demo." >&2
    exit 1
  }
done

cd "${ROOT_DIR}"
docker compose --profile workloads up --detach --build --wait \
  postgres api mcp-server agent portal

.venv/bin/python -m verideploy.demo_workloads.demo

echo
echo "Portal:       http://127.0.0.1:3000"
echo "Control API:  http://127.0.0.1:8000/docs"
echo "Agent API:    http://127.0.0.1:8001/docs"
echo "MCP endpoint: http://127.0.0.1:8002/mcp"
