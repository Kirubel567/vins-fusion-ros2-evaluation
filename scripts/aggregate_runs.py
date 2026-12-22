#!/usr/bin/env python3
"""Collect metrics.json of all runs of one configuration into a summary.

    python3 aggregate_runs.py results/MH_05_difficult/mono_imu
Writes summary.json and summary.md in that folder.
"""
import glob
import json
import os
import re
import sys

import numpy as np


def parse_time_v(path):
    """CPU time and memory from `/usr/bin/time -v` output."""
    out = {}
    if not os.path.exists(path):
        return out
    txt = open(path).read()
    for key, pat in [("user_s", r"User time \(seconds\): ([\d.]+)"),
                     ("sys_s", r"System time \(seconds\): ([\d.]+)"),
                     ("cpu_percent", r"Percent of CPU this job got: (\d+)%"),
                     ("max_rss_kb", r"Maximum resident set size \(kbytes\): (\d+)"),
                     ("wall", r"Elapsed \(wall clock\) time .*: ([\d:.]+)")]:
        m = re.search(pat, txt)
        if m:
            out[key] = m.group(1) if key == "wall" else float(m.group(1))
    return out


def main(folder):
    runs = sorted(glob.glob(os.path.join(folder, "run*", "metrics.json")))
    if not runs:
        sys.exit(f"no runs in {folder}")
    rows = []
    for p in runs:
        d = os.path.dirname(p)
        m = json.load(open(p))
        t = parse_time_v(os.path.join(d, "vins_time.txt"))
        info = dict(l.split(": ", 1) for l in open(os.path.join(d, "run_info.txt")).read().splitlines()
                    if ": " in l) if os.path.exists(os.path.join(d, "run_info.txt")) else {}
        rows.append({
            "run": os.path.basename(d),
            "ate_rmse": m["ate_se3_trans_m"]["rmse"],
            "ate_mean": m["ate_se3_trans_m"]["mean"],
            "ate_max": m["ate_se3_trans_m"]["max"],
            "ate_sim3_rmse": m["ate_sim3_trans_m"]["rmse"],
            "sim3_scale": m["sim3_scale"],
            "ate_rot_rmse_deg": m["ate_se3_rot_deg"]["rmse"],
            "rpe1_trans_rmse": m["rpe"]["1"]["trans_m"].get("rmse"),
            "rpe1_rot_rmse": m["rpe"]["1"]["rot_deg"].get("rmse"),
            "rpe10_trans_mean": m["rpe"]["10"]["trans_m"].get("mean"),
            "rpe40_trans_mean": m["rpe"]["40"]["trans_m"].get("mean"),
            "vm_err_mean": m.get("vins_mono_protocol", {}).get("trans_err_after_window_m", {}).get("mean"),
            "vm_err_max": m.get("vins_mono_protocol", {}).get("trans_err_after_window_m", {}).get("max"),
            "vm_err_final": m.get("vins_mono_protocol", {}).get("trans_err_after_window_m", {}).get("final"),
            "lat_median_s": m.get("output_latency_s", {}).get("median"),
            "lat_p95_s": m.get("output_latency_s", {}).get("p95"),
            "start_delay_s": m["est_start_delay_s"],
            "poses": m["est_poses"],
            "rate_hz": m["est_rate_hz"],
            "matched_len_m": m["matched_path_length_m"],
            "gt_len_m": m["gt_path_length_m"],
            "cpu_s": (t.get("user_s", 0) + t.get("sys_s", 0)) or None,
            "cpu_percent": t.get("cpu_percent"),
            "max_rss_mb": t["max_rss_kb"] / 1024 if "max_rss_kb" in t else None,
            "bag_wall_s": float(info["bag_play_wall_s"]) if "bag_play_wall_s" in info else None,
        })
    keys = [k for k in rows[0] if k != "run"]
    agg = {}
    for k in keys:
        v = np.array([r[k] for r in rows if r[k] is not None], dtype=float)
        if len(v):
            agg[k] = {"mean": float(v.mean()), "std": float(v.std(ddof=1)) if len(v) > 1 else 0.0,
                      "min": float(v.min()), "max": float(v.max())}
    json.dump({"runs": rows, "aggregate": agg}, open(os.path.join(folder, "summary.json"), "w"),
              indent=2)
    with open(os.path.join(folder, "summary.md"), "w") as f:
        f.write("| run | ATE RMSE [m] | ATE max [m] | RPE 1 m trans RMSE [m] | RPE 1 m rot RMSE [deg] "
                "| poses | CPU [%] | max RSS [MB] |\n|---|---|---|---|---|---|---|---|\n")
        for r in rows:
            f.write(f"| {r['run']} | {r['ate_rmse']:.3f} | {r['ate_max']:.3f} | "
                    f"{r['rpe1_trans_rmse']:.3f} | {r['rpe1_rot_rmse']:.3f} | {r['poses']} | "
                    f"{r['cpu_percent'] or float('nan'):.0f} | {r['max_rss_mb'] or float('nan'):.0f} |\n")
        a = agg
        f.write(f"| mean ± std | {a['ate_rmse']['mean']:.3f} ± {a['ate_rmse']['std']:.3f} | "
                f"{a['ate_max']['mean']:.3f} | {a['rpe1_trans_rmse']['mean']:.3f} ± "
                f"{a['rpe1_trans_rmse']['std']:.3f} | {a['rpe1_rot_rmse']['mean']:.3f} | | | |\n")
    print(open(os.path.join(folder, "summary.md")).read())


if __name__ == "__main__":
    main(sys.argv[1])
