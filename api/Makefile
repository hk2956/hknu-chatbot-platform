.PHONY: sync dev run lint typecheck test compose-up compose-down compose-logs

sync:
	uv sync

dev:
	uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

run:
	uv run uvicorn app.main:app --host 0.0.0.0 --port 8000

lint:
	uv run ruff check .

typecheck:
	uv run mypy app

test:
	uv run pytest

compose-up:
	docker compose up --build

compose-down:
	docker compose down

compose-logs:
	docker compose logs -f api
