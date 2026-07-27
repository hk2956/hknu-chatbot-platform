import asyncio

from app.domains.map.service import sync_map_data_from_json


async def main():
    result = await sync_map_data_from_json()
    print(result)


if __name__ == "__main__":
    asyncio.run(main())