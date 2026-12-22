#!/usr/bin/env python3
"""Convert a phone recording (video + IMU CSVs) into a ROS 2 bag for VINS-Fusion.

Input layout = OpenCamera Sensors (github.com/prime-slam/OpenCamera-Sensors),
"Enable sync video IMU recording" ON:
    <name>.mp4
    <name>_gyro.csv        x, y, z, timestamp_ns     (rad/s)
    <name>_accel.csv       x, y, z, timestamp_ns     (m/s^2, incl. gravity)
    <name>_timestamps.csv  timestamp_ns              (one line per video frame)
All timestamps come from the same clock, so camera and IMU are synchronized
up to a small offset that VINS-Fusion estimates online (estimate_td: 1).

Output bag topics (what config/handheld/phone_mono_imu_config.yaml expects):
    /cam0/image_raw  sensor_msgs/Image  mono8, raw sensor orientation
    /imu0            sensor_msgs/Imu    gyro samples + accel interpolated

    python3 phone_to_ros2bag.py --video VID.mp4 --out ~/handheld/bag/loop1 \
        [--gyro ..] [--accel ..] [--frame-ts ..] [--width 640] [--fps 20]
"""
import argparse
import os
import sys

import cv2
import numpy as np
from rosbags.rosbag2 import Writer
from rosbags.typesys import Stores, get_typestore


def read_csv_numeric(path):
    """Rows of floats; non-numeric lines (headers) are skipped."""
    rows = []
    with open(path) as f:
        for line in f:
            parts = [p.strip() for p in line.replace(";", ",").split(",") if p.strip()]
            try:
                rows.append([float(p) for p in parts])
            except ValueError:
                continue
    return np.array(rows)


