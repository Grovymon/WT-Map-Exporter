"""Run in Blender background with --factory-startup --python tests/demo.py.
Use -- --render to also create the camera reference image. No add-on is needed.
"""
from pathlib import Path
from math import cos, sin, pi, radians, exp
from tempfile import TemporaryDirectory
import sys
import bpy
import numpy as np
from mathutils import Vector, Euler

if not bpy.app.background:
    raise RuntimeError("Run from a fresh Blender background process.")
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
out = Path(__file__).resolve().parent
scene.render.engine = 'CYCLES'
scene.cycles.samples = 8
scene.cycles.use_denoising = True
scene.render.resolution_x = 1600
scene.render.resolution_y = 1000
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.use_stamp_filename = False
scene.render.use_stamp_date = False
scene.render.filepath = '//blender.png'
scene.world = bpy.data.worlds.new("Sky")
scene.world.color = (.58, .69, .88)
scene.render.film_transparent = False
scene.render.use_file_extension = True
scene.render.fps = 24


def collection(name):
    group = bpy.data.collections.new(name)
    scene.collection.children.link(group)
    return group


terrain = collection('01 Landscape')
district = collection('02 Clock square')
furniture = collection('03 Street furniture')
native = collection('04 CDK assets - proxy meshes')
preview = collection('05 Preview only')
preview['wt_exclude'] = True


def material(name, rgb, roughness=.66, metal=0.):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*rgb, 1)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = mat.diffuse_color
    shader.inputs['Roughness'].default_value = roughness
    shader.inputs['Metallic'].default_value = metal
    return mat


def enamel():
    """Packed RGBA image with a cream compass star and transparent corners."""
    size = 256
    y, x = np.mgrid[-1:1:complex(size), -1:1:complex(size)]
    radius = np.hypot(x, y)
    star = np.sqrt(abs(x)) + np.sqrt(abs(y)) < .89
    image = np.zeros((size, size, 4), dtype=np.float32)
    image[..., :3] = [.012, .24, .26]
    image[star | ((radius > .84) & (radius < .91)), :3] = [1., .86, .59]
    image[..., 3] = np.where(radius < .96, 1., 0.)
    img = bpy.data.images.new('Compass', size, size, alpha=True)
    img.pixels.foreach_set(image.ravel())
    with TemporaryDirectory() as temp:
        img.filepath_raw = str(Path(temp) / 'compass.png')
        img.file_format = 'PNG'
        img.save()
        img.pack()
    img.filepath_raw = '//compass.png'
    mat = material("Compass enamel", (.02, .38, .32))
    tree = mat.node_tree
    tex = tree.nodes.new('ShaderNodeTexImage')
    tex.image = img
    tex.location = (-460, 220)
    for source, dest in [('Color', 'Base Color'), ('Alpha', 'Alpha')]:
        tree.links.new(tex.outputs[source], tree.nodes['Principled BSDF'].inputs[dest])
    return mat


stone = material('Limestone', (.77, .666, .46))
stucco = material('Plaster', (.828, .702, .52))
roof = material('Terracotta', (.61, .127, .045))
deep = material('Slate', (.045, .088, .102), .42, .3)
copper = material('Verdigris', (.049, .289, .28), .36, .44)
glass = material('Azure', (.04, .14, .2), .18)
sunny = material('Saffron', (.88, .352, .045))
grass = material('Lawn', (.185, .35, .117))
leaf = material('Tree crowns', (.062, .23, .102))
road = material('Road', (.119, .13, .14))
chalk = material('Chalk', (.893, .836, .67))
water = material('Water', (.04, .465, .57), .12)
badge = enamel()


