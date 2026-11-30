# spec.md — Gemelo Digital por Captura de Movimiento (Camino 1)

## 1. Objetivo
Webcam -> MediaPipe Pose (offline) -> filtro One Euro -> UDP/JSON -> Blender (Armature) y (b) ROS 2 (`sensor_msgs/JointState`).

## 2. Restricciones 
- MediaPipe se usa con `mp.solutions.pose`
- Se usan `pose_world_landmarks` (metros, origen en caderas), NO los normalizados [0,1]
  (la escala normalizada cambia si el usuario se acerca/aleja de la cámara).
- Blender no ejecuta un bucle bloqueante: usa Modal Operator + TIMER + socket no bloqueante.
- Orientaciones SIEMPRE como cuaterniones (sin Euler -> sin Gimbal Lock).
- UDP en lugar de TCP: un paquete viejo retransmitido es inútil; se prioriza latencia mínima.

## 3. Topología
Productor (`Producer.py`) --UDP 127.0.0.1:5005--> Blender (`Blender consumer.py`)
                         --UDP 127.0.0.1:5006--> Nodo ROS 2 (`Ros2joint publisher.py`)

## 4. Contrato de datos (JSON, 1 paquete = 1 frame)
```json
{"timestamp": 1698754321.05, "joint_id": "full_body",
 "landmarks": [{"id": 11, "x": 0.12, "y": -0.31, "z": -0.05, "v": 0.99}, "... 33 en total"]}
```
- Marco de coordenadas del paquete: MediaPipe world (+X derecha, +Y abajo, +Z hacia el fondo), metros.
- `timestamp` en segundos (time.time()); se usa para velocidad y filtro.
- Los landmarks que estén fuera del cuadro reciben `v = 0`; los consumidores ignoran
  landmarks con `v < 0.5`.

## 5. Transformaciones de ejes
| Destino | Fórmula desde MediaPipe (x, y, z) |
|---|---|
| Blender (X der, Y fondo, Z arriba) | (x, z, -y) |
| ROS REP 103 (X adelante, Y izq, Z arriba) | (-z, x, -y) |

## 6. Matemática
- Para una articulación B: v1 = P_A - P_B ; v2 = P_C - P_B.
- `theta = acos(v1·v2 / (|v1||v2|))`; codo, muñeca, cadera y rodilla usan
  `flexion = pi - theta`. Hombro usa `theta`; tobillo usa `theta - pi/2`.
- Se publican 12 articulaciones escalares (seis por lado): hombro, codo, muñeca,
  cadera, rodilla y tobillo. Son una aproximación 1-DoF por articulación.
- eje n = v1 × v2 ; cuaternión de v_rest a v_objetivo: eje = rest × objetivo, ángulo = acos(rest·objetivo)

## 7. Filtro One Euro (productor)
`fc_min` = 1.0 (más bajo = menos temblor en reposo), `beta` = 0.05 (más alto = menos retardo en movimiento rápido).

## 8. Comportamiento asíncrono / fallos
- Si no llega paquete en un tick: Blender mantiene la última pose (no se congela la GUI).
- Si se pierden N paquetes seguidos: el Armature queda "congelado" en la última pose válida.
- Landmarks con visibilidad < 0.5 se ignoran en ese frame.
- Si un landmark requerido es inválido, esa articulación conserva su último valor.
- Las posiciones ROS se limitan según los rangos del nodo y de `humanoid.urdf`.
- Los índices MediaPipe de lado izquierdo/derecho se mantienen fijos; no hay un
  clasificador adicional para detectar intercambios de lado durante oclusiones.
- ROS limita los 12 valores según sus rangos. Blender limita la flexión de codos y
  rodillas a 145°; los demás huesos no tienen todavía límites articulares explícitos.

## 9. Checklist de lanzamiento
1. `python Producer.py` (verificar webcam)  2. confirmar tráfico UDP
3. En entorno ROS 2: `python "Ros2joint publisher.py"`
4. Blender: Alt+P sobre `Blender consumer.py`.
5. Inspeccionar `/joint_states` con `ros2 topic echo /joint_states`.

El URDF incluido (`humanoid.urdf`) es un esqueleto cinemático sin mallas visuales.
La salida ROS 2 no se considera validada hasta ejecutar el nodo en un entorno ROS 2.