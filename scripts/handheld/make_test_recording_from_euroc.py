#!/usr/bin/env python3
"""Write an EuRoC ROS 2 bag out as an OpenCamera-Sensors-style recording.

Used only to test the Part 5 pipeline (phone_to_ros2bag.py -> VINS) before
the real phone data exists: the output has the same files and CSV formats
as a phone recording (mp4 video + _gyro/_accel/_timestamps CSVs).

    python3 make_test_recording_from_euroc.py --bag ~/datasets/euroc/MH_05_difficult/MH_05_difficult_ros2 \
        --out /tmp/fake_phone/VID_test.mp4
"""
import argparse
import os

import cv2
import numpy as np
from rosbags.highlevel import AnyReader
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bag", required=True)
    ap.add_argument("--out", required=True, help="output .mp4 path")
    ap.add_argument("--image-topic", default="/cam0/image_raw")
    ap.add_argument("--imu-topic", default="/imu0")
    a = ap.parse_args()
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    base = os.path.splitext(a.out)[0]

    writer, n_img, n_imu = None, 0, 0
    with AnyReader([Path(a.bag)]) as r, \
            open(base + "_timestamps.csv", "w") as fts, \
            open(base + "_gyro.csv", "w") as fg, open(base + "_accel.csv", "w") as fa:
        conns = [c for c in r.connections if c.topic in (a.image_topic, a.imu_topic)]
        for c, _, raw in r.messages(connections=conns):
            m = r.deserialize(raw, c.msgtype)
            t = m.header.stamp.sec * 1_000_000_000 + m.header.stamp.nanosec
            if c.topic == a.imu_topic:
                w, acc = m.angular_velocity, m.linear_acceleration
                fg.write(f"{w.x},{w.y},{w.z},{t}\n")
                fa.write(f"{acc.x},{acc.y},{acc.z},{t}\n")
                n_imu += 1
            else:
                img = np.frombuffer(m.data, np.uint8).reshape(m.height, m.width)
                if writer is None:
                    writer = cv2.VideoWriter(a.out, cv2.VideoWriter_fourcc(*"mp4v"), 20,
                                             (m.width, m.height), isColor=True)
                writer.write(cv2.cvtColor(img, cv2.COLOR_GRAY2BGR))
                fts.write(f"{t}\n")
                n_img += 1
    writer.release()
    print(f"wrote {a.out}: {n_img} frames, {n_imu} IMU samples")


if __name__ == "__main__":
    main()
