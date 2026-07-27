from asyncpg import Record

from app.db.pool import get_pool


async def upsert_kiosk_profile(
    user_id: str,
    building_id: int | None = None,
    building_name: str | None = None,
    bg_image_url: str | None = None,
    is_active: bool = True,
) -> dict:
    pool = await get_pool()

    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            INSERT INTO kiosk_profiles (
                user_id,
                building_id,
                building_name,
                bg_image_url,
                is_active,
                updated_at
            )
            VALUES ($1, $2, $3, $4, $5, NOW())
            ON CONFLICT (user_id) DO UPDATE
            SET building_id = $2,
                building_name = $3,
                bg_image_url = $4,
                is_active = $5,
                updated_at = NOW()
            RETURNING user_id, building_id, building_name, bg_image_url, is_active
            """,
            user_id,
            building_id,
            building_name,
            bg_image_url,
            is_active,
        )

    return dict(row)


async def get_kiosk_profile(user_id: str) -> dict | None:
    pool = await get_pool()

    async with pool.acquire() as conn:
        row: Record | None = await conn.fetchrow(
            """
            SELECT user_id, building_id, building_name, bg_image_url, is_active
            FROM kiosk_profiles
            WHERE user_id = $1
            """,
            user_id,
        )

    return dict(row) if row else None


async def list_kiosk_profiles() -> list[dict]:
    pool = await get_pool()

    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT
                kp.user_id,
                u.name,
                u.department,
                u.role,
                kp.building_id,
                kp.building_name,
                kp.bg_image_url,
                kp.is_active
            FROM kiosk_profiles kp
            JOIN users u ON u.user_id = kp.user_id
            ORDER BY kp.user_id
            """
        )

    return [dict(row) for row in rows]
