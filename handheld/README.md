# Part 5: handheld camera experiment (bonus)

VINS-Fusion needs either two cameras or one camera **plus an IMU**. A phone has
one rear camera and an IMU, so we use the mono+IMU mode, the same mode we ran
on EuRoC in Part 3.

Both partners do everything below together, and both reports get the same
Appendix A.

## 1. Install the recording app (Android)

Install **OpenCamera Sensors** (APK from
github.com/prime-slam/OpenCamera-Sensors/releases). It records the video
together with gyroscope and accelerometer CSV files whose timestamps use the
same clock as the video frames. A normal camera app can't do that, and without
a shared clock VINS has no way to fuse the camera and the IMU.

Settings:

1. Preferences → enable **Camera2 API**.
2. Preferences → IMU settings → turn on **Enable sync video IMU recording**.
3. In the preview, check that **Timestamp source** shows `realtime`. If it
   doesn't, this phone can't synchronise camera and IMU; try another phone.
4. Video settings: **disable video stabilization** and **OIS**. Resolution
   **640x480 or 1280x720**, 30 fps.
5. Focus: **locked / fixed focus**, not continuous autofocus. Refocusing
   changes the focal length, and then the calibration is no longer valid.

## 2. Calibrate the camera (same phone, same video settings)

1. Print a checkerboard (for example 10x7 squares, giving 9x6 inner corners)
   flat on A4 card, and measure the square size in metres.
2. Record a ~60 s video with the same app and the same settings, moving the
   phone around the board: all corners and edges of the image, tilted views,
   near and far. Keep the board sharp, with no motion blur.
3. Copy the video from `DCIM/OpenCamera/` on the phone to the PC, for example
   to `handheld/raw/calib/` (the calibration only needs the video).
4. Run:

```bash
cd /mnt/d/2Month/python/robotics/assignment
python3 scripts/handheld/calibrate_camera.py --video handheld/raw/calib/VID_xxx.mp4 \
    --cols 9 --rows 6 --square 0.025 --width 640 \
    --out config/handheld/cam0_pinhole.yaml
```

The values for the report (fx, fy, cx, cy, k1, k2, p1, p2 and the RMS
reprojection error) end up in `config/handheld/cam0_pinhole_report.json`.
Anything below 0.5 px is a good calibration. Then set
`image_width` and `image_height` in `config/handheld/phone_mono_imu_config.yaml`
to the size the script printed: 640x480 for 4:3 video, 640x360 for 16:9.

## 3. Record the closed loop

* Choose the route: the NB corridor, around the library grass, or entrance →
  library → entrance. Put tape on the floor at the start point.
* Start recording, **then hold the phone still for 2 s and move it gently
  sideways and up/down for 3-5 s** before you start walking. Monocular VIO
  needs acceleration to see metric scale, so it can't initialise while the
  phone is standing still.
* Walk at a normal pace, holding the phone in front of you with the rear
  camera looking forward. Avoid pointing at blank walls or the sky, and avoid
  fast turns.
* Finish exactly on the tape mark, facing the same way, and stop recording.
* Record 2-3 loops, so you aren't stuck if one of them goes wrong.
* Write down the route, the approximate length (count steps or use the map),
  the time, the light, and how many people were walking around.

**Where the files are on the phone.** OpenCamera Sensors splits each
recording over two places (connect the phone by USB, choose "File transfer",
or use the phone's Files app):

* `DCIM/OpenCamera/VID_xxx.mp4`: the video;
* `DCIM/OpenCamera/<date of the video>/`: a subfolder with
  `VID_xxx_gyro.csv`, `VID_xxx_accel.csv` and `VID_xxx_timestamps.csv`
  (plus `_magnetic.csv` and `_flash.csv`, which we don't use).

If the subfolder or the CSVs are missing, "Enable sync video IMU recording"
was off. If a CSV is empty (0 KB), the recording failed. Record again in both cases.

Put the video **and** its three CSVs together in one folder on the PC,
`handheld/raw/loop1/`, `handheld/raw/loop2/`, ...: the converter looks for the
CSVs next to the video (or pass `--gyro`, `--accel`, `--frame-ts` explicitly).
`handheld/raw/` is git-ignored because the videos are large.

## 4. Convert, run, evaluate

```bash
cd /mnt/d/2Month/python/robotics/assignment
# video + IMU -> ROS 2 bag (raw sensor orientation, 640 px wide, 20 Hz)
python3 scripts/handheld/phone_to_ros2bag.py --video handheld/raw/loop1/VID_xxx.mp4 \
    --out ~/handheld/bag/loop1 --width 640 --fps 20

# run VINS-Fusion with RViz. Play at 0.25x: at 1.0x this laptop cannot keep up
# and VINS diverges once IMU data is dropped (see report Table 4).
CONFIG=$PWD/config/handheld/phone_mono_imu_config.yaml \
BAG=~/handheld/bag/loop1 OUT=$PWD/results/handheld/loop1 RVIZ=1 RATE=0.25 RVIZ_HOLD=30 \
    bash scripts/06_run_vins.sh
```

Meanwhile, in a Windows terminal, record the RViz window (the video is the
"shown in a video" evidence for Part 5). `--seconds` = walk length in s × 4 + ~40
(300 for a 65 s walk); needs `pip install imageio-ffmpeg`:

```powershell
python scripts/record_screen.py --out media/handheld_loop1.mp4 --seconds 300 --fps 5
```

In RViz, pan and zoom (mouse) until the whole loop is in view; the saved view in
`config/rviz/vins_mono_imu.rviz` is centred on the EuRoC machine hall.

```bash
# end-point error of the loop (start and end are the same physical point)
python3 scripts/handheld/loop_endpoint_error.py --est results/handheld/loop1/est.tum \
    --out results/handheld/loop1
```

If VINS doesn't initialise, or the trajectory flies off in the first few
seconds, check `results/handheld/loop1/vins.log`. The usual suspects are:

* wrong `image_width`/`image_height`;
* a calibration made with different video settings;
* too little motion at the start;
* the extrinsic rotation guess is wrong for this phone. Set
  `estimate_extrinsic: 2` to calibrate the rotation from scratch while you
  rotate the phone about all three axes in the first ~10 s.

## Optional: test the pipeline without a phone

`scripts/handheld/make_test_recording_from_euroc.py` writes the EuRoC bag out in the
phone app's format (MP4 plus gyro, accel and timestamp CSVs), so the steps in section 4
can be tested before any phone data exists. Our result is in `results/handheld_pipeline_test/`
(report Appendix A.4).

```bash
python3 scripts/handheld/make_test_recording_from_euroc.py \
    --bag ~/datasets/euroc/MH_05_difficult/MH_05_difficult_ros2 --out /tmp/fake_phone/VID_test.mp4
```

## 5. What goes into Appendix A

1. Calibration: the intrinsics and the RMS reprojection error, with the board and settings used.
2. RViz screenshot and video of the run; the `loop_trajectory.png` plot.
3. End-point error from `endpoint.json`, in metres and as a percentage of the path length.
4. Where VINS worked and where it failed, explained with Part 1 principles:
   * textureless walls → few features;
   * motion blur and rolling shutter in fast turns;
   * glass and reflections;
   * people walking → moving features that break the static-world assumption;
   * the phone IMU's noise and its uncalibrated extrinsic and time offset;
   * no loop closure in this ROS 2 port, so drift is never corrected.
5. Setup and problems, in the same symptom / diagnosis / fix format as Section 4.
