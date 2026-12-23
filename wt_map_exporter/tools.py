"""Launch the same editor executable and arguments as the installed dagored.cmd."""
import os
from pathlib import Path
import re
import shlex
import subprocess


def open_editor(cdk, root, name, log):
    if root != cdk:
        raise ValueError("Copy the levels and develop trees into the CDK root and select it as output.")
    level = Path("levels") / name / (name+'.level.blk')
    if not (root/level).is_file():
        raise FileNotFoundError(root/level)
    startup = (cdk/'dagored.cmd').read_text(encoding="utf-8-sig")
    match = re.search(r'(?im)^start\s+\S*daEditor3x-dev\.exe\s+(.+)$', startup)
    if not match:
        raise ValueError("Unknown CDK launcher. Open the .level.blk with dagored.cmd.")
    exe = cdk / "dagor_cdk/windows-x86_64/daEditor3x-dev.exe"
    args = [str(exe), *shlex.split(match[1], posix=True), level.as_posix()]
    log(f"Launching {args}")
    process = subprocess.Popen(args, cwd=cdk)
    log(f"DaEditorX PID {process.pid}")
