#!/bin/bash
# Start de CTSA-API op poort 8001 (aanpasbaar met CTSA_PORT in .env).
# Eerst: zet OPENAI_API_KEY in .env (zie .env.example).
set -e
cd "$(dirname "$0")"
if [ -f .env ]; then
  set -a
  . ./.env
  set +a
fi
if [ -d .venv ]; then
  . .venv/bin/activate
fi
exec uvicorn app:app --host 0.0.0.0 --port "${CTSA_PORT:-8001}"
