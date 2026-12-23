<div align="center">

<img src="docs/icon.svg" alt="WT Map Exporter" width="200" />

# WT Map Exporter

**Export Blender scenes as editable War Thunder CDK locations**

**[ Русский ](README_RU.md)** &nbsp;|&nbsp; **[ English ](README.md)**

[![Blender](https://img.shields.io/badge/Blender-5.3.1-1E293B?logo=blender&logoColor=F5792A)](https://www.blender.org/)
[![War Thunder](https://img.shields.io/badge/War_Thunder-CDK-1E293B)](https://wiki.warthunder.com/cdk/creation_location)
[![dag4blend](https://img.shields.io/badge/Dagor-dag4blend-1E293B?logo=github&logoColor=76D9B3)](https://github.com/GaijinEntertainment/DagorEngine/tree/main/prog/tools/dag4blend)

[![Releases](https://img.shields.io/github/v/release/Grovymon/WT-Map-Exporter?color=1E293B&logo=github&logoColor=00E676)](https://github.com/Grovymon/WT-Map-Exporter/releases)
[![Downloads](https://img.shields.io/github/downloads/Grovymon/WT-Map-Exporter/total?color=1E293B&logo=github&logoColor=0088CC)](https://github.com/Grovymon/WT-Map-Exporter/releases)
[![Stars](https://img.shields.io/github/stars/Grovymon/WT-Map-Exporter?color=1E293B&logo=github&logoColor=F5A623)](https://github.com/Grovymon/WT-Map-Exporter/stargazers)
[![Issues](https://img.shields.io/github/issues/Grovymon/WT-Map-Exporter?color=1E293B&logo=github&logoColor=E53935)](https://github.com/Grovymon/WT-Map-Exporter/issues)
[![Discord](https://img.shields.io/badge/Discord-Community-1E293B?logo=discord&logoColor=5865F2)](https://discord.gg/gUPsQCnTeN)

**[↓ Download WT_Map_Exporter.zip](https://github.com/Grovymon/WT-Map-Exporter/releases/latest/download/WT_Map_Exporter.zip)** &nbsp;·&nbsp; [Release notes](https://github.com/Grovymon/WT-Map-Exporter/releases)

</div>

---

## Contents

1. [About](#1-about)
2. [Features](#2-features)
3. [Compatibility](#3-compatibility)
4. [Installation](#4-installation)
5. [First export](#5-first-export)
6. [Updating a map](#6-updating-a-map)
7. [Building and testing](#7-building-and-testing)
8. [Feedback](#8-feedback)

## 1. About

**WT Map Exporter** adds a **WT CDK** tab to Blender’s 3D Viewport. Open a `.blend` file, mark the terrain and export a location you can edit in DaEditorX. A building you placed ten times in Blender can share one DAG resource and keep ten separate placements in the editor.

![Clock Square with a fountain, shops and a bell tower](docs/clock-square.png)

*Clock Square, rendered in Blender. The [demo script](tests/demo.py) generates the scene locally. Trees, lamps and two houses stand in for stock CDK assets.*

The exporter was used for a location with **1,878 placements and 1,649 distinct model resources**. We checked the compiled level and its collision geometry. The original map and game assets are excluded from this repository.

## 2. Features

| Blender input | CDK output |
| --- | --- |
| Meshes, linked copies and collection instances | DAG models and placements with world transforms |
| Principled BSDF and UVs | `simple_aces` materials, TGA textures and CPU baking for supported inputs |
| One terrain mesh | Editable heightmap with a chosen LandClass |
| Poly and Bézier curves | Splines using a CDK class ID |
| Stock objects | References to existing assets by ID |
| Collision settings | Mesh, bounding box, custom collider or disabled collision |

Export the full scene or a selection. Use **Exclude** on objects or collections to keep helpers out of the level. Use **Alt+D** for linked duplicates. Object-level materials, modifiers and custom collision can require separate resources.

## 3. Compatibility

| Component | Tested configuration |
| --- | --- |
| Platform | Windows x64, Blender 5.3.1 |
| War Thunder CDK | DaEditorX revision `c8315eb735`, template `flat_location_4_tests` |
| Blender dependencies | [dag4blend](https://github.com/GaijinEntertainment/DagorEngine/tree/main/prog/tools/dag4blend) and Python package `zstandard` for compressed `riDesc.bin` |
| Interface | Russian and English |

Terrain sampling keeps the highest surface at each point. Model bridges, tunnels and overhangs as separate meshes. The six-mask terrain and reinforced wall profiles target the original Enshujyo scene only. Arbitrary shader graphs, UDIMs, animation and AI navigation export are outside the scope of this version.

## 4. Installation

1. Install War Thunder CDK inside your War Thunder folder. Check that `dagored.cmd` opens DaEditorX.
2. Install and enable **dag4blend** in Blender. In Blender’s Python Console, run `import zstandard`. If it fails, install the package in Blender’s Python environment.
3. Download **[WT_Map_Exporter.zip](https://github.com/Grovymon/WT-Map-Exporter/releases/latest/download/WT_Map_Exporter.zip)** from Releases. Keep it zipped.
4. Open **Edit → Preferences → Add-ons → ▾ → Install from Disk**, select the ZIP and enable **WT Map Exporter**.
5. In the 3D Viewport press **N → WT CDK**. Select **English** at the top of the panel.

## 5. First export

1. Save a working copy and switch to **Object Mode**. Under **Project Settings**, set **CDK Path** to the folder containing `dagored.cmd`. Leave **Project Root** empty to write directly into the CDK.
2. Enter a new **Map Name**, for example `clock_square`. Use 2–40 lowercase Latin letters, digits or underscores, starting with a letter.
3. For each custom mesh, check UV0 and assign a Principled BSDF material to every used slot. Mark one ground mesh as **Terrain**. Without one, the default project starts flat.
4. In **Export Settings**, set **Side, m** to cover the scene around the world origin. For the demo use `512` and a `256` heightmap. Blender Z becomes CDK Y.
5. Press **Validate Scene**, then **Export Full Map**. Save the working copy again to retain generated object IDs.
6. Press **Open in Location Editor**. For the demo, the project file is `levels/clock_square/clock_square.level.blk`.

> [!NOTE]
> The add-on creates an editable CDK project. To play it, use the CDK to [export the location](https://wiki.warthunder.com/cdk/creation_location), package custom resources and [create a mission](https://wiki.warthunder.com/cdk/761-singleplayer-mission-creation-basics). In-game testing is separate.

## 6. Updating a map

Close the project in DaEditorX before using **Update Existing Map**. The update synchronizes the full export, including removals. Move objects in Blender and export again to keep static collisions aligned.

| Path | Purpose |
| --- | --- |
| `levels/<name>/.wtme.json` | Tracks generated files. Missing or manually edited files stop the update. |
| `develop/assets/entities/wtme_<name>/` | Models, textures and registration rules |
| `wtme_backups/<name>/` | Previous project and assets, grouped by timestamp |
| `wtme_logs/` | Validation and export logs |

If the update detects manual changes, export under a fresh name and compare the projects. Keep the original manifest.

## 7. Building and testing

From the repository root, run these commands in PowerShell with Python and Blender on PATH. Adjust the CDK path. The first Python command creates the installable ZIP. The Blender checks use a temporary export folder.

```powershell
$cdk = "D:\SteamLibrary\steamapps\common\War Thunder\WarThunderCDK"
python tests/release.py
$zip = (Resolve-Path build/WT_Map_Exporter.zip).Path
blender -b --factory-startup --python-exit-code 1 --python tests/regression.py -- $cdk $zip
blender -b --factory-startup --python-exit-code 1 --python tests/demo.py
blender -b --factory-startup --disable-autoexec tests/demo.blend --python-exit-code 1 --python tests/demo_export.py -- $cdk $zip
```

Expect `REGRESSION PASS` and `DEMO PASS`. Open `tests/demo.blend` to try the workflow interactively.

## 8. Feedback

[Open an issue](https://github.com/Grovymon/WT-Map-Exporter/issues) with your Blender and CDK versions, the export action, reproduction steps and a relevant excerpt from **Open Logs**. Remove private paths and share only assets you have permission to publish.

[Discord community](https://discord.gg/gUPsQCnTeN) · [Releases](https://github.com/Grovymon/WT-Map-Exporter/releases)

Independent project by [Grovymon](https://github.com/Grovymon). War Thunder, the CDK and dag4blend are distributed separately by Gaijin.
