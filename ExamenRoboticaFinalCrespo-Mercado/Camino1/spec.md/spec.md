# spec.md — Gemelo Digital por Captura de Movimiento (Camino 1)

## 1. Objetivo
Webcam -> MediaPipe Pose (offline) -> filtro One Euro -> UDP/JSON -> (a) Blender (Armature) y (b) ROS 2 (`sensor_msgs/JointState`).

## 2. Restricciones (no negociables)
- MediaPipe se usa con `mp.solutions.pose` (modelo incluido en el paquete). **Prohibido** descargar modelos por URL.
- Se usan `pose_world_landmarks` (metros, origen en caderas), NO los normalizados [0,1]
  (la escala normalizada cambia si el usuario se acerca/aleja de la cámara).
- Blender NUNCA ejecuta `while True`. Se usa Modal Operator + TIMER + socket no bloqueante.
- Orientaciones SIEMPRE como cuaterniones (sin Euler -> sin Gimbal Lock).
- UDP en lugar de TCP: un paquete viejo retransmitido es inútil; se prioriza latencia mínima.

## 3. Topología
Productor (`Producer.py`) --UDP 127.0.0.1:5005--> Blender (`Blender consumer.py`)  
Productor (`Producer.py`) --UDP 127.0.0.1:5006--> Nodo ROS 2 (`Ros2joint publisher.py`)

## 4. Contrato de datos (JSON, 1 paquete = 1 frame)
```json
{"timestamp": 1698754321.05, "joint_id": "full_body",
 "landmarks": [{"id": 11, "x": 0.12, "y": -0.31, "z": -0.05, "v": 0.99}, "... 33 en total"]}
```
- Marco de coordenadas del paquete: MediaPipe world (+X derecha, +Y abajo, +Z hacia el fondo), metros.
- `timestamp` en segundos (`time.time()`); se usa para velocidad y filtro.
- Los 33 landmarks deben conservar `id`, `x`, `y`, `z`, `v`.

## 5. Transformaciones de ejes
| Destino | Fórmula desde MediaPipe (x, y, z) |
|---|---|
| Blender (X der, Y fondo, Z arriba) | `(x, z, -y)` |
| ROS REP 103 (X adelante, Y izq, Z arriba) | `(-z, x, -y)` |

## 6. Matemática
- `v1 = P_codo - P_hombro` ; `v2 = P_muñeca - P_codo`
- `cos(theta) = v1·v2 / (|v1||v2|)`  -> `flexión = pi - theta`
- Eje `n = v1 × v2`; cuaternión de `v_rest` a `v_objetivo`: `eje = rest × objetivo`, `ángulo = acos(rest·objetivo)`

## 7. Filtro One Euro (productor)
- `fc_min = 1.0` (más bajo = menos temblor en reposo).
- `beta = 0.05` (más alto = menos retardo en movimiento rápido).

## 8. Comportamiento asíncrono / fallos
- Si no llega paquete en un tick: Blender mantiene la última pose (no se congela la GUI).
- Si se pierden N paquetes seguidos: el Armature queda "congelado" en la última pose válida.
- Landmarks con visibilidad `< 0.5` se ignoran en ese frame.
- El consumidor debe drenar el socket y quedarse con el paquete más reciente para reducir latencia.

## 9. Requisitos del modelo 3D / Armature (obligatorio)
El modelo usado para retargeting **debe tener esqueleto/armature**; una malla sin rig no cumple Camino 1.

| Requisito | Criterio de aceptación |
|---|---|
| Malla volumétrica | Humanoide con volumen real cerrado (torso, cuello, brazos, antebrazos, manos, muslos, piernas, pies). No stick figure. |
| Armature/Rig | Debe existir un Armature con huesos nombrados/mapeables (Mixamo, Rigify u otro esquema documentado). |
| Skinning / Weight Painting | La malla debe estar emparentada al Armature con pesos funcionales; al flexionar codos/rodillas no debe desgarrarse la geometría. |
| Pose base | Definir y calibrar T-pose/A-pose/rest pose antes de iniciar captura. |
| Identidad | Para la rúbrica, el humanoide debe incorporar identidad/foto personal del estudiante (gemelo digital), no un avatar genérico sin rasgos. |
| Compatibilidad | El Armature activo debe ser el que recibe la animación; los huesos usados por el consumidor deben existir en el mapeo. |

