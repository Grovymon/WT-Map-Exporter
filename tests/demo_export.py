"""Smoke-test the demo in a temporary project using the packaged add-on."""
from pathlib import Path
import sys
import tempfile
import zipfile

import addon_utils
import bpy

if not bpy.app.background or Path(bpy.data.filepath).name != "demo.blend":
    raise RuntimeError("Run in background with tests/demo.blend")
cdk, archive = sys.argv[sys.argv.index("--") + 1:]
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp).resolve()
    with zipfile.ZipFile(archive) as package:
        package.extractall(root)
    sys.path.insert(0, tmp)
    module = addon_utils.enable("wt_map_exporter", default_set=True)
    assert Path(module.__file__).is_relative_to(root)
    from wt_map_exporter import project
    settings = bpy.context.scene.wt_map
    settings.lang = "EN"
    settings.developer = True
    settings.cdk = cdk
    settings.root = tmp
    settings.name = "clock_square"
    settings.resolution = "256"
    settings.size = 512
    for action in ("VALIDATE", "FULL"):
        assert bpy.ops.wtmap.run(action=action) == {"FINISHED"}
    level, assets = project.paths(root, settings.name)
    files = project.check(root, settings.name, True)
    land = level / "heightmapLand"
    assert (land / "heightmap.r32.zst").stat().st_size
    assert (land / "splines.blk").stat().st_size
    assert (level / "clipping/wtme_collision.dag").stat().st_size
    entities = (land / "entities.blk").read_text()
    assert "tree_birch_medium_a" in entities and "user_clock_square_" in entities
    assert list(assets.glob("*.lod01.dag"))
    print("DEMO PASS", len(files), "files,", entities.count("entity{"), "placements")
    addon_utils.disable("wt_map_exporter", default_set=True)
