#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONPATH="$PWD/studio:$PWD/v72:$PWD/ui73:$PWD"
for suite in check views_test test42 test50 test51 test52 test53 test531 test54 test541 test542 test70 test71 final_test test72; do
    python "v72/$suite.py"
done
python ui73/checks.py
