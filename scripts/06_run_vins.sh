#!/usr/bin/env bash
# Run VINS on a ROS 2 bag (EuRoC or a phone walk) and record the trajectory.
# RATE, RUN, RVIZ=1, RVIZ_HOLD (s) and CONFIG/BAG/OUT can be set; defaults below.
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
RVIZ_CONFIG=${RVIZ_CONFIG:-$REPO/config/rviz/vins_mono_imu.rviz}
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
  nice -n 10 rviz2 -d "$RVIZ_CONFIG" > "$OUT/rviz.log" 2>&1 &
  RVIZ_PID=$!
fi
sleep 5

TOPICS="/cam0/image_raw /imu0"
echo "topics: $TOPICS" >> "$OUT/run_info.txt"

START=$(date +%s.%N)
ros2 bag play "$BAG" --rate "$RATE" --clock --topics $TOPICS > "$OUT/bag.log" 2>&1
END=$(date +%s.%N)
echo "bag_play_wall_s: $(awk -v a="$START" -v b="$END" 'BEGIN{printf "%.1f", b-a}')" >> "$OUT/run_info.txt"

# wait until est.tum stops growing
prev=-1
for _ in $(seq 1 60); do
  cur=$(wc -l < "$OUT/est.tum" 2>/dev/null || echo 0)
  [ "$cur" = "$prev" ] && break
  prev=$cur; sleep 3
done

kill -INT $REC_PID 2>/dev/null || true
# /usr/bin/time ignores SIGINT, so signal its child
pkill -INT -P $VINS_PID 2>/dev/null || true
[ -n "${RVIZ_PID:-}" ] && { sleep "${RVIZ_HOLD:-0}"; kill -INT $RVIZ_PID 2>/dev/null || true; }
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
