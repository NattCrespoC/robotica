## 3. Checklist por minuto

### Minuto 1 - Identidad del humanoide y mapeo antropométrico
- Mostrar avatar 3D creado desde la foto personal.
- Justificar volumen 3D y topología.
- Si no se usó un humanoide propio desde cero, mostrar proceso en Blender.
- Mostrar jerarquía ósea/Armature y cómo se mapea a articulaciones anatómicas.

### Minuto 2 - SDD y contrato UDP
- Mostrar [spec.md](spec.md): objetivo, restricciones, topología, contrato, transformaciones, falla esperada.
- Explicar JSON UDP: `timestamp`, `joint_id`, `landmarks` con 33 puntos `id,x,y,z,v`.
- Aclarar que se usan `pose_world_landmarks` en metros, no landmarks normalizados.
- Explicar rol de Ingeniero de Contexto: definir spec, restricciones y contrato antes/delegando a IA.

### Minuto 3 - Matemática y arquitectura
- Vectores desde la articulación B: `v1 = P_A-P_B`, `v2 = P_C-P_B`; `theta = acos(v1·v2/(|v1||v2|))`.
- Codo, muñeca, cadera y rodilla: `flexion = pi - theta`; un miembro extendido da 0 rad. Hombro usa `theta`; tobillo usa `theta - pi/2`.
- ROS publica 12 posiciones escalares limitadas (hombro, codo, muñeca, cadera, rodilla y tobillo por lado); son una aproximación 1-DoF, no una captura completa de orientación 3D.
- Cuaterniones: rotación de `rest` a `target` con eje/ángulo o `rotation_difference`; evita Gimbal Lock.
- Conversión ejes: MediaPipe `(x,y,z)` -> Blender `(x,z,-y)`; MediaPipe -> ROS REP 103 `(-z,x,-y)`.
- Filtro One Euro: suaviza jitter en reposo y responde rápido en movimiento.
- Blender: Modal Operator + `Timer` + socket no bloqueante; no hay un bucle bloqueante que congele la interfaz.

### Minuto 4 - Demo en vivo
1. `python Producer.py`
2. Verificar webcam y ventana del productor.
3. Ejecutar `python "Ros2joint publisher.py"` en entorno ROS 2.
4. En Blender, abrir el `.blend`, seleccionar Armature y ejecutar `Blender consumer.py` con Alt+P.
5. Moverse frente a cámara: el avatar debe seguir sin congelar Blender.

### Minuto 5 - Camino 2
- Herramienta evaluada: Rokoko Video / QuickMagic / FreeMoCap.
- Problema T-Pose vs A-Pose: ajustar pose de descanso o mapa de huesos antes de retargeting.
- Retargeting: mapear hueso fuente -> hueso destino, conservar dirección/rotación relativa, compensar longitudes distintas.

### Minuto 6 - ROS 2 y comparativa
- Camino 1: publica `sensor_msgs/JointState` en `/joint_states`.
- Telemetría CSV: [Ros2joint publisher.py](Ros2joint%20publisher.py) escribe `joint_telemetry_ros.csv`.
- Comparar Camino 1 vs Camino 2: latencia, precisión, costo, aplicabilidad física.

### Minuto 7 - Cierre
- Errores superados: jitter, inversión de ejes, bloqueo GUI, pérdida de paquetes, nombres de huesos.
- Viabilidad: prototipo de captura; para robot real faltan validación ROS 2 en vivo, calibración, seguridad y un URDF con geometría/inercia adecuadas.

## 4. Respuestas rápidas para preguntas probables

### ¿Qué es un cuaternión?
Un cuaternión es una representación matemática de rotación 3D con cuatro componentes: `q = (w, x, y, z)`, donde `w` es la parte escalar y `(x,y,z)` el eje vectorial escalado. Sirve para rotar vectores/huesos sin los problemas típicos de los ángulos de Euler.

**Por qué lo usamos aquí:** en [Blender consumer.py](Blender%20consumer.py) calculamos la rotación con `a.rotation_difference(b)` y aplicamos `pb.rotation_quaternion = ...`, evitando Gimbal Lock y permitiendo interpolación suave con `slerp`.

### ¿Qué es Gimbal Lock y por qué los cuaterniones lo evitan?
Gimbal Lock ocurre cuando se usan Euler (X,Y,Z) y dos ejes se alinean, perdiendo un grado de libertad. Los cuaterniones representan la orientación como una rotación única en 3D, sin esa secuencia dependiente de ejes, por lo que evitan la pérdida de grado de libertad.

### ¿Cómo hago que solo gire la cabeza?
En [Blender consumer.py](Blender%20consumer.py), cambiar:

