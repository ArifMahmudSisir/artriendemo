#!/bin/sh
set -e
alembic upgrade head
python -m app.seed
if [ "$#" -gt 0 ]; then
  exec "$@"
fi
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
