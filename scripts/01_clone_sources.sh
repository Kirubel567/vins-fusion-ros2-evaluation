#!/usr/bin/env bash
# VINS-Fusion ROS 2 port at the commit we used.
set -euo pipefail
WS=${WS:-$HOME/vins_ws}
mkdir -p "$WS/src"
cd "$WS/src"
clone_at () {  # url dir commit
  [ -d "$2" ] || git clone "$1" "$2"
  git -C "$2" fetch -q origin && git -C "$2" checkout -q "$3"
  echo "$2 @ $(git -C "$2" rev-parse HEAD)"
}
clone_at https://github.com/yangfuyuan/vins_fusion_ros2 vins_fusion_ros2 0cdd0224b210ec40fdd951eca8a1973c18a7dc26
