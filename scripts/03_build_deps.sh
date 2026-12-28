#!/usr/bin/env bash
# glog 0.6.0 and Ceres 2.1.0 into ~/opt/vins_deps. The port wants Ceres 2.1, apt on 22.04 has 2.0.
# About 40 min on 2 cores; more than 2 jobs ran WSL (3 GB) out of memory.
set -euo pipefail

PREFIX=${PREFIX:-$HOME/opt/vins_deps}
JOBS=${JOBS:-2}
SRC=${SRC:-$HOME/opt/src}
mkdir -p "$PREFIX" "$SRC"

fetch () {  # url dir
  [ -d "$SRC/$2" ] || { curl -sSL "$1" | tar -xz -C "$SRC"; }
}

fetch https://github.com/google/glog/archive/refs/tags/v0.6.0.tar.gz glog-0.6.0
cmake -S "$SRC/glog-0.6.0" -B "$SRC/glog-0.6.0/build" \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$PREFIX" \
  -DWITH_GFLAGS=OFF -DWITH_GTEST=OFF -DWITH_UNWIND=OFF -DBUILD_TESTING=OFF \
  -DBUILD_SHARED_LIBS=ON
cmake --build "$SRC/glog-0.6.0/build" -j"$JOBS"
cmake --install "$SRC/glog-0.6.0/build"

fetch http://ceres-solver.org/ceres-solver-2.1.0.tar.gz ceres-solver-2.1.0
cmake -S "$SRC/ceres-solver-2.1.0" -B "$SRC/ceres-solver-2.1.0/build" \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$PREFIX" \
  -DCMAKE_PREFIX_PATH="$PREFIX" \
  -DBUILD_TESTING=OFF -DBUILD_EXAMPLES=OFF -DBUILD_BENCHMARKS=OFF \
  -DBUILD_SHARED_LIBS=ON -DGFLAGS=OFF -DSUITESPARSE=OFF -DCXSPARSE=OFF \
  -DLAPACK=OFF -DEIGENSPARSE=ON
cmake --build "$SRC/ceres-solver-2.1.0/build" -j"$JOBS"
cmake --install "$SRC/ceres-solver-2.1.0/build"

echo "Installed glog + Ceres into $PREFIX"
echo "Before building the workspace run:  export CMAKE_PREFIX_PATH=$PREFIX:\$CMAKE_PREFIX_PATH"
echo "and at run time:                     export LD_LIBRARY_PATH=$PREFIX/lib:\$LD_LIBRARY_PATH"
