#!/usr/bin/env bash
# Linux / macOS 宿主机直接启动（不使用 Docker 时）
set -e
cd "$(dirname "$0")/.."
PY=./venv/bin/python
[ -x "$PY" ] || PY=python
"$PY" scripts/check_deploy.py
export TCM_WEB_HOST="${TCM_WEB_HOST:-127.0.0.1}"
export TCM_WEB_PORT="${TCM_WEB_PORT:-7860}"
exec "$PY" scripts/web_demo.py
