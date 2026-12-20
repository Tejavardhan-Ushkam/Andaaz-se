#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONPATH="$PWD/studio:$PWD/v72:$PWD/ui73:$PWD"
: "${ANDAAZ_BUCKET:?Set ANDAAZ_BUCKET first}"
cd studio
exec python -m uvicorn cook73:app --host 127.0.0.1 --port 8010 --workers 1
