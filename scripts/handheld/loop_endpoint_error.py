#!/usr/bin/env python3
"""End-point error of a closed-loop handheld run (no ground truth needed).

The walk starts and ends at the same marked spot, so the distance between
the first and last estimated positions is the accumulated drift.

    python3 loop_endpoint_error.py --est est.tum --out results/handheld/loop1
"""
import argparse
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--est", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--title", default="Handheld closed loop")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    d = np.loadtxt(a.est)
    t, p = d[:, 0], d[:, 1:4]
    steps = np.linalg.norm(np.diff(p, axis=0), axis=1)
    length = float(steps.sum())
    err_vec = p[-1] - p[0]
    err = float(np.linalg.norm(err_vec))
    res = {
        "poses": int(len(p)), "duration_s": float(t[-1] - t[0]),
        "path_length_m": length,
        "end_point_error_m": err,
        "end_point_error_xyz_m": err_vec.tolist(),
        "end_point_error_horizontal_m": float(np.linalg.norm(err_vec[:2])),
        "end_point_error_vertical_m": float(abs(err_vec[2])),
        "drift_percent_of_length": 100.0 * err / length if length > 0 else None,
        "max_step_m": float(steps.max()),
    }
    with open(os.path.join(a.out, "endpoint.json"), "w") as f:
        json.dump(res, f, indent=2)

    fig, axs = plt.subplots(1, 2, figsize=(10, 4.5), gridspec_kw={"width_ratios": [1.3, 1]})
    axs[0].plot(p[:, 0], p[:, 1], lw=1.2, color="tab:blue")
    axs[0].plot(*p[0, :2], "go", ms=8, label="start")
    axs[0].plot(*p[-1, :2], "rx", ms=10, mew=2, label="end")
    axs[0].set_xlabel("x [m]"); axs[0].set_ylabel("y [m]"); axs[0].axis("equal")
    axs[0].grid(alpha=0.3); axs[0].legend()
    axs[0].set_title(f"{a.title}: end-point error {err:.2f} m "
                     f"({res['drift_percent_of_length']:.1f}% of {length:.1f} m)")
    axs[1].plot(t - t[0], p[:, 2], color="tab:purple")
    axs[1].set_xlabel("time [s]"); axs[1].set_ylabel("z [m]"); axs[1].grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(a.out, "loop_trajectory.png"), dpi=200)
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
