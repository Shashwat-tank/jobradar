from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration, read from environment variables (or a .env file)."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./jobradar.db"
    cors_origins: str = "http://localhost:3000"
    # Optional: free Adzuna API keys (https://developer.adzuna.com) unlock Canadian
    # job posts with salaries. Without them the pipeline uses keyless sources only.
    adzuna_app_id: str | None = None
    adzuna_app_key: str | None = None
    adzuna_pages: int = 5
    adzuna_queries: str = "software developer,data analyst,data scientist,machine learning,devops,cloud engineer"

    @property
    def sqlalchemy_url(self) -> str:
        # Tolerate values pasted with surrounding quotes or spaces (common when copying from a .env file).
        url = self.database_url.strip().strip('"').strip("'").strip()
        # Neon/Render hand out postgres:// URLs; SQLAlchemy wants the psycopg dialect.
        if url.startswith("postgres://"):
            url = "postgresql+psycopg://" + url[len("postgres://") :]
        elif url.startswith("postgresql://"):
            url = "postgresql+psycopg://" + url[len("postgresql://") :]
        return url


@lru_cache
def get_settings() -> Settings:
    return Settings()
