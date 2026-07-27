import asyncio
import unittest
from unittest.mock import AsyncMock, patch

from src.jobs.runner import JobRunner
from src.search.hybrid_search import _build_context
from src.storage.local_storage import DownloadValidationError, _validate_download


class DownloadValidationTests(unittest.TestCase):
    def test_accepts_document_payload(self) -> None:
        _validate_download(b"%PDF-1.7 valid", "application/pdf", "notice.pdf")

    def test_rejects_empty_and_html_payloads(self) -> None:
        invalid_payloads = (
            (b"", "application/pdf"),
            (b"<html>upstream error</html>", "text/html"),
            (b"<br>download error", "application/octet-stream"),
        )

        for payload, content_type in invalid_payloads:
            with (
                self.subTest(content_type=content_type),
                self.assertRaises(DownloadValidationError),
            ):
                _validate_download(payload, content_type, "notice.pdf")


class JobRunnerTests(unittest.IsolatedAsyncioTestCase):
    async def test_concurrent_start_accepts_only_one_job(self) -> None:
        gate = asyncio.Event()
        runner = JobRunner(snapshot_interval=60)

        async def handler(ctx):
            await gate.wait()
            return {"ok": True}

        with (
            patch(
                "src.jobs.runner.job_repo.start_job",
                new_callable=AsyncMock,
            ),
            patch(
                "src.jobs.runner.job_repo.snapshot_job",
                new_callable=AsyncMock,
            ),
            patch(
                "src.jobs.runner.job_repo.finish_job",
                new_callable=AsyncMock,
            ),
        ):
            first, second = await asyncio.gather(
                runner.start("first", handler),
                runner.start("second", handler),
            )
            accepted = [result for result in (first, second) if result["ok"]]
            rejected = [result for result in (first, second) if not result["ok"]]

            self.assertEqual(len(accepted), 1)
            self.assertEqual(len(rejected), 1)
            self.assertEqual(rejected[0]["message"], "job already running")

            gate.set()
            task = runner._task
            self.assertIsNotNone(task)
            await task


class SearchContextTests(unittest.TestCase):
    def test_context_combines_multiple_chunks_from_same_notice(self) -> None:
        hits = [
            {
                "title": "등록금 분할납부 안내",
                "date": "2026-07-27",
                "matched_file": None,
                "_content": "제목 청크",
                "_contents": [
                    "제목 청크",
                    "신청기간은 8월 3일부터 8월 6일까지입니다.",
                    "1차 기한 미납 시 대상에서 제외됩니다.",
                ],
            }
        ]

        context = _build_context(hits)

        self.assertIn("신청기간은 8월 3일부터 8월 6일까지", context)
        self.assertIn("1차 기한 미납 시 대상에서 제외", context)


if __name__ == "__main__":
    unittest.main()
