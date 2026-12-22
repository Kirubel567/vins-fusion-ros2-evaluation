#!/usr/bin/env python3
"""ATE / RPE evaluation of one estimated trajectory against ground truth.

Uses evo (github.com/MichaelGrupp/evo) as a library so that every number in
the report comes from one script with fixed settings:

* association: nearest timestamp, max 10 ms difference
* ATE: translation part after SE(3) Umeyama alignment (rigid, no scale,
  the equivalent of Horn's method used in the VINS-Fusion paper). A Sim(3)
  ATE is also given for reference, with the recovered scale.
* RPE: translation [m] and rotation [deg] over fixed travelled distances of
  1, 2, 10, 20, 30, 40 m (the distances of Fig. 4 in the VINS-Fusion paper).

    python3 evaluate.py --gt gt.tum --est est.tum --out results/dir --label "VINS-Fusion mono+IMU"
"""
import argparse
import copy
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from evo.core import metrics, sync
from evo.tools import file_interface

RPE_DELTAS_M = [1, 2, 10, 20, 30, 40]


def stats(metric):
    s = metric.get_all_statistics()
    return {k: float(v) for k, v in s.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gt", required=True)
    ap.add_argument("--est", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--label", default="estimate")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    ref_full = file_interface.read_tum_trajectory_file(a.gt)
    est_full = file_interface.read_tum_trajectory_file(a.est)
    ref, est = sync.associate_trajectories(ref_full, est_full, max_diff=0.01)

    # ---- ATE, SE(3) alignment -------------------------------------------
    est_se3 = copy.deepcopy(est)
    R, t, _ = est_se3.align(ref, correct_scale=False)
    ape = metrics.APE(metrics.PoseRelation.translation_part)
    ape.process_data((ref, est_se3))
    ape_rot = metrics.APE(metrics.PoseRelation.rotation_angle_deg)
    ape_rot.process_data((ref, est_se3))

    # ---- ATE, Sim(3) alignment (reference only) ---------------------------
    est_sim3 = copy.deepcopy(est)
    _, _, scale = est_sim3.align(ref, correct_scale=True)
    ape_sim3 = metrics.APE(metrics.PoseRelation.translation_part)
    ape_sim3.process_data((ref, est_sim3))

    # ---- RPE over fixed distances ---------------------------------------
    rpe = {}
    for d in RPE_DELTAS_M:
        entry = {}
        for name, rel in [("trans_m", metrics.PoseRelation.translation_part),
                          ("rot_deg", metrics.PoseRelation.rotation_angle_deg)]:
            m = metrics.RPE(rel, delta=d, delta_unit=metrics.Unit.meters,
                            rel_delta_tol=0.1, all_pairs=True)
            try:
                m.process_data((ref, est))
                entry[name] = stats(m)
                entry[name + "_values"] = m.error.tolist()
            except Exception as e:  # too few pairs for long deltas
                entry[name] = {"error": str(e)}
        rpe[str(d)] = entry

    # ---- VINS-Mono protocol (Sect. IX-A of the VINS-Mono paper) ------------
    # "throw the first 100 outputs, use the following 150 outputs to align with
    # the ground truth, and compare the remaining outputs". VINS-Mono outputs at
    # 10 Hz, so this is done by time: skip 10 s, align on the next 15 s.
    tm = est.timestamps - est.timestamps[0]
    win = np.where((tm >= 10.0) & (tm < 25.0))[0]
    rest = np.where(tm >= 25.0)[0]
    e_w, r_w = copy.deepcopy(est), copy.deepcopy(ref)
    e_w.reduce_to_ids(win); r_w.reduce_to_ids(win)
    Rm, tm_, _ = e_w.align(r_w, correct_scale=False)
    Tm = np.eye(4); Tm[:3, :3] = Rm; Tm[:3, 3] = tm_
    est_vm = copy.deepcopy(est); est_vm.transform(Tm)
    err_vm = np.linalg.norm(est_vm.positions_xyz - ref.positions_xyz, axis=1)
    dist = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(ref.positions_xyz, axis=0), axis=1))])
    vm = {"align_window_s": [10.0, 25.0],
          "trans_err_after_window_m": {"mean": float(err_vm[rest].mean()),
                                       "max": float(err_vm[rest].max()),
                                       "final": float(err_vm[-1])},
          "distance_m": dist[::10].tolist(), "trans_err_m": err_vm[::10].tolist()}

    t_est = est_full.timestamps
    t_ref = ref_full.timestamps
    res = {
        "label": a.label,
        "gt_file": a.gt, "est_file": a.est,
        "gt_path_length_m": float(ref_full.path_length),
        "gt_duration_s": float(t_ref[-1] - t_ref[0]),
        "est_poses": int(est_full.num_poses),
        "est_first_stamp": float(t_est[0]),
        "est_last_stamp": float(t_est[-1]),
        "est_start_delay_s": float(t_est[0] - t_ref[0]),
        "est_rate_hz": float((est_full.num_poses - 1) / (t_est[-1] - t_est[0])),
        "matched_poses": int(est.num_poses),
        "matched_path_length_m": float(ref.path_length),
        "ate_se3_trans_m": stats(ape),
        "ate_se3_rot_deg": stats(ape_rot),
        "ate_sim3_trans_m": stats(ape_sim3),
        "sim3_scale": float(scale),
        "rpe": {k: {kk: vv for kk, vv in v.items() if not kk.endswith("_values")}
                for k, v in rpe.items()},
        "end_point_drift_m": float(np.linalg.norm(
            est_se3.positions_xyz[-1] - ref.positions_xyz[-1])),
        "vins_mono_protocol": vm,
    }
    lat_file = a.est + ".latency"
    if os.path.exists(lat_file) and os.path.getsize(lat_file) > 0:
        lat = np.loadtxt(lat_file, ndmin=2)[:, 1]
        res["output_latency_s"] = {"median": float(np.median(lat)),
                                   "p95": float(np.percentile(lat, 95)),
                                   "max": float(lat.max())}
    with open(os.path.join(a.out, "metrics.json"), "w") as f:
        json.dump(res, f, indent=2)
    np.savez(os.path.join(a.out, "errors.npz"),
             t=est_se3.timestamps, ate=ape.error,
             **{f"rpe_trans_{k}": np.array(v.get("trans_m_values", []))
                for k, v in rpe.items()},
             **{f"rpe_rot_{k}": np.array(v.get("rot_deg_values", []))
                for k, v in rpe.items()})
    file_interface.write_tum_trajectory_file(os.path.join(a.out, "est_aligned_se3.tum"), est_se3)

    # ---- plots -----------------------------------------------------------
    gt_pos = ref_full.positions_xyz
    ep = est_se3.positions_xyz
    fig, ax = plt.subplots(figsize=(6.5, 5.5))
    ax.plot(gt_pos[:, 0], gt_pos[:, 1], color="0.35", lw=1.6, label="ground truth")
    sc = ax.scatter(ep[:, 0], ep[:, 1], c=ape.error, s=4, cmap="viridis",
                    label=f"{a.label} (SE(3)-aligned)")
    fig.colorbar(sc, ax=ax, label="ATE [m]")
    ax.plot(gt_pos[0, 0], gt_pos[0, 1], "ks", ms=6, label="GT start")
    ax.set_xlabel("x [m]"); ax.set_ylabel("y [m]"); ax.axis("equal")
    ax.set_title(f"Top view, ATE RMSE = {res['ate_se3_trans_m']['rmse']:.3f} m")
    ax.legend(loc="best", fontsize=8); ax.grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(os.path.join(a.out, "traj_xy.png"), dpi=200); plt.close(fig)

    fig, axs = plt.subplots(4, 1, figsize=(7, 7.5), sharex=True)
    t0 = ref.timestamps[0]
    for i, n in enumerate("xyz"):
        axs[i].plot(ref.timestamps - t0, ref.positions_xyz[:, i], color="0.35", label="ground truth")
        axs[i].plot(est_se3.timestamps - t0, ep[:, i], color="tab:blue", lw=1, label=a.label)
        axs[i].set_ylabel(f"{n} [m]"); axs[i].grid(alpha=0.3)
    axs[0].legend(fontsize=8, loc="best")
    axs[3].plot(est_se3.timestamps - t0, ape.error, color="tab:red", lw=1)
    axs[3].set_ylabel("ATE [m]"); axs[3].set_xlabel("time since first matched pose [s]")
    axs[3].grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(os.path.join(a.out, "traj_xyz_ate.png"), dpi=200); plt.close(fig)

    ok = [d for d in RPE_DELTAS_M if d >= 2 and rpe[str(d)].get("trans_m_values")]
    fig, axs = plt.subplots(1, 2, figsize=(9, 3.6))
    axs[0].boxplot([rpe[str(d)]["trans_m_values"] for d in ok], tick_labels=[str(d) for d in ok],
                   showfliers=False)
    axs[0].set_xlabel("distance [m]"); axs[0].set_ylabel("translation error [m]")
    axs[1].boxplot([rpe[str(d)]["rot_deg_values"] for d in ok], tick_labels=[str(d) for d in ok],
                   showfliers=False)
    axs[1].set_xlabel("distance [m]"); axs[1].set_ylabel("rotation error [deg]")
    for x in axs:
        x.grid(alpha=0.3)
    fig.suptitle(f"Relative pose error, {a.label}")
    fig.tight_layout(); fig.savefig(os.path.join(a.out, "rpe_vs_distance.png"), dpi=200); plt.close(fig)

    print(json.dumps({"ate_rmse_m": res["ate_se3_trans_m"]["rmse"],
                      "rpe_1m_trans_rmse_m": res["rpe"]["1"].get("trans_m", {}).get("rmse"),
                      "poses": res["est_poses"], "matched": res["matched_poses"]}, indent=1))


if __name__ == "__main__":
    main()
