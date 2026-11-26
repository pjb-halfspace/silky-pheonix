#!/usr/bin/env bash
# Start the API (port 8000) and the React dev server together. Ctrl+C stops both.
set -euo pipefail
cd "$(dirname "$0")"

uv run uvicorn api:app --reload --port 8000 &
API_PID=$!
trap 'kill $API_PID 2>/dev/null' EXIT

cd web
[ -d node_modules ] || npm install
npm run dev
