from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    env: str = "dev"
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/rayza"
    jwt_secret: str = "dev-only-change-me-0123456789abcdef"
    jwt_ttl_minutes: int = 60 * 12
    cors_origins: str = "http://localhost:3000"
    demo_today: str | None = None  # freeze "today" for demos/screenshots (YYYY-MM-DD)

    # LLM
    llm_provider: str = "local"  # local | gemini
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-2.5-flash"
    gemini_embed_model: str = "gemini-embedding-001"
    embed_dim: int = 768

    # Agent limits
    agent_max_steps: int = 8
    agent_run_token_cap: int = 60_000
    agent_daily_usd_cap: float = 1.00
    price_in_per_mtok: float = 0.30
    price_out_per_mtok: float = 2.50

    def validate_for_prod(self) -> None:
        if self.env == "prod" and self.jwt_secret.startswith("dev-only"):
            raise RuntimeError("JWT_SECRET must be set in production")
        if self.env == "prod" and self.llm_provider == "gemini" and not self.gemini_api_key:
            raise RuntimeError("GEMINI_API_KEY is required when LLM_PROVIDER=gemini")


@lru_cache
def get_settings() -> Settings:
    return Settings()
