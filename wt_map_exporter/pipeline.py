"""Blender to editable CDK project transaction."""
import os
from pathlib import Path
import tempfile
import re
import traceback
import bpy
from . import blk, geometry, materials, placement, project, registry, splines, terrain, tools, validation
from .logging_io import Journal


def _build(stage, cdk, settings, entries, scale, log, progress, cache):
    s = settings
    level, assets = project.paths(stage,s.name)
    land = level/'heightmapLand'
    if s.generate:
        project.create(cdk,stage,s.name,s.template,s.size)
    else:
        land.mkdir(parents=True)
    heights = next((e.obj for e in entries if e.kind=='TERRAIN'),None)
    if s.generate or heights:
        if not s.generate:
            config = 'heightmapLand.plugin.blk'
            (land/config).write_bytes((cdk/'levels'/s.template/'heightmapLand'/config).read_bytes())
        terrain.export(heights,land,s.size,int(s.resolution),scale,s.land,log)
        if heights and heights.get('wt_ground_profile') == 'ensyujyo':
            from .ground import layers
            layers(heights,land,assets,s.name,s.size,scale,log)
    progress(28)
    written = set()
    objects, roads = [], []
    for i, e in enumerate(entries):
        log(f"{e.kind}: {e.obj.name} -> {e.name}, {e.asset}")
        if e.kind == 'SPLINE':
            roads.append(splines.export(e.obj,e.matrix,e.asset,scale,e.name))
        if e.kind in ('MESH','ASSET'):
            target = e.asset
            if e.kind == 'MESH':
                if not written:
                    registry.register(cdk,assets)
                if target not in written:
                    geometry.export_object(e.obj,assets,target,collision=e.collision,custom=e.custom,log=log,cache=cache)
                    written.add(target)
                target = 'user_'+target
            if s.placement:
                objects.append(blk.placement(e.name,target,e.matrix,scale))
        progress(28+int(60*(i+1)/len(entries)))
    ent = land/'entities.blk'
    tail = ent.read_text(encoding="utf-8-sig") if s.generate else ''
    ent.write_text(''.join(objects)+tail, encoding="utf-8")
    (land/'splines.blk').write_text(''.join(roads),encoding="utf-8")
    if s.generate and s.collisions and s.placement and written:
        from . import level_collision
        proxies = None
        if heights and heights.get('wt_ground_profile') == 'ensyujyo':
            from . import enshu_walls
            auto = [(e.name,e.obj,e.asset) for e in entries if e.kind=='MESH' and e.collision=='AUTO']
            proxies = level_collision.enshu_proxies(bpy.context.scene.objects,
                ((name,obj) for name,obj,_ in auto))
            enshu_walls.reinforce(assets,auto,proxies,log)
        level_collision.build(level,assets,log,proxies=proxies)
    log(f"{len(objects)} placements, {len(written)} DAG resources, {len(roads)} curves")
    validation.check_files(stage,s.name,entries,s,log)
    progress(93)


def _convert(entries, folder, log):
    geometry.ensure_dag4blend()
    folder.mkdir(parents=True)
    done = set()
    converted = []
    try:
        for e in entries:
            if e.kind != 'MESH' or e.asset in done:
                continue
            done.add(e.asset)
            ev = e.obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
            sources = [slot.material.original for slot in ev.material_slots]
            for i, src in enumerate(sources):
                mat = materials.convert_material(src,folder,e.asset,log,obj=e.obj,slot=i)
                converted.append(mat)
                mat.use_fake_user = True
                for index in (0,2):
                    tex = mat.dagormat.textures
                    tex[f'tex{index}'] = str(folder / tex[f'tex{index}'])
        if not done:
            raise ValueError("No Mesh objects to convert")
    except Exception:
        for mat in converted:
            bpy.data.materials.remove(mat)
        raise
    log(f"Converted {len(converted)} materials in {folder}")


def run(context, action):
    s = context.scene.wt_map
    cdk = Path(bpy.path.abspath(s.cdk)).resolve()
    root = Path(bpy.path.abspath(s.root)).resolve() if s.root else cdk
    if action == 'LOGS':
        if not s.logfile or not Path(s.logfile).is_file():
            raise ValueError("No log yet")
        os.startfile(s.logfile)
        return s.logfile
    if not re.fullmatch('[a-z][a-z0-9_]{1,39}',s.name) or Path(s.name).is_reserved():
        raise ValueError("Map ID: 2–40 lowercase ASCII letters, digits or _, starting with a letter")
    if action == 'FOLDER':
        folder = project.paths(root,s.name)[0]
        os.startfile(str(folder if folder.is_dir() else root))
        return str(folder)
    log = Journal(s,root)
    wm = context.window_manager
    wm.progress_begin(0,100)
    try:
        log(f"{action} {s.name} | Blender {bpy.app.version_string} | CDK {cdk} | output {root}")
        if action == 'OPEN':
            tools.open_editor(cdk,root,s.name,log)
        else:
            if action not in {'VALIDATE','FULL','UPDATE','SELECTED','CONVERT'}:
                raise ValueError("Unknown action")
            if context.mode != 'OBJECT':
                raise ValueError("Switch to Object Mode")
            if not s.cdk or not cdk.is_dir() or not root.is_dir():
                raise ValueError("Select existing CDK and output directories")
            update = action == 'UPDATE'
            exporting = action in {'FULL','UPDATE','SELECTED'}
            if exporting:
                project.check(root,s.name,update)
                if update and not s.generate:
                    raise ValueError("Enable Generate Level Project to update a map")
            scale = s.scale * context.scene.unit_settings.scale_length
            entries = placement.collect(context,s,action=='SELECTED',exporting,log)
            validation.validate(context,s,entries,cdk,scale,log)
            wm.progress_update(12)
            if action == 'VALIDATE' and project.manifest_path(root,s.name).exists():
                project.check(root,s.name,True)
            if action == 'CONVERT':
                _convert(entries,root/'wtme_materials'/s.name/log.stamp,log)
            if exporting:
                with tempfile.TemporaryDirectory(dir=root,prefix='.wtme_stage_') as tmp:
                    stage = Path(tmp)
                    cache = {}
                    try:
                        _build(stage,cdk,s,entries,scale,log,wm.progress_update,cache)
                    finally:
                        for mat in cache.values():
                            bpy.data.materials.remove(mat)
                    project.commit(stage,root,s.name,update,log)
                if s.open_after and s.generate:
                    try:
                        tools.open_editor(cdk,root,s.name,log)
                    except Exception as exc:
                        log(f"WARNING: project saved. Editor launch failed: {exc}")
        wm.progress_update(100)
        result = (f"Готово. Предупреждений: {log.warnings}" if s.lang=='RU'
                  else f"Done. Warnings: {log.warnings}")
        log(result)
        return result
    except Exception as exc:
        log(f"ERROR: {exc}")
        if s.developer:
            log(traceback.format_exc())
        raise
    finally:
        wm.progress_end()
