"""BLK serialization for heightmapLand. Derived from location_sample entities."""
import math
import re


def identifier(value):
    if not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]*", value):
        raise ValueError(f"{value!r}: use an ASCII asset ID without a path")
    return value


def placement(name, asset, matrix, scale):
    # Blender stores basis vectors as columns. Dagor writes rows X, Z, Y, origin.
    rows = [[matrix[r][c] * scale for r in (0, 2, 1)] for c in (0, 2, 1, 3)]
    if not all(math.isfinite(x) for row in rows for x in row):
        raise ValueError(f"{name}: invalid transform")
    tm = " ".join("[" + ", ".join(f"{x:.9g}" for x in row) + "]" for row in rows)
    return (f'entity{{\n  name:t="{identifier(name)}"\n  entName:t="{identifier(asset)}"\n'
            f'  place_on_collision:b=no\n  tm:m=[{tm}]\n}}\n')
