#!/usr/bin/env bash
# Start a disposable VeriDeploy stack for the live end-to-end specs: an API with its own
# temporary SQLite database, the release-advisor agent, the MCP server and a portal pointed at
# them. Nothing touches .local/data. Press Ctrl+C to stop everything and delete the database.
#
#   ./deploy/scripts/e2e-stack.sh
#   # in another terminal:
#   cd apps/portal && VERIDEPLOY_LIVE_E2E=1 VERIDEPLOY_E2E_BASE_URL=http://127.0.0.1:5199 \
#     npx playwright test e2e/admin-capabilities.spec.ts
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"

# nvm only activates Node for interactive shells; the portal below needs npx.
. "${ROOT}/deploy/scripts/lib/node-env.sh"

API_PORT="${E2E_API_PORT:-8100}"
AGENT_PORT="${E2E_AGENT_PORT:-8101}"
MCP_PORT="${E2E_MCP_PORT:-8102}"
PORTAL_PORT="${E2E_PORTAL_PORT:-5199}"
DATA_DIR="$(mktemp -d -t verideploy-e2e)"
LOG_DIR="$DATA_DIR/logs"
mkdir -p "$LOG_DIR"
PIDS=()

cleanup() {
  # macOS ships bash 3.2, where an empty array is "unbound" under set -u.
  for pid in ${PIDS[@]+"${PIDS[@]}"}; do kill "$pid" 2>/dev/null || true; done
  wait 2>/dev/null || true
  rm -rf "$DATA_DIR"
  echo "Stopped the e2e stack and removed its database."
}
trap cleanup EXIT INT TERM

for port in "$API_PORT" "$AGENT_PORT" "$MCP_PORT" "$PORTAL_PORT"; do
  if lsof -iTCP:"$port" -sTCP:LISTEN >/dev/null 2>&1; then
    echo "Port $port is already in use; set E2E_*_PORT to choose another." >&2
    exit 1
  fi
done

cd "$ROOT"
VERIDEPLOY_MCP_HOST=127.0.0.1 \
VERIDEPLOY_CONTROL_PLANE_URL="http://127.0.0.1:$API_PORT" \
VERIDEPLOY_MCP_PUBLIC_URL="http://127.0.0.1:$MCP_PORT" \
  .venv/bin/uvicorn verideploy.demo_workloads.mcp_server:app --app-dir apps/api/src \
  --host 127.0.0.1 --port "$MCP_PORT" >"$LOG_DIR/mcp.log" 2>&1 &
PIDS+=($!)
VERIDEPLOY_MCP_URL="http://127.0.0.1:$MCP_PORT/mcp" \
  .venv/bin/uvicorn verideploy.demo_workloads.agent:app --app-dir apps/api/src \
  --host 127.0.0.1 --port "$AGENT_PORT" >"$LOG_DIR/agent.log" 2>&1 &
PIDS+=($!)
VERIDEPLOY_DATABASE_URL="sqlite:///$DATA_DIR/e2e.db" \
VERIDEPLOY_MONITORING_INTERVAL_SECONDS=10 \
VERIDEPLOY_RUNTIME_API_URL="http://127.0.0.1:$API_PORT" \
VERIDEPLOY_RUNTIME_AGENT_URL="http://127.0.0.1:$AGENT_PORT" \
VERIDEPLOY_RUNTIME_MCP_URL="http://127.0.0.1:$MCP_PORT" \
  .venv/bin/uvicorn verideploy.main:app --app-dir apps/api/src \
  --host 127.0.0.1 --port "$API_PORT" >"$LOG_DIR/api.log" 2>&1 &
PIDS+=($!)
(
  cd apps/portal
  VERIDEPLOY_API_TARGET="http://127.0.0.1:$API_PORT" \
  VERIDEPLOY_AGENT_TARGET="http://127.0.0.1:$AGENT_PORT" \
    exec npx vite --host 127.0.0.1 --port "$PORTAL_PORT" --strictPort
) >"$LOG_DIR/portal.log" 2>&1 &
PIDS+=($!)

for _ in $(seq 1 60); do
  if curl -sf "http://127.0.0.1:$API_PORT/health/ready" >/dev/null &&
    curl -sf "http://127.0.0.1:$AGENT_PORT/health/ready" >/dev/null &&
    curl -sf "http://127.0.0.1:$PORTAL_PORT/" >/dev/null; then
    echo "e2e stack ready: portal http://127.0.0.1:$PORTAL_PORT, API http://127.0.0.1:$API_PORT"
    echo "database $DATA_DIR/e2e.db (deleted on exit); logs in $LOG_DIR"
    wait
    exit 0
  fi
  sleep 1
done
echo "The e2e stack did not become ready; see the logs in $LOG_DIR" >&2
tail -n 20 "$LOG_DIR"/*.log >&2
exit 1
