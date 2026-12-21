#!/usr/bin/env bash
# Converts the ROS 1 EuRoC bag to a ROS 2 bag and extracts the ground truth.
set -euo pipefail
SEQ=${SEQ:-MH_05_difficult}
DATA=${DATA:-$HOME/datasets/euroc}
HERE="$(cd "$(dirname "$0")" && pwd)"
export PATH="$HOME/.local/bin:$PATH"

cd "$DATA/$SEQ"
# 1) ROS 1 .bag -> ROS 2 bag folder (sqlite3). Only the topics VINS needs.
if [ ! -d "${SEQ}_ros2" ]; then
  rosbags-convert --src "$SEQ.bag" --dst "${SEQ}_ros2" \
    --include-topic /cam0/image_raw /cam1/image_raw /imu0
fi

# 2) Ground truth (already extracted by 02_get_euroc.py) -> TUM file.
if [ ! -f gt.tum ]; then
  [ -f asl/mav0/state_groundtruth_estimate0/data.csv ] || \
    unzip -o -q "$SEQ.zip" "mav0/state_groundtruth_estimate0/data.csv" -d asl
  python3 "$HERE/euroc_gt_to_tum.py" asl/mav0/state_groundtruth_estimate0/data.csv gt.tum
fi
ls -la "$DATA/$SEQ"
