"""Material conversion into the WT simple_aces profile."""
from pathlib import Path
import bpy
import bmesh
import numpy as np
from .textures import check_image, read_pixels, save_maps


def _shader(material):
    tree = material.node_tree
    if tree is None:
        return None
    output = next((node for node in tree.nodes if node.type == 'OUTPUT_MATERIAL' and node.is_active_output), None)
    if not output or not output.inputs['Surface'].is_linked:
        raise ValueError("connect Principled BSDF to the active Material Output")
    if output.inputs['Volume'].is_linked or output.inputs['Displacement'].is_linked:
        raise ValueError("volume or shader displacement is unsupported; convert the effect to geometry first")
    shader = output.inputs['Surface'].links[0].from_node
    if shader.type not in {'BSDF_PRINCIPLED', 'EMISSION'}:
        raise ValueError(f"unsupported shader {shader.type}; use Principled BSDF or Emission")
    return shader


def validate_material(material, obj=None):
    if material is None:
        return ["Empty material slot: assign a material"]
    try:
        shader = _shader(material)
        if shader:
            alpha = shader.inputs.get('Alpha')
            if alpha and not alpha.is_linked and alpha.default_value < .5:
                raise ValueError("Alpha below 0.5 makes the whole cutout invisible")
            for key in ('Transmission Weight', 'Subsurface Weight', 'Coat Weight', 'Sheen Weight'):
                sock = shader.inputs.get(key)
                if sock and (sock.is_linked or sock.default_value != 0):
                    raise ValueError(f"{key} is unsupported in simple_aces; bake to Base Color first")
            pending, seen = [shader], set()
            while pending:
                node = pending.pop()
                if node in seen:
                    continue
                seen.add(node)
                if node.type == 'TEX_IMAGE':
                    check_image(node.image)
                if node.type == 'GROUP' and node.node_tree:
                    pending.extend(n for n in node.node_tree.nodes if n.type == 'GROUP_OUTPUT')
                pending.extend(link.from_node for sock in node.inputs for link in sock.links)
    except ValueError as exc:
        return [f"{material.name}: {exc}"]
    return []


def _bake(material, obj, slot, name, log):
    """Bake only the requested material slot. Never change the working scene or nodes."""
    if not obj or obj.type != 'MESH' or not obj.data.uv_layers:
        raise ValueError(f"{material.name}: {name} requires a UV-unwrapped mesh for baking")
    resolution = int(material.get('wt_bake_size', 512))
    if resolution not in (64, 128, 256, 512, 1024, 2048, 4096):
        raise ValueError(f"{material.name}: use wt_bake_size = 64…4096 (power of two)")
    log(f"Baking {obj.name} / {material.name} / {name} ({resolution}px, Cycles CPU)")
    scene = bpy.data.scenes.new('WTME bake')
    target = mesh = copy = image = None
    try:
        scene.render.engine = 'CYCLES'
        scene.cycles.device = 'CPU'
        scene.cycles.samples = 1
        if obj.modifiers and obj.name in bpy.context.view_layer.objects:
            deps = bpy.context.evaluated_depsgraph_get()
            mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(deps), depsgraph=deps,
                                                    preserve_all_data_layers=True)
        else:
            mesh = obj.data.copy()
        if any(face.material_index != slot for face in mesh.polygons):
            bm = bmesh.new()
            try:
                bm.from_mesh(mesh)
                bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index != slot],
                                 context='FACES_ONLY')
                bm.to_mesh(mesh)
            finally:
                bm.free()
        if not mesh.polygons:
            raise ValueError(f"{material.name}: unused material slot {slot}, remove it before baking")
        target = bpy.data.objects.new('WTME bake', mesh)
        scene.collection.objects.link(target)
        target.matrix_world = obj.matrix_world
        copy = material.copy()
        mesh.materials.clear()
        mesh.materials.append(copy)
        for face in mesh.polygons:
            face.material_index = 0
        tree = copy.node_tree
        shader = _shader(copy)
        kind = 'NORMAL' if name == 'Normal' else 'EMIT'
        if kind == 'EMIT':
            emission = tree.nodes.new('ShaderNodeEmission')
            output = next(n for n in tree.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output)
            source = shader.inputs[name].links[0].from_socket
            tree.links.new(source, emission.inputs['Color'])
            tree.links.new(emission.outputs[0], output.inputs['Surface'])
        image = bpy.data.images.new('WTME bake', resolution, resolution, alpha=True, float_buffer=True)
        image.colorspace_settings.name = 'Non-Color'
        node = tree.nodes.new('ShaderNodeTexImage')
        node.image = image
        tree.nodes.active = node
        layer = scene.view_layers[0]
        layer.objects.active = target
        target.select_set(True, view_layer=layer)
        with bpy.context.temp_override(scene=scene, view_layer=layer, active_object=target,
                                       object=target, selected_objects=[target],
                                       selected_editable_objects=[target]):
            status = bpy.ops.object.bake(type=kind, margin=4, normal_space='TANGENT',
                                         uv_layer=mesh.uv_layers[0].name)
            if 'FINISHED' not in status:
                raise ValueError(f"{material.name}: failed to bake {name}, check UVs and Cycles")
        return read_pixels(image)
    except RuntimeError as exc:
        raise ValueError(f"{material.name}: Cycles failed to bake {name}: {exc}") from exc
    finally:
        for collection, item in ((bpy.data.objects, target), (bpy.data.meshes, mesh),
                                 (bpy.data.materials, copy), (bpy.data.images, image),
                                 (bpy.data.scenes, scene)):
            if item is not None:
                collection.remove(item, do_unlink=True)


