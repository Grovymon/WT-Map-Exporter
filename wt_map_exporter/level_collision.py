"""Bake per-placement CDK collision DAGs from WTME's one-node local resources.

DAG IDs and layouts follow dag4blend constants.py, exporter/writer.py and
exporter/exporter.py. The CDK Collision plugin reads the RCVSHADOW flag.
"""
import re
import struct
import numpy as np

DAG_ID = 0x1A474144
NODE, TM, DATA, OBJ, CHILDREN = 1, 1, 2, 4, 7
MESH, BIGMESH, RCVSHADOW = 1, 2, 4
IDENTITY = np.eye(4,3,dtype='<f4')


def chunks(data):
    i = 0
    while i < len(data):
        size, kind = struct.unpack_from('<II',data,i)
        if size < 4 or i+size+4 > len(data):
            raise ValueError('Invalid collision DAG chunk')
        yield kind, data[i+8:i+size+4]
        i += size+4


def chunk(kind, raw):
    return struct.pack('<II',len(raw)+4,kind)+raw


def read_mesh(path):
    data = memoryview(path.read_bytes())
    if struct.unpack_from('<I',data)[0] != DAG_ID:
        raise ValueError(f'Invalid DAG {path}')
    main = dict(chunks(data[4:]))[DAG_ID]
    root = dict(chunks(main))[NODE]
    nodes = list(chunks(dict(chunks(root))[CHILDREN]))
    if len(nodes)!=1 or nodes[0][0]!=NODE:
        raise ValueError(f'Expected a single WTME collision mesh in {path}')
    fields = dict(chunks(nodes[0][1]))
    local = np.frombuffer(fields[TM],dtype='<f4').reshape(4,3)
    kind, buf = next(chunks(fields[OBJ]))
    if kind not in (MESH,BIGMESH):
        raise ValueError(f'Not a mesh: {path}')
    width = 2 if kind==MESH else 4
    idx = '<u'+str(width)
    nv = int(np.frombuffer(buf,dtype=idx,count=1)[0])
    verts = np.frombuffer(buf,dtype='<f4',count=nv*3,offset=width).reshape(nv,3)
    pos = width+nv*12
    nf = int(np.frombuffer(buf,dtype=idx,count=1,offset=pos)[0])
    dtype = np.dtype([('v',idx,(3,)),('s','<u4'),('m','<u2')])
    faces = np.frombuffer(buf,dtype=dtype,offset=pos+width,count=nf)['v']
    if not nv or not nf or faces.max()>=nv:
        raise ValueError(f'Bad indices or empty collision: {path}')
    return verts @ local[:3] + local[3], faces


def placements(text):
    for body in re.findall(r'(?m)^entity\s*\{([^}]+)\}', text):
        ref = re.search(r'entName:t="user_([a-zA-Z0-9_]+)"',body)
        if not ref:
            continue
        name = re.search(r'(?m)^\s*name:t="([\w.-]+)"',body)[1]
        rows = re.search(r'tm:m=(.*)',body)[1]
        tm = np.fromstring(re.sub(r'[\[\],]',' ',rows),sep=' ',dtype='<f4').reshape(4,3)
        yield name, ref[1], tm


def encode_node(index, name, verts, faces, *, flags=RCVSHADOW, tm=IDENTITY):
    # Static clipping vertices already use world axes. RI nodes use dag4blend axes.
    if len(verts)>=65536 or len(faces)>=65536:
        raise ValueError(f'{name}: split collider into smaller chunks')
    rec = np.zeros(len(faces),dtype=[('v','<u2',(3,)),('s','<u4'),('m','<u2')])
    rec['v'] = faces
    geo = (struct.pack('<H',len(verts)) + verts.astype('<f4').tobytes() +
           struct.pack('<H',len(faces)) + rec.tobytes() + b'\0')
    info = struct.pack('<HHI',index,0,flags) + name.encode('ascii')
    return chunk(NODE,chunk(DATA,info)+chunk(TM,tm.tobytes())+chunk(OBJ,chunk(MESH,geo)))


