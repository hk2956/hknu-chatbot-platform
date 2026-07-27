from __future__ import annotations

import asyncio

from src.database import close, init_db


async def main() -> None:
    await init_db()
    await close()


if __name__ == "__main__":
    asyncio.run(main())
