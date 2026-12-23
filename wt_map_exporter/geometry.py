"""Local DAGs via the installed dag4blend, with Blender state restoration."""
import bpy
import addon_utils
import shutil
from . import materials, collision as colliders


def ensure_dag4blend():
    if not hasattr(bpy.types.Material, "dagormat"):
        if not addon_utils.enable('dag4blend', default_set=True):
            raise RuntimeError("Install and enable dag4blend in Blender Preferences")
    from dag4blend.helpers.getters import get_preferences
    prefs = get_preferences()
    if not prefs.projects:
        prefs.projects.add().name = "WT"
        prefs.project_active = '0'


def _single_dag(temp, path):
    # dag4blend's generic operator scans every object against a list on each
    # export. Use its same serializer for one detached mesh in large scenes.
    from dag4blend.exporter import exporter as dag
    class Single:
        modifiers = mopt = False
        normals = True
        def __getattr__(self, key):
            return getattr(dag.DagExporter,key).__get__(self)
    exporter = Single()
    exporter.last_index = 0
    exporter.nodes = []
    exporter.materials = {}
    exporter.textures = []
    writer = exporter.writer = dag.writer.DagWriter()
    before = set(bpy.data.objects)
    writer.open(str(path))
    try:
        writer.writeHeader(dag.DAG_ID)
        root = exporter.createRootNode()
        chunk = writer.beginChunk(dag.DAG_ID)
        if exporter.enumerate([temp],[temp],root,bpy.context.scene)==-1:
            raise ValueError(f"{temp.name}: dag4blend rejected mesh")
        exporter.saveTextures()
        exporter.saveMaterials()
        exporter.saveNodes(root)
        writer.endChunk(chunk)
        writer.endChunk(writer.beginChunk(dag.DAG_END))
    finally:
        writer.close()
        for copy in set(bpy.data.objects)-before:
            if not copy.users_collection and copy.get('og_name')==temp.name:
                data = copy.data
                bpy.data.objects.remove(copy,do_unlink=True)
                if not data.users:
                    bpy.data.meshes.remove(data)


def _write(mesh, path, name, mats, fast):
    layer = bpy.context.view_layer
    indices = [p.material_index for p in mesh.polygons]
    mesh.materials.clear()
    for mat in mats:
        mesh.materials.append(mat)
    for poly, index in zip(mesh.polygons, indices):
        poly.material_index = index if len(mats) > 1 else 0
    temp = bpy.data.objects.new(name, mesh)
    try:
        if fast:
            _single_dag(temp,path)
        else:
            bpy.context.scene.collection.objects.link(temp)
            layer.update()
            for o in layer.objects:
                if o.select_get():
                    o.select_set(False)
            temp.select_set(True)
            layer.objects.active = temp
            bpy.ops.export_scene.dag(filepath=str(path), limits='Sel.Joined', modifiers=False,
                                     normals=True, mopt=False)
        buf = path.read_bytes()
        if not buf.startswith(b'DAG') or b'simple_aces' not in buf or b'_c' not in buf:
            raise RuntimeError(f"{path}: DAG texture or shader missing")
    finally:
        bpy.data.objects.remove(temp, do_unlink=True)


def export_object(obj, directory, asset, scale=1, collision='AUTO', custom=None, log=print, cache=None):
    ensure_dag4blend()
    layer = bpy.context.view_layer
    active = layer.objects.active
    fast = len(bpy.data.objects)>400
    selected = [] if fast else [o for o in layer.objects if o.select_get()]
    if fast and not obj.modifiers and not obj.data.shape_keys:
        ev, mesh = obj, obj.data.copy()
    else:
        graph = bpy.context.evaluated_depsgraph_get()
        ev = obj.evaluated_get(graph)
        mesh = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=graph)
    mats = []
    col = None
    try:
        if not mesh.polygons or not mesh.uv_layers:
            raise ValueError(f"{obj.name}: add faces and UVs")
        sources = [s.material.original if s.material else None for s in ev.material_slots]
        for i, material in enumerate(sources):
            shared = cache is not None and material and material.get('wt_shared_atlas')
            if shared and material in cache:
                mats.append(cache[material])
                continue
            converted = materials.convert_material(material, directory, asset, log, obj=obj, slot=i)
            mats.append(converted)
            if shared:
                cache[material] = converted
        if not mats:
            raise ValueError(f"{obj.name}: assign a material")
        if collision not in ('NONE','AUTO'):
            col = colliders.build(obj, mesh, collision, custom)
            if not col.polygons:
                raise ValueError(f"{obj.name}: empty collision")
        visual = directory / (asset + '.lod00.dag')
        _write(mesh, visual, asset, mats, fast)
        if collision == 'AUTO':
            shutil.copyfile(visual,directory / (asset+'.lod01.dag'))
        if col:
            _write(col, directory / (asset + '.lod01.dag'), asset+'_col', mats[:1], fast)
        log(f"DAG {obj.name} -> {asset} ({len(mesh.polygons)} faces, collision {collision})")
    finally:
        for data in (mesh, col):
            if data:
                bpy.data.meshes.remove(data)
        for mat in mats:
            if not cache or mat not in cache.values():
                bpy.data.materials.remove(mat)
        for o in selected:
            o.select_set(True)
        if not fast:
            layer.objects.active = active