class Mesh:
    """Small architectural primitives with a separate UV island per face."""
    def __init__(self):
        self.vertices, self.faces, self.materials = [], [], []

    def shape(self, verts, faces, mat):
        start = len(self.vertices)
        self.vertices.extend(verts)
        for f in faces:
            self.faces.append(tuple(v + start for v in f))
            self.materials.append(mat)

    def box(self, pos, size, mat, rot=(0, 0, 0)):
        rotation = Euler(rot).to_matrix()
        verts = []
        for dz in (-1, 1):
            for dx, dy in [(-1,-1), (1,-1), (1,1), (-1,1)]:
                local = Vector((dx*size[0], dy*size[1], dz*size[2])) * .5
                verts.append(Vector(pos) + rotation @ local)
        self.shape(verts, [(3,2,1,0), (4,5,6,7), (0,1,5,4), (1,2,6,5),
                           (2,3,7,6), (3,0,4,7)], mat)

    def drum(self, pos, r, h, mat, top=None, sides=20, rot=(0,0,0)):
        if top is None:
            top = r
        rotation = Euler(rot).to_matrix()
        verts = []
        for radius, z in [(r, 0), (top, h)]:
            for i in range(sides):
                a = 2*pi*i/sides
                verts.append(Vector(pos)+rotation @ Vector((radius*cos(a),radius*sin(a),z)))
        faces = [tuple(reversed(range(sides))), tuple(range(sides,sides*2))]
        for i in range(sides):
            j = (i+1) % sides
            faces.append((i,j,j+sides,i+sides))
        self.shape(verts, faces, mat)

    def finish(self, name):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.vertices, [], self.faces)
        mesh.update()
        uv = mesh.uv_layers.new(name='UVMap')
        slots = {}
        for face, mat in zip(mesh.polygons, self.materials):
            if mat.name not in slots:
                slots[mat.name] = len(mesh.materials)
                mesh.materials.append(mat)
            face.material_index = slots[mat.name]
            count = len(face.vertices)
            for i, loop in enumerate(face.loop_indices):
                if count == 4:
                    point = [(0,0),(1,0),(1,1),(0,1)][i]
                else:
                    a = 2*pi*i/count
                    point = (.5+.5*cos(a), .5+.5*sin(a))
                uv.data[loop].uv = point
        return mesh


def place(data, label, group, location, kind="MESH", rot=0, collision="AUTO", asset=None):
    obj = bpy.data.objects.new(label, data)
    group.objects.link(obj)
    obj.location = location
    obj.rotation_euler.z = radians(rot)
    obj['wt_type'] = kind
    obj['wt_collision'] = collision
    if asset:
        obj['wt_asset'] = asset
    return obj


def elevation(x, y):
    if abs(x) <= 42 and -29 < y < 46:
        return 10.
    return 10 + max(0, min(1, (y-46)/26)) * (
        17*exp(-((x-55)**2 + (y-97)**2)/5600)
        + 19*exp(-((x+58)**2 + (y-80)**2)/3100)
    ) + max(0,min(1, (abs(x)-45)/20))*8*exp(-((abs(x)-75)**2+(y-38)**2)/1200)


grid = [-256] + list(range(-160,161,4)) + [256]
land = bpy.data.meshes.new('Heights')
n = len(grid)
land.from_pydata([(x,y,elevation(x,y)) for y in grid for x in grid], [],
                 [(v,v+1,v+1+n,v+n) for v in range(n*(n-1)) if (v+1) % n])
land.materials.append(grass)
uv = land.uv_layers.new()
for loop in land.loops:
    x,y,z = land.vertices[loop.vertex_index].co
    uv.data[loop.index].uv = (x/512+.5,y/512+.5)
for p in land.polygons:
    p.use_smooth = True
place(land, 'Garden hill', terrain, (0,0,0), 'TERRAIN')
path = bpy.data.curves.new('Seafront route', 'CURVE')
path.dimensions = '3D'
route = path.splines.new('POLY')
route.points.add(4)
for point, x in zip(route.points, [-130,-50,0,50,130]):
    point.co = (x,-10,10,1)
place(path, 'Promenade', terrain, (0,0,0), 'SPLINE', asset='decal_asphalt_road_highway')
paving = Mesh()
paving.box((0,-10,.014), (260,14.2,.025), road)
for i in range(-26,27):
    paving.box((i*4.5,-10,.032), (2,.14,.012), chalk)
