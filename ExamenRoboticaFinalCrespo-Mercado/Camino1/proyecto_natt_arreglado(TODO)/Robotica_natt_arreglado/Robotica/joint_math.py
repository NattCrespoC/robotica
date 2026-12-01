"""Shared MediaPipe-to-ROS joint angle calculations."""
import math


VIS_MIN = 0.5

# name: (landmark A, joint landmark B, landmark C, angle mode, lower, upper)
JOINT_SPECS = {
    "hombro_izq": (23, 11, 13, "shoulder", 0.0, math.radians(150)),
    "codo_izq": (11, 13, 15, "flexion", 0.0, math.radians(145)),
    ##"muneca_izq": (13, 15, 19, "flexion", 0.0, math.radians(90)),
    "muneca_izq": (14, 16, 20, "flexion", 0.0, math.radians(90)),
    "cadera_izq": (11, 23, 25, "flexion", 0.0, math.radians(120)),
    "rodilla_izq": (23, 25, 27, "flexion", 0.0, math.radians(145)),
    "tobillo_izq": (25, 27, 31, "ankle", math.radians(-50), math.radians(30)),
    "hombro_der": (24, 12, 14, "shoulder", 0.0, math.radians(150)),
    "codo_der": (12, 14, 16, "flexion", 0.0, math.radians(145)),
    ##"muneca_der": (14, 16, 20, "flexion", 0.0, math.radians(90)),
    "muneca_der": (13, 15, 19, "flexion", 0.0, math.radians(90)),
    "cadera_der": (12, 24, 26, "flexion", 0.0, math.radians(120)),
    "rodilla_der": (24, 26, 28, "flexion", 0.0, math.radians(145)),
    "tobillo_der": (26, 28, 32, "ankle", math.radians(-50), math.radians(30)),
}
JOINT_NAMES = tuple(JOINT_SPECS)


def parse_landmarks(raw_landmarks):
    """Validate the producer's 33-point JSON landmark array."""
    if not isinstance(raw_landmarks, list):
        raise ValueError("landmarks debe ser una lista")

    landmarks = {}
    for item in raw_landmarks:
        if not isinstance(item, dict):
            raise ValueError("cada landmark debe ser un objeto")
        try:
            landmark_id = int(item["id"])
            point = {
                "x": float(item["x"]),
                "y": float(item["y"]),
                "z": float(item["z"]),
                "v": float(item["v"]),
            }
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"landmark inválido: {exc}") from exc
        if not 0 <= landmark_id < 33 or landmark_id in landmarks:
            raise ValueError(f"id de landmark inválido o repetido: {landmark_id}")
        if not all(math.isfinite(value) for value in point.values()):
            raise ValueError(f"landmark {landmark_id} contiene valores no finitos")
        landmarks[landmark_id] = point

    if len(landmarks) != 33:
        raise ValueError(f"se esperaban 33 landmarks y llegaron {len(landmarks)}")
    return landmarks


def mp_to_ros(landmark):
    """Convert MediaPipe world coordinates to REP 103."""
    return -landmark["z"], landmark["x"], -landmark["y"]


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _subtract(a, b):
    return tuple(x - y for x, y in zip(a, b))


def _length(vector):
    return math.sqrt(_dot(vector, vector))


def _angle_at_joint(a, b, c):
    """Angle between the two vectors pointing out from joint B."""
    v1 = _subtract(a, b)
    v2 = _subtract(c, b)
    denominator = _length(v1) * _length(v2)
    if denominator < 1e-8:
        return None
    cosine = max(-1.0, min(1.0, _dot(v1, v2) / denominator))
    return math.acos(cosine)


def calculate_joint_positions(landmarks, previous=None):
    """Return all 12 bounded joint positions, holding values for invalid landmarks."""
    previous = previous or {}
    positions = {}
    for name, spec in JOINT_SPECS.items():
        ids = spec[:3]
        if any(
            landmark_id not in landmarks
            or landmarks[landmark_id].get("v", 0.0) < VIS_MIN
            for landmark_id in ids
        ):
            positions[name] = previous.get(name, 0.0)
            continue

        a, b, c = (mp_to_ros(landmarks[landmark_id]) for landmark_id in ids)
        angle = _angle_at_joint(a, b, c)
        if angle is None:
            positions[name] = previous.get(name, 0.0)
            continue

        mode, lower, upper = spec[3:]
        if mode == "shoulder":
            value = angle
        elif mode == "ankle":
            value = angle - math.pi / 2
        else:
            value = math.pi - angle
        positions[name] = max(lower, min(upper, value))
    return positions
