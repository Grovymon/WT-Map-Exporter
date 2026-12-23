"""Native CDK heightmap export. Source coordinates are in Blender world space."""

import math
import re
import struct
from pathlib import Path

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree


def _raw_frame(stream, data):
    """RFC 8878 single-segment frame, four-byte content size, raw blocks."""
    stream.write(struct.pack("<IBI", 0xFD2FB528, 0xA0, len(data)))
    block_size = 128 * 1024
    for start in range(0, len(data), block_size):
        block = data[start:start + block_size]
        final = start + len(block) == len(data)
        stream.write(((len(block) << 3) | final).to_bytes(3, "little"))
        stream.write(block)


def _write_zstd(path, heights, log):
    data = memoryview(heights.astype("<f4", copy=False)).cast("B")
    try:
        from zstandard import ZstdCompressor
    except ImportError:
        with path.open("wb") as stream:
            _raw_frame(stream, data)
        log("Using Zstd raw blocks (install zstandard for smaller heightmaps)")
    else:
        path.write_bytes(ZstdCompressor(level=3).compress(data))
    log(f"{path.name}: {len(data)} bytes -> {path.stat().st_size} bytes")


def _extend_edges(values):
    """Interpolate holes along rows, then fill any remaining empty rows."""
    for grid in (values, values.T):
        for row in grid:
            known = np.flatnonzero(np.isfinite(row))
            if 0 < known.size < row.size:
                missing = np.flatnonzero(np.isnan(row))
                row[missing] = np.interp(missing, known, row[known])


def _sample(obj, size, resolution, scale, log):
    if obj is None:
        return np.zeros((resolution, resolution), dtype=np.float32)
    if obj.type != "MESH":
        raise ValueError(f"{obj.name}: choose a mesh for Terrain")
    depsgraph = bpy.context.evaluated_depsgraph_get()
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    try:
        if not mesh or not mesh.polygons:
            raise ValueError(f"{obj.name}: terrain has no faces")
        transform = evaluated.matrix_world
        points = [(transform @ v.co) * scale for v in mesh.vertices]
        xyz = np.asarray(points, dtype=np.float32)
        if not np.isfinite(xyz).all():
            raise ValueError(f"{obj.name}: terrain contains invalid coordinates")
        lower = xyz.min(axis=0)
        upper = xyz.max(axis=0)
        # Match Blender's tessellation for non-planar quads and concave faces.
        mesh.calc_loop_triangles()
        triangles = [tri.vertices[:] for tri in mesh.loop_triangles]
        tree = BVHTree.FromPolygons(points, triangles, all_triangles=True)
    finally:
        evaluated.to_mesh_clear()

    heights = np.full((resolution, resolution), np.nan, dtype=np.float32)
    origin_z = float(upper[2]) + max(1.0, size * 0.01)
    step = size / resolution
    positions = np.arange(resolution) * step - size / 2
    ix = np.flatnonzero((positions >= lower[0]) & (positions <= upper[0]))
    iy = np.flatnonzero((positions >= lower[1]) & (positions <= upper[1]))
    if np.any(lower[:2] < -size / 2) or np.any(upper[:2] > size / 2):
        log(f"WARNING: {obj.name} clipped to map bounds ±{size / 2:g} m")
    log(f"{obj.name}: sampling upper surface at {step:g} m intervals")
    columns = [(int(i), float(positions[i])) for i in ix]
    for j in iy:
        y = float(positions[j])
        for i, x in columns:
            point = tree.ray_cast((x, y, origin_z), (0, 0, -1))[0]
            if point is not None:
                heights[j, i] = point.z

    holes = int(np.isnan(heights).sum())
    if holes == heights.size:
        raise ValueError(f"{obj.name}: no terrain under grid. Centre mesh or increase resolution")
    if holes:
        log(f"WARNING: {obj.name}: {holes} uncovered samples filled by edge extension/interpolation")
        _extend_edges(heights)
    return heights


def _configure(text, values):
    for key, value in values.items():
        pattern = rf"(?m)^(\s*{key}:\w+\s*=\s*)[^\r\n]*"
        text, count = re.subn(pattern, lambda m: m[1] + str(value), text, count=1)
        if not count:
            raise ValueError(f"Template lacks {key}. Use flat_location_4_tests")
    return text


def export(obj, folder, size, resolution, scale, land, log):
    """Write heightmapLand files into a staging directory based on the CDK flat template."""
    folder = Path(folder)
    resolution = int(resolution)
    if resolution < 128 or resolution > 8192 or resolution & (resolution - 1):
        raise ValueError("Heightmap resolution must be a power of two between 128 and 8192")
    if not all(math.isfinite(x) and x > 0 for x in (size, scale)):
        raise ValueError("Terrain size and scale must be finite and positive")
    if not re.fullmatch(r"[a-zA-Z0-9_\-.]+", land):
        raise ValueError("Set the terrain LandClass ID, for example air_vietnam_grassfield_a")
    config = folder / "heightmapLand.plugin.blk"
    heights = _sample(obj, size, resolution, scale, log)
    low, high = float(heights.min()), float(heights.max())
    # Leave editing headroom on either side of the imported surface.
    offset = math.floor(low) - 25
    span = math.ceil(high) + 25 - offset
    log(f"Heightmap: {resolution}², {size:g} m, heights {low:g}…{high:g} m; LandClass={land}")
    settings = {
        "gridCellSize": f"{size / resolution:.10g}",
        "heightScale": span, "heightOffset": offset,
        "lastMinHeight": offset, "lastHeightRange": span,
        "heightMapOffset": f"{-size / 2:.10g}, {-size / 2:.10g}",
        "heightMapSizeX": resolution, "heightMapSizeY": resolution,
        "meshErrorThreshold": 0.15, "meshCells": 32, "numMeshVertices": 85000,
        "lc1": f'"{land}"',
    }
    text = _configure(config.read_text(encoding="utf-8-sig"), settings)
    # This legacy template enables AI export without selecting a supported
    # navmesh type. No AI navigation data is authored by this add-on.
    text = re.sub(r'(navMesh\s*\{[^}]*?export:b\s*=\s*)yes', r'\g<1>no', text)
    _write_zstd(folder / "heightmap.r32.zst", (heights - offset) / span, log)
    config.write_text(text, encoding="utf-8")
    log(f"Wrote {config.name}")
