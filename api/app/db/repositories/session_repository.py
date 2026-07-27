from pydantic_ai.messages import ModelMessagesTypeAdapter
from app.ai.message_pipeline import merge_new_messages
from app.db.pool import get_pool
from pydantic_ai.messages import ModelResponse, TextPart


async def load_session(user_id: str) -> list:
    pool = await get_pool()

    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            SELECT messages
            FROM sessions
            WHERE user_id = $1
            """,
            user_id,
        )

    if(not row or not row["messages"]):
        return []

    return ModelMessagesTypeAdapter.validate_json(row["messages"])


async def save_session(user_id: str, new_messages: list) -> None:
    pool = await get_pool()

    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            SELECT messages
            FROM sessions
            WHERE user_id = $1
            """,
            user_id
        )

        if(row and row["messages"]):
            existing = ModelMessagesTypeAdapter.validate_json(row["messages"])
        else:
            existing = []

        merged = merge_new_messages(existing, new_messages)

        _assert_valid_text_parts(merged)

        json_str = ModelMessagesTypeAdapter.dump_json(merged).decode()

        await conn.execute(
            """
            INSERT INTO sessions (user_id, messages, updated_at)
            VALUES ($1, $2, NOW())
            ON CONFLICT (user_id) DO UPDATE
            SET messages = $2, updated_at = NOW()
            """,
            user_id,
            json_str
        )


async def clear_session(user_id: str) -> None:
    pool = await get_pool()

    async with pool.acquire() as conn:
        await conn.execute(
            """
            DELETE FROM sessions
            WHERE user_id = $1
            """,
            user_id
        )

def _assert_valid_text_parts(messages: list) -> None:
    for message in messages:
        if isinstance(message, ModelResponse):
            for part in message.parts:
                if isinstance(part, TextPart) and not isinstance(part.content, str):
                    raise TypeError(
                        f"Invalid TextPart.content before save: "
                        f"{type(part.content)} / {part.content!r}"
                    )