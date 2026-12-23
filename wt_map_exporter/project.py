"""Assemble a clean flat CDK project and commit only files owned by this add-on."""
from pathlib import Path
from datetime import datetime
import hashlib
import json
import re
import shutil
import os
import tempfile


def paths(root, name):
    return root / "levels" / name, root / "develop/assets/entities" / ("wtme_" + name)


def create(cdk, stage, name, template, size):
    source = cdk / "levels" / template
    level, assets = paths(stage, name)
    for f in source.rglob("*.blk"):
        if "autosave" in f.name or ".local." in f.name:
            continue
        target = level / str(f.relative_to(source)).replace(template, name)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(f.read_bytes().replace(template.encode(), name.encode()))
    config = source.with_suffix(".blk").read_text(encoding="utf-8-sig")
    config = re.sub(r"(?m)^customLevel(?:Tank)?Map:.*$", "", config)
    for key in ("tankMapCoord", "aiTanksMapCoord"):
        for i, val in enumerate((-size/2, size/2)):
            config = re.sub(rf"(?m)^{key}{i}:p2.*$", f"{key}{i}:p2 = {val:g}, {val:g}", config)
    config = re.sub(r"(?m)^tankGridSize:p2.*$", f"tankGridSize:p2 = {size:g}, {size:g}", config)
    config = re.sub(r"(?m)^tankGridSteps:p2.*$", f"tankGridSteps:p2 = {round(size/10)}, {round(size/10)}", config)
    level.with_suffix(".blk").write_text(config, encoding="utf-8")
    return level / "heightmapLand", assets


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def manifest_path(root, name):
    return root / "levels" / name / ".wtme.json"


def check(root, name, update):
    level, assets = paths(root, name)
    meta = manifest_path(root, name)
    if not update:
        for path in (level, level.with_suffix(".blk"), assets):
            if path.exists():
                raise FileExistsError(f"Already exists: {path}. Change map name or use Update.")
        return {}
    if not meta.is_file():
        raise ValueError("No WTME manifest. Use a new project name.")
    data = json.loads(meta.read_text(encoding="utf-8"))
    if data.get("map") != name or data.get("format") != 1:
        raise ValueError("Mismatched WTME manifest")
    for key, sha in data["files"].items():
        target = (root / key).resolve()
        if not (target.is_relative_to(level) or target.is_relative_to(assets)
                or target == level.with_suffix(".blk")):
            raise ValueError(f"Unsafe manifest entry: {key}")
        if not target.is_file() or digest(target) != sha:
            raise ValueError(f"Manual edit or missing file: {key}. Export under a new name.")
    return data["files"]


def commit(stage, root, name, update, log):
    previous = check(root, name, update)
    files = {f.relative_to(stage).as_posix(): digest(f) for f in stage.rglob("*") if f.is_file()}
    meta = manifest_path(stage, name)
    meta.write_text(json.dumps(dict(format=1, map=name, files=files), indent=2), encoding="utf-8")
    changed = [key for key, sha in files.items() if previous.get(key) != sha]
    for key in changed:
        if key not in previous and (root / key).exists():
            raise ValueError(f"Unmanaged file: {key}")
    obsolete = sorted(set(previous) - set(files))
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    backup = root / "wtme_backups" / name / stamp
    if update:
        for source in (*paths(root, name), paths(root, name)[0].with_suffix(".blk")):
            dest = backup / source.relative_to(root)
            if source.is_dir():
                shutil.copytree(source, dest)
            elif source.exists():
                shutil.copy2(source, dest)
        log(f"Backup: {backup}")
    applied = []
    try:
        for key in changed + obsolete + [meta.relative_to(stage).as_posix()]:
            target = root / key
            target.parent.mkdir(parents=True, exist_ok=True)
            if key in obsolete:
                target.unlink()
            else:
                os.replace(stage / key, target)
            applied.append(key)
            log(f"{'Removed' if key in obsolete else 'Wrote'} {key}")
        check(root, name, True)
    except Exception:
        for key in reversed(applied):
            if (backup / key).is_file():
                shutil.copy2(backup / key, root / key)
            else:
                (root / key).unlink(missing_ok=True)
        raise
