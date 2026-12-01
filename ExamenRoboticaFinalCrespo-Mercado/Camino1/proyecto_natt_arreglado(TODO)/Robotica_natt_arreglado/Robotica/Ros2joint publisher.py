"""Nodo ROS 2: UDP -> 12 ángulos limitados -> sensor_msgs/JointState."""
import csv
import json
import math
import socket
from pathlib import Path
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import JointState
from joint_math import JOINT_NAMES, calculate_joint_positions, parse_landmarks

PORT = 5006
CSV_PATH = Path(__file__).resolve().parent / "joint_telemetry_ros.csv"


class MocapPublisher(Node):
    def __init__(self):
        super().__init__("mocap_joint_publisher")
        self.pub = self.create_publisher(JointState, "/joint_states", 10)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(("127.0.0.1", PORT))
        self.sock.setblocking(False)
        self.positions = {name: 0.0 for name in JOINT_NAMES}
        self.t_prev = None
        self._csv_file = CSV_PATH.open("w", newline="", encoding="utf-8")
        self._csv = csv.writer(self._csv_file)
        self._csv.writerow(["timestamp", "joint_name", "position_rad", "velocity_rad_s"])
        self.get_logger().info(f"Escribiendo telemetría en {CSV_PATH}")
        self.create_timer(1 / 100, self.tick)

    def tick(self):
        data = None
        while True:
            try:
                data, _ = self.sock.recvfrom(65535)
            except BlockingIOError:
                break
        if not data:
            return
        try:
            pkt = json.loads(data)
            timestamp = float(pkt["timestamp"])
            if not math.isfinite(timestamp):
                raise ValueError("timestamp no finito")
            landmarks = parse_landmarks(pkt["landmarks"])
        except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
            self.get_logger().warning(f"Paquete UDP inválido; se ignora: {exc}")
            return
        if self.t_prev is not None and timestamp <= self.t_prev:
            return

        positions = calculate_joint_positions(landmarks, self.positions)
        dt = timestamp - self.t_prev if self.t_prev is not None else 0.0
        velocities = {
            name: (positions[name] - self.positions[name]) / dt if dt > 0 else 0.0
            for name in JOINT_NAMES
        }
        self.positions = positions
        self.t_prev = timestamp

        msg = JointState()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.name = list(JOINT_NAMES)
        msg.position = [positions[name] for name in JOINT_NAMES]
        msg.velocity = [velocities[name] for name in JOINT_NAMES]
        self.pub.publish(msg)

        for name in JOINT_NAMES:
            self._csv.writerow([timestamp, name, positions[name], velocities[name]])
        self._csv_file.flush()

    def destroy_node(self):
        self.sock.close()
        self._csv_file.close()
        super().destroy_node()


def main():
    rclpy.init()
    node = MocapPublisher()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()