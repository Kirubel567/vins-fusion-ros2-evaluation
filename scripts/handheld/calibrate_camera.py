#!/usr/bin/env python3
"""Intrinsic calibration of a phone/webcam from a checkerboard video or images.

Writes the result in the camodocal PINHOLE format that VINS-Fusion reads
(cam0_pinhole.yaml) plus a JSON report with the RMS reprojection error.

The images must have the SAME size and orientation as the frames that
phone_to_ros2bag.py writes into the bag (same --width, raw sensor
orientation), otherwise the intrinsics do not apply.

    python3 calibrate_camera.py --video calib.mp4 --cols 9 --rows 6 \
        --square 0.025 --width 640 --out config/handheld/cam0_pinhole.yaml
    python3 calibrate_camera.py --images "calib/*.jpg" ...

--cols/--rows are the number of INNER corners (a 10x7-square board has 9x6).
"""
import argparse
import glob
import json
import os

import cv2
import numpy as np


def frames_from_video(path, step):
    cap = cv2.VideoCapture(path)
    # keep the raw sensor orientation, exactly as phone_to_ros2bag.py does
    if hasattr(cv2, "CAP_PROP_ORIENTATION_AUTO"):
        cap.set(cv2.CAP_PROP_ORIENTATION_AUTO, 0)
    i = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if i % step == 0:
            yield frame
        i += 1


def resize_to_width(img, width):
    if not width or img.shape[1] == width:
        return img
    h = int(round(img.shape[0] * width / img.shape[1]))
    return cv2.resize(img, (width, h), interpolation=cv2.INTER_AREA)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video")
    ap.add_argument("--images")
    ap.add_argument("--cols", type=int, default=9, help="inner corners per row")
    ap.add_argument("--rows", type=int, default=6, help="inner corners per column")
    ap.add_argument("--square", type=float, default=0.025, help="square size [m]")
    ap.add_argument("--width", type=int, default=640, help="resize frames to this width")
    ap.add_argument("--step", type=int, default=10, help="use every n-th video frame")
    ap.add_argument("--max-views", type=int, default=60)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    if a.video:
        frames = frames_from_video(a.video, a.step)
    elif a.images:
        frames = (cv2.imread(p) for p in sorted(glob.glob(a.images)))
    else:
        ap.error("give --video or --images")

    pattern = (a.cols, a.rows)
    objp = np.zeros((a.cols * a.rows, 3), np.float32)
    objp[:, :2] = np.mgrid[0:a.cols, 0:a.rows].T.reshape(-1, 2) * a.square

    obj_pts, img_pts, size, seen = [], [], None, 0
    crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 50, 1e-4)
    for frame in frames:
        seen += 1
        gray = cv2.cvtColor(resize_to_width(frame, a.width), cv2.COLOR_BGR2GRAY)
        size = gray.shape[::-1]
        ok, corners = cv2.findChessboardCorners(
            gray, pattern, cv2.CALIB_CB_ADAPTIVE_THRESH | cv2.CALIB_CB_NORMALIZE_IMAGE)
        if not ok:
            continue
        corners = cv2.cornerSubPix(gray, corners, (5, 5), (-1, -1), crit)
        obj_pts.append(objp)
        img_pts.append(corners)
    print(f"frames examined: {seen}, checkerboard found in: {len(img_pts)}")
    if len(img_pts) < 10:
        raise SystemExit("need at least 10 views with the full board visible")

    # spread the views evenly if there are too many (calibration is O(n))
    if len(img_pts) > a.max_views:
        idx = np.linspace(0, len(img_pts) - 1, a.max_views).astype(int)
        obj_pts = [obj_pts[i] for i in idx]
        img_pts = [img_pts[i] for i in idx]

    # radial-tangential model (k1, k2, p1, p2), as used by camodocal PINHOLE
    flags = cv2.CALIB_FIX_K3
    rms, K, dist, rvecs, tvecs = cv2.calibrateCamera(obj_pts, img_pts, size, None, None,
                                                     flags=flags)
    per_view = []
    for o, i, r, t in zip(obj_pts, img_pts, rvecs, tvecs):
        proj, _ = cv2.projectPoints(o, r, t, K, dist)
        per_view.append(float(np.sqrt(np.mean(np.sum((proj - i) ** 2, axis=2)))))
    k1, k2, p1, p2 = dist.ravel()[:4]
    fx, fy, cx, cy = K[0, 0], K[1, 1], K[0, 2], K[1, 2]

    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w") as f:
        f.write(f"""%YAML:1.0
---
model_type: PINHOLE
camera_name: camera
image_width: {size[0]}
image_height: {size[1]}
distortion_parameters:
   k1: {k1:.8e}
   k2: {k2:.8e}
   p1: {p1:.8e}
   p2: {p2:.8e}
projection_parameters:
   fx: {fx:.8e}
   fy: {fy:.8e}
   cx: {cx:.8e}
   cy: {cy:.8e}
""")
    report = {"views_used": len(img_pts), "image_size": list(size),
              "rms_reprojection_px": float(rms),
              "per_view_rms_px": {"mean": float(np.mean(per_view)),
                                  "max": float(np.max(per_view))},
              "fx": fx, "fy": fy, "cx": cx, "cy": cy,
              "k1": float(k1), "k2": float(k2), "p1": float(p1), "p2": float(p2),
              "board": {"inner_corners": pattern, "square_m": a.square}}
    with open(os.path.splitext(a.out)[0] + "_report.json", "w") as f:
        json.dump(report, f, indent=2)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
