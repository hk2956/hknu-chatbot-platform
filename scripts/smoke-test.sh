#!/usr/bin/env sh
set -eu

api_url="${API_URL:-http://localhost:${API_PORT:-8000}}"
rag_url="${RAG_URL:-http://localhost:${RAG_PORT:-8100}}"

wait_for_health() {
  name="$1"
  url="$2"
  attempts=60

  while [ "$attempts" -gt 0 ]; do
    if curl -fsS "$url/health" >/dev/null 2>&1; then
      printf '%s health: ok\n' "$name"
      return 0
    fi
    attempts=$((attempts - 1))
    sleep 2
  done

  printf '%s health: failed (%s/health)\n' "$name" "$url" >&2
  return 1
}

wait_for_health "API" "$api_url"
wait_for_health "RAG" "$rag_url"

notice_count="$(curl -fsS "$rag_url/admin/stats" \
  | sed -n 's/^{"notices":\([0-9][0-9]*\).*/\1/p')"

if [ -z "$notice_count" ] || [ "$notice_count" -lt 1 ]; then
  printf 'RAG seed: failed (notice count=%s)\n' "${notice_count:-unknown}" >&2
  exit 1
fi

curl -fsS -X POST "$rag_url/search" \
  -H "content-type: application/json" \
  --data '{"query":"등록금 납부","k":3}' \
  | grep -q '"hits":\[[{]'

printf 'RAG seed/search: ok (%s notices)\n' "$notice_count"
printf 'Smoke test passed.\n'
