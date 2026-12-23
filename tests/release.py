"""Build a reproducible installation archive containing just the add-on."""
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

base = Path(__file__).resolve().parents[1]
output = base / "build" / "WT_Map_Exporter.zip"
output.parent.mkdir(exist_ok=True)
with ZipFile(output, "w") as archive:
    for source in sorted((base / "wt_map_exporter").glob("*.py")):
        name = source.relative_to(base).as_posix()
        entry = ZipInfo(name)
        entry.create_system = 3
        entry.external_attr = 0o100644 << 16
        archive.writestr(entry, source.read_bytes(), compress_type=ZIP_DEFLATED)
print(output)