def _read_socket(material, obj, slot, sock, log):
    name = sock.name
    if not sock.is_linked:
        return np.asarray(sock.default_value, dtype='f')
    if name == 'Normal':
        node = sock.links[0].from_node
        if (node.type != 'NORMAL_MAP' or node.space != 'TANGENT' or node.uv_map
                or node.inputs['Strength'].is_linked or node.inputs['Strength'].default_value != 1):
            return _bake(material, obj, slot, name, log)
        sock = node.inputs['Color']
        if not sock.is_linked:
            return np.asarray(sock.default_value, dtype='f')
    link = sock.links[0]
    source = link.from_node
    scalar = sock.type == 'VALUE'
    uses_uv0 = not obj or not obj.data.uv_layers or obj.data.uv_layers[0].active_render
    if source.type == 'SEPARATE_COLOR' and source.mode == 'RGB' and scalar and uses_uv0 and source.inputs[0].is_linked:
        image = source.inputs[0].links[0].from_node
        if (image.type == 'TEX_IMAGE' and not image.inputs['Vector'].is_linked
                and image.extension == 'REPEAT' and image.projection == 'FLAT'):
            return read_pixels(image.image)[..., list(source.outputs).index(link.from_socket)]
    if (source.type == 'TEX_IMAGE' and uses_uv0 and not source.inputs['Vector'].is_linked
            and source.extension == 'REPEAT' and source.projection == 'FLAT'
            and (scalar or link.from_socket.name == 'Color')):
        pixels = read_pixels(source.image)
        if link.from_socket.name == 'Alpha':
            return pixels[..., 3]
    else:
        pixels = _bake(material, obj, slot, name, log)
    return pixels[..., :3] @ np.array([.2126, .7152, .0722], dtype='f') if scalar else pixels


def _channels(material, obj, slot, log):
    shader = _shader(material)
    channels = {
        'Normal': np.asarray([.5, .5]), 'Alpha': np.asarray(material.diffuse_color[3]),
        'Base Color': np.asarray(material.diffuse_color[:3]), 'Roughness': np.asarray(material.roughness),
        'Metallic': np.asarray(material.metallic),
    }
    if shader is None:
        return channels
    if shader.type == 'EMISSION':
        channels['Base Color'] = np.zeros(3)
        channels['Alpha'] = np.asarray(1.)
        color, strength = 'Color', 'Strength'
    else:
        for name in channels:
            sock = shader.inputs[name]
            if name != 'Normal' or sock.is_linked:
                channels[name] = _read_socket(material, obj, slot, sock, log)
        color, strength = 'Emission Color', 'Emission Strength'
    power = _read_socket(material, obj, slot, shader.inputs[strength], log)
    if np.any(power):
        tint = _read_socket(material, obj, slot, shader.inputs[color], log)
        if np.any(tint[..., :3]):
            channels['Emission'] = tint[..., :3]
            channels['Power'] = power
            log(f"WARNING: {material.name}: emission approximated in albedo, simple_aces does not guarantee glow")
    return channels


def convert_material(material, directory, asset, log, *, obj=None, slot=0):
    errors = validate_material(material, obj)
    if errors:
        raise ValueError('; '.join(errors))
    prefix = f"{asset}_m{slot:03}"
    channels = _channels(material, obj, slot, log)
    paths, clip = save_maps(channels, Path(directory), prefix, log)
    converted = bpy.data.materials.new(prefix)
    try:
        dm = converted.dagormat
        dm.shader_class = 'simple_aces'
        if 'Emission' in channels and channels['Emission'].ndim == 1 and not channels['Power'].ndim:
            dm.emissive = tuple(np.clip(channels['Emission'] * channels['Power'], 0, 1))
        dm.optional['atest'] = 127 if clip else 0
        dm.optional['normal'] = True
        dm.optional['reflectance'] = True
        dm.sides = 0 if material.use_backface_culling else 1
        for index, path in paths.items():
            dm.textures[f'tex{index}'] = path.name
        log(f"{material.name} -> {prefix}: simple_aces (cutout={clip})")
        return converted
    except Exception:
        bpy.data.materials.remove(converted)
        raise
