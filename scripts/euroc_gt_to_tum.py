#!/usr/bin/env python3
"""EuRoC ground truth (data.csv) to TUM. It is in the IMU frame, same as /odometry."""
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
