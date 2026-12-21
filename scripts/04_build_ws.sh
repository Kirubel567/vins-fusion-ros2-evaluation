#!/usr/bin/env bash
# Builds the vins_fusion_ros2 package against the user-prefix glog/Ceres.
set -eo pipefail
WS=${WS:-$HOME/vins_ws}
PREFIX=${PREFIX:-$HOME/opt/vins_deps}
JOBS=${JOBS:-2}

source /opt/ros/humble/setup.bash
export CMAKE_PREFIX_PATH="$PREFIX:${CMAKE_PREFIX_PATH:-}"
export LD_LIBRARY_PATH="$PREFIX/lib:${LD_LIBRARY_PATH:-}"

cd "$WS"
MAKEFLAGS="-j$JOBS" colcon build --packages-select vins_fusion_ros2 \
  --parallel-workers 1 \
  --cmake-args -DCMAKE_BUILD_TYPE=Release -DCMAKE_PREFIX_PATH="$PREFIX"
