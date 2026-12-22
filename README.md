# VINS-Fusion vs VINS-Mono: choosing an odometry method (combination 23)

This is our robotics assignment on odometry method selection. We read two visual-inertial odometry
papers, VINS-Fusion (paper 9: Qin et al., arXiv 2019) and VINS-Mono (paper 10: Qin et al., T-RO
2018), and replicated one of them in ROS 2 on a public benchmark.

What we ran: **VINS-Fusion in mono + IMU mode**, using the ROS 2 port
`yangfuyuan/vins_fusion_ros2` at commit `0cdd022`, on **EuRoC MH_05_difficult**. Both papers
report results on that sequence (VINS-Fusion Table I, VINS-Mono Figs. 13-14). The bonus part we
did is Part 5, the handheld phone experiment; see [handheld/README.md](handheld/README.md).

The report is [report/report.pdf](report/report.pdf), and the screen recording of the RViz run is
[media/rviz_mh05_mono_imu_run.mp4](media/rviz_mh05_mono_imu_run.mp4).

## What is where

```
config/euroc/        the estimator configs we used, copied unchanged from the package
config/rviz/         RViz layouts: live run (vins_mono_imu.rviz), estimate vs ground truth (aligned_paths.rviz)
config/handheld/     phone mono+IMU config for Part 5
scripts/             numbered setup, run and evaluation scripts (in the order below)
scripts/handheld/    camera calibration, phone video+IMU -> ROS 2 bag, loop end-point error
results/MH_05_difficult/mono_imu/run1..run5/   trajectory, logs, metrics.json and plots per run
results/MH_05_difficult/mono_imu/summary.md    mean ± std over the 5 runs
results/MH_05_difficult/mono_imu/rviz/         the run shown in the video (not in the statistics)
results/MH_05_difficult/mono_imu_rate1.0/      the two runs at full speed that diverged
results/handheld_pipeline_test/                Part 5 pipeline tested on EuRoC data
report/              report source (template.html, narrative.py, problems.py, build_report.py) and the PDF
media/               screen recordings and RViz screenshots
handheld/            how to do the Part 5 recording; its results go to results/handheld/
```

## Reproducing our run

We used Ubuntu 22.04 in WSL 2 on Windows 10, with ROS 2 Humble already installed
(`ros-humble-desktop`), on an Intel i7-6500U laptop with 3 GB of RAM given to WSL. Run everything
from the repository root inside Ubuntu.

```bash
# 0. Python tools for your user: evo 1.31.0, rosbags 0.10.9, numpy 1.24.4
bash scripts/00_install_python_tools.sh
export PATH=$HOME/.local/bin:$PATH

# 1. Get the source at the exact commit we used (into ~/vins_ws/src)
bash scripts/01_clone_sources.sh

# 2. Build glog 0.6.0 and Ceres 2.1.0 into ~/opt/vins_deps. No root needed; took us ~40 min on 2 cores.
#    (Ubuntu 22.04's apt only has Ceres 2.0, but the port asks for 2.1.)
bash scripts/03_build_deps.sh

# 3. Build the ROS 2 package
bash scripts/04_build_ws.sh

# 4. Download only MH_05_difficult out of the 12.7 GB machine_hall.zip
#    (HTTP range requests, about 2.5 GB) into ~/datasets/euroc/MH_05_difficult
python3 scripts/02_get_euroc.py --seq MH_05_difficult
bash scripts/05_prepare_dataset.sh          # ROS 1 bag -> ROS 2 bag, ground truth -> gt.tum

# 5. Five runs at half speed (VINS is multithreaded, so runs differ slightly)
for i in 1 2 3 4 5; do RATE=0.5 RUN=run$i bash scripts/06_run_vins.sh; done

#    The run for the video, with RViz open. We used 0.25x so that RViz and the screen
#    capture don't starve VINS. Meanwhile, on Windows, record the RViz window
#    (needs: pip install imageio-ffmpeg):
#      python scripts/record_screen.py --out media/rviz_mh05_mono_imu_run.mp4 --seconds 500 --fps 5
RATE=0.25 RVIZ=1 RVIZ_HOLD=30 RUN=rviz bash scripts/06_run_vins.sh

# 6. Evaluate: ATE (SE(3)-aligned) and RPE (1-40 m) for every run, then mean ± std
bash scripts/07_evaluate_all.sh
python3 scripts/evaluate.py --gt results/MH_05_difficult/gt.tum \
    --est results/MH_05_difficult/mono_imu/rviz/est.tum --out results/MH_05_difficult/mono_imu/rviz
cat results/MH_05_difficult/mono_imu/summary.md

# 7. Look at the estimate and the aligned ground truth together in RViz
python3 scripts/publish_aligned_paths.py --gt results/MH_05_difficult/gt.tum \
    --est results/MH_05_difficult/mono_imu/run1/est.tum &
rviz2 -d config/rviz/aligned_paths.rviz
```

A few things worth knowing about the runs:

* The estimator config is the package's own `euroc_mono_imu_config.yaml`; we did not change it.
* `RATE` sets the playback speed (default 1.0; the bag is played with `--clock`). All the runs in
  the report use 0.5×. At 1.0× our 2-core laptop fell behind, dropped IMU data and diverged; those
  runs are kept in `results/MH_05_difficult/mono_imu_rate1.0/`.
* The node runs with `use_sim_time:=true`.
* The port creates `vio.csv` but never writes anything to it, so `scripts/record_odometry_tum.py`
  saves every `/odometry` message as a TUM line instead.

## How we evaluate

`scripts/evaluate.py` uses evo as a library:

* Each estimate is matched to the nearest ground-truth timestamp, at most 10 ms away.
* ATE is the RMSE of the translation error after an SE(3) Umeyama (Horn) alignment, without scale,
  which is how VINS-Fusion's Table I was computed. We also store the Sim(3) value for reference.
* RPE is computed in translation and rotation over 1, 2, 10, 20, 30 and 40 m of travelled
  distance (VINS-Fusion's Fig. 4 uses 2-40 m).
* The ground truth is EuRoC's `state_groundtruth_estimate0` (IMU/body frame), converted to TUM
  format by `scripts/euroc_gt_to_tum.py`.

## Rebuilding the report

On Windows (it uses headless Edge for the PDF):

```bash
python report/build_report.py    # fills report/template.html from results/ -> report.html and report.pdf
```

On another system the script still writes `report/report.html`; print that to PDF from any browser.

## Papers

The PDFs are not in the repository (copyright). The arXiv versions are
[VINS-Fusion, 1901.03638](https://arxiv.org/abs/1901.03638) and
[VINS-Mono, 1708.03852](https://arxiv.org/abs/1708.03852).
