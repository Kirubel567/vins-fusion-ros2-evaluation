# Part 5: handheld phone experiment (bonus)

A phone has one camera and an IMU, so we used VINS-Fusion's mono + IMU mode, as on EuRoC. We
walked a closed loop on campus (library entrance → NB building → back) twice with one phone, and
both partners use the same Appendix A.

## Recording app

**OpenCamera Sensors** (github.com/prime-slam/OpenCamera-Sensors). It saves the video together with
gyroscope and accelerometer CSVs on the same clock as the frames, which VINS needs to fuse them.

Settings: Camera2 API on; "Enable sync video IMU recording" on (Timestamp source must show
`realtime`); video stabilization and OIS off; 640x480 at 30 fps; focus locked.

The video is saved in `DCIM/OpenCamera/`, the CSVs in a subfolder named after the date. Put each
video and its three CSVs (`gyro`, `accel`, `timestamps`) in one folder, e.g. `handheld/raw/loop1/`.
`handheld/raw/` is git-ignored.

## Calibration

We printed `checkerboard_9x6_25mm.pdf` (9x6 inner corners, 25 mm squares) and filmed it for about
a minute with the same phone and settings. Result: `config/handheld/cam0_pinhole.yaml`, report in
`config/handheld/cam0_pinhole_report.json` (RMS 0.316 px, 60 views).

```bash
python3 scripts/handheld/calibrate_camera.py --video handheld/raw/calib/VID_xxx.mp4 \
    --cols 9 --rows 6 --square 0.025 --width 640 --step 5 --out config/handheld/cam0_pinhole.yaml
```

## Convert, run, evaluate

```bash
# video + IMU -> ROS 2 bag, 640 px wide (a 30 fps video gives 15 Hz images)
python3 scripts/handheld/phone_to_ros2bag.py --video handheld/raw/loop1/VID_xxx.mp4 \
    --out ~/handheld/bag/loop1 --width 640 --fps 20

# walk 1 at 0.25x, walk 2 at 0.5x; at 1.0x this laptop cannot keep up
CONFIG=$PWD/config/handheld/phone_mono_imu_config.yaml BAG=~/handheld/bag/loop1 \
OUT=$PWD/results/handheld/loop1 RATE=0.25 bash scripts/06_run_vins.sh

# end-point error (the walk starts and ends on the same spot)
python3 scripts/handheld/loop_endpoint_error.py --est results/handheld/loop1/est.tum \
    --out results/handheld/loop1
```

`config/handheld/phone_mono_imu_config.yaml` is the EuRoC mono + IMU config; the lines we changed
(image size, calibration, IMU noise, extrinsic and time-offset estimation) are marked `CHANGED`.

## Pipeline test without a phone

`scripts/handheld/make_test_recording_from_euroc.py` writes the EuRoC bag out in the app's format,
so the steps above can be tested on EuRoC data. Our result is in `results/handheld_pipeline_test/`
(report Appendix A.4).

```bash
python3 scripts/handheld/make_test_recording_from_euroc.py \
    --bag ~/datasets/euroc/MH_05_difficult/MH_05_difficult_ros2 --out /tmp/fake_phone/VID_test.mp4
```
