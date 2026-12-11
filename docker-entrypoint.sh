#!/bin/sh
set -eu

python -m app.retrieval
exec uvicorn app.api:app --host 0.0.0.0 --port 8000 --no-access-log