```python
ACTIVE_GROUPS = {"head", "arm_L", "arm_R", "leg_L", "leg_R"}
```

por:

```python
ACTIVE_GROUPS = {"head"}
```

Esto deja activos solo los huesos del grupo `head`; los demás se resetean a reposo en el código.

### ¿Cómo cambio los parámetros del One Euro?
En [Producer.py](Producer.py):

```python
FC_MIN, BETA = 1.0, 0.05
```

- `FC_MIN`: frecuencia de corte mínima. Más bajo = más suavizado en reposo, pero más retardo.
- `BETA`: sensibilidad a la velocidad. Más alto = responde más rápido en movimiento, pero puede dejar pasar más jitter.

En [one_euro.py](one_euro.py) también existe `d_cutoff` (cutoff del derivado), por defecto `1.0`.

### ¿Qué hace el filtro One Euro?
Es un filtro pasa-bajos adaptativo. Cuando el movimiento es lento, baja la frecuencia de corte para eliminar temblor/jitter. Cuando el movimiento es rápido, sube la frecuencia de corte para reducir latencia/retardo.

### ¿Por qué UDP y no TCP?
UDP prioriza baja latencia. En teleoperación, un paquete viejo retransmitido por TCP ya no sirve; es mejor perder un frame y usar el más reciente. Por eso [Producer.py](Producer.py) envía con `socket.SOCK_DGRAM`.

### ¿Qué pasa si se pierde un paquete?
El consumidor Blender drena el socket y se queda con el último paquete válido. Si no llega dato en un tick, mantiene la última pose; la GUI no se congela porque el socket es no bloqueante y el procesamiento va en `modal()` con `TIMER`.

### ¿Por qué Blender no usa `while True`?
Porque bloquearía el hilo principal de Blender y congelaría la interfaz. La solución es un `Modal Operator` que atiende eventos `TIMER` y lee el socket en modo no bloqueante.

### ¿Por qué usan `pose_world_landmarks` y no los normalizados?
`pose_world_landmarks` está en metros y con origen en caderas, más estable para cinemática 3D. Los landmarks normalizados `[0,1]` cambian con la distancia del usuario a la cámara y la posición en imagen, lo que distorsiona escala/profundidad.

### ¿Qué contiene el JSON enviado por UDP?
Un frame con:

```json
{
  "timestamp": 1698754321.05,
  "joint_id": "full_body",
  "landmarks": [
    {"id": 11, "x": 0.12, "y": -0.31, "z": -0.05, "v": 0.99}
  ]
}
```

Son 33 landmarks de MediaPipe Pose. `v` es visibilidad.

### ¿Cómo convierten coordenadas MediaPipe a Blender?
En [Blender consumer.py](Blender%20consumer.py):

```python
return Vector((lm["x"], lm["z"], -lm["y"]))
```

MediaPipe: +X derecha, +Y abajo, +Z fondo. Blender: +X derecha, +Y fondo, +Z arriba.

### ¿Cómo convierten a ROS REP 103?
En [Ros2joint publisher.py](Ros2joint%20publisher.py):

```python
return -landmark["z"], landmark["x"], -landmark["y"]
```

REP 103: +X adelante, +Y izquierda, +Z arriba.

### ¿Cómo se calcula el ángulo de las articulaciones ROS?
Se forman dos vectores desde la articulación B: `v1 = P_A-P_B`, `v2 = P_C-P_B`. Para codo, muñeca, cadera y rodilla se calcula `pi - theta`, de modo que un miembro extendido produce 0 rad. Hombro y tobillo usan offsets específicos. Se limitan los valores y se publican 12 joints (hombro, codo, muñeca, cadera, rodilla y tobillo por lado).

### ¿Qué es `sensor_msgs/JointState`?
Es el mensaje estándar de ROS para estado de articulaciones. Incluye `name`, `position`, `velocity`, `effort` y `header.stamp`. En este proyecto se publican nombres y posiciones; velocidad se deriva por diferencia temporal.

### ¿Cómo se relaciona con URDF?
[`humanoid.urdf`](humanoid.urdf) define 12 joints revolutos con los mismos nombres que `msg.name`, además de joints fijos para el torso. Es un modelo cinemático sin geometría visual; se debe verificar en ROS 2 antes de afirmar que la integración fue probada.

El publicador ROS limita sus 12 valores y el URDF declara los mismos rangos. En Blender se limita la flexión de codos y rodillas a 145°. Estos límites son de demostración, no una certificación de seguridad para hardware.

### ¿Qué es T-Pose y A-Pose?
- **T-Pose**: brazos extendidos horizontalmente, formando una T.
- **A-Pose**: brazos ligeramente caídos, formando una A.