for y in [-15.35,-4.65]:
    paving.box((0,y,.031),(260,.19,.01),chalk)
place(paving.finish('Road preview'), 'Spline preview', preview, (0,0,10), 'SKIP')

# Terraced square and stone inlay
base = Mesh()
base.box((0,0,.08),(45,27,.24),stone)
for x in [-19.5,-12,12,19.5]:
    base.box((x,0,.207),(.19,26,.016),deep)
for y in [-12,12]:
    base.box((0,y,.21),(39,.16,.02),deep)
base.drum((0,-2,.2),6,.038,deep,sides=48)
base.drum((0,-2,.238),5.73,.02,stucco,sides=48)
place(base.finish('Quay'), 'Quay', district, (0,10.6,10), collision='BOX')


def house(name, color):
    m = Mesh()
    m.box((0,0,4),(10,8,8),color)
    m.box((0,0,.42),(10.18,8.17,.77),stone)
    m.box((0,0,4.2),(10.2,8.2,.23),chalk)
    m.box((0,0,7.88),(10.38,8.42,.24),chalk)
    for s in (-1,1):
        m.box((0,s*2.15,8.99),(10.7,4.9,.27),roof,(-s*radians(25),0,0))
    m.box((0,0,10.03),(10.8,.4,.32),roof)
    m.box((-3,1.8,9.3),(.8,.8,2.7),stone)
    for s in (-1,1):
        m.box((s*5.02,0,8.8),(.13,2.83,2.83),color,(pi/4,0,0))
        for y in (-2.25,0,2.25):
            for z in (2.24,6.12):
                m.box((s*5.04,y,z),(.15,1.28,1.9),deep)
                m.box((s*5.13,y,z),(.11,.08,1.9),chalk)
    for x in (-3.29,-1.1,1.1,3.29):
        m.box((x,-4.06,6.15),(1.4,.15,2.05),glass)
        m.box((x,-4.15,6.15),(.07,.08,2.05),chalk)
        m.box((x,-4.13,5.08),(1.7,.32,.13),chalk)
    for x in (-3.02,0,3.02):
        m.box((x,-4.1,1.96),(2.63,.18,2.8),deep)
        m.box((x,-4.21,2.18),(2.38,.05,2),glass)
        m.box((x,-4.25,2.15),(.09,.08,2.4),chalk)
    for i in range(15):
        shade = chalk if i%2 else copper
        m.box(((i-7)*.64,-4.83,3.6),(.64,1.76,.11),shade,(.35,0,0))
        m.box(((i-7)*.64,-5.64,3.17),(.64,.1,.33),shade)
    return m.finish(name)


shop = house('Shop',stucco)
for x in (-17.2,17.2):
    place(shop, 'Bookshop', district, (x,21,10), collision='BOX')
bakery = house('Bakery', sunny)
for x in (-20.7,20.7):
    place(bakery,'Bakery',district,(x,8,10),rot=-90 if x>0 else 90,collision='BOX')
tower = Mesh()
tower.box((0,0,7.65),(8,7.2,15.3),stucco)
tower.box((0,0,1),(8.3,7.4,1.97),stone)
for z in (5,10,14.95):
    tower.box((0,0,z),(8.48,7.69,.36),chalk)
tower.drum((0,0,15.28),6.2,4.46,copper,top=1.2,sides=4,rot=(0,0,pi/4))
tower.drum((0,0,19.74),.63,2,sunny,top=.12,sides=8)
for i in range(4):
    a = i*pi/2
    distance = 3.63 if i%2==0 else 4.03
    radial = Vector((sin(a),-cos(a),0))
    for offset, radius, mat in [(0,1.87,deep),(.13,1.6,chalk)]:
        tower.drum(radial*(distance+offset)+Vector((0,0,12.42)),radius,.13,mat,
                   sides=32,rot=(pi/2,0,a))
    for r,l in [(.6,1.24),(-1.04,.89)]:
        pos = radial*(distance+.32)+Vector((cos(a)*sin(r)*l/2,sin(a)*sin(r)*l/2,12.42+cos(r)*l/2))
        tower.box(pos,(.15,.12,l),deep,(0,r,a))
    for offset in (-2.45,0,2.45):
        pos = radial*distance + Vector((cos(a)*offset,sin(a)*offset,7.55))
        tower.box(pos,(1.13,.21,2.72),deep,(0,0,a))
