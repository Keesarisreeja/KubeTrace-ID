#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export PYTHONPATH="$ROOT/src${PYTHONPATH:+:$PYTHONPATH}"
python -m kubetrace_id.cli replay "$ROOT/data/fixtures/single_trial" --config "$ROOT/configs/default.yaml"
python -m kubetrace_id.cli replay "$ROOT/data/fixtures/ambiguous_trial" --config "$ROOT/configs/default.yaml"
python -m kubetrace_id.cli replay "$ROOT/data/fixtures/misleading_time_trial" --config "$ROOT/configs/default.yaml"
echo 'Synthetic demo complete. Fixture outputs are software-verification results only.'
