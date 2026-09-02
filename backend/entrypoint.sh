#!/bin/bash
set -e

echo "Waiting for PostgreSQL ($POSTGRES_HOST:$POSTGRES_PORT)..."
while ! nc -z "$POSTGRES_HOST" "$POSTGRES_PORT"; do
  sleep 0.5
done
echo "PostgreSQL is reachable."

echo "Waiting for Redis ($REDIS_HOST:$REDIS_PORT)..."
while ! nc -z "$REDIS_HOST" "$REDIS_PORT"; do
  sleep 0.5
done
echo "Redis is reachable."

# Run DB migrations only if starting the main backend API
if [ "$1" = "uvicorn" ]; then
    echo "Running database schema migrations..."
    alembic upgrade head || python -c "from app.core.database import Base, engine; import asyncio; asyncio.run(engine.run_sync(Base.metadata.create_all))"
    echo "Database ready."
fi

exec "$@"