def enshu_proxies(objects, instances):
    """Use authored LOD1 meshes only where model family and transform agree."""
    lods = {}
    def family(o):
        return re.split(r'[.( ]',o.name.lower())[0]
    for obj in objects:
        key = family(obj)
        if obj.type=='MESH' and '_lod_' in key and '_lod_02' not in key:
            lods.setdefault(key.replace('_lod_','_'),[]).append(obj)
    result = {}
    for name,obj in instances:
        for lod in lods.get(family(obj),[]):
            if max(abs(x) for r in (obj.matrix_world-lod.matrix_world) for x in r) > .0001:
                continue
            mesh = lod.data
            mesh.calc_loop_triangles()
            xyz = np.empty(len(mesh.vertices)*3, dtype='f')
            mesh.vertices.foreach_get('co',xyz)
            ids = np.empty(len(mesh.loop_triangles)*3, dtype='i')
            mesh.loop_triangles.foreach_get('vertices',ids)
            result[name] = xyz.reshape(-1,3)[:,[0,2,1]], ids.reshape(-1,3)[:,[0,2,1]]
            break
    return result


def build(level, assets, log=print, *, require_all=False, proxies=None):
    """Build only meshes with an explicit collision LOD. Stock RIs remain native."""
    text = (level/'heightmapLand/entities.blk').read_text(encoding='utf-8-sig')
    nodes, count, tris = [], 0, 0
    for name, asset, tm in placements(text):
        src = assets/(asset+'.lod01.dag')
        if not src.is_file():
            if require_all:
                raise FileNotFoundError(src)
            continue
        verts, faces = proxies[name] if proxies and name in proxies else read_mesh(src)
        verts = verts @ tm[:3] + tm[3]
        if not np.isfinite(verts).all():
            raise ValueError(f'{name}: invalid collision transform')
        if np.linalg.det(tm[:3])<0:
            faces = faces[:,::-1]
        # Weld texture/normal seams, remove collapsed triangles.
        verts, ids = np.unique(verts,axis=0,return_inverse=True)
        faces = ids.reshape(-1)[faces]
        a,b,c = verts[faces].transpose(1,0,2)
        faces = faces[np.linalg.norm(np.cross(b-a,c-a),axis=1)>1e-8]
        if proxies:
            # The source contains coplanar reversed duplicates on foliage cards.
            # Keep one geometric surface in the static ray tracing mesh.
            _, unique = np.unique(np.sort(faces,axis=1),axis=0,return_index=True)
            faces = faces[np.sort(unique)]
        if not len(faces):
            raise ValueError(f'{name}: empty world-space collider')
        count += 1
        tris += len(faces)
        for i in range(0,len(faces),20000):
            used, remap = np.unique(faces[i:i+20000],return_inverse=True)
            label = name if not i else f'{name}_{i}'
            nodes.append(encode_node(len(nodes)+1,label,verts[used],remap.reshape(-1,3)))
    if not nodes:
        return
    clip = level/'clipping'
    target = clip/'wtme_collision.dag'
    root = chunk(DATA,struct.pack('<HHI',65535,len(nodes),0))+chunk(CHILDREN,b''.join(nodes))
    target.write_bytes(struct.pack('<I',DAG_ID)+chunk(DAG_ID,chunk(NODE,root)+chunk(0,b'')))
    profile = clip/'clipping.plugin.blk'
    cfg = profile.read_text(encoding='utf-8-sig')
    if not re.search(r'EditClipPlugNames\s*\{[^}]*name:t="DAG files"',cfg):
        cfg = cfg.replace('EditClipPlugNames{','EditClipPlugNames{\n  name:t="DAG files"')
    if 'dag:t="wtme_collision.dag"' not in cfg:
        cfg = 'dag:t="wtme_collision.dag"\n'+cfg
    profile.write_text(cfg,encoding='utf-8')
    main = level/(level.name+'.level.blk')
    cfg = main.read_text(encoding='utf-8-sig')
    cfg = re.sub(r'(?m)^[ \t]*name:t="(?:\(srv\) Render instance entities|Collision plugin)"\n','',cfg)
    main.write_text(cfg,encoding='utf-8')
    log(f'Level collision: {count} placements, {len(nodes)} nodes, {tris} triangles, {target.stat().st_size} bytes')
    return count
