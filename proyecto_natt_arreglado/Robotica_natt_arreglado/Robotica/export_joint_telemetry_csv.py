"""Exporta telemetría de articulaciones a CSV sin ROS 2.

Escucha los paquetes UDP del Producer (puerto 5006), calcula ángulos por
producto punto y escribe joint_telemetry_ros.csv en esta misma carpeta.
"""
import csv
import json
import math
import socket
import time
from pathlib import Path

from joint_math import JOINT_NAMES, calculate_joint_positions, parse_landmarks

PORT = 5006
HOST = "127.0.0.1"
ACTIVE = set(JOINT_NAMES)
CSV_PATH = Path(__file__).resolve().parent / "joint_telemetry_ros.csv"

def main():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind((HOST, PORT))
    sock.setblocking(False)

    previous = {name: 0.0 for name in JOINT_NAMES}
    t_prev = None
    rows = 0
    print(f"Escuchando UDP {HOST}:{PORT}. Escribiendo en {CSV_PATH}")
    print("Ejecuta Producer.py en otra terminal. Ctrl+C para detener.")

    with CSV_PATH.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["timestamp", "joint_name", "position_rad", "velocity_rad_s"])
        f.flush()
        try:
            while True:
                data = None
                while True:
                    try:
                        data, _ = sock.recvfrom(65535)
                    except BlockingIOError:
                        break
                if not data:
                    time.sleep(0.01)
                    continue

                try:
                    pkt = json.loads(data)
                    t = float(pkt["timestamp"])
                    if not math.isfinite(t):
                        raise ValueError("timestamp no finito")
                    lms = parse_landmarks(pkt["landmarks"])
                except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
                    print(f"Paquete UDP inválido; se ignora: {exc}")
                    continue
                if t_prev is not None and t <= t_prev:
                    continue
                positions = calculate_joint_positions(lms, previous)
                dt = t - t_prev if t_prev is not None else 0.0
                for name in JOINT_NAMES:
                    if name not in ACTIVE:
                        continue
                    p = positions[name]
                    v = (p - previous[name]) / dt if dt > 0 else 0.0
                    writer.writerow([t, name, p, v])
                    rows += 1
                previous, t_prev = positions, t
                f.flush()
        except KeyboardInterrupt:
            print(f"\nDetenido. Filas escritas: {rows}. CSV: {CSV_PATH}")
        finally:
            sock.close()


if __name__ == "__main__":
    main()