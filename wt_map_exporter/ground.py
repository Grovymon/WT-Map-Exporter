"""Translate the six packed Enshujyo terrain weight maps to Landscape genLayers."""
import struct
import numpy as np
from .textures import read_pixels, write_tga


def gray_tiff(path, data):
    height, width = data.shape
    tags = [(256,4,width),(257,4,height),(258,3,8),(259,3,1),(262,3,1),
            (273,4,8+2+9*12+4),(277,3,1),(278,4,height),(279,4,width*height)]
    with path.open('wb') as f:
        f.write(struct.pack('<2sHIH', b'II',42,8,len(tags)))
        for key, typ, val in tags:
            f.write(struct.pack('<HHII',key,typ,1,val))
        f.write(bytes(4))
        f.write(np.uint8(np.clip(data*255,0,255)).tobytes())


def layers(obj,land,assets,name,size,scale,log):
    nodes = obj.active_material.node_tree.nodes
    images = {n.image.name:n.image for n in nodes if n.type=='TEX_IMAGE' and n.image}
    config = land/'heightmapLand.plugin.blk'
    text = config.read_text(encoding="utf-8")
    assets.mkdir(parents=True,exist_ok=True)
    # This scene uses UV(0,0) at world (+500,+500). TIFF starts at (-X,+Z).
    axis = (np.arange(1024)+.5-512)*size/1024/scale
    src = np.floor((500-axis)*1024/1000).astype(int)
    valid = (src>=0)&(src<1024)
    src = np.clip(src,0,1023)
    blocks = []
    weights = np.stack([read_pixels(images[f'map_ensyujyo weight {i+1}'])[...,0] for i in range(6)])
    if weights.shape != (6,1024,1024):
        raise ValueError("Unexpected Enshujyo terrain mask size")
    dominant = weights.argmax(axis=0)
    for i, tile in enumerate((8,11,7,9,10,9)):
        base = f"{name}_surface_{i}"
        mask = (dominant[np.ix_(src,src)]==i) & valid[:,None] & valid[None,:]
        gray_tiff(land/(base+'.tif'), mask[::-1])
        color = read_pixels(images[f'diffuse-{i}.png'])
        # Landscape modulates base and detail using the same atlas.
        # Calibrated against the Enshujyo Blender and editor camera views.
        color[...,:3] *= (.64, .88, .83, .84, .64, .78)[i]
        color[...,3] = 1
        write_tga(assets/(base+'_c.tga'),color)
        phys = 'road' if i in (0,4,5) else 'soil'
        detail = 'biome_detail_asphalt_town_road_a_tex_r' if phys=='road' else 'detail_ground_dirt_r'
        cls = ['className:t="landClass"','detail{', f'  texture:t="{base}_c"',
               '  splattingmap:t="air_vietnam_grassfield_a_tex_m"',f'  size:p2={tile},{tile}', '  detailSize:r=5']
        for k in ('Red','Blue','Green','Black'):
            cls.extend([f'  detail{k}:t="{base}_c"',f'  detail2{k}:t="{detail}"',
                        f'  physMat{k}:t="{phys}"',f'  detailSize{k}:r={tile}'])
        (assets/(base+'.land.blk')).write_text('\n'.join(cls+['}']),encoding='utf-8')
        blocks.append(f"""
  layer{{
    name:t="{base}"
    lc1:t="{base}"
    mask_conv:i=1
    mask:t="{base}"
    writeDetTexThres:r=0.1
    writeLand1Thres:r=0.1
    writeLand2Thres:r=0.001
  }}""")
        log(f"Land {base} coverage {mask.mean():.3f}, {tile} m")
    idx=text.index('\n}',text.index('genLayers{'))
    config.write_text(text[:idx]+''.join(blocks)+text[idx:],encoding='utf-8')
