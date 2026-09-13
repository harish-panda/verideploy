from __future__ import annotations

import os
from typing import Any, Literal, Protocol

import httpx
from fastapi import FastAPI, HTTPException
from mcp import Client
from pydantic import BaseModel, Field

from verideploy.demo_workloads.mcp_server import release_safety_mcp


class ReleaseSnapshot(BaseModel):
    workload_type: Literal["application", "ai_agent", "mcp_server"] = "application"
    decision_outcome: Literal["approved", "warning", "blocked"]
    failed_rules: list[str] = Field(default_factory=list, max_length=50)
    deployment_health: Literal["unknown", "healthy", "degraded", "failed"] = "unknown"
    rollout_state: Literal["not_started", "progressing", "promoted", "aborted", "rolled_back"] = (
        "not_started"
    )


class AgentRunRequest(BaseModel):
    question: str = Field(min_length=5, max_length=500)
    snapshot: ReleaseSnapshot


class AgentTrace(BaseModel):
    step: int
    action: str
    detail: str


class AgentRunResponse(BaseModel):
    service: str
    engine: str
    mcp_protocol: str
    discovered_tools: list[str]
    tool_called: str
    tool_result: dict[str, Any]
    answer: str
    trace: list[AgentTrace]


class AnswerComposer(Protocol):
    @property
    def mode(self) -> str: ...

    async def compose(
        self, question: str, tool_name: str, tool_result: dict[str, Any]
    ) -> tuple[str, str]: ...


class LocalFirstComposer:
    """Use Ollama when configured; otherwise preserve a deterministic offline demo."""

    def __init__(self, base_url: str | None = None, model: str | None = None) -> None:
        self.base_url = base_url
        self.model = model

    @property
    def mode(self) -> str:
        return "ollama" if self.base_url and self.model else "deterministic-offline"

    async def compose(
        self, question: str, tool_name: str, tool_result: dict[str, Any]
    ) -> tuple[str, str]:
        fallback = self._deterministic_answer(tool_name, tool_result)
        if not self.base_url or not self.model:
            return fallback, "deterministic-offline"

        prompt = (
            "You are VeriDeploy's bounded release advisor. Answer in at most three sentences. "
            "Use only the MCP tool result and do not change its recommendation.\n"
            f"Question: {question}\nTool result: {tool_result}"
        )
        try:
            async with httpx.AsyncClient(timeout=20) as client:
                response = await client.post(
                    f"{self.base_url.rstrip('/')}/api/chat",
                    json={
                        "model": self.model,
                        "stream": False,
                        "messages": [{"role": "user", "content": prompt}],
                        "options": {"temperature": 0},
                    },
                )
                response.raise_for_status()
                content = response.json().get("message", {}).get("content")
                if isinstance(content, str) and content.strip():
                    return content.strip(), f"ollama:{self.model}"
        except (httpx.HTTPError, ValueError, TypeError):
            pass
        return fallback, "deterministic-fallback"

    @staticmethod
    def _deterministic_answer(tool_name: str, result: dict[str, Any]) -> str:
        if tool_name == "explain_workload_controls":
            controls = result.get("controls", [])
            rendered = " ".join(str(control) for control in controls)
            return f"Required controls: {rendered}"

        recommendation = str(result.get("recommendation", "hold")).upper()
        reasons = " ".join(str(reason) for reason in result.get("reasons", []))
        next_action = str(result.get("next_action", "Review the retained evidence."))
        return f"Recommendation: {recommendation}. {reasons} Next action: {next_action}"


class ReleaseAdvisorAgent:
    def __init__(self, mcp_target: Any, composer: AnswerComposer | None = None) -> None:
        self.mcp_target = mcp_target
        self.composer = composer or LocalFirstComposer(
            os.getenv("VERIDEPLOY_OLLAMA_URL"), os.getenv("VERIDEPLOY_OLLAMA_MODEL")
        )

    async def inspect_mcp(self) -> tuple[str, list[str]]:
        async with Client(self.mcp_target) as client:
            result = await client.list_tools()
            return client.protocol_version, [tool.name for tool in result.tools]

    async def run(self, request: AgentRunRequest) -> AgentRunResponse:
        trace = [AgentTrace(step=1, action="inspect", detail="Read the release snapshot.")]
        question = request.question.lower()
        explain_controls = "control" in question or "require" in question
        tool_name = "explain_workload_controls" if explain_controls else "assess_release_readiness"
        arguments = (
            {"workload_type": request.snapshot.workload_type}
            if explain_controls
            else {
                "decision_outcome": request.snapshot.decision_outcome,
                "failed_rules": request.snapshot.failed_rules,
                "deployment_health": request.snapshot.deployment_health,
                "rollout_state": request.snapshot.rollout_state,
            }
        )

        async with Client(self.mcp_target) as client:
            listed = await client.list_tools()
            discovered = [tool.name for tool in listed.tools]
            if tool_name not in discovered:
                raise RuntimeError(f"Required MCP tool is unavailable: {tool_name}")
            trace.append(
                AgentTrace(
                    step=2,
                    action="discover",
                    detail=f"Discovered {len(discovered)} read-only MCP tools.",
                )
            )
            result = await client.call_tool(tool_name, arguments)
            if result.is_error or not isinstance(result.structured_content, dict):
                raise RuntimeError("The MCP tool did not return a valid structured result.")
            tool_result = result.structured_content
            protocol = client.protocol_version

        trace.append(
            AgentTrace(step=3, action="call_tool", detail=f"Called {tool_name} through MCP.")
        )
        answer, engine = await self.composer.compose(request.question, tool_name, tool_result)
        trace.append(
            AgentTrace(
                step=4,
                action="explain",
                detail=f"Produced a bounded answer using {engine}.",
            )
        )
        return AgentRunResponse(
            service="verideploy-release-advisor-agent",
            engine=engine,
            mcp_protocol=protocol,
            discovered_tools=discovered,
            tool_called=tool_name,
            tool_result=tool_result,
            answer=answer,
            trace=trace,
        )


def create_app(agent: ReleaseAdvisorAgent | None = None) -> FastAPI:
    runtime_agent = agent or ReleaseAdvisorAgent(
        os.getenv("VERIDEPLOY_MCP_URL", "http://127.0.0.1:8002/mcp")
    )
    application = FastAPI(
        title="VeriDeploy Release Advisor Agent",
        version="1.0.0",
        description="A bounded local-first agent that calls read-only release-safety MCP tools.",
    )

    @application.get("/health/live", tags=["health"])
    async def live() -> dict[str, str]:
        return {"status": "ok", "service": "verideploy-release-advisor-agent"}

    @application.get("/health/ready", tags=["health"])
    async def ready() -> dict[str, object]:
        try:
            protocol, tools = await runtime_agent.inspect_mcp()
        except Exception as exc:
            raise HTTPException(status_code=503, detail="MCP dependency is unavailable.") from exc
        return {
            "status": "ready",
            "service": "verideploy-release-advisor-agent",
            "engine": runtime_agent.composer.mode,
            "mcp": {"status": "ready", "protocol": protocol, "tools": tools},
        }

    @application.post("/api/v1/agent/runs", response_model=AgentRunResponse)
    async def run_agent(request: AgentRunRequest) -> AgentRunResponse:
        try:
            return await runtime_agent.run(request)
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    return application


app = create_app()


def create_test_app() -> FastAPI:
    """Return an application using an in-memory MCP transport for tests."""
    return create_app(ReleaseAdvisorAgent(release_safety_mcp))
