# Proyecto Robótica (Camino A) — versión arreglada

## Qué estaba mal y qué se arregló

- **Problema:** el esqueleto se movía pero el cuerpo se quedaba quieto. La malla `Mesh_0` tenía los 19 grupos de vértices con los nombres correctos pero **todos vacíos** (0 pesos en los 4227 vértices). Blender había avisado "Bone Heat Weighting: failed to find solution", porque la malla viene partida en 136 piezas y con 1432 vértices duplicados.
- **Arreglo:** se calcularon pesos automáticos sobre una copia soldada y se pasaron a la malla original. La forma, las UV y el material no cambiaron. El archivo arreglado es `figura final natt.blend` (el de esta carpeta).
- **Respaldo:** tu archivo original está en `respaldo_original/`, sin tocar.
- **Código:** `Producer.py`, `Blender consumer.py`, `joint_math.py` y el resto de `Robotica/` están igual que los enviaste. No hizo falta cambiarlos.

## Qué se comprobó

- Con el consumidor tal cual, cada paquete mueve la extremidad correcta: brazo izquierdo, brazo derecho, codo, y cada rodilla. El torso se queda quieto.
- Las 6 pruebas de `test_joint_math.py` pasan.
- El consumidor detecta los 9 huesos que necesita: `head`, `upper_arm.L/R`, `forearm.L/R`, `thigh.L/R`, `shin.L/R`.
- El formato del paquete de `Producer.py` coincide con el que lee el consumidor.

## Cómo ejecutarlo (Windows)

1. **Entorno** (solo si no tienes ya tu `.venv`; esta carpeta no lo incluye porque no se puede copiar entre computadoras):
   ```
   cd Robotica
   py -3.12 -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```
   Tu entorno anterior usaba Python 3.12 y `mediapipe 0.10.14`. Si una versión nueva da errores con `mp.solutions`, instala esa: `pip install mediapipe==0.10.14`.
2. **Productor** (cámara y MediaPipe), con el entorno activado, dentro de `Robotica`:
   ```
   python Producer.py
   ```
   Se cierra con la tecla `q`.
3. **Blender:** abre `figura final natt.blend` → pestaña **Scripting** → Open → `Robotica\Blender consumer.py` → **Alt+P** con el cursor sobre el editor de texto. En la consola aparecen los 9 huesos detectados.
   - Tecla **C** (con el cursor sobre Blender): calibra la pose neutral de pie y de frente.
   - Tecla **ESC**: detiene el consumidor.
4. **Telemetría sin ROS 2** (opcional): `python export_joint_telemetry_csv.py` escucha el puerto 5006 y escribe `joint_telemetry_ros.csv`.
5. **Pruebas:** `python -m unittest test_joint_math -v` (dentro de `Robotica`).

## Si el cuerpo vuelve a no seguir al esqueleto

1. Prueba a mano: modo Pose, selecciona `upper_arm.L` y pulsa **R**. Si el brazo del cuerpo no gira, faltan pesos.
2. Abre tu `.blend`, pestaña Scripting, abre `arreglar_pesos.py`, pulsa **Run Script** y guarda con Ctrl+S. Dentro del script, `MESH_NAME` y `ARMATURE_NAME` deben coincidir con los nombres de tu escena (`Mesh_0` y `Armature`).

## Versión de Blender

`figura final natt.blend` se guardó con Blender 5.3. Tu archivo original venía de una 5.2. Si tu Blender es más viejo y avisa de que el archivo es de una versión más nueva, abre `respaldo_original/figura final natt (original sin pesos).blend` y ejecuta `arreglar_pesos.py` sobre él.
