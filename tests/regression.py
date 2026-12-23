"""Run in factory-startup headless Blender with -- <cdk> <addon.zip>."""
import addon_utils,bpy,sys,tempfile,zipfile
from pathlib import Path
assert bpy.app.background
with tempfile.TemporaryDirectory() as td:
    root=Path(td).resolve()
    with zipfile.ZipFile(sys.argv[-1]) as z:
        z.extractall(root)
    sys.path.insert(0,td)
    mod=addon_utils.enable('wt_map_exporter',default_set=True)
    assert Path(mod.__file__).is_relative_to(root)
    from wt_map_exporter import pipeline,project
    ctx=bpy.context
    s=ctx.scene.wt_map
    s.cdk=sys.argv[-2]
    s.root=td
    s.resolution='128'
    cube=ctx.active_object
    cube.data.materials.clear()
    def fail(action,word):
        try:
            pipeline.run(ctx,action)
        except Exception as exc:
            assert word in str(exc),exc
            print('PASS reject',word)
        else:
            raise AssertionError(word)
    fail('VALIDATE','Principled')
    mat=bpy.data.materials.new('Check')
    mat.use_nodes=True
    cube.data.materials.append(mat)
    cube.wtme_id='test'
    other=cube.copy()
    ctx.collection.objects.link(other)
    other.location=(8,0,2)
    ctx.view_layer.update()
    fail('VALIDATE','duplicate')
    other.wtme_id='clone'
    assert bpy.ops.wtmap.run(action='FULL')=={'FINISHED'}
    level,assets=project.paths(root,s.name)
    ent=level/'heightmapLand/entities.blk'
    assert len(list(assets.glob('*.lod00.dag')))==1 and ent.read_text().count('entity{')==2
    assert '[8, 2, 0]' in ent.read_text()
    from wt_map_exporter.level_collision import chunks, DAG_ID,NODE,CHILDREN,OBJ,MESH
    import numpy as np
    def clips():
        payload=(level/'clipping/wtme_collision.dag').read_bytes()
        root=dict(chunks(payload[4:]))[DAG_ID]
        nodes=dict(chunks(dict(chunks(root))[NODE]))[CHILDREN]
        for _,raw in chunks(nodes):
            mesh=dict(chunks(dict(chunks(raw))[OBJ]))[MESH]
            nv=int.from_bytes(mesh[:2],'little')
            yield np.frombuffer(mesh,dtype='<f4',offset=2,count=nv*3).reshape(-1,3)
    centers=sorted(tuple(v.mean(axis=0)) for v in clips())
    assert centers==[(0,0,0),(8,2,0)],centers
    assert 'dag:t="wtme_collision.dag"' in (level/'clipping/clipping.plugin.blk').read_text()
    assert 'Collision plugin' not in (level/(s.name+'.level.blk')).read_text()
    print('PASS world collision and editor settings')
    print('PASS linked copies + XYZ')
    fail('FULL','Already exists')
    (level/'mine.txt').write_text('kept')
    orig=next(assets.glob('*.lod00.dag'))
    col=other
    cube.wtme_collision='CUSTOM'
    cube.wt_custom_collision=col
    cube.location.x=1
    ctx.view_layer.update()
    assert bpy.ops.wtmap.run(action='UPDATE')=={'FINISHED'}
    assert not orig.exists() and len(list(assets.glob('*.lod01.dag')))==1
    assert [tuple(v.mean(axis=0)) for v in clips()]==[(8,2,0)]
    assert ent.read_text().count('entity{')==1 and (level/'mine.txt').read_text()=='kept'
    assert list((root/'wtme_backups').rglob(orig.name))
    print('PASS custom collider, removed assets, unmanaged file, backup')
    ent.write_text('edited')
    fail('UPDATE','Manual edit')
    assert ent.read_text()=='edited'
    s.name='sel_test'
    cube.select_set(True)
    assert bpy.ops.wtmap.run(action='SELECTED')=={'FINISHED'}
    assert bpy.ops.wtmap.run(action='CONVERT')=={'FINISHED'}
    print('PASS selected and material conversion')
    addon_utils.disable('wt_map_exporter',default_set=True)
    print('REGRESSION PASS')
