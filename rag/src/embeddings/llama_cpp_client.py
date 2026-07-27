from __future__ import annotations

import asyncio
import logging

import httpx

from src.config import settings

logger = logging.getLogger(__name__)
_MAX_ATTEMPTS = 3
_RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}
_client: httpx.AsyncClient | None = None


class EmbeddingDimensionError(ValueError):
    pass


class EmbeddingResponseError(ValueError):
    pass


def _get_client() -> httpx.AsyncClient:
    global _client
    if _client is None:
        _client = httpx.AsyncClient(
            timeout=httpx.Timeout(60),
            limits=httpx.Limits(max_connections=10, max_keepalive_connections=5),
        )
    return _client


async def close_embedding_client() -> None:
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None


async def create_embedding(text: str) -> list[float]:
    client = _get_client()
    for attempt in range(_MAX_ATTEMPTS):
        try:
            response = await client.post(
                f"{settings.embedding_url.rstrip('/')}/embeddings",
                json={"model": settings.embedding_model, "input": text},
            )
            response.raise_for_status()
            payload = response.json()
            break
        except httpx.HTTPStatusError as exc:
            if (
                exc.response.status_code not in _RETRYABLE_STATUS_CODES
                or attempt + 1 == _MAX_ATTEMPTS
            ):
                raise
            logger.warning(
                "embedding request retry status=%s attempt=%s",
                exc.response.status_code,
                attempt + 1,
            )
        except httpx.TransportError:
            if attempt + 1 == _MAX_ATTEMPTS:
                raise
            logger.warning(
                "embedding transport retry attempt=%s",
                attempt + 1,
                exc_info=True,
            )
        await asyncio.sleep(0.5 * (2**attempt))

    try:
        embedding = payload["data"][0]["embedding"]
    except (KeyError, IndexError, TypeError) as exc:
        raise EmbeddingResponseError("invalid embedding response payload") from exc

    if not isinstance(embedding, list):
        raise EmbeddingResponseError("embedding response is not a list")
    if len(embedding) != settings.embedding_dimension:
        raise EmbeddingDimensionError(
            f"embedding dimension {len(embedding)} != DB dimension {settings.embedding_dimension}"
        )
    return [float(v) for v in embedding]
