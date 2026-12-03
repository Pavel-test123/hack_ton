#!/bin/sh
set -e

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

alembic upgrade head

cd "$ROOT/src"
exec python -m main
