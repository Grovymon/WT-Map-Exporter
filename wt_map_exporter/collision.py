"""Create a separate local-space collision source for CDK collision resources."""
from itertools import product
import bpy
import bmesh


def build(obj, mesh, mode, custom):
    if mode == 'AUTO':
        return mesh.copy()
    if mode == 'CUSTOM':
        if not custom or custom.type != 'MESH':
            raise ValueError(f"{obj.name}: choose a custom mesh")
        ev = custom.evaluated_get(bpy.context.evaluated_depsgraph_get())
        relative = obj.matrix_world.inverted() @ ev.matrix_world
        col = bpy.data.meshes.new_from_object(ev)
        col.transform(relative)
        if relative.to_3x3().determinant() < 0:
            col.flip_normals()
        return col
    if mode != 'BOX':
        raise ValueError(f"{obj.name}: invalid collision mode")
    lower, upper = zip(*[(min(v), max(v)) for v in zip(*(p.co for p in mesh.vertices))])
    bm = bmesh.new()
    try:
        bmesh.ops.create_cube(bm, size=1)
        for vert in bm.verts:
            for i in range(3):
                vert.co[i] = (upper[i]+lower[i])/2 + max(.01, upper[i]-lower[i])*vert.co[i]
        col = bpy.data.meshes.new("WT_Box")
        bm.to_mesh(col)
        return col
    finally:
        bm.free()
