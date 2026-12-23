bl_info = {
    "name": "WT Map Exporter",
    "author": "WT Map Exporter contributors",
    "version": (0, 1, 0),
    "blender": (5, 3, 0),
    "location": "View3D > Sidebar > WT CDK",
    "description": "Export editable War Thunder CDK location projects using dag4blend",
    "category": "Import-Export",
}


def register():
    from . import ui
    ui.register()


def unregister():
    from . import ui
    ui.unregister()
