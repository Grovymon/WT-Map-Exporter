"""Read scene-linear pixels, author TGA files in the local CDK entities profile."""
from pathlib import Path
import struct
import numpy as np
import bpy


def check_image(image):
    if image is None:
        raise ValueError("Missing image: assign a texture to Image Texture")
    if image.source not in {'FILE', 'GENERATED'}:
        raise ValueError(f"{image.name}: use a single image or bake UDIM/sequence first")
    if image.source == 'FILE' and not image.packed_file:
        path = Path(bpy.path.abspath(image.filepath, library=image.library))
        if not path.is_file():
            raise ValueError(f"{image.name}: missing {path}, relink or pack the image")
    if min(image.size) <= 0 or image.channels != 4:
        raise ValueError(f"{image.name}: could not decode RGBA; reload as PNG/TGA")
    if max(image.size) > 8192:
        raise ValueError(f"{image.name}: reduce the source image to 8192 pixels per side or smaller")


def read_pixels(image):
    check_image(image)
    width, height = image.size
    result = np.empty(width * height * 4, dtype='f')
    image.pixels.foreach_get(result)
    return result.reshape(height, width, 4)


def srgb(rgb):
    rgb = np.clip(rgb, 0, 1)
    return np.where(rgb <= .0031308, rgb * 12.92, 1.055 * rgb ** (1 / 2.4) - .055)


def write_tga(path, rgba):
    height, width = rgba.shape[:2]
    if not np.isfinite(rgba).all():
        raise ValueError(f"{path.name}: non-finite pixel; check material nodes")
    data = np.rint(np.clip(rgba, 0, 1) * 255).astype('uint8')
    # Blender pixels and a bottom-origin TGA both start on the bottom scanline.
    with path.open('wb') as stream:
        stream.write(struct.pack('<BBBHHBHHHHBB', 0, 0, 2, 0, 0, 0, 0, 0, width, height, 32, 8))
        stream.write(data[:, :, [2, 1, 0, 3]].tobytes())


def resize(values, height, width):
    if values.ndim < 2 or values.shape[:2] == (height, width):
        return values
    y = ((np.arange(height) + .5) * values.shape[0] / height).astype(int)
    x = ((np.arange(width) + .5) * values.shape[1] / width).astype(int)
    return values[y[:, None], x]


def save_maps(channels, directory, prefix, log):
    directory.mkdir(parents=True, exist_ok=True)
    dims = [value.shape[:2] for value in channels.values() if value.ndim >= 2]
    height, width = (max([16] + [dim[i] for dim in dims]) for i in [0, 1])
    if max(height, width) > 8192:
        raise ValueError(f"{prefix}: reduce textures to 8192 pixels per side or smaller")
    if height % 4 or width % 4:
        height, width = ((n + 3) // 4 * 4 for n in (height, width))
        log(f"{prefix}: resized to {width}x{height} for block compression")
    def channel(key):
        return resize(channels[key], height, width)
    alpha = channel('Alpha')
    clip = bool(np.min(alpha) < .999)
    if np.max(alpha) < .5:
        raise ValueError(f"{prefix}: alpha test would hide the whole mesh; use a cutout mask")
    if clip and np.any((alpha > .001) & (alpha < .999)):
        log(f"WARNING: {prefix} alpha converted to binary cutout (threshold 0.5)")
    rgba = np.empty((height, width, 4), dtype='f')
    rgb = channel('Base Color')[..., :3]
    if 'Emission' in channels:
        rgb = rgb + channel('Emission') * channel('Power')[..., None]
    rgba[..., :3] = srgb(rgb)
    rgba[..., 3] = alpha >= .5
    paths = {0: directory / f'{prefix}_c.tga', 2: directory / f'{prefix}_n.tga'}
    write_tga(paths[0], rgba)
    # develop/assets/entities/.folder.blk swizzles _n maps on import.
    rgba[..., :2] = channel('Normal')[..., :2]
    rgba[..., 2] = channel('Metallic')
    rgba[..., 3] = 1 - channel('Roughness')
    write_tga(paths[2], rgba)
    for path in paths.values():
        log(f"Texture {path} ({width}x{height})")
    return paths, clip
