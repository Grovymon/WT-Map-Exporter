"""Convert Blender curve paths into editable Location Editor splines."""

import math
import re


def _point(vector, scale):
    x, y, z = vector
    if not all(math.isfinite(v) for v in vector):
        raise ValueError("Invalid spline point or handle")
    return ", ".join(f"{v * scale:.9g}" for v in (x, z, y))


def _knots(path, matrix):
    if path.type == "BEZIER":
        basis = matrix.to_3x3()
        for p in path.bezier_points:
            yield (matrix @ p.co, basis @ (p.handle_left - p.co), basis @ (p.handle_right - p.co))
    elif path.type == "POLY":
        points = [matrix @ p.co.xyz for p in path.points]
        for i, point in enumerate(points):
            prev = points[i - 1] if i or path.use_cyclic_u else point
            following = points[(i + 1) % len(points)] if i + 1 < len(points) or path.use_cyclic_u else point
            yield point, (prev - point) / 3, (following - point) / 3
    else:
        raise ValueError(f"{path.type}: convert to POLY or BEZIER before export")


def export(obj, matrix, asset, scale, name):
    """Serialize a CURVE's editable paths, retaining relative Bézier handles."""
    if obj.type != "CURVE" or not obj.data.splines:
        raise ValueError(f"{obj.name}: select a curve with at least one path")
    if not re.fullmatch(r"[a-zA-Z0-9_.-]+", asset):
        raise ValueError(f"{obj.name}: assign a spline asset ID")
    if not name or re.search(r'["~\x00-\x1f]', name):
        raise ValueError(f"{obj.name}: invalid spline name")
    if not math.isfinite(scale) or scale <= 0:
        raise ValueError(f"{obj.name}: scale must be positive")
    blocks = []
    for index, path in enumerate(obj.data.splines):
        knots = list(_knots(path, matrix))
        if len(knots) < (3 if path.use_cyclic_u else 2):
            raise ValueError(f"{obj.name}: too few knots in path {index + 1}")
        path_name = name if not index else f"{name}_{index + 1}"
        rows = [
            "spline{",
            f'  name:t="{path_name}"',
            f'  blkGenName:t="{asset}"',
            "  modifType:i=0",
            "  exportable:b=yes",
            "  closed:b=" + ("yes" if path.use_cyclic_u else "no"),
        ]
        for i, (point, incoming, outgoing) in enumerate(knots):
            if (i or path.use_cyclic_u) and (point - knots[i-1][0]).length * scale < 1e-6:
                raise ValueError(f"{obj.name}: remove duplicate spline knot {i + 1}")
            rows.extend([
                "  point{",
                "    useDefSplineGen:b=yes",
                f"    pt:p3={_point(point, scale)}",
                f"    in:p3={_point(incoming, scale)}",
                f"    out:p3={_point(outgoing, scale)}",
                "  }",
            ])
        blocks.append("\n".join(rows + ["}"]) + "\n")
    return "".join(blocks)
