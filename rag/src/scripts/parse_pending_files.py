from __future__ import annotations

import argparse
import asyncio

from src.crawler_orchestrator import run_extract_type
from src.database import close


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "file_type",
        choices=[
            "pdf",
            "hwp",
            "hwpx",
            "doc",
            "docx",
            "ppt",
            "pptx",
            "xls",
            "xlsx",
            "zip",
            "txt",
            "csv",
            "html",
            "xml",
            "json",
            "image",
        ],
    )
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    print(await run_extract_type(args.file_type, args.force))
    await close()


if __name__ == "__main__":
    asyncio.run(main())
