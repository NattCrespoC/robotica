"""Consumidor Blender: Modal Operator + socket no bloqueante. Ejecutar con Alt+P.
Detecta automáticamente los huesos de tu armadura (Mixamo, Rigify, Tripo, etc.)."""
import bpy, socket, json, re, math
from mathutils import Vector, Quaternion

PORT = 5005
VIS_MIN = 0.5
SMOOTHING = 1.0  # 0.1 = muy suave/lento, 1.0 = sin suavizado extra (más respuesta)
_RUNNING_ID = None

# ====== QUÉ PARTES SE MUEVEN (edita solo esta línea) ======
# Opciones: "head", "arm_L", "arm_R", "leg_L", "leg_R"python Producer.py
# Para desactivar una parte, quítala del set. Ej: {"arm_L", "arm_R"} mueve solo brazos.
ACTIVE_GROUPS = {"head", "arm_L", "arm_R", "leg_L", "leg_R"}
# ===========================================================

# Si la detección automática falla, escribe aquí el nombre REAL de tu hueso.
# Ej: OVERRIDES = {"forearm.L": "L_Forearm", "head": "Head"}
OVERRIDES = {}

# (grupo, rol, landmark_inicio, landmark_fin, rol_padre)  -- ordenar padre -> hijo
# inicio/fin pueden ser un id o una tupla de ids (se promedian).
BONE_MAP = [
    ("head",  "head",        (11, 12), (7, 8), None),
    ("arm_L", "upper_arm.L", 11, 13, None), ("arm_L", "forearm.L", 13, 15, "upper_arm.L"),
    ("arm_R", "upper_arm.R", 12, 14, None), ("arm_R", "forearm.R", 14, 16, "upper_arm.R"),
    ("leg_L", "thigh.L", 23, 25, None),     ("leg_L", "shin.L", 25, 27, "thigh.L"),
    ("leg_R", "thigh.R", 24, 26, None),     ("leg_R", "shin.R", 26, 28, "thigh.R"),
]
MAX_FLEXION = {
    "forearm.L": math.radians(145), "forearm.R": math.radians(145),
    "shin.L": math.radians(145), "shin.R": math.radians(145),
}


# ---------- detección de nombres de huesos ----------
def _side(n):
    if "left" in n or re.search(r"(^|[._:\-])l($|[._\-])", n) or n.endswith("_l"):
        return "L"
    if "right" in n or re.search(r"(^|[._:\-])r($|[._\-])", n) or n.endswith("_r"):
        return "R"
    return None


def _role(n):
    if "head" in n and "top" not in n and "end" not in n:
        return "head"
    if any(k in n for k in ("shoulder", "clavicle", "hand", "finger", "thumb", "index",
                            "middle", "ring", "pinky", "toe", "foot", "twist")):
        return None
    if any(k in n for k in ("forearm", "lowerarm", "lower_arm", "fore_arm")):
        return "forearm"
    if any(k in n for k in ("upperarm", "upper_arm", "uparm")) or re.search(r"(^|[^a-z])arm($|[^a-z])", n) \
            or n.endswith("arm"):
        return "upper_arm"
    if any(k in n for k in ("upleg", "thigh", "upperleg", "upper_leg")):
        return "thigh"
    if any(k in n for k in ("calf", "shin", "lowerleg", "lower_leg")) or n.endswith("leg"):
        return "shin"
    return None


def resolve_bones(arm_obj):
    found = {}
    for b in arm_obj.pose.bones:
        n = b.name.lower()
        role = _role(n)
        if role == "head":
            found.setdefault("head", b.name)
        elif role:
            side = _side(n)
            if side:
                found.setdefault(f"{role}.{side}", b.name)
    found.update(OVERRIDES)
    needed = {r for _, r, _, _, _ in BONE_MAP}
    print("[mocap] Armature:", arm_obj.name)
    for r in sorted(needed):
        print(f"[mocap]   {r:14s} -> {found.get(r, '*** NO ENCONTRADO (usa OVERRIDES) ***')}")
    return found


# ---------- matemática ----------
def mp_to_blender(lm):
    """MediaPipe (+Y abajo, +Z fondo) -> Blender (+Z arriba, +Y fondo)."""
    return Vector((lm["x"], lm["z"], -lm["y"]))


def point(lms, ids):
    ids = ids if isinstance(ids, tuple) else (ids,)
    pts = [mp_to_blender(lms[i]) for i in ids]
    return sum(pts, Vector()) / len(pts)


def visible(lms, ids):
    ids = ids if isinstance(ids, tuple) else (ids,)
    return all(lms[i]["v"] >= VIS_MIN for i in ids)


def shortest_arc(a, b):
    """Cuaternión que lleva a -> b (eje = a x b, ángulo por producto punto)."""
    return a.normalized().rotation_difference(b.normalized())


def clamp_flexion(parent_direction, child_direction, max_flexion):
    """Limit a child segment's bend relative to its parent, preserving its bend plane."""
    toward_parent = -parent_direction.normalized()
    child_direction = child_direction.normalized()
    theta = toward_parent.angle(child_direction)
    flexion = math.pi - theta
    axis = toward_parent.cross(child_direction)
    if flexion <= max_flexion or axis.length < 1e-6:
        return child_direction
    target_theta = math.pi - max_flexion
    return Quaternion(axis.normalized(), target_theta - theta) @ toward_parent


