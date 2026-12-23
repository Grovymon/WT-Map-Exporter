"""Snapshot evaluated placements before running any operators."""
from dataclasses import dataclass
from hashlib import sha256
from uuid import uuid4
import bpy


@dataclass
class Entry:
    obj: object
    matrix: object
    kind: str
    asset: str
    collision: str
    custom: object
    name: str
    parent: object


def short(value):
    return sha256(value.encode()).hexdigest()[:16]


def collect(ctx, settings, selected, persist, log):
    graph = ctx.evaluated_depsgraph_get()
    excluded = set()
    for col in bpy.data.collections:
        if col.get("wt_exclude"):
            excluded.update(col.all_objects)
    ignored = {getattr(o, 'wt_custom_collision', None) for o in bpy.data.objects}
    snapshots = []
    for inst in graph.object_instances:
        obj = inst.object.original
        parent = inst.parent.original if inst.is_instance and inst.parent else None
        if obj in ignored or obj in excluded or parent in excluded or obj.get("wt_exclude"):
            continue
        if parent and (parent.get("wt_exclude") or parent.get("wt_type") == "SKIP"):
            continue
        if selected and not (parent or obj).select_get():
            continue
        kind = obj.get("wt_type", "AUTO")
        if kind == "AUTO":
            kind = {"MESH":"MESH", "CURVE":"SPLINE"}.get(obj.type, "SKIP")
        if kind == "SKIP" or (kind == "TERRAIN" and not settings.terrain) or (kind == "SPLINE" and not settings.splines):
            continue
        if kind == 'ASSET' and not settings.placement:
            continue
        snapshots.append((obj, inst.matrix_world.copy(), kind, parent, tuple(inst.persistent_id)))
    ids, owners = {}, {}
    def uid(data):
        if data not in ids:
            value = data.get("wt_uuid")
            if data.library:
                value = short(data.library.filepath + data.name_full)
            if not isinstance(value, str) or not value or value in owners:
                if value:
                    log(f"WARNING: {data.name}: duplicate generated UUID repaired for copy")
                value = uuid4().hex
                if persist:
                    data['wt_uuid'] = value
            owners[value] = data
            ids[data] = value
        return ids[data]
    result = []
    for obj, matrix, kind, parent, pid in snapshots:
        key = uid(obj)
        name = obj.get("wt_id") or 'o_' + short(key)
        if parent:
            name += '_' + short(uid(parent)+str(pid))
        mode = obj.get("wt_collision","INHERIT")
        if mode == "INHERIT":
            mode = next((c.get("wt_collision") for c in obj.users_collection if c.get("wt_collision")), "AUTO")
        if not settings.collisions:
            mode = "NONE"
        custom = getattr(obj, "wt_custom_collision", None)
        asset = obj.get("wt_asset","").strip()
        if kind == 'MESH' and obj.type == 'MESH':
            unique = obj.modifiers or mode == 'CUSTOM' or any(m.link=='OBJECT' for m in obj.material_slots)
            asset = settings.name + '_' + short((key if unique else uid(obj.data))+mode)
        result.append(Entry(obj,matrix,kind,asset,mode,custom,name,parent))
    return result
