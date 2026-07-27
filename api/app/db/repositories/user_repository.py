from asyncpg import Record
from app.db.pool import get_pool

async def get_user_by_id(user_id: str) -> Record | None:
    pool = await get_pool()

    async with pool.acquire() as conn:
        return await conn.fetchrow(
            """
            SELECT user_id, password_hash, name, department, role, created_at
            FROM users
            WHERE user_id = $1
            """,
            user_id,
        )

async def create_user(
    user_id: str,
    password_hash: str,
    name: str,
    department: str,
    role: str = "student"
)-> bool:
    pool = await get_pool()
    async with pool.acquire() as conn:
        result = await conn.execute(
            """
            INSERT INTO users (user_id, password_hash, name, department, role)
            VALUES ($1, $2, $3, $4, $5)
            ON CONFLICT (user_id) DO NOTHING
            """,
            user_id,
            password_hash,
            name,
            department,
            role,
        )

    return result == "INSERT 0 1"