tower.box((0,-3.69,2),(2.92,.17,4.1),deep)
tower.box((0,-3.85,4.17),(3.49,.78,.28),copper)
place(tower.finish('Clock tower'),'Clock tower',district,(0,19.64,10))
fountain = Mesh()
for z,r,h,mat in [(0,3.6,.24,deep),(.24,3.34,.62,stucco),(.86,3.03,.046,water),
                  (.9,.64,1.43,copper),(2.33,1.29,.21,stone),(2.54,.18,.87,sunny)]:
    fountain.drum((0,0,z),r,h,mat,sides=32)
place(fountain.finish('Fountain'),'Fountain',furniture,(0,8.6,10.26))
flag = Mesh()
flag.box((0,0,3.1),(.1,.1,6.2),deep)
flag.box((1.36,0,5),(2.7,.025,2.7),badge)
flag_mesh = flag.finish('Compass flag')
for x in (-10,7.35):
    place(flag_mesh,'Compass flag',furniture,(x,.7,10.2),collision='NONE')

tree = Mesh()
tree.drum((0,0,0),.24,8,deep,sides=8)
tree.drum((0,0,3.1),2.48,3.5,leaf,top=3.37,sides=9)
tree.drum((0,0,6.6),3.37,5.83,leaf,top=.4,sides=9)
birch = tree.finish('Birch proxy')
for x,y in [(s*x,y) for s in (-1,1) for x,y in [(12,1),(9,14),(30,16),(29,27),(18,36),(5,38),(33,-23)]]:
    place(birch,'Birch',native,(x,y,10),'ASSET',asset='tree_birch_medium_a')
lamp = Mesh()
lamp.drum((0,0,0),.128,8,deep,sides=8)
lamp.box((0,0,8.1),(.5,.8,.42),chalk)
lamp_mesh = lamp.finish('Lamp proxy')
for x in (-24,-14,0,14,24):
    place(lamp_mesh,'Street lamp',native,(x,-2,10.2),'ASSET',asset='american_lamp_post_high_a')
for x in (-34,34):
    obj = place(shop,'Suburban house',native,(x,4,10),'ASSET',asset='sided_house_2_floor_a')
    obj.scale = (1.36,1.31,1.0)

sun = bpy.data.lights.new('Sun','SUN')
sun.energy = 3.3
sun.angle = radians(8)
place(sun,'Sun',preview,(0,0,90),'SKIP').rotation_euler = (radians(27),radians(-31),radians(-23))
camera = bpy.data.cameras.new("Square overview")
cam = place(camera,'Square overview',preview,(36,-56,42),'SKIP')
direction = (Vector((0,8,13.8))-cam.location).normalized()
cam.rotation_euler = direction.to_track_quat('-Z','Y').to_euler()
camera.angle = radians(64)
camera.clip_end = 5000
scene.camera = cam
for area in bpy.context.screen.areas:
    if area.type == 'VIEW_3D':
        area.spaces.active.region_3d.view_perspective = 'CAMERA'
        area.spaces.active.shading.color_type = 'MATERIAL'
        area.spaces.active.overlay.show_overlays = False
        area.spaces.active.clip_end = 5000
bpy.context.preferences.filepaths.save_version = 0
bpy.context.view_layer.update()
for obj in scene.objects:
    if obj.type == 'MESH':
        assert obj.data.uv_layers and obj.data.materials and not obj.data.validate(), obj.name
bpy.ops.wm.save_as_mainfile(filepath=str(out/'demo.blend'),compress=True)
print("DaEditorX: camera.at 36 42 -56",direction.x,direction.z,direction.y,64)
if '--render' in sys.argv:
    bpy.ops.render.render(write_still=True)
