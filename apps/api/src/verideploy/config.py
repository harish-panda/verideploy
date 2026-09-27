from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_HS256_SECRET = "local-development-secret-change-me"
# Development-only default for the seeded platform admin. Never used outside development.
DEFAULT_BOOTSTRAP_PASSWORD = "VeriDeploy@Admin2026"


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


@lru_cache
def get_settings() -> Settings:
    return Settings()
