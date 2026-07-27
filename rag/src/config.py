from __future__ import annotations

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = Field(
        "postgresql://hknu:hknu1234@localhost:5432/hknu",
        alias="DATABASE_URL",
    )
    data_dir: Path = Field(Path("data"), alias="RAG_DATA_DIR")
    embedding_url: str = Field("http://localhost:8081/v1", alias="EMBEDDING_URL")
    embedding_model: str = Field("gemma-embedding-model", alias="EMBEDDING_MODEL")
    embedding_dimension: int = Field(768, alias="EMBEDDING_DIMENSION")
    legacy_chroma_enabled: bool = Field(False, alias="LEGACY_CHROMA_ENABLED")
    crawl_days: int = Field(30, alias="CRAWL_DAYS")
    crawl_pages: int = Field(3, alias="CRAWL_PAGES")
    crawl_page_size: int = Field(10, alias="CRAWL_PAGE_SIZE")
    crawl_timeout: float = Field(30.0, alias="CRAWL_TIMEOUT")
    crawl_user_agent: str = Field(
        "Mozilla/5.0 (compatible; HKNUNoticeRAG/0.1)",
        alias="CRAWL_USER_AGENT",
    )
    app_host: str = Field("0.0.0.0", alias="RAG_HOST")
    app_port: int = Field(8100, alias="RAG_PORT")

    @property
    def attachment_dir(self) -> Path:
        return self.data_dir / "attachments"

    @property
    def artifact_dir(self) -> Path:
        return self.data_dir / "artifacts"


settings = Settings()
