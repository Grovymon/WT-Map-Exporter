"""Preflight Blender data, CDK configuration and staged cross-references."""
import math
import re
import bpy
from . import blk, materials, registry, splines


def validate(ctx, settings, entries, cdk, scale, log):
    issues = []
    reg = registry.Registry(cdk)
    if not entries:
        issues.append("Scene: nothing to export. Check visibility, selection and filters.")
    if settings.template != 'flat_location_4_tests':
        issues.append("Project: select flat_location_4_tests")
    for path in ('levels/flat_location_4_tests/flat_location_4_tests.level.blk',
                 'levels/flat_location_4_tests/heightmapLand/heightmapLand.plugin.blk',
                 'levels/flat_location_4_tests.blk','develop/assets/entities/rendinst_2lods/.folder.blk',
                 'develop/assets/_ri_collision_lod1.blk','dagored.cmd'):
        if not (cdk / path).is_file():
            issues.append(f"Project: missing {cdk / path}. Select the CDK root.")
    if not reg.has("LAND",settings.land):
        issues.append(f"Project: unknown LandClass {settings.land}. Choose a .land.blk ID.")
    if not math.isfinite(scale) or scale <= 0:
        issues.append("Project: set a positive map scale")
    if sum(e.kind == 'TERRAIN' for e in entries)>1:
        issues.append("Terrain: keep one heightfield. Mark other overhangs as Mesh.")
    names = set()
    seen = set()
    graph = ctx.evaluated_depsgraph_get()
    for e in entries:
        obj = e.obj
        try:
            blk.identifier(e.name)
            if e.name in names:
                raise ValueError(f"duplicate ID {e.name}. Clear or change WT ID")
            names.add(e.name)
            if e.kind not in {'MESH','ASSET','SPLINE','TERRAIN'}:
                raise ValueError("choose a supported WT object type")
            if not all(math.isfinite(v) for row in e.matrix for v in row) or abs(e.matrix.to_3x3().determinant()) < 1e-12:
                raise ValueError("invalid transform. Check scale and coordinates")
            if e.kind in {'ASSET','SPLINE'}:
                if not reg.has(e.kind,blk.identifier(e.asset)):
                    raise ValueError(f"unknown {e.kind} '{e.asset}'. Check CDK resource ID")
                if e.kind == 'SPLINE':
                    splines.export(obj,e.matrix,e.asset,scale,e.name)
                continue
            if obj.type != 'MESH':
                raise ValueError("convert to Mesh first")
            if e.kind == 'TERRAIN' and e.parent:
                raise ValueError("use a direct terrain mesh, not an instance")
            if e.kind == 'MESH':
                if not settings.geometry:
                    raise ValueError("enable Geometry or assign a stock ASSET")
                if not settings.materials or not settings.textures:
                    raise ValueError("custom DAGs require Materials and Textures. Enable both.")
                if e.collision == 'CUSTOM' and (not e.custom or e.custom.type != 'MESH' or e.custom == obj):
                    raise ValueError("assign a separate collision mesh")
                if e.asset in seen:
                    continue
                seen.add(e.asset)
            ev = obj.evaluated_get(graph)
            mesh = ev.data
            if not mesh.polygons or any(p.area < 1e-12 for p in mesh.polygons):
                raise ValueError("empty mesh or degenerate face. Clean geometry.")
            if any(not math.isfinite(v) for p in mesh.vertices for v in p.co):
                raise ValueError("nonfinite vertex. Repair mesh.")
            if e.kind == 'TERRAIN':
                continue
            if not mesh.uv_layers:
                issues.append(f"{obj.name}: unwrap UV0 before export")
            if not ev.material_slots:
                issues.append(f"{obj.name}: assign a Principled material")
            for slot in ev.material_slots:
                issues.extend(f"{obj.name}: {err}" for err in materials.validate_material(slot.material, obj))
        except (ValueError,TypeError) as exc:
            issues.append(f"{obj.name}: {exc}")
    if issues:
        for problem in issues:
            log("ERROR "+problem)
        raise ValueError(f"{len(issues)} issue(s). {issues[0]}")
    log(f"Validated {len(entries)} entries, {len(seen)} custom resources")


def check_files(stage, name, entries, settings, log):
    from .project import paths
    level, assets = paths(stage,name)
    land = level/'heightmapLand'
    if settings.generate:
        required = (level/(name+'.level.blk'),level.with_suffix('.blk'),land/'heightmap.r32.zst',
                    land/'heightmapLand.plugin.blk',land/'entities.blk',land/'splines.blk')
        for path in required:
            if not path.is_file():
                raise ValueError(f"Missing generated file {path}")
        main = required[0].read_text(encoding="utf-8-sig")
        if f'levels/{name}.bin' not in main:
            raise ValueError("Incorrect level exportPath")
    entity_text = (land/'entities.blk').read_text(encoding='utf-8')
    spline_text = (land/'splines.blk').read_text(encoding='utf-8')
    for e in entries:
        if e.kind == 'SPLINE' and f'blkGenName:t="{e.asset}"' not in spline_text:
            raise ValueError(f"{e.obj.name}: missing spline reference")
        if e.kind not in ('MESH','ASSET'):
            continue
        target = e.asset
        if e.kind == 'MESH':
            target = 'user_'+target
            for suffix in ['.lod00.dag'] + ([] if e.collision=='NONE' else ['.lod01.dag']):
                if not (assets/(e.asset+suffix)).is_file():
                    raise ValueError(f"Missing DAG: {target}{suffix}")
            if not (assets/'.folder.blk').is_file():
                raise ValueError(f"Missing registration: {target}")
        if settings.placement and f'entName:t="{target}"' not in entity_text:
            raise ValueError(f"{e.obj.name}: broken placement reference {target}")
    log("Verified generated file structure and entity/spline references")
