#!/usr/bin/env python3
"""ROS 2 node: write every nav_msgs/Odometry message to a TUM trajectory file.

The vins_fusion_ros2 port does not write its own result file (it creates
vio.csv but never fills it), so the trajectory is taken from /odometry.
The header stamp is the image time from the dataset, so the file can be
compared with ground truth directly.

    python3 record_odometry_tum.py --topic /odometry --out est.tum
"""
import argparse
import signal
import sys

import rclpy
from nav_msgs.msg import Odometry
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy


class Recorder(Node):
    def __init__(self, topic, path):
        super().__init__("odometry_tum_recorder")
        self.f = open(path, "w", buffering=1)
        self.last_t = None
        self.n = 0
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
        self.n += 1

    def close(self):
        self.f.close()
        print(f"wrote {self.n} poses", file=sys.stderr)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--topic", default="/odometry")
    ap.add_argument("--out", required=True)
    a, ros_args = ap.parse_known_args()
    rclpy.init(args=ros_args)
    node = Recorder(a.topic, a.out)
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt))
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.close()
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
