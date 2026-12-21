# Part 5: handheld camera experiment (bonus)

VINS-Fusion needs either two cameras or one camera **plus an IMU**. A phone has
one rear camera and an IMU, so the run uses the mono+IMU mode, the same mode
as the EuRoC replication in Part 3.

Everything below is done by both partners together. Both reports contain the
same Appendix A.

## 1. Install the recording app (Android)

Install **OpenCamera Sensors** (F-Droid: `com.opencamera_sensors.app`, or the
APK from github.com/prime-slam/OpenCamera-Sensors/releases). It records the
video together with gyroscope and accelerometer CSV files whose timestamps use
the same clock as the video frames. A normal camera app cannot do this, and
without a shared clock VINS cannot fuse camera and IMU.

Settings:

1. Preferences → enable **Camera2 API**.
2. Preferences → IMU settings → turn on **Enable sync video IMU recording**.
3. In the preview, check that **Timestamp source** shows `realtime`. If it
   does not, the phone cannot synchronize camera and IMU: use another phone.
4. Video settings: **disable video stabilization** and **OIS**. Resolution
   **640x480 or 1280x720**, 30 fps.
5. Focus: **locked / fixed focus**, not continuous autofocus. Focus changes
   the focal length, and the calibration then no longer holds.

## 2. Calibrate the camera (same phone, same video settings)

1. Print a checkerboard (for example 10x7 squares, giving 9x6 inner corners)
   flat on A4 card, and measure the square size in metres.
2. Record a ~60 s video with the same app and the same settings, moving the
   phone around the board: all corners and edges of the image, tilted views,
   near and far. Keep the board sharp, with no motion blur.
3. Copy the folder `DCIM/OpenCamera/...` to the PC, for example to
   `handheld/raw/calib/`.
4. Run:

```bash
cd /mnt/d/2Month/python/robotics/assignment
python3 scripts/handheld/calibrate_camera.py --video handheld/raw/calib/VID_xxx.mp4 \
    --cols 9 --rows 6 --square 0.025 --width 640 \
    --out config/handheld/cam0_pinhole.yaml
```

Report fx, fy, cx, cy, k1, k2, p1, p2 and the RMS reprojection error from
`config/handheld/cam0_pinhole_report.json`. Below 0.5 px is good. Then set
`image_width` and `image_height` in `config/handheld/phone_mono_imu_config.yaml`
to the size the script printed: 640x480 for 4:3 video, 640x360 for 16:9.

## 3. Record the closed loop

* Choose the route: the NB corridor, around the library grass, or entrance →
  library → entrance. Put tape on the floor at the start point.
* Start recording, **then hold the phone still for 2 s and move it gently
  sideways and up/down for 3-5 s** before walking. A monocular VIO needs
  acceleration to make metric scale observable, and cannot initialise while
  standing still.
* Walk at a normal pace, holding the phone in front of you with the rear
  camera looking forward. Avoid pointing at blank walls or the sky, and avoid
  fast turns.
* Finish exactly on the tape mark, facing the same way, and stop recording.
* Record 2-3 loops, so that one bad run is not the only one you have.
* Write down the route, the approximate length (count steps or use the map),
  the time, the light, and how many people were walking around.

Copy each recording folder to `handheld/raw/loop1/`, `handheld/raw/loop2/`, ...
(`handheld/raw/` is git-ignored because the videos are large).

## 4. Convert, run, evaluate

```bash
cd /mnt/d/2Month/python/robotics/assignment
# video + IMU -> ROS 2 bag (raw sensor orientation, 640 px wide, 20 Hz)
python3 scripts/handheld/phone_to_ros2bag.py --video handheld/raw/loop1/VID_xxx.mp4 \
    --out ~/handheld/bag/loop1 --width 640 --fps 20

# run VINS-Fusion with RViz (record the screen while this runs)
CONFIG=$PWD/config/handheld/phone_mono_imu_config.yaml \
BAG=~/handheld/bag/loop1 OUT=$PWD/results/handheld/loop1 RVIZ=1 \
    bash scripts/06_run_vins.sh

# end-point error of the loop (start and end are the same physical point)
python3 scripts/handheld/loop_endpoint_error.py --est results/handheld/loop1/est.tum \
    --out results/handheld/loop1
```

If VINS does not initialise, or the trajectory flies away in the first
seconds, look at `results/handheld/loop1/vins.log`. The usual causes are:

* wrong `image_width`/`image_height`;
* a calibration made with different video settings;
* too little motion at the start;
* the extrinsic rotation guess is wrong for this phone. Set
  `estimate_extrinsic: 2` to calibrate the rotation from scratch while you
  rotate the phone about all three axes in the first ~10 s.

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
