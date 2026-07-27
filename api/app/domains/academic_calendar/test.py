import asyncio

from app.domains.academic_calendar.service import sync_current_academic_calendar


async def main():
    result = await sync_current_academic_calendar()
    print(result)


if __name__ == "__main__":
    asyncio.run(main())