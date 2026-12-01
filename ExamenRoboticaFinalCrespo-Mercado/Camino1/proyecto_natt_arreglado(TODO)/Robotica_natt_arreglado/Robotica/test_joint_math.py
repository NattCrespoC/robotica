import math
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from joint_math import JOINT_NAMES, JOINT_SPECS, calculate_joint_positions, parse_landmarks


def landmark(x, y, z, visibility=1.0):
    return {"x": x, "y": y, "z": z, "v": visibility}


class JointMathTests(unittest.TestCase):
    def test_straight_elbow_is_zero_flexion(self):
        landmarks = {
            11: landmark(0, 0, 0),
            13: landmark(0, 1, 0),
            15: landmark(0, 2, 0),
        }
        positions = calculate_joint_positions(landmarks)
        self.assertAlmostEqual(positions["codo_izq"], 0.0)

    def test_invalid_visibility_holds_last_value(self):
        landmarks = {
            23: landmark(0, 0, 0),
            11: landmark(0, 1, 0, visibility=0.2),
            13: landmark(1, 1, 0),
        }
        positions = calculate_joint_positions(landmarks, {"hombro_izq": 0.4})
        self.assertEqual(positions["hombro_izq"], 0.4)

    def test_returns_all_joint_names_and_respects_limits(self):
        positions = calculate_joint_positions({})
        self.assertEqual(set(positions), set(JOINT_NAMES))
        self.assertTrue(all(math.isfinite(value) for value in positions.values()))

    def test_elbow_flexion_is_capped_at_human_limit(self):
        landmarks = {
            11: landmark(0, 1, 0),
            13: landmark(0, 0, 0),
            15: landmark(math.sin(0.1), math.cos(0.1), 0),
        }
        positions = calculate_joint_positions(landmarks)
        self.assertAlmostEqual(positions["codo_izq"], math.radians(145))

    def test_rejects_incomplete_landmark_packet(self):
        with self.assertRaises(ValueError):
            parse_landmarks([])

    def test_urdf_joint_names_and_limits_match_publisher(self):
        urdf_path = Path(__file__).with_name("humanoid.urdf")
        root = ET.parse(urdf_path).getroot()
        joints = {
            joint.get("name"): joint
            for joint in root.findall("joint")
            if joint.get("type") == "revolute"
        }
        self.assertEqual(set(joints), set(JOINT_NAMES))
        for name, spec in JOINT_SPECS.items():
            limit = joints[name].find("limit")
            self.assertAlmostEqual(float(limit.get("lower")), spec[4], places=5)
            self.assertAlmostEqual(float(limit.get("upper")), spec[5], places=5)


if __name__ == "__main__":
    unittest.main()
