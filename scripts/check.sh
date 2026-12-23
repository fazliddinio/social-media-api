#!/bin/sh
# Every check for this project, on your own machine. After `make setup` it also runs before each push.
set -eu
cd "$(dirname "$0")/.."

uv sync --locked --quiet
uv run ruff check --quiet .
uv run ruff format --check --quiet .
echo "Lint passed."

# The concurrency tests need Postgres. If it is installed, use a throwaway server that is reachable
# only through a private folder and is removed afterwards. Without it, the rest runs on SQLite.
if [ -z "${DATABASE_URL:-}" ] && command -v initdb >/dev/null && command -v pg_ctl >/dev/null; then
    dir=$(mktemp -d /tmp/check-pg.XXXXXX)
    trap 'pg_ctl -D "$dir/data" stop -m immediate >/dev/null 2>&1 || true; rm -rf "$dir"' EXIT
    initdb -D "$dir/data" -A trust >/dev/null
    pg_ctl -D "$dir/data" -l "$dir/log" -w -o "-k $dir -c listen_addresses= -c fsync=off" start >/dev/null
    export DATABASE_URL="postgres:///$dir/postgres"
fi

uv run pytest -q --cov --cov-fail-under=95 --cov-report=
echo "All checks passed."
