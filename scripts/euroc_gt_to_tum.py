#!/usr/bin/env python3
"""Convert EuRoC state_groundtruth_estimate0/data.csv to TUM format.

EuRoC columns: timestamp[ns], p_RS_R_x, y, z [m], q_RS_w, x, y, z, v..., b...
TUM columns:   timestamp[s] tx ty tz qx qy qz qw
The ground truth is the pose of the IMU (body) frame, which is also the
frame VINS-Fusion reports on /odometry, so no extrinsic is applied.
"""
import csv
import sys


def main(src, dst):
    n = 0
    with open(src) as f, open(dst, "w") as out:
        for row in csv.reader(f):
            if not row or row[0].startswith("#"):
                continue
            t = int(row[0]) * 1e-9
            px, py, pz, qw, qx, qy, qz = map(float, row[1:8])
            out.write(f"{t:.9f} {px} {py} {pz} {qx} {qy} {qz} {qw}\n")
            n += 1
    print(f"wrote {n} poses to {dst}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: euroc_gt_to_tum.py data.csv out.tum")
    main(sys.argv[1], sys.argv[2])
