#!/usr/bin/env bash
# Builds glog 0.6.0 and Ceres Solver 2.1.0 into a user prefix (no root needed).
#
# Why build them ourselves: the port's README asks for Ceres 2.1.0, but
# Ubuntu 22.04's apt only has Ceres 2.0.0 (libceres-dev), and our setup ran
# without root anyway. We have not tested the port against apt's Ceres 2.0.
#
# Takes about 40 min on a 2-core i7-6500U with JOBS=2; more jobs ran the
# 3 GB WSL VM out of memory.
set -euo pipefail

PREFIX=${PREFIX:-$HOME/opt/vins_deps}
JOBS=${JOBS:-2}          # keep low: each Ceres TU needs ~1 GB RAM
SRC=${SRC:-$HOME/opt/src}
mkdir -p "$PREFIX" "$SRC"

fetch () {  # url dir
  [ -d "$SRC/$2" ] || { curl -sSL "$1" | tar -xz -C "$SRC"; }
}

# ---- glog 0.6.0 (no gflags dependency) -----------------------------------
fetch https://github.com/google/glog/archive/refs/tags/v0.6.0.tar.gz glog-0.6.0
cmake -S "$SRC/glog-0.6.0" -B "$SRC/glog-0.6.0/build" \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$PREFIX" \
  -DWITH_GFLAGS=OFF -DWITH_GTEST=OFF -DWITH_UNWIND=OFF -DBUILD_TESTING=OFF \
  -DBUILD_SHARED_LIBS=ON
cmake --build "$SRC/glog-0.6.0/build" -j"$JOBS"
cmake --install "$SRC/glog-0.6.0/build"

# ---- Ceres Solver 2.1.0 ---------------------------------------------------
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