### Estado de modelos revisados
- [robotica.blend](C:/Users/win/Downloads/Nueva%20carpeta%20(2)/Nueva%20carpeta%20(2)/robotica.blend): inspección binaria muestra señales de armature Mixamo (`mixamorig:*`), `OBArmature`/`ARArmature.001` y malla Tripo. **Pendiente validar en Blender GUI:** pesos, deformación, pose base y retargeting en vivo.
- [Figura3.blend](C:/Users/win/Downloads/Figura3.blend): inspección binaria **no muestra evidencia de armature/esqueleto** (sin `OBArmature`/`ARArmature`, sin huesos Mixamo, sin `pose.bones`/vertex groups visibles). Solo se observan señales de malla (`OBMesh_0.005`/`MEMesh_0.005`). **Conclusión:** esta figura no sirve para mocap/retargeting hasta agregarle rig (armature + parenting + weight painting).

## 10. Checklist de cumplimiento (Camino 1)
- [ ] `spec.md` actualizado y consistente con el código.
- [ ] Producer usa `mp.solutions.pose` y `pose_world_landmarks`.
- [ ] Producer/consumidor/ROS aplican regla de visibilidad `< 0.5`.
- [ ] One Euro configurado según spec (`fc_min=1.0`, `beta=0.05`) o justificar cambio.
- [ ] Blender consumer: Modal Operator + TIMER + socket no bloqueante + cuaterniones.
- [ ] ROS publica `/joint_states` con convención REP 103 y joints requeridos por la entrega.
- [ ] Modelo con armature activo, pesos limpios y pose base calibrada.
- [ ] Evidencia de ejecución: webcam, UDP, Blender animándose, ROS topic.
- [ ] Evidencia de defensa: bitácora de prompts, 4–6 commits progresivos, Live Code Mutation.

## 11. Brechas actuales detectadas (a resolver)
- [Producer.py](C:/Users/win/Downloads/Nueva%20carpeta%20(2)/Nueva%20carpeta%20(2)/Robotica/Producer.py): `BETA=0.5` difiere del valor de spec `0.05`; alinear o documentar justificación técnica.
- [Producer.py](C:/Users/win/Downloads/Nueva%20carpeta%20(2)/Nueva%20carpeta%20(2)/Robotica/Producer.py): envía landmarks aunque tengan visibilidad baja; el filtrado ocurre en Blender, pero falta política explícita en todo el pipeline.
- [Ros2joint publisher.py](C:/Users/win/Downloads/Nueva%20carpeta%20(2)/Nueva%20carpeta%20(2)/Robotica/Ros2joint%20publisher.py): `ACTIVE={"codo_der"}` por defecto; confirmar si la entrega exige más joints.
- [Ros2joint publisher.py](C:/Users/win/Downloads/Nueva%20carpeta%20(2)/Nueva%20carpeta%20(2)/Robotica/Ros2joint%20publisher.py): no filtra visibilidad `< 0.5`.
- [Figura3.blend](C:/Users/win/Downloads/Figura3.blend): **sin esqueleto/armature**; requiere rigging antes de usarse como gemelo digital.
- Falta evidencia de proceso/rúbrica: prompt log, commits progresivos, demo grabada, prueba de mutación en vivo.

## 12. Camino 2 (resumen para documentación)
Camino 2 es flujo industrial/freemium; no reemplaza el entendimiento técnico.

| Entregable | Descripción |
|---|---|
| Captura/fuente | Video procesado en Rokoko / QuickMagic / FreeMoCap u herramienta freemium equivalente. |
| Retargeting | Importar animación al humanoide en Blender, resolver T-pose/A-pose y escalado de eslabones. |
| Telemetría | Script en Blender que exporte `joint_telemetry_ros.csv` con marcas de tiempo y radianes. |
| Comparativa | Matriz comparativa Camino 1 vs Camino 2 (latencia, control, calidad, limitaciones). |
| Defensa | Explicar visión profunda, retargeting, offsets de pose base y extracción de telemetría. |

## 13. Checklist de lanzamiento
1. `python Producer.py` (verificar webcam y landmarks).
2. Confirmar tráfico UDP en 5005/5006.
3. `python Ros2joint publisher.py` y verificar `/joint_states`.
4. Abrir `.blend` con Armature activo y ejecutar `Blender consumer.py` (Alt+P).
5. Verificar que el modelo tenga esqueleto, pesos limpios y pose base calibrada antes de capturar.