def sibling(video, suffix):
    base = os.path.splitext(video)[0]
    for cand in (base + suffix, os.path.join(os.path.dirname(video),
                                             os.path.basename(base) + suffix)):
        if os.path.exists(cand):
            return cand
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--gyro")
    ap.add_argument("--accel")
    ap.add_argument("--frame-ts")
    ap.add_argument("--out", required=True, help="output bag folder (must not exist)")
    ap.add_argument("--width", type=int, default=640, help="resize frames to this width")
    ap.add_argument("--fps", type=float, default=20.0,
                    help="max image rate written to the bag (0 = keep all frames)")
    ap.add_argument("--trim-start", type=float, default=0.0, help="skip first seconds")
    ap.add_argument("--trim-end", type=float, default=0.0, help="drop last seconds")
    a = ap.parse_args()

    gyro_p = a.gyro or sibling(a.video, "_gyro.csv")
    acc_p = a.accel or sibling(a.video, "_accel.csv")
    ts_p = a.frame_ts or sibling(a.video, "_timestamps.csv")
    for n, p in [("gyro", gyro_p), ("accel", acc_p), ("frame timestamps", ts_p)]:
        if not p:
            sys.exit(f"cannot find the {n} file next to the video; pass it explicitly")

    gyro = read_csv_numeric(gyro_p)       # x y z t
    acc = read_csv_numeric(acc_p)
    fts = read_csv_numeric(ts_p)[:, 0].astype(np.int64)
    gyro = gyro[np.argsort(gyro[:, 3])]
    acc = acc[np.argsort(acc[:, 3])]
    g_t = gyro[:, 3].astype(np.int64)
    a_t = acc[:, 3].astype(np.int64)
    print(f"gyro {len(gyro)} samples @ {1e9 * (len(g_t) - 1) / (g_t[-1] - g_t[0]):.1f} Hz, "
          f"accel {len(acc)} @ {1e9 * (len(a_t) - 1) / (a_t[-1] - a_t[0]):.1f} Hz, "
          f"frames {len(fts)} @ {1e9 * (len(fts) - 1) / (fts[-1] - fts[0]):.1f} Hz")
    lo, hi = max(g_t[0], a_t[0]), min(g_t[-1], a_t[-1])
    if fts[0] > hi or fts[-1] < lo:
        sys.exit("frame timestamps do not overlap the IMU timestamps: different clocks? "
                 "Check 'Timestamp source: realtime' in the app.")

    # IMU messages at gyro times; accelerometer linearly interpolated
    keep = (g_t >= lo) & (g_t <= hi)
    g_t, gyro = g_t[keep], gyro[keep]
    acc_i = np.stack([np.interp(g_t, a_t, acc[:, k]) for k in range(3)], axis=1)

    t_start = max(fts[0], lo) + int(a.trim_start * 1e9)
    t_end = min(fts[-1], hi) - int(a.trim_end * 1e9)

    ts = get_typestore(Stores.ROS2_HUMBLE)
    Image = ts.types["sensor_msgs/msg/Image"]
    Imu = ts.types["sensor_msgs/msg/Imu"]
    Header = ts.types["std_msgs/msg/Header"]
    Time = ts.types["builtin_interfaces/msg/Time"]
    Vec3 = ts.types["geometry_msgs/msg/Vector3"]
    Quat = ts.types["geometry_msgs/msg/Quaternion"]

    def header(t_ns, frame):
        return Header(stamp=Time(sec=int(t_ns // 1_000_000_000),
                                 nanosec=int(t_ns % 1_000_000_000)), frame_id=frame)

    cap = cv2.VideoCapture(a.video)
    if hasattr(cv2, "CAP_PROP_ORIENTATION_AUTO"):
        cap.set(cv2.CAP_PROP_ORIENTATION_AUTO, 0)  # raw sensor orientation
    n_video = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    if abs(n_video - len(fts)) > 2:
        print(f"warning: video has {n_video} frames but {len(fts)} timestamps; "
              "using the first min(n) and assuming no dropped frames", file=sys.stderr)

    min_dt = int(1e9 / a.fps) if a.fps > 0 else 0
    with Writer(a.out, version=8) as w:   # metadata v8: rosbags-convert output, read fine by Humble
        c_img = w.add_connection("/cam0/image_raw", Image.__msgtype__, typestore=ts)
        c_imu = w.add_connection("/imu0", Imu.__msgtype__, typestore=ts)
        n_imu = 0
        for t, g, ac in zip(g_t, gyro, acc_i):
            if t < t_start - int(0.5e9) or t > t_end + int(0.5e9):
                continue
            msg = Imu(header=header(t, "imu"),
                      orientation=Quat(x=0.0, y=0.0, z=0.0, w=1.0),
                      orientation_covariance=np.full(9, -1.0),  # orientation unknown
                      angular_velocity=Vec3(x=g[0], y=g[1], z=g[2]),
                      angular_velocity_covariance=np.zeros(9),
                      linear_acceleration=Vec3(x=ac[0], y=ac[1], z=ac[2]),
                      linear_acceleration_covariance=np.zeros(9))
            w.write(c_imu, int(t), ts.serialize_cdr(msg, Imu.__msgtype__))
            n_imu += 1

        n_img, last, size = 0, None, None
        for i, t in enumerate(fts):
            ok, frame = cap.read()
            if not ok:
                break
            if t < t_start or t > t_end or (last is not None and t - last < min_dt):
                continue
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            if a.width and gray.shape[1] != a.width:
                h = int(round(gray.shape[0] * a.width / gray.shape[1]))
                gray = cv2.resize(gray, (a.width, h), interpolation=cv2.INTER_AREA)
            size = gray.shape
            msg = Image(header=header(t, "cam0"), height=gray.shape[0], width=gray.shape[1],
                        encoding="mono8", is_bigendian=0, step=gray.shape[1],
                        data=np.ascontiguousarray(gray).reshape(-1))
            w.write(c_img, int(t), ts.serialize_cdr(msg, Image.__msgtype__))
            n_img, last = n_img + 1, t
    print(f"wrote {a.out}: {n_img} images {size[1]}x{size[0]}, {n_imu} IMU msgs, "
          f"{(t_end - t_start) / 1e9:.1f} s")


if __name__ == "__main__":
    main()
