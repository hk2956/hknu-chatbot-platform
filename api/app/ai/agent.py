from pydantic_ai import Agent
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider
from pydantic_ai.providers.ollama import OllamaProvider
from pydantic_ai.settings import ModelSettings
import httpx

from app.core.config import get_settings
from app.ai.schemas import AgentDeps


def _ollama_settings() -> ModelSettings | None:
    settings = get_settings()

    if settings.model_enable_thinking:
        return None

    return ModelSettings(
        extra_body={
            "chat_template_kwargs": {
                "enable_thinking": False,
            }
        }
    )


def _openrouter_provider() -> OpenAIProvider:
    settings = get_settings()

    if not settings.openrouter_api_key:
        raise RuntimeError(
            "MODEL_PROVIDER=openrouter requires OPENROUTER_API_KEY "
            "or OPEN_ROUTER_API_KEY."
        )

    headers = {}

    if settings.openrouter_site_url:
        headers["HTTP-Referer"] = settings.openrouter_site_url

    if settings.openrouter_app_name:
        headers["X-Title"] = settings.openrouter_app_name

    http_client = httpx.AsyncClient(headers=headers) if headers else None

    return OpenAIProvider(
        base_url=settings.openrouter_base_url,
        api_key=settings.openrouter_api_key,
        http_client=http_client,
    )


def _get_model() -> OpenAIChatModel:
    settings = get_settings()
    provider_name = settings.model_provider.strip().lower()

    if settings.use_openrouter or provider_name == "openrouter":
        return OpenAIChatModel(
            model_name=settings.model_name,
            provider=_openrouter_provider(),
        )

    if provider_name in {"ollama", "local"}:
        return OpenAIChatModel(
            model_name=settings.model_name,
            provider=OllamaProvider(base_url=settings.proxy_server_url),
            settings=_ollama_settings(),
        )

    return OpenAIChatModel(
        model_name=settings.model_name,
        provider=OpenAIProvider(
            base_url=settings.proxy_server_url,
            api_key=settings.openrouter_api_key,
        ),
    )


hankyung_agent = Agent(
    _get_model(),
    deps_type=AgentDeps
)