Importa porque el retargeting asume una pose de referencia. Si el esqueleto fuente y destino tienen distinta pose base, hay que compensar offsets para que el movimiento no salga girado.

### ¿Qué es retargeting?
Es transferir movimiento de un esqueleto fuente a otro destino con distinta proporción/nombres/pose base. Se mapea huesos equivalentes y se ajustan rotaciones y longitudes para conservar la intención del movimiento.

### ¿Cómo funciona el retargeting en este proyecto?
[Blender consumer.py](Blender%20consumer.py) detecta nombres de huesos por heurística (`resolve_bones`), obtiene dirección de reposo, calcula dirección objetivo desde landmarks, obtiene cuaternión de rotación con `shortest_arc`, lo convierte al espacio local del hueso y aplica `slerp`.

### ¿Qué pasa con landmarks de baja visibilidad?
Si un landmark tiene visibilidad `< 0.5` o está fuera del cuadro, se ignora para las articulaciones que lo usan; estas mantienen el último valor válido.

## 5. Chuleta para Minuto 8 (mutaciones en vivo)

### A. Solo girar la cabeza
Archivo: [Blender consumer.py](Blender%20consumer.py)

```python
ACTIVE_GROUPS = {"head"}
```

Efecto: solo se actualiza el grupo `head`; brazos y piernas vuelven a pose de reposo.

### B. Cambiar suavizado / retardo (One Euro)
Archivo: [Producer.py](Producer.py)

```python
FC_MIN, BETA = 1.0, 0.05
```

- Subir `BETA` (ej. `0.5`): responde más rápido, pero puede temblar.
- Bajar `FC_MIN` (ej. `0.2`): más suave en reposo, pero más lag.

### C. Inyectar `team_id` en JSON
Archivo: [Producer.py](Producer.py)

```python
TEAM_ID = "equipo_01"
```

El payload incluirá `team_id`. Útil para demostrar modificación del contrato.

### D. Invertir eje de codo / dirección
Archivo: [Blender consumer.py](Blender%20consumer.py), función `mp_to_blender` o signo del vector target. Ejemplo conceptual:

```python
target = world_to_arm @ (point(lms, i1) - point(lms, i0))
target.x *= -1  # inversión de eje X (solo como prueba)
```

Efecto: el movimiento se espeja/invierte en ese eje. Explicar qué eje se invirtió y por qué.

### E. Cambiar puerto UDP
Archivos: [Producer.py](Producer.py) y [Blender consumer.py](Blender%20consumer.py) / [Ros2joint publisher.py](Ros2joint%20publisher.py). Deben coincidir productor-consumidor.

### F. Elegir articulaciones en el exportador CSV sin ROS
Archivo: [export_joint_telemetry_csv.py](export_joint_telemetry_csv.py)

```python
ACTIVE = set(JOINT_NAMES)
```

El nodo ROS publica las 12 articulaciones por defecto. El exportador CSV permite filtrar
las filas con `ACTIVE`; la telemetría no valida por sí sola el movimiento en un robot.

## 6. Matriz comparativa sugerida (llenar con datos reales)

| Criterio | Camino 1: Python + MediaPipe + Blender/ROS | Camino 2: Freemium (Rokoko/QuickMagic/FreeMoCap) |
|---|---|---|
| Latencia | Baja/media; depende de webcam, CPU y filtro. Medir FPS y retardo percibido. | Media; depende de nube/procesamiento/exportación. |
| Precisión | Buena para prototipo; sensible a oclusiones y visibilidad. | Puede ser mejor en pose estimation/retargeting según herramienta. |
| Costo | Bajo: Python, MediaPipe, Blender; ROS 2 open source. | Freemium: gratis con límites, funciones avanzadas pueden costar. |
| Control técnico | Alto: control total de contrato, filtros, ejes, URDF. | Medio/bajo: depende de caja negra del servicio. |
| Aplicabilidad física | Alta para prototipado/HIL si se calibra y mapea a URDF. | Útil para animación; integración física requiere exportación/retargeting adicional. |
| Reproducibilidad | Alta si se fija spec y entorno. | Depende de versión/plataforma/licencia. |

## 7. Comandos rápidos

```powershell
# Instalar dependencias Python
python -m pip install -r requirements.txt

# Ejecutar productor
python Producer.py

# Ejecutar publicador ROS 2 (en entorno ROS 2 configurado)
python "Ros2joint publisher.py"
```

En Blender: abrir escena con Armature, abrir [Blender consumer.py](Blender%20consumer.py) en Text Editor y ejecutar con `Alt+P`. `ESC` detiene el listener; `C` calibra pose neutral.