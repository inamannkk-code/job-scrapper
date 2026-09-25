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

if [ "$1" = "uvicorn" ]; then
    echo "Running database schema migrations..."
    alembic upgrade head || python -c "from app.core.database import Base, engine; import asyncio; async def init(): async with engine.begin() as c: await c.run_sync(Base.metadata.create_all); asyncio.run(init())" || true
    echo "Database ready."
fi

exec "$@"
