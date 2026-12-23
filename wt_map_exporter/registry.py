"""Resource names from local game descriptors, land/spline files and user packs."""
from functools import lru_cache
from pathlib import Path
import re


def register(cdk, folder):
    rules = cdk / "develop/assets/entities/rendinst_2lods/.folder.blk"
    text = rules.read_text(encoding="utf-8-sig")
    if "_ri_collision_lod1" not in text or 'name:t="user_$1"' not in text:
        raise ValueError(f"Unknown registration rules: {rules}")
    text, count = re.subn(r'(?m)^\s*lod\s*\{[^}]*\.lod01\.dag[^}]*\}', '', text)
    if count != 1:
        raise ValueError(f"Unknown LOD rules: {rules}")
    folder.mkdir(parents=True, exist_ok=True)
    (folder / ".folder.blk").write_text(text.replace("range:r=50;", "range:r=6000;"), encoding="utf-8")


@lru_cache(maxsize=8)
def descriptors(path, timestamp):
    data = path.read_bytes()
    if data[:1] == b"\x02" and data[4:8] == b"\x28\xb5\x2f\xfd":
        try:
            import zstandard
        except ImportError as exc:
            raise ValueError("Install zstandard in Blender's Python to read War Thunder riDesc.bin") from exc
        try:
            data = zstandard.ZstdDecompressor().decompress(data[4:])
        except zstandard.ZstdError as exc:
            raise ValueError(f"Cannot decompress {path}. Verify game files.") from exc
    # Gaijin's blk_serialize.cpp: read_names_base, loadFromBinDump, read_packed.
    # The name map also includes shader keys and texture names. Only root
    # children are render instances, so never use all names as a whitelist.
    if data[:1] != b"\x01":
        raise ValueError(f"Unsupported descriptor version: {path}")
    pos = 1
    def integer():
        nonlocal pos
        value = shift = 0
        while pos < len(data) and shift <= 28:
            byte = data[pos]
            pos += 1
            value |= (byte & 127) << shift
            if byte < 128:
                return value
            shift += 7
        raise ValueError(f"Invalid riDesc integer in {path}")

    count, size = integer(), integer()
    names = data[pos:pos+size].decode("utf-8", "replace").split("\0")
    pos += size
    blocks, params, extra = integer(), integer(), integer()
    pos += extra + params * 8
    if len(names) != count + 1 or names[-1] or blocks == 0:
        raise ValueError(f"Invalid riDesc name map in {path}")
    integer()  # root name
    integer()  # root parameter count
    children = integer()
    if children >= blocks or (children and integer() != 1):
        raise ValueError(f"Invalid root block in {path}")
    assets = set()
    for _ in range(children):
        name_id = integer()
        if not 1 <= name_id <= count:
            raise ValueError(f"Invalid riDesc resource name in {path}")
        assets.add(names[name_id - 1])
        integer()  # parameter count
        if integer():  # children count
            integer()  # first child
    return assets


class Registry:
    def __init__(self, cdk):
        self.base = Path(cdk) / "develop/assets"
        self.res = Path(cdk).parent / "content/base/res/riDesc.bin"
        self.known = {}

    def has(self, kind, name):
        if kind not in {"ASSET", "LAND", "SPLINE"} or not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]*", name):
            return False
        if kind == "ASSET":
            if name.startswith("user_") and any((self.base / "entities").rglob(name[5:] + ".lod00.dag")):
                return True
            if self.res.exists() and name in descriptors(self.res, self.res.stat().st_mtime_ns):
                return True
            if kind not in self.known:
                self.known[kind] = {f.name.removesuffix(".composit.blk") for f in self.base.rglob("*.composit.blk")}
            return name in self.known[kind]
        if kind not in self.known:
            suffix = ".land.blk" if kind == "LAND" else ".spline.blk"
            root = self.base / ("landclasses" if kind == "LAND" else "splines_n_lands")
            self.known[kind] = {f.name[:-len(suffix)] for f in root.rglob("*"+suffix)}
        return name in self.known[kind]
