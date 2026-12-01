"""
arreglar_pesos.py  --  Hace que el cuerpo siga al esqueleto (pesos automáticos que SÍ funcionan)

PROBLEMA QUE ARREGLA
    La malla tiene los grupos de vértices con los nombres de los huesos, pero TODOS vacíos (0 pesos).
    Blender avisó "Bone Heat Weighting: failed to find solution for one or more bones" porque la malla
    viene partida en muchas piezas y con vértices duplicados (típico de modelos importados de IA/glTF).
    Con pesos vacíos, el esqueleto se mueve y la malla se queda quieta.

QUÉ HACE
    1. Crea una copia temporal de la malla con los vértices duplicados soldados.
    2. Calcula en esa copia los pesos automáticos (los mismos de Ctrl+P > Con pesos automáticos).
    3. Pasa esos pesos a TU malla original (cada vértice copia los del vértice más cercano).
    4. Pone el modificador Armature y borra la copia. Tu malla NO cambia de forma, ni UV ni materiales.

USO
    1. Abre tu .blend (haz una copia antes: Archivo > Guardar como).
    2. Pestaña Scripting -> Open -> este archivo -> Run Script.
    3. Sale un resumen en la consola (Window > Toggle System Console). Si dice OK, guarda con Ctrl+S.
    4. Prueba: modo Pose, selecciona upper_arm.L y pulsa R -> el brazo del cuerpo debe girar.
"""
import bpy
import bmesh
from mathutils import Quaternion, kdtree

MESH_NAME = "Mesh_0"
ARMATURE_NAME = "Armature"
SOLDAR_DIST = 1e-3          # distancia (unidades de Blender) para soldar vértices duplicados


def main():
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")

    ob = bpy.data.objects.get(MESH_NAME)
    arm = bpy.data.objects.get(ARMATURE_NAME)
    if ob is None or ob.type != "MESH":
        raise RuntimeError(f"No encuentro la malla '{MESH_NAME}'. Cambia MESH_NAME arriba.")
    if arm is None or arm.type != "ARMATURE":
        raise RuntimeError(f"No encuentro el esqueleto '{ARMATURE_NAME}'. Cambia ARMATURE_NAME arriba.")

    # Esqueleto en reposo para que los pesos se calculen sobre la pose original
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = Quaternion()
        pb.location = (0.0, 0.0, 0.0)
        pb.scale = (1.0, 1.0, 1.0)
    arm.data.pose_position = "POSE"
    bpy.context.view_layer.update()

    # Limpiar lo que había: modificadores Armature viejos y grupos vacíos
    for m in list(ob.modifiers):
        if m.type == "ARMATURE":
            ob.modifiers.remove(m)
    ob.vertex_groups.clear()

    # 1) Copia temporal soldada
    tmp_mesh = ob.data.copy()
    tmp = ob.copy()
    tmp.data = tmp_mesh
    tmp.name = "TMP_pesos"
    for m in list(tmp.modifiers):
        tmp.modifiers.remove(m)
    tmp.vertex_groups.clear()
    bpy.context.scene.collection.objects.link(tmp)
    bm = bmesh.new()
    bm.from_mesh(tmp.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=SOLDAR_DIST)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(tmp.data)
    bm.free()
    tmp.data.update()

    # 2) Pesos automáticos en la copia
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    tmp.select_set(True)
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    with bpy.context.temp_override(active_object=arm, object=arm,
                                   selected_objects=[tmp, arm], selected_editable_objects=[tmp, arm]):
        bpy.ops.object.parent_set(type="ARMATURE_AUTO", keep_transform=True)

    # 3) Pasar pesos a la malla original (vértice más cercano)
    tmp_names = {g.index: g.name for g in tmp.vertex_groups}
    for g in tmp.vertex_groups:
        ob.vertex_groups.new(name=g.name)
    kd = kdtree.KDTree(len(tmp.data.vertices))
    for v in tmp.data.vertices:
        kd.insert(v.co, v.index)
    kd.balance()
    for v in ob.data.vertices:
        _, idx, _ = kd.find(v.co)
        for g in tmp.data.vertices[idx].groups:
            if g.weight > 1e-6:
                ob.vertex_groups[tmp_names[g.group]].add([v.index], g.weight, "REPLACE")

    # 4) Modificador Armature y limpieza
    mod = ob.modifiers.new("Esqueleto", "ARMATURE")
    mod.object = arm
    bpy.data.objects.remove(tmp, do_unlink=True)
    bpy.data.meshes.remove(tmp_mesh)

    # Resumen
    sin_peso = 0
    for v in ob.data.vertices:
        if sum(g.weight for g in v.groups) < 1e-6:
            sin_peso += 1
    print("=" * 60)
    print(f"Malla '{ob.name}': {len(ob.data.vertices)} vértices, {len(ob.vertex_groups)} grupos, sin peso: {sin_peso}")
    print("Modificador Armature ->", mod.object.name)
    print("RESULTADO:", "OK, ya puedes guardar" if sin_peso == 0 else "REVISAR: quedaron vértices sin peso")
    print("=" * 60)
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm


main()
