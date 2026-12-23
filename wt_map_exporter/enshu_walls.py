"""Solid backing for one-sided Enshujyo facades in both CDK collision paths."""
import re
import struct
import numpy as np
from . import level_collision as clip


def footprints(model):
    # Local X/Z sections in metres, inset from wall planes. Keep the visual
    # mesh for roofs, detail, doors, fences and anything outside these cores.
    def box(x0,z0,x1,z1,top,base=0):
        return [(x0,z0),(x1,z0),(x1,z1),(x0,z1)],base,top

    if model=='buill01':
        # Recessed garage doors on the -Z side, deeper recess to their right.
        return [box(-7.04,-6.32,7.19,7.19,14.18),
                box(-6.19,-6.91,1.96,-6.23,3.75)]
    if model in ('shop03','shop04','shop06'):
        return [([(-7.06,-6.97),(4.15,-6.97),(6.83,-4.29),(6.83,7.13),(-7.06,7.13)],
                 0,14.21 if model=='shop03' else 9.48)]
    if model in ('house01','house02'):
        parts=[box(-5.75,-4.35,5.63,4.61,3.91),
               box(5.5,-1.69,6.96,4.61,3.91),
               box(-5.75,-4.35,5.04,4.61,7.41,3.8)]
        if model=='house02':
            parts=[([(z,-x) for x,z in p],lo,hi) for p,lo,hi in parts]
        return parts
    if model in ('house03','house04'):
        parts=[box(-4.74,-3.83,4.29,6.65,7.32),
               box(-4.58,-6.29,2.01,-3.72,4.25)]
        if model=='house04':
            parts=[([(-x,z) for x,z in reversed(p)],lo,hi) for p,lo,hi in parts]
        return parts
    if model=='schoold':
        # Leave the through-passage clear up to the underside of the slab.
        return [box(-7.71,-7.61,.43,7.61,16.9),
                box(7.54,-7.61,7.75,7.61,16.9),
                box(.33,-7.61,7.63,7.61,16.9,4.36)]
    if model=='aparta':
        return [box(-20.87,-5.58,20.87,2.88,12.85)]+[
            box(a,2.77,b,5.82,12.85) for a,b in
            [(-20.87,-15.1),(-12.9,-1.1),(1.1,12.9),(15.1,20.87)]]
    simple={
        'shop01':(-4.94,-6.72,4.94,6.98,8.35),
        'shop02':(-4.63,-6.48,4.63,6.98,8.32),
        'shop05':(-4.05,-6.01,4.05,6.24,7.55),
        'house05':(-10.11,-13.98,9.85,14.19,27.65),
        'soko01':(-3.28,-5.62,3.19,4.32,5.02),
        'schoola':(-19.7,-7.57,19.7,7.57,16.9),
        'schoolb':(-7.71,-7.61,7.71,7.61,16.9),
        'schoolc':(-7.61,-7.61,7.61,7.61,16.9),
        'schoolgym':(-21.18,-21.18,21.18,21.11,11.8),
    }
    return [box(*simple[model])] if model in simple else []


def shells(parts):
    vertices, faces = [], []
    for polygon,low,high in parts:
        ring=np.array(polygon,dtype=float)
        centre=ring.mean(axis=0)
        # Separate skins survive face welding and backface rejection. The
        # inner skin faces the interior. Each footprint is convex and CCW.
        for inset in (0.,.04):
            start=len(vertices)
            n=len(ring)
            points=ring+(centre-ring)*inset/np.max(abs(centre-ring),axis=0)
            for y in (low+inset,high-inset):
                vertices.extend((x,y,z) for x,z in points)
            tris=[]
            for i in range(n):
                j=(i+1)%n
                tris.extend([(i,i+n,j),(j,i+n,j+n)])
            for i in range(1,n-1):
                tris.extend([(0,i,i+1),(n,n+i+1,n+i)])
            if inset:
                tris=[t[::-1] for t in tris]
            faces.extend(np.asarray(tris)+start)
    return np.asarray(vertices,dtype='<f4'),np.asarray(faces,dtype=np.int32)


def combine(source,extra):
    v,f=source
    return np.vstack((v,extra[0])),np.vstack((f,extra[1]+len(v)))


def reinforce(assets,instances,proxies,log=print):
    count=0
    written={}
    for name,obj,asset in instances:
        family=re.split(r'[.( ]',obj.name.lower())[0]
        match=re.fullmatch(r'map_(?:enshujyo|enshujo)_([a-z0-9]+)_(?:ymm|nkd)',family)
        if not match:
            continue
        parts=footprints(match[1])
        if not parts:
            continue
        extra=shells(parts)
        if asset not in written:
            src=clip.read_mesh(assets/(asset+'.lod00.dag'))
            # Reject an unrelated mesh renamed to match a known building.
            if (np.any(extra[0].min(0)<src[0].min(0)-.12) or
                    np.any(extra[0].max(0)>src[0].max(0)+.12)):
                raise ValueError(f'{obj.name}: Enshujyo collision profile outside mesh')
            v,f=combine(src,extra)
            # Match the reflected node basis of the visual DAG. Swap vertex
            # axes back as well so the resulting local positions stay fixed.
            node=clip.encode_node(1,asset+'_col',v[:,[0,2,1]],f,flags=7,
                                  tm=clip.IDENTITY[:,[0,2,1]])
            root=clip.chunk(clip.DATA,struct.pack('<HHI',65535,1,0))+clip.chunk(clip.CHILDREN,node)
            data=clip.chunk(clip.NODE,root)+clip.chunk(0,b'')
            (assets/(asset+'.lod01.dag')).write_bytes(
                struct.pack('<I',clip.DAG_ID)+clip.chunk(clip.DAG_ID,data))
            written[asset]=family
        if written[asset]!=family:
            raise ValueError(f'Conflicting collision profiles for {asset}')
        if name in proxies:
            proxies[name]=combine(proxies[name],extra)
        count+=1
    log(f'Enshujyo reinforced buildings: {count} placements, {len(written)} resources')
    return count
