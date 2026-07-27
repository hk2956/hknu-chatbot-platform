from __future__ import annotations

import asyncio

from src.crawler_orchestrator import run_embed_type
from src.database import close


async def main() -> None:
    print(await run_embed_type(file_type=None))
    await close()


if __name__ == "__main__":
    asyncio.run(main())
