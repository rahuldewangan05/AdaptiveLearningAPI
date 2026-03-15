from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Application
    app_name: str = "AdaptiveLearningAPI"
    app_env: str = "development"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"
    secret_key: str = "change-me"

    # Database
    database_url: str = "postgresql+asyncpg://adaptive:adaptive_pass@localhost:5432/adaptive_learning"
    database_pool_size: int = 20
    database_max_overflow: int = 10

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # Celery
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"

    # LLM - Primary (Anthropic)
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-4-20250514"
    anthropic_fallback_model: str = "claude-haiku-4-20250414"

    # LLM Settings
    llm_timeout_seconds: int = 15
    llm_max_retries: int = 2

    # Quiz Settings
    quiz_default_question_count: int = 10
    pre_assessment_count: int = 3
    personalization_update_interval: int = 3

    # Embedding (local numerical vectors — no external API needed)
    embedding_dimensions: int = 64

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"


settings = Settings()
