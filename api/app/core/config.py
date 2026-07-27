from functools import lru_cache

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    database_url:str
    secret_key:str

    app_env: str = "local"

    access_token_expire_hours: int = 24

    chat_window_size: int = 5
    tool_window_size: int = 5

    rag_url: str = "http://localhost:8100"
    rag_timeout:float = 10.0
    notice_rag_llm_timeout: float = 5.0

    model_provider: str = "ollama"
    use_openrouter: bool = False
    model_name: str = "gemma4:26b"
    proxy_server_url: str = "http://localhost:11434/v1"
    openrouter_base_url: str = Field(
        default="https://openrouter.ai/api/v1",
        validation_alias=AliasChoices("OPENROUTER_BASE_URL", "OPEN_ROUTER_BASE_URL"),
    )
    openrouter_api_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices("OPENROUTER_API_KEY", "OPEN_ROUTER_API_KEY"),
    )
    openrouter_site_url: str | None = Field(
        default=None,
        validation_alias=AliasChoices("OPENROUTER_SITE_URL", "OPEN_ROUTER_SITE_URL"),
    )
    openrouter_app_name: str = Field(
        default="HKNU AI Chatbot",
        validation_alias=AliasChoices("OPENROUTER_APP_NAME", "OPEN_ROUTER_APP_NAME"),
    )
    model_enable_thinking: bool = False




    model_config = SettingsConfigDict(
        env_file = ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings: return Settings()
