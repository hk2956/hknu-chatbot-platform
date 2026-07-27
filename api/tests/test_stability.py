import unittest
from unittest.mock import AsyncMock

from pydantic import ValidationError
from pydantic_ai.messages import ModelRequest, ToolReturnPart

from app.ai.message_pipeline import MAX_TOOL_RETURN_CHARS, truncate_tool_return_parts
from app.db import pool as pool_module
from app.domains.auth.schemas import RegisterRequest
from app.domains.notice.service import _accept_clear_results


class AuthSchemaTests(unittest.TestCase):
    def test_public_registration_cannot_request_admin_role(self) -> None:
        with self.assertRaises(ValidationError):
            RegisterRequest(
                user_id="attacker",
                password="password",
                name="attacker",
                department="external",
                role="admin",
            )


class MessagePipelineTests(unittest.TestCase):
    def test_tool_return_is_truncated_without_losing_call_metadata(self) -> None:
        message = ModelRequest(
            parts=[
                ToolReturnPart(
                    tool_name="search_hknu_notice",
                    tool_call_id="call-1",
                    content="x" * (MAX_TOOL_RETURN_CHARS + 1000),
                )
            ]
        )

        result = truncate_tool_return_parts([message])
        part = result[0].parts[0]

        self.assertLess(len(part.content), MAX_TOOL_RETURN_CHARS + 100)
        self.assertEqual(part.tool_name, "search_hknu_notice")
        self.assertEqual(part.tool_call_id, "call-1")


class DatabasePoolTests(unittest.IsolatedAsyncioTestCase):
    async def test_close_pool_closes_and_clears_global_pool(self) -> None:
        fake_pool = AsyncMock()
        original_pool = pool_module._pool
        pool_module._pool = fake_pool
        try:
            await pool_module.close_pool()
            fake_pool.close.assert_awaited_once()
            self.assertIsNone(pool_module._pool)
        finally:
            pool_module._pool = original_pool


class NoticeResultEvaluationTests(unittest.TestCase):
    def test_clear_retrieval_result_is_accepted_without_auxiliary_llm(self) -> None:
        result = _accept_clear_results(
            [
                {"article_id": "notice-1", "score": 0.55},
                {"article_id": "notice-2", "score": 0.48},
            ]
        )

        self.assertIsNotNone(result)
        self.assertEqual(result.decision, "accept")
        self.assertEqual(result.selected_ids, ["notice-1", "notice-2"])

    def test_weak_retrieval_result_still_requires_evaluation(self) -> None:
        result = _accept_clear_results(
            [{"article_id": "notice-1", "score": 0.39}]
        )

        self.assertIsNone(result)


if __name__ == "__main__":
    unittest.main()
