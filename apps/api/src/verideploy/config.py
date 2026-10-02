from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_HS256_SECRET = "local-development-secret-change-me"
# Development-only default for the seeded platform admin. Never used outside development.
DEFAULT_BOOTSTRAP_PASSWORD = "VeriDeploy@Admin2026"
# Development-only client secret the MCP server uses for token exchange.
DEFAULT_MCP_CLIENT_SECRET = "local-mcp-client-secret-change-me"
# 32 bytes, URL-safe base64. Encrypts TOTP secrets at rest (ADR 0033); development only.
DEFAULT_MFA_ENCRYPTION_KEY = "bG9jYWwtbWZhLWtleS1kZXZlbG9wbWVudC1vbmx5ISE="


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="VERIDEPLOY_", env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./.local/data/verideploy.db"
    environment: str = "development"
    log_level: str = "INFO"
    oidc_issuer: str = "https://local.verideploy.test"
    oidc_audience: str = "verideploy-api"
    oidc_hs256_secret: str = DEFAULT_HS256_SECRET
    bootstrap_org_slug: str = "verideploy"
    bootstrap_org_name: str = "VeriDeploy Platform"
    bootstrap_admin_email: str = "admin@verideploy.local"
    bootstrap_admin_password: str | None = None
    # Service monitoring (ADR 0026). The collector probes and scrapes only allowlisted hosts,
    # because a monitoring URL is otherwise a server-side request forgery primitive.
    # One background loop seals the audit chain (ADR 0028) and, when enabled, collects
    # monitoring data. Tests turn it off and call each step directly.
    background_enabled: bool = True
    # Evaluation jobs (ADR 0029): "inline" runs them in the API process right after the
    # request; "worker" leaves them for `python -m verideploy.worker`.
    job_dispatch: str = "inline"
    job_timeout_seconds: int = 300
    job_max_attempts: int = 3
    worker_poll_seconds: float = 2.0
    database_pool_size: int = 5
    database_max_overflow: int = 10
    monitoring_enabled: bool = True
    monitoring_interval_seconds: int = 30
    monitoring_retention_days: int = 7
    monitoring_timeout_seconds: float = 3.0
    monitoring_allowed_hosts: str = (
        "127.0.0.1,localhost,api,agent,mcp-server,host.docker.internal,.svc.cluster.local"
    )
    # Where the runtime-lab processes answer, for "Monitor the runtime lab" in the portal.
    runtime_api_url: str = "http://127.0.0.1:8000"
    runtime_agent_url: str = "http://127.0.0.1:8001"
    runtime_mcp_url: str = "http://127.0.0.1:8002"

    # Model Context Protocol access (ADR 0030). Tokens for the MCP server carry their own
    # audience, so an API session token is never accepted there, and the MCP server reaches the
    # control plane only by exchanging the user's token with its own client credentials.
    mcp_audience: str = "verideploy-mcp"
    mcp_token_ttl_seconds: int = 300
    mcp_client_id: str = "verideploy-mcp-server"
    mcp_client_secret: str = DEFAULT_MCP_CLIENT_SECRET
    # Two-step sign-in (ADR 0033). The challenge token only proves the password step.
    mfa_encryption_key: str = DEFAULT_MFA_ENCRYPTION_KEY
    mfa_challenge_audience: str = "verideploy-mfa"
    mfa_challenge_ttl_seconds: int = 300
    mfa_issuer_name: str = "VeriDeploy"
    # "required" makes the MCP server refuse every unauthenticated request; "off" keeps the
    # local demonstration's public snapshot tools open while live-data tools still need a token.
    mcp_auth: str = "off"
    control_plane_url: str = "http://127.0.0.1:8000"
    mcp_public_url: str = "http://127.0.0.1:8002"

    def monitoring_host_allowed(self, host: str) -> bool:
        """Match exact hosts, or DNS suffixes written with a leading dot."""
        host = host.lower().rstrip(".")
        for entry in (item.strip().lower() for item in self.monitoring_allowed_hosts.split(",")):
            if entry and (host == entry or (entry.startswith(".") and host.endswith(entry))):
                return True
        return False

    def bootstrap_password(self) -> str | None:
        """Return the seed password, or None when no platform admin should be seeded.

        Development falls back to a documented default so a fresh checkout can sign in. Any
        other environment must supply its own password, and the public default is refused.
        """
        if self.environment == "development":
            return self.bootstrap_admin_password or DEFAULT_BOOTSTRAP_PASSWORD
        if self.bootstrap_admin_password in (None, "", DEFAULT_BOOTSTRAP_PASSWORD):
            return None
        return self.bootstrap_admin_password

    def assert_safe_for_environment(self) -> None:
        """Refuse to serve password sign-in outside development with the public secret.

        Anyone who knows the default secret can mint a token for any tenant and role, which
        would make every stored password irrelevant.
        """
        if self.environment != "development" and self.oidc_hs256_secret == DEFAULT_HS256_SECRET:
            raise RuntimeError(
                "VERIDEPLOY_OIDC_HS256_SECRET must be changed when "
                "VERIDEPLOY_ENVIRONMENT is not 'development'"
            )
        if (
            self.environment != "development"
            and self.mcp_client_secret == DEFAULT_MCP_CLIENT_SECRET
        ):
            raise RuntimeError(
                "VERIDEPLOY_MCP_CLIENT_SECRET must be changed when "
                "VERIDEPLOY_ENVIRONMENT is not 'development'"
            )
        if (
            self.environment != "development"
            and self.mfa_encryption_key == DEFAULT_MFA_ENCRYPTION_KEY
        ):
            raise RuntimeError(
                "VERIDEPLOY_MFA_ENCRYPTION_KEY must be changed when "
                "VERIDEPLOY_ENVIRONMENT is not 'development'"
            )


@lru_cache
def get_settings() -> Settings:
    return Settings()
