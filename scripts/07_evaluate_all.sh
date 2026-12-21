#!/usr/bin/env bash
# Evaluates every run of one configuration and writes the summary table.
#   SEQ [MH_05_difficult]  MODE [mono_imu]
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
DATA=${DATA:-$HOME/datasets/euroc}
SEQ=${SEQ:-MH_05_difficult}
MODE=${MODE:-mono_imu}
GT="$DATA/$SEQ/gt.tum"
DIR="$REPO/results/$SEQ/$MODE"
export MPLBACKEND=Agg

cp "$GT" "$REPO/results/$SEQ/gt.tum"     # keep the ground truth used, for reproducibility
for run in "$DIR"/run*/; do
  [ -s "$run/est.tum" ] || { echo "skip $run (no est.tum)"; continue; }
  echo "== $run"
  python3 "$REPO/scripts/evaluate.py" --gt "$GT" --est "$run/est.tum" --out "$run" \
    --label "VINS-Fusion ${MODE/_/+}"
done
python3 "$REPO/scripts/aggregate_runs.py" "$DIR"
