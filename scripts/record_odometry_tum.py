#!/usr/bin/env python3
"""ROS 2 node: write every nav_msgs/Odometry message to a TUM trajectory file.

The vins_fusion_ros2 port does not write its own result file (it creates
vio.csv but never fills it), so the trajectory is taken from /odometry.
The header stamp is the image time from the dataset, so the file can be
compared with ground truth directly.

With use_sim_time:=true (bag played with --clock) the node also logs the
output latency of every pose, i.e. /clock time at reception minus the pose's
image stamp, in <out>.latency (seconds of dataset time). It shows whether the
estimator keeps up with the data rate.

    python3 record_odometry_tum.py --topic /odometry --out est.tum --ros-args -p use_sim_time:=true
"""
import argparse
import signal
import sys

import numpy as np
import rclpy
from nav_msgs.msg import Odometry
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import HistoryPolicy, QoSProfile, ReliabilityPolicy
from rclpy.signals import SignalHandlerOptions


class Recorder(Node):
    def __init__(self, topic, path):
        super().__init__("odometry_tum_recorder")
        self.f = open(path, "w", buffering=1)
        self.lat = open(path + ".latency", "w", buffering=1)
        self.last_t = None
        self.n = 0
        self.latencies = []
        qos = QoSProfile(depth=1000, reliability=ReliabilityPolicy.RELIABLE,
                         history=HistoryPolicy.KEEP_LAST)
        self.create_subscription(Odometry, topic, self.cb, qos)
        self.get_logger().info(f"recording {topic} -> {path}")

    def cb(self, msg):
        t = msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9
        if self.last_t is not None and t <= self.last_t:
            return  # the publisher may repeat the latest pose; keep one per stamp
        self.last_t = t
        p = msg.pose.pose.position
        q = msg.pose.pose.orientation
        self.f.write(f"{t:.9f} {p.x} {p.y} {p.z} {q.x} {q.y} {q.z} {q.w}\n")
        now = self.get_clock().now().nanoseconds * 1e-9
        if now > 1e9:  # only meaningful once /clock is received
            self.latencies.append(now - t)
            self.lat.write(f"{t:.9f} {now - t:.4f}\n")
        self.n += 1

    def close(self):
        self.f.close()
        self.lat.close()
        msg = f"wrote {self.n} poses"
        if self.latencies:
            l = np.array(self.latencies)
            msg += (f"; latency [s, dataset time] median {np.median(l):.3f} "
                    f"p95 {np.percentile(l, 95):.3f} max {l.max():.3f}")
        print(msg, file=sys.stderr)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--topic", default="/odometry")
    ap.add_argument("--out", required=True)
    a, ros_args = ap.parse_known_args()
    # Handle SIGINT/SIGTERM ourselves: with rclpy's own handler the node
    # sometimes hung or raised RCLError when stopped during a callback.
    rclpy.init(args=ros_args, signal_handler_options=SignalHandlerOptions.NO)
    node = Recorder(a.topic, a.out)
    stop = []
    signal.signal(signal.SIGINT, lambda *_: stop.append(1))
    signal.signal(signal.SIGTERM, lambda *_: stop.append(1))
    try:
        while not stop and rclpy.ok():
            rclpy.spin_once(node, timeout_sec=0.2)
    except ExternalShutdownException:
        pass
    finally:
        node.close()
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
