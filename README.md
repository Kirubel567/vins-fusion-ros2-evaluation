# VINS-Fusion vs VINS-Mono: odometry method selection (combination 23)

Robotics assignment: two visual-inertial odometry papers, and a replication of one of them
in ROS 2 on a public benchmark.

| | |
|---|---|
| Papers | [9] VINS-Fusion (Qin et al., arXiv 2019) and [10] VINS-Mono (Qin et al., T-RO 2018) |
| Replicated | **VINS-Fusion, mono + IMU**, ROS 2 port `yangfuyuan/vins_fusion_ros2` @ `0cdd022` |
| Sequence | **EuRoC MH_05_difficult**: reported by both papers (VINS-Fusion Table I, VINS-Mono Figs. 13-14) |
| Bonus | Part 5, handheld phone camera experiment ([handheld/README.md](handheld/README.md)) |
| Report | [report/report.pdf](report/report.pdf) |

## Repository layout

```
config/euroc/        estimator configs used (copied unchanged from the package)
config/rviz/         RViz layout: tracking image, point cloud, VINS path, ground-truth path
config/handheld/     phone mono+IMU config (Part 5)
scripts/             numbered setup / run / evaluation scripts (see below)
scripts/handheld/    camera calibration, phone video+IMU -> ROS 2 bag, loop end-point error
results/MH_05_difficult/mono_imu/runN/   est.tum, logs, metrics.json, plots for every run
results/MH_05_difficult/mono_imu/summary.{md,json}   mean ± std over runs
report/              report source (template.html + build_report.py) and report.pdf
media/               screen recording and RViz screenshots
handheld/            Part 5 procedure; results go to results/handheld/
```

## Reproduce the run

Tested on Ubuntu 22.04 (WSL 2 on Windows 10) with ROS 2 Humble already installed
(`ros-humble-desktop`), on an Intel i7-6500U with 3 GB RAM given to WSL. Run everything from the
repository root inside Ubuntu.

```bash
# 0. Python tools for the current user: evo 1.31.0, rosbags 0.10.9, numpy 1.24.4
bash scripts/00_install_python_tools.sh
export PATH=$HOME/.local/bin:$PATH

# 1. Sources at the exact commit used (into ~/vins_ws/src)
bash scripts/01_clone_sources.sh

# 2. Dependencies: glog 0.6.0 + Ceres 2.1.0 into ~/opt/vins_deps (no root needed, ~40 min on 2 cores)
#    With sudo you can instead run: sudo apt install libgoogle-glog-dev libceres-dev
bash scripts/03_build_deps.sh

# 3. Build the ROS 2 package
bash scripts/04_build_ws.sh

# 4. Data: only MH_05_difficult is pulled out of the 12.7 GB machine_hall.zip
#    (HTTP range requests; ~2.5 GB download) into ~/datasets/euroc/MH_05_difficult
python3 scripts/02_get_euroc.py --seq MH_05_difficult
bash scripts/05_prepare_dataset.sh          # ROS 1 bag -> ROS 2 bag, ground truth -> gt.tum

# 5. Run (5 repetitions, VINS is multi-threaded and not deterministic)
for i in 1 2 3 4 5; do RUN=run$i bash scripts/06_run_vins.sh; done
RVIZ=1 RUN=rviz bash scripts/06_run_vins.sh  # same, with RViz open (used for the video)

# 6. Evaluate: ATE (SE(3)-aligned) and RPE (1-40 m) per run, then mean ± std
bash scripts/07_evaluate_all.sh
cat results/MH_05_difficult/mono_imu/summary.md

# 7. Show estimate and aligned ground truth together in RViz
python3 scripts/publish_aligned_paths.py --gt results/MH_05_difficult/gt.tum \
    --est results/MH_05_difficult/mono_imu/run1/est.tum &
rviz2 -d config/rviz/vins_mono_imu.rviz
```

Run-time settings:

* The estimator config is the package's `euroc_mono_imu_config.yaml`, unchanged.
* The bag is played at the rate given by `RATE` (default 1.0) with `--clock`.
* The node runs with `use_sim_time:=true`.
* `scripts/record_odometry_tum.py` stores every `/odometry` message as a TUM line, because the
  port creates `vio.csv` but never writes to it.

## Evaluation protocol

`scripts/evaluate.py` uses evo as a library:

* Association: nearest timestamp, at most 10 ms apart.
* ATE: RMSE of the translation error after SE(3) Umeyama (Horn) alignment, with no scale. This is
  the protocol of VINS-Fusion's Table I. A Sim(3) value is also stored for reference.
* RPE: translation and rotation errors over 1, 2, 10, 20, 30 and 40 m of travelled distance
  (Fig. 4 of the VINS-Fusion paper uses 2-40 m).
* Ground truth: `state_groundtruth_estimate0` (IMU/body frame), converted to TUM format by
  `scripts/euroc_gt_to_tum.py`.

## Rebuild the report

```bash
python3 report/build_report.py         # fills report/template.html from results/ -> report/report.html
# PDF: print report.html with headless Edge or Chrome (Windows), or any browser: "Save as PDF"
```

## Papers

PDFs are not committed (copyright). arXiv versions:
[VINS-Fusion, 1901.03638](https://arxiv.org/abs/1901.03638) ·
[VINS-Mono, 1708.03852](https://arxiv.org/abs/1708.03852)
