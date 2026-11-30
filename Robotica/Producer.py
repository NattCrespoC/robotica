"""Productor: webcam -> MediaPipe (modelo local, sin URL) -> One Euro -> UDP."""
import json, socket, time
import cv2
import mediapipe as mp
from one_euro import OneEuro

PORTS = (5005, 5006)          # Blender, ROS 2
HOST = "127.0.0.1"
FC_MIN, BETA = 1.0, 0.05  # FC_MIN: suaviza reposo; BETA: más alto = menos retardo al moverse (alineado con spec.md)
TEAM_ID = None            # Minuto 8: ej. TEAM_ID = "equipo_01" para inyectar team_id en el JSON
VIS_MIN = 0.5

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
filters = [[OneEuro(FC_MIN, BETA) for _ in range(3)] for _ in range(33)]

pose = mp.solutions.pose.Pose(
    model_complexity=1,           # modelo empaquetado en pip
    smooth_landmarks=False,       # el suavizado lo hacemos nosotros (One Euro)
    min_detection_confidence=0.5,
    min_tracking_confidence=0.5,
)

cap = cv2.VideoCapture(0)
cap.set(cv2.CAP_PROP_FPS, 60)

try:
    while cap.isOpened():
        ok, frame = cap.read()
        if not ok:
            break
        t = time.time()
        res = pose.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        if res.pose_world_landmarks:      # metros, origen en caderas
            lms = []
            screen_landmarks = (
                res.pose_landmarks.landmark if res.pose_landmarks else None
            )
            for i, lm in enumerate(res.pose_world_landmarks.landmark):
                fx, fy, fz = (filters[i][k](v, t) for k, v in enumerate((lm.x, lm.y, lm.z)))
                visibility = lm.visibility
                if screen_landmarks is not None:
                    screen_lm = screen_landmarks[i]
                    if not (0.0 <= screen_lm.x <= 1.0 and 0.0 <= screen_lm.y <= 1.0):
                        visibility = 0.0
                lms.append({"id": i, "x": round(fx, 4), "y": round(fy, 4),
                            "z": round(fz, 4), "v": round(visibility, 2)})
            payload = {"timestamp": t, "joint_id": "full_body", "landmarks": lms}
            if TEAM_ID is not None:
                payload["team_id"] = TEAM_ID
            msg = json.dumps(payload).encode()
            for p in PORTS:
                sock.sendto(msg, (HOST, p))
            mp.solutions.drawing_utils.draw_landmarks(
                frame, res.pose_landmarks, mp.solutions.pose.POSE_CONNECTIONS)
        cv2.imshow("Productor (q para salir)", frame)
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break
finally:
    cap.release()
    cv2.destroyAllWindows()
    pose.close()