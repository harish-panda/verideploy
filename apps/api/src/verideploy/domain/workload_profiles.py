from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator, model_validator
from verideploy.domain.enums import WorkloadType


class ProfileModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ToolDeclaration(ProfileModel):
    name: str = Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9._-]{1,79}$")
    purpose: str = Field(min_length=5, max_length=240)
    access: Literal["read", "write", "execute"]
    requires_human_approval: bool = False
    scopes: list[str] = Field(min_length=1, max_length=20)

    @field_validator("scopes")
    @classmethod
    def scopes_are_unique(cls, value: list[str]) -> list[str]:
        if len(value) != len(set(value)):
            raise ValueError("tool scopes must be unique")
        return value


class ApplicationProfile(ProfileModel):
    profile_version: Literal["1"] = "1"
    environment: str = Field(default="staging", pattern=r"^[a-z][a-z0-9-]{1,39}$")
    public_access: bool = False
    authentication_required: bool = True
    service_account: str = Field(default="verideploy", pattern=r"^[a-z][a-z0-9-]{1,62}$")
    health_check_path: str = Field(default="/health/ready", pattern=r"^/[a-zA-Z0-9/_-]*$")
    network_egress: list[str] = Field(default_factory=list, max_length=20)
    secret_refs: list[str] = Field(default_factory=list, max_length=20)

    @field_validator("secret_refs")
    @classmethod
    def secrets_are_references(cls, value: list[str]) -> list[str]:
        if any(not item.startswith("secret://") for item in value):
            raise ValueError("secret_refs must contain references, never secret values")
        return value


class AgentProfile(ProfileModel):
    profile_version: Literal["1"] = "1"
    model_provider: str = Field(min_length=2, max_length=80)
    model_id: str = Field(min_length=2, max_length=120)
    capabilities: list[str] = Field(min_length=1, max_length=20)
    tools: list[ToolDeclaration] = Field(min_length=1, max_length=20)
    network_egress: list[str] = Field(default_factory=list, max_length=20)
    secret_refs: list[str] = Field(default_factory=list, max_length=20)
    data_classification: Literal["public", "internal", "confidential", "restricted"]
    memory: Literal["none", "session", "persistent"] = "session"
    memory_encrypted: bool = False
    memory_retention_days: int = Field(default=1, ge=1, le=365)
    telemetry_enabled: bool = True

    @field_validator("capabilities", "network_egress", "secret_refs")
    @classmethod
    def declarations_are_unique(cls, value: list[str]) -> list[str]:
        if len(value) != len(set(value)):
            raise ValueError("profile declarations must be unique")
        return value

    @field_validator("secret_refs")
    @classmethod
    def secrets_are_references(cls, value: list[str]) -> list[str]:
        if any(not item.startswith("secret://") for item in value):
            raise ValueError("secret_refs must contain references, never secret values")
        return value


class MCPServerProfile(ProfileModel):
    profile_version: Literal["1"] = "1"
    protocol_version: Literal["2026-07-28", "2025-11-25"] = "2026-07-28"
    transport: Literal["stdio", "streamable_http"]
    endpoint: HttpUrl | None = None
    tools: list[ToolDeclaration] = Field(min_length=1, max_length=50)
    resource_scopes: list[str] = Field(default_factory=list, max_length=30)
    secret_refs: list[str] = Field(default_factory=list, max_length=20)
    auth_method: Literal["none", "oauth2"]
    audience_validation: bool = False
    issuer_validation: bool = False
    token_passthrough: bool = False
    user_consent_required: bool = True
    task_context_binding: bool = True
    telemetry_enabled: bool = True

    @model_validator(mode="after")
    def endpoint_matches_transport(self):
        if self.transport == "streamable_http" and self.endpoint is None:
            raise ValueError("streamable_http MCP servers require an HTTPS endpoint")
        if self.endpoint is not None and self.endpoint.scheme != "https":
            raise ValueError("network MCP endpoints must use HTTPS")
        if self.endpoint is not None and (self.endpoint.username or self.endpoint.password):
            raise ValueError("MCP endpoints must not embed credentials")
        if self.transport == "stdio" and self.endpoint is not None:
            raise ValueError("stdio MCP servers must not declare a network endpoint")
        return self

    @field_validator("resource_scopes", "secret_refs")
    @classmethod
    def declarations_are_unique(cls, value: list[str]) -> list[str]:
        if len(value) != len(set(value)):
            raise ValueError("profile declarations must be unique")
        return value

    @field_validator("secret_refs")
    @classmethod
    def secrets_are_references(cls, value: list[str]) -> list[str]:
        if any(not item.startswith("secret://") for item in value):
            raise ValueError("secret_refs must contain references, never secret values")
        return value


def validate_workload_profile(
    workload_type: WorkloadType, profile: dict[str, Any]
) -> dict[str, Any]:
    model = {
        WorkloadType.APPLICATION: ApplicationProfile,
        WorkloadType.AI_AGENT: AgentProfile,
        WorkloadType.MCP_SERVER: MCPServerProfile,
    }[workload_type]
    return model.model_validate(profile).model_dump(mode="json")
