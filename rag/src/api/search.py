from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel, Field

from src.search import search

router = APIRouter()


class SearchRequest(BaseModel):
    query: str
    k: int = Field(5, ge=1, le=20)


@router.post("/search")
async def search_endpoint(request: SearchRequest):
    return await search(request.query, request.k)
