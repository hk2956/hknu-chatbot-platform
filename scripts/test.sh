#!/usr/bin/env sh
set -eu

docker compose run --rm --no-deps api \
  python -m unittest discover -s tests -v

docker compose run --rm --no-deps rag \
  python -m unittest discover -s tests -v
