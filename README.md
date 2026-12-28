# VINS-Fusion vs VINS-Mono: choosing an odometry method (combination 23)

Robotics assignment on odometry method selection. Papers: VINS-Fusion (paper 9, Qin et al., arXiv
2019) and VINS-Mono (paper 10, Qin et al., T-RO 2018). We replicated **VINS-Fusion in mono + IMU
mode** with the ROS 2 port `yangfuyuan/vins_fusion_ros2` (commit `0cdd022`) on **EuRoC
MH_05_difficult**. The bonus is Part 5, a handheld phone experiment: see
[handheld/README.md](handheld/README.md).

Report: [report/report.pdf](report/report.pdf). Screen recording of the RViz run:
[media/rviz_mh05_mono_imu_run.mp4](media/rviz_mh05_mono_imu_run.mp4).

## What is where

```
config/euroc/        estimator configs, unchanged from the package
config/handheld/     phone mono+IMU config and our phone calibration (Part 5)
config/rviz/         RViz layouts for the EuRoC run and the phone walks
scripts/             setup, run and evaluation scripts, numbered in the order below
scripts/handheld/    camera calibration, phone video+IMU -> ROS 2 bag, loop end-point error
results/MH_05_difficult/mono_imu/run1..run5/   trajectory, logs, metrics.json and plots per run
results/MH_05_difficult/mono_imu/summary.md    mean ± std over the 5 runs
results/MH_05_difficult/mono_imu/rviz/         the run in the video (not in the statistics)
results/MH_05_difficult/mono_imu_rate1.0/      the two full-speed runs that diverged
results/handheld/                              Part 5: walk 1, walk 2 and the walk 2 run in the video
results/handheld_pipeline_test/                Part 5 pipeline tested on EuRoC data
media/               screen recordings: EuRoC MH_05 and phone walk 2
handheld/            Part 5 instructions and the checkerboard we printed
```

## Reproducing our run

Ubuntu 22.04 in WSL 2, ROS 2 Humble (`ros-humble-desktop`), Intel i7-6500U, 3 GB of RAM for WSL.
Run from the repository root.

```bash
bash scripts/00_install_python_tools.sh     # evo 1.31.0, rosbags 0.10.9, numpy 1.24.4
export PATH=$HOME/.local/bin:$PATH
bash scripts/01_clone_sources.sh            # the port at 0cdd022, into ~/vins_ws/src
bash scripts/03_build_deps.sh               # glog 0.6.0 + Ceres 2.1.0 into ~/opt/vins_deps (~40 min)
bash scripts/04_build_ws.sh                 # colcon build

python3 scripts/02_get_euroc.py --seq MH_05_difficult   # ~2.5 GB of the 12.7 GB zip
bash scripts/05_prepare_dataset.sh          # ROS 2 bag and gt.tum

for i in 1 2 3 4 5; do RATE=0.5 RUN=run$i bash scripts/06_run_vins.sh; done
bash scripts/07_evaluate_all.sh             # ATE/RPE per run, then the mean ± std table
cat results/MH_05_difficult/mono_imu/summary.md
```

Notes:

* The estimator config is the package's `euroc_mono_imu_config.yaml`, unchanged.
* All runs in the report play the bag at 0.5×. At 1.0× the laptop fell behind, dropped IMU data
  and diverged (`results/MH_05_difficult/mono_imu_rate1.0/`).
* The port creates `vio.csv` but never writes to it, so `scripts/record_odometry_tum.py` saves
  `/odometry` as a TUM file.

## How we evaluate

`scripts/evaluate.py` uses evo as a library. Poses are matched to ground truth by timestamp (at
most 10 ms apart). ATE is the RMSE after SE(3) alignment without scale, as in VINS-Fusion's Table I;
RPE is computed over 1-40 m of travelled distance, as in its Fig. 4. The ground truth is EuRoC's
`state_groundtruth_estimate0`, converted by `scripts/euroc_gt_to_tum.py`.

## Papers

The PDFs are not in the repository (copyright). The arXiv versions are
[VINS-Fusion, 1901.03638](https://arxiv.org/abs/1901.03638) and
[VINS-Mono, 1708.03852](https://arxiv.org/abs/1708.03852).
