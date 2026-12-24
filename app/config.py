from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):

    # PostgreSQL
    database_url: str

    # Embedding configuration
    embedding_provider: str = "gemini"
    embedding_model: str = "gemini-embedding-001"
    embedding_dimension: int = 768

    # News providers
    tavily_api_key: str | None = None
    serpapi_key: str | None = None

    # LLM providers
    groq_api_key: str | None = None
    gemini_api_key: str

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()