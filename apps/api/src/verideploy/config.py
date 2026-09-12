from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="VERIDEPLOY_", env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./.local/data/verideploy.db"
    environment: str = "development"
    log_level: str = "INFO"
    oidc_issuer: str = "https://local.verideploy.test"
    oidc_audience: str = "verideploy-api"
    oidc_hs256_secret: str = "local-development-secret-change-me"


@lru_cache
def get_settings() -> Settings:
    return Settings()
