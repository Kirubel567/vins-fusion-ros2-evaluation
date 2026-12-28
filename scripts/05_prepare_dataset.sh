#!/usr/bin/env bash
# ROS 1 bag -> ROS 2 bag, ground truth -> gt.tum
set -euo pipefail
SEQ=${SEQ:-MH_05_difficult}
DATA=${DATA:-$HOME/datasets/euroc}
HERE="$(cd "$(dirname "$0")" && pwd)"
export PATH="$HOME/.local/bin:$PATH"

cd "$DATA/$SEQ"
if [ ! -d "${SEQ}_ros2" ]; then
  rosbags-convert --src "$SEQ.bag" --dst "${SEQ}_ros2" \
    --include-topic /cam0/image_raw /cam1/image_raw /imu0
fi

if [ ! -f gt.tum ]; then
  [ -f asl/mav0/state_groundtruth_estimate0/data.csv ] || \
    unzip -o -q "$SEQ.zip" "mav0/state_groundtruth_estimate0/data.csv" -d asl
  python3 "$HERE/euroc_gt_to_tum.py" asl/mav0/state_groundtruth_estimate0/data.csv gt.tum
fi
ls -la "$DATA/$SEQ"
