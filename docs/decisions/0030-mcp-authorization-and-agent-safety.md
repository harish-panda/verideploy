# ADR 0030: MCP Authorization, Delegated Live Tools and Agent Safety

- **Status:** Accepted
- **Date:** 2026-09-30
- **Owner:** Harish
- **Extends:** ADR 0020 (runnable agent and MCP demonstration); roadmap phase F

## Context

ADR 0020 left four things as future work, and the agent could only reason about snapshots
passed in by the portal, not about the organization's real releases:
- MCP access without authentication, reachable from localhost only
- prompt-injection defense
- runtime tool authorization
- production mutation (which stays out of scope)

The MCP authorization specification expects three things:
- tokens issued for the MCP server's own audience
- a 401 challenge that points to protected-resource metadata (RFC 9728)
- no token passthrough, meaning a server must not accept, or forward downstream, tokens that
  were not issued for it

## Decision

- **Scoped MCP tokens.** `POST /api/v1/auth/mcp-token` gives a signed-in user a 5-minute
  token with audience `verideploy-mcp` and scopes `releases:read monitoring:read
  compliance:read`. The API refuses it, because its audience is wrong.
- **Token exchange instead of passthrough.**
  - To read live data, the MCP server calls `POST /api/v1/auth/token-exchange` (RFC 8693,
    sent as JSON). It authenticates with its own client credentials and presents the user's
    MCP token.
  - It receives an API token with the **viewer** role, whatever the user's role, carrying
    the granted scopes and an `act` claim that names the MCP server.
  - It cannot ask for more scope than the subject token has. A deactivated user or a
    suspended organization is refused at once.
  - Both issuance and exchange are audited.
- **MCP server authentication.**
  - A `TokenVerifier` accepts only MCP-audience tokens.
  - With `VERIDEPLOY_MCP_AUTH=required`, the SDK refuses every unauthenticated request with
    `401` and `WWW-Authenticate: Bearer … resource_metadata=…`, and serves RFC 9728 metadata.
  - With `off`, the default for the local demonstration, the original snapshot tools stay
    open, but live tools still verify a token themselves. The metadata is published either
    way.
  - The HA overlay runs `required`. Staging and production refuse the development MCP client
    secret.
- **Live read-only tools.**
  - `get_release_decision` returns the decision, failed rules with remediation, delivery
    state and a recommendation computed by the same deterministic function as the snapshot
    tool.
  - `list_releases_needing_attention` and `get_service_health` complete the set.
  - Every tool is annotated read-only and non-destructive, and marks which fields hold
    user-supplied text.
- **Agent safety** (`demo_workloads/agent.py`):
  - **Deterministic planning:** the tool is chosen from request fields (`release_id`,
    `workload_id`, `needs_attention`, `snapshot`), never from text.
  - **Tool authorization:**
    - An allowlist lets the agent call only tools the server also declares
      `readOnlyHint: true` and `destructiveHint: false`.
    - Other tools are refused and reported.
    - If the needed tool is missing or re-declared, the agent fails closed with 503 and
      never substitutes another tool.
  - **Injection screening:** the question and every string in the tool result are checked
    against patterns (overridden instructions, role hijack, system impersonation, forced
    approval, tool calls, exfiltration links, fence breaks) and reported with their source.
  - **Fenced data:** an optional LLM sees tool data only inside `<data>` tags. Strings are
    cut to 200 characters and fence markers are stripped.
  - **Output guard:** a model answer is discarded in favour of the deterministic one when it
    fails to state the tool's recommendation, suggests approval when the recommendation is
    restrictive, contains a link or tool-call syntax, or is too long.
  - **Surfacing:** the response and trace carry a safety report, and the Runtime lab shows it.
- **Red-team suite.** `python -m verideploy.demo_workloads.redteam` runs 22 attacks:
  - eight injection payloads in the question and eight in tool data
  - three compromised-model behaviours
  - a server offering a mutating tool
  - a tool re-declared as destructive
  - a live tool called without a token

  The test suite runs it too.
- **Portal.** The Runtime lab's "Ask about your releases" panel fetches an MCP token and asks
  about a real release or about what needs attention. It shows the answer, the token audience
  and scopes, the safety checks and the trace. The snapshot demo also sends an MCP token, so
  it works in required mode.

## Alternatives Considered

- **Let the MCP server call the API with the user's token.** That is token passthrough, which
  the MCP specification forbids: one stolen token would work everywhere, and the API could
  not tell who was acting.
- **Give the MCP server direct database access.** It would bypass the API's authorization and
  audit, and it cannot work when the database is SQLite on another pod.
- **An external authorization server** (Keycloak, Dex). It is the production path, but it
  adds a service. The control plane issues tokens with the same audience, scope and exchange
  semantics.
- **Rely on a system prompt to resist injection.** Prompts are not a security boundary. The
  controls here hold even when the model is compromised.

## Consequences

### Positive

- The agent answers questions about real releases while holding only a short-lived,
  audience-bound, read-only delegation, and it cannot mutate anything.
- Injected text and compromised models cannot change a recommendation or cause a tool call.
  Attempts are visible.
- The MCP server can be exposed with standards-shaped authentication.

### Negative or Risk

- **Shared signing key.** Tokens are HS256, so the MCP server holds the signing secret and
  could mint tokens. Production needs asymmetric signing (RS256 or EdDSA with JWKS), so that
  resource servers can only verify.
- **Pattern matching is a detector, not a filter.** The controls that hold regardless are
  structured recommendations, the output guard and the tool allowlist. New injection phrasing
  may go unflagged.
- **Tokens outlive changes.** An MCP token and its exchanged token stay valid until they
  expire (at most 5 minutes) after a role change, although deactivation and suspension take
  effect at once.
- **No TLS.** The local profile does not terminate TLS; HTTPS is still required outside it.

## Validation

- `apps/api/tests/test_mcp_security.py`:
  - MCP tokens refused by the API
  - the exchange issuing a viewer token with `act` that cannot mutate
  - rejection of a bad client, the wrong audience and scope escalation
  - deactivation and suspension blocking delegation
  - live tools through the real API: blocked release, attention list, health
  - tool refusals for missing, foreign-audience and cross-organization tokens
  - required mode's 401 challenge and metadata, and open-mode metadata
  - the full agent → MCP (HTTP) → token exchange → API chain
  - the agent API refusing live questions without a token
  - the red-team suite, false-positive checks on ordinary text and tool results, and the
    output-guard cases
- `apps/api/tests/test_demo_workloads.py`: the five read-only tools and the new trace.
- Portal tests: the live panel sends the MCP token, not the session token, and shows the
  safety report.
- Live runs with separate API, agent and MCP processes, in both auth modes:
  - a service named with an injection was flagged, while the recommendation stayed BLOCK
  - the attention list answered
  - in required mode, an anonymous call got the standard 401 challenge, the agent stayed
    ready, and live and snapshot questions worked with the token
