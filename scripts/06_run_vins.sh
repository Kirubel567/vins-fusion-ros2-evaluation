#!/usr/bin/env bash
# Runs vins_fusion_ros2 on one EuRoC sequence and records the trajectory.
#
# Environment variables (defaults in brackets):
#   SEQ    [MH_05_difficult]   EuRoC sequence
#   MODE   [mono_imu]          selects config/euroc/euroc_<MODE>_config.yaml (only mono_imu is included)
#   RATE   [1.0]               ros2 bag play rate
#   RVIZ   [0]                 1 = open RViz with config/rviz/vins_mono_imu.rviz
#   RUN    [run1]              output sub-folder name
#   RVIZ_HOLD [0]              seconds to keep RViz open after the bag ends
#   CONFIG, BAG, OUT           override config file, bag folder, output folder
# Output: results/<SEQ>/<MODE>/<RUN>/{est.tum, vins.log, vins_time.txt, ...}
set -eo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
WS=${WS:-$HOME/vins_ws}
PREFIX=${PREFIX:-$HOME/opt/vins_deps}
DATA=${DATA:-$HOME/datasets/euroc}
SEQ=${SEQ:-MH_05_difficult}
MODE=${MODE:-mono_imu}
RATE=${RATE:-1.0}
RVIZ=${RVIZ:-0}
RUN=${RUN:-run1}
CONFIG=${CONFIG:-$REPO/config/euroc/euroc_${MODE}_config.yaml}
BAG=${BAG:-$DATA/$SEQ/${SEQ}_ros2}
OUT=${OUT:-$REPO/results/$SEQ/$MODE/$RUN}
mkdir -p "$OUT"

source /opt/ros/humble/setup.bash
source "$WS/install/setup.bash"
export LD_LIBRARY_PATH="$PREFIX/lib:${LD_LIBRARY_PATH:-}"
export RCUTILS_COLORIZED_OUTPUT=0

NODE="$WS/install/vins_fusion_ros2/lib/vins_fusion_ros2/vins_fusion_ros2_node"
echo "[run] seq=$SEQ mode=$MODE rate=$RATE config=$CONFIG -> $OUT"
{
  echo "date: $(date -Iseconds)"; echo "seq: $SEQ"; echo "mode: $MODE"
  echo "rate: $RATE"; echo "config: $CONFIG"; echo "rviz: $RVIZ"
  echo "vins_fusion_ros2 commit: $(git -C "$WS/src/vins_fusion_ros2" rev-parse HEAD)"
} > "$OUT/run_info.txt"

/usr/bin/time -v -o "$OUT/vins_time.txt" "$NODE" --ros-args \
  -p config_file:="$CONFIG" -p use_sim_time:=true > "$OUT/vins.log" 2>&1 &
VINS_PID=$!
python3 "$REPO/scripts/record_odometry_tum.py" --topic /odometry --out "$OUT/est.tum" \
  --ros-args -p use_sim_time:=true > "$OUT/recorder.log" 2>&1 &
REC_PID=$!
if [ "$RVIZ" = "1" ]; then
  nice -n 10 rviz2 -d "$REPO/config/rviz/vins_mono_imu.rviz" > "$OUT/rviz.log" 2>&1 &
  RVIZ_PID=$!
fi
sleep 5

# play only the topics this mode uses (halves disk reads for mono+IMU)
case "$MODE" in
  mono_imu) TOPICS="/cam0/image_raw /imu0" ;;
  stereo)   TOPICS="/cam0/image_raw /cam1/image_raw" ;;
  *)        TOPICS="${TOPICS:-/cam0/image_raw /cam1/image_raw /imu0}" ;;
esac
echo "topics: $TOPICS" >> "$OUT/run_info.txt"

START=$(date +%s.%N)
ros2 bag play "$BAG" --rate "$RATE" --clock --topics $TOPICS > "$OUT/bag.log" 2>&1
END=$(date +%s.%N)
echo "bag_play_wall_s: $(awk -v a="$START" -v b="$END" 'BEGIN{printf "%.1f", b-a}')" >> "$OUT/run_info.txt"

# let the estimator drain its queue: stop once est.tum has not grown for 3 s
prev=-1
for _ in $(seq 1 60); do
  cur=$(wc -l < "$OUT/est.tum" 2>/dev/null || echo 0)
  [ "$cur" = "$prev" ] && break
  prev=$cur; sleep 3
done

kill -INT $REC_PID 2>/dev/null || true
# /usr/bin/time ignores SIGINT, so signal the node (its child) directly
pkill -INT -P $VINS_PID 2>/dev/null || true
[ -n "${RVIZ_PID:-}" ] && { sleep "${RVIZ_HOLD:-0}"; kill -INT $RVIZ_PID 2>/dev/null || true; }
# give every process 10 s to exit cleanly, then force it
for pid in $REC_PID $VINS_PID ${RVIZ_PID:-}; do
  for _ in $(seq 1 20); do kill -0 "$pid" 2>/dev/null || break; sleep 0.5; done
  if kill -0 "$pid" 2>/dev/null; then
    echo "[run] pid $pid did not exit, killing" >&2
    pkill -KILL -P "$pid" 2>/dev/null || true; kill -KILL "$pid" 2>/dev/null || true
  fi
  wait "$pid" 2>/dev/null || true
done
echo "[run] poses written: $(wc -l < "$OUT/est.tum")"
tail -1 "$OUT/recorder.log"
