# Three-Workload Demonstration

## Purpose

This demonstration proves that VeriDeploy can run three distinct local processes and show
their interaction:

1. The VeriDeploy cloud-native FastAPI control plane
2. A bounded release-advisor agent
3. A release-safety MCP server using Streamable HTTP

The agent discovers the MCP server's tools through the protocol, calls one read-only tool
and explains the structured result. It cannot deploy, promote, abort or mutate a release.

## Fastest Demo with Docker Compose

From the repository root:

```bash
./deploy/scripts/demo-three-workloads.sh
```

The script builds and starts the `workloads` profile, waits for dependency health and runs
one safe and one blocked agent-to-MCP interaction.

Open:

- Portal: `http://127.0.0.1:3000`
- Control-plane OpenAPI: `http://127.0.0.1:8000/docs`
- Agent OpenAPI: `http://127.0.0.1:8001/docs`
- MCP Streamable HTTP endpoint: `http://127.0.0.1:8002/mcp`

In the portal, find **Live workload lab**, select **Check services**, then select
**Run agent + MCP**. A successful result shows:

- Three `ready` services
- MCP protocol `2026-07-28`
- Discovered tool `assess_release_readiness`
- Recommendation `accept`
- The inspect, discover, call-tool and explain trace

The MCP endpoint is a protocol endpoint, not a webpage. Opening it with an ordinary browser
GET is not the demonstration. Use the portal, SDK client or demo script.

## Kubernetes Demo

Build and load the shared local image, apply the GitOps-compatible overlay, then verify it:

```bash
./deploy/scripts/kind-load.sh
./deploy/scripts/apply-demo-workloads.sh
./deploy/scripts/verify-demo-workloads.sh
```

The verification script checks that the active context is exactly `kind-verideploy`, opens
three temporary localhost port-forwards, runs the same agent-to-MCP proof and closes the
forwards automatically.

Expected Deployments:

```text
verideploy-api                       1/1
verideploy-release-advisor-agent     1/1
verideploy-release-safety-mcp        1/1
```

## Local Model Option

The reliable default engine is `deterministic-offline`. It selects a read-only MCP tool and
produces a bounded answer without a model download or API key.

If Ollama is installed separately, configure both variables before starting the profile:

```bash
export VERIDEPLOY_OLLAMA_URL=http://host.docker.internal:11434
export VERIDEPLOY_OLLAMA_MODEL=<installed-local-model>
./deploy/scripts/demo-three-workloads.sh
```

The agent still treats the MCP result as authoritative. The model may explain the result but
cannot change its recommendation. If Ollama is unavailable, the response fails safely back
to the deterministic explanation and reports `deterministic-fallback`.

## Safe Stop

Stop only the two optional workload processes:

```bash
docker compose --profile workloads stop agent mcp-server
```

This does not delete the PostgreSQL volume or presentation data.

## What This Proves

- The three workload processes are genuinely running.
- The MCP server uses the official MCP Python SDK and Streamable HTTP.
- The agent performs protocol discovery and a real MCP tool call.
- Safe and blocked recommendations remain deterministic and inspectable.
- The same services run in Docker Compose and kind Kubernetes.

## What This Does Not Prove

- Autonomous production changes
- Arbitrary tool execution
- Hosted LLM availability
- Prompt-injection resistance
- Production OAuth for the MCP endpoint
- TLS termination, internet exposure or high availability
