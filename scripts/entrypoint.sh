#!/bin/sh
# Apply database migrations, then start the given command (uvicorn by default).
set -e

echo "Running database migrations..."
alembic upgrade head

exec "$@"