class MOCAP_OT_listener(bpy.types.Operator):
    bl_idname = "wm.mocap_listener"
    bl_label = "Mocap UDP Listener"

    _timer = None
    _sock = None
    _arm = None
    _names = None

    def modal(self, context, event):
        if _RUNNING_ID != id(self):
            self.cancel(context)
            return {'CANCELLED'}
        if event.type == 'ESC':
            self.cancel(context)
            return {'CANCELLED'}
        if event.type == 'C' and event.value == 'PRESS':
            self._do_calib = True
            self.report({'INFO'}, "Calibrando pose neutral en el siguiente frame...")
            return {'RUNNING_MODAL'}
        if event.type == 'TIMER':
            data = None
            while True:                         # drenar cola, quedarse con el último
                try:
                    data, _ = self._sock.recvfrom(65535)
                except BlockingIOError:         # no bloquea la GUI
                    break
            if data:
                try:
                    self.apply(json.loads(data))
                except (ValueError, KeyError):
                    pass                        # paquete corrupto: se ignora
        return {'PASS_THROUGH'}

    def rest_dir(self, pb, role):
        """Dirección de reposo del hueso: hacia la cabeza de su hijo mapeado, o hacia su tail."""
        for _, r, _, _, parent in BONE_MAP:
            if parent == role and r in self._names:
                child = self._arm.data.bones.get(self._names[r])
                if child:
                    return child.head_local - pb.bone.head_local
        return pb.bone.tail_local - pb.bone.head_local

    def apply(self, pkt):
        lms = {l["id"]: l for l in pkt["landmarks"]}
        total = {}                              # rotación total (espacio armature) por rol
        directions = {}
        # Convierte direcciones del mundo Blender (ejes) al espacio local del armature,
        # por si el objeto Armature tiene rotación/escala en Object Mode.
        world_to_arm = self._arm.matrix_world.to_3x3().inverted_safe()
        for group, role, i0, i1, parent in BONE_MAP:
            if role not in self._names:
                continue
            pb = self._arm.pose.bones.get(self._names[role])
            if pb is None:
                continue
            pb.rotation_mode = 'QUATERNION'
            if group not in ACTIVE_GROUPS:
                pb.rotation_quaternion = Quaternion()   # apagado: vuelve a pose de reposo
                self._last_total.pop(role, None)
                self._last_dirs.pop(role, None)
                continue
            if not (visible(lms, i0) and visible(lms, i1)):
                if role in self._last_total:
                    total[role] = self._last_total[role]
                    last_direction = self._last_dirs.get(role)
                    if last_direction is not None:
                        directions[role] = last_direction
                continue
            target = world_to_arm @ (point(lms, i1) - point(lms, i0))
            if directions.get(parent) is not None and role in MAX_FLEXION:
                target = clamp_flexion(
                    directions[parent], target, MAX_FLEXION[role]
                )
            rest = self.rest_dir(pb, role)
            if target.length < 1e-4 or rest.length < 1e-6:
                if role in self._last_total:
                    total[role] = self._last_total[role]
                    last_direction = self._last_dirs.get(role)
                    if last_direction is not None:
                        directions[role] = last_direction
                continue
            q_arm = shortest_arc(rest, target)
            q_parent = total.get(parent, self._last_total.get(parent, Quaternion()))
            R = pb.bone.matrix_local.to_quaternion()
            target_quat = (R.inverted() @ (q_parent.inverted() @ q_arm) @ R).normalized()
            if self._do_calib:
                self._calib_local[role] = target_quat
            if role in self._calib_local:
                target_quat = (self._calib_local[role].inverted() @ target_quat).normalized()
            cur = pb.rotation_quaternion.normalized()
            if cur.dot(target_quat) < 0.0:
                target_quat.negate()  # evita giro largo por doble cobertura del cuaternión
            pb.rotation_quaternion = cur.slerp(target_quat, SMOOTHING)
            total[role] = q_arm
            self._last_total[role] = q_arm
            directions[role] = target.normalized()
            self._last_dirs[role] = directions[role]
        if self._do_calib:
            self._do_calib = False
            self.report({'INFO'}, "Pose neutral calibrada (frente a cámara)")

    def execute(self, context):
        global _RUNNING_ID
        obj = context.active_object
        if obj is None or obj.type != 'ARMATURE':
            obj = next((o for o in context.scene.objects if o.type == 'ARMATURE'), None)
        if obj is None:
            self.report({'ERROR'}, "No hay Armature en la escena")
            return {'CANCELLED'}
        self._arm = obj
        self._names = resolve_bones(obj)
        self._last_total = {}
        self._last_dirs = {}
        self._calib_local = {}   # rol -> quat local en pose neutral (frente a cámara)
        self._do_calib = False
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            self._sock.bind(("127.0.0.1", PORT))
        except OSError as exc:
            self._sock.close()
            self.report({'ERROR'}, f"No se pudo abrir UDP {PORT}: {exc}")
            return {'CANCELLED'}
        self._sock.setblocking(False)
        _RUNNING_ID = id(self)
        wm = context.window_manager
        self._timer = wm.event_timer_add(1 / 60, window=context.window)
        wm.modal_handler_add(self)
        self.report({'INFO'}, f"Mocap escuchando UDP {PORT} en {obj.name} (ESC para detener)")
        return {'RUNNING_MODAL'}

    def cancel(self, context):
        global _RUNNING_ID
        if _RUNNING_ID == id(self):
            _RUNNING_ID = None
        if self._timer is not None:
            context.window_manager.event_timer_remove(self._timer)
            self._timer = None
        if self._sock is not None:
            self._sock.close()
            self._sock = None


try:
    bpy.utils.unregister_class(MOCAP_OT_listener)   # permite recargar con Alt+P en vivo
except Exception:
    pass
bpy.utils.register_class(MOCAP_OT_listener)
bpy.ops.wm.mocap_listener()