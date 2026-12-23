"""WT CDK sidebar and saved Blender properties."""
import os
from pathlib import Path
import re
import textwrap

import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, PointerProperty, StringProperty
from bpy.types import Object, Collection, Scene, Panel, PropertyGroup, Operator


def detect_cdk():
    roots = [os.getenv("WT_CDK", "")]
    for drive in getattr(os, "listdrives", lambda: ["X:/", "C:/"])():
        roots.extend(str(Path(drive) / folder / "steamapps/common/War Thunder/WarThunderCDK")
                     for folder in ("SteamLibrary", "Program Files (x86)/Steam"))
    roots.append(os.path.expandvars(r"%LOCALAPPDATA%\WarThunderCDK"))
    return next((root for root in roots if root and (Path(root) / "dagored.cmd").is_file()
                 and (Path(root) / "levels/flat_location_4_tests").is_dir()), "")


def version(root):
    """This build has no file version, use the revision recorded by DaEditorX."""
    if root:
        try:
            path = max((Path(bpy.path.abspath(root)) / ".logs").glob("daEditor3x-dev.exe-*/debug"),
                       key=lambda p: p.stat().st_mtime)
            with path.open(encoding="utf-8", errors="ignore") as stream:
                match = re.search(r"rev: ([a-f0-9]{10})", stream.read(1024))
                if match:
                    return "rev. " + match[1]
        except (ValueError, OSError):
            pass
    return ""


def update_version(self, context):
    self.version = version(self.cdk)


CDK = detect_cdk()
FLAGS = (
    ("geometry", "Геометрия", "Export Geometry"),
    ("materials", "Материалы", "Export Materials"),
    ("textures", "Текстуры", "Export Textures"),
    ("terrain", "Рельеф", "Export Terrain"),
    ("collisions", "Коллизии", "Export Collisions"),
    ("placement", "Размещение объектов", "Export Object Placement"),
    ("splines", "Сплайны", "Export Splines"),
    ("generate", "Создать проект локации", "Generate Level Project"),
    ("open_after", "Открыть после экспорта", "Open Editor After Export"),
    ("developer", "Режим разработчика", "Developer Mode"),
)
ACTIONS = (
    ("VALIDATE", "Проверить сцену", "Validate Scene", "CHECKMARK"),
    ("CONVERT", "Преобразовать материалы", "Convert Materials", "MATERIAL"),
    ("SELECTED", "Экспортировать выделенное", "Export Selected", "RESTRICT_SELECT_OFF"),
    ("FULL", "Экспортировать всю карту", "Export Full Map", "EXPORT"),
    ("UPDATE", "Обновить существующую карту", "Update Existing Map", "FILE_REFRESH"),
    ("OPEN", "Открыть в DaEditorX", "Open in Location Editor", "WINDOW"),
    ("FOLDER", "Открыть папку проекта", "Open Project Folder", "FILE_FOLDER"),
    ("LOGS", "Открыть журнал", "Open Logs", "TEXT"),
)


class WTMapSettings(PropertyGroup):
    cdk: StringProperty(subtype='DIR_PATH', default=CDK, update=update_version)
    root: StringProperty(subtype='DIR_PATH')
    name: StringProperty(default="my_location")
    template: StringProperty(default="flat_location_4_tests")
    version: StringProperty(default=version(CDK))
    scale: FloatProperty(default=1, min=.0001, precision=4)
    size: FloatProperty(default=1024, min=1)
    resolution: EnumProperty(items=[(str(2**i), str(2**i), "") for i in range(7,14)], default="1024")
    land: StringProperty(default="air_vietnam_grassfield_a")
    lang: EnumProperty(items=[("RU","Русский",""),("EN","English","")], default="RU")
    status: StringProperty(options={'SKIP_SAVE'})
    logfile: StringProperty(subtype="FILE_PATH")
    failed: BoolProperty(options={'SKIP_SAVE'})
    for key, russian, english in FLAGS:
        __annotations__[key] = BoolProperty(default=key not in {"open_after", "developer"})


class WTMAP_OT_run(Operator):
    bl_idname = "wtmap.run"
    bl_label = "WT Map Exporter"
    bl_options = {'INTERNAL'}
    action: EnumProperty(items=[(key, eng, "") for key, _, eng, _ in ACTIONS])

    @classmethod
    def description(cls, context, properties):
        language = context.scene.wt_map.lang
        return next((ru if language == 'RU' else en for key, ru, en, _ in ACTIONS
                     if key == properties.action), cls.bl_label)

    def execute(self, context):
        settings = context.scene.wt_map
        settings.failed = False
        try:
            from .pipeline import run
            result = run(context, self.action)
            if result:
                settings.status = result
                self.report({'INFO'}, result)
            return {'FINISHED'}
        except Exception as exc:
            if settings.developer:
                import traceback
                traceback.print_exc()
            settings.failed = True
            settings.status = str(exc) or type(exc).__name__
            self.report({'ERROR'}, settings.status[:500])
            return {'CANCELLED'}


def choice(key, rows):
    # Keep enum labels alive across draws and persist string IDs on the data-block.
    labels = [[(r[0], r[i], "", j) for j, r in enumerate(rows)] for i in (1, 2)]
    codes = [row[0] for row in rows]
    def items(self, context):
        return labels[int(bool(context and context.scene and context.scene.wt_map.lang == "EN"))]
    def get(self):
        value = self.get(key)
        return codes.index(value) if value in codes else 0
    def set_value(self, value):
        self[key] = codes[value]
    return EnumProperty(items=items, get=get, set=set_value, options=set())


def stored(key, prop, default):
    return prop(get=lambda self: self.get(key, default),
                set=lambda self, value: self.__setitem__(key, value), options=set())


MODES = [("AUTO", "По геометрии", "Automatic"), ("NONE", "Нет", "None"),
         ("BOX", "Габаритный бокс", "Bounding Box")]
FIELDS = (
    (Object, "wtme_type", choice("wt_type", [
        ("AUTO", "Авто", "Automatic"), ("MESH", "Модель", "Mesh"),
        ("ASSET", "Ресурс CDK", "CDK Asset"), ("SPLINE", "Сплайн", "Spline"),
        ("TERRAIN", "Рельеф", "Terrain"), ("SKIP", "Пропустить", "Skip")])),
    (Object, "wtme_collision", choice("wt_collision", [
        ("INHERIT", "Из коллекции", "Use Collection"), *MODES,
        ("CUSTOM", "Своя модель", "Custom Mesh")])),
    (Object, "wtme_asset", stored("wt_asset", StringProperty, "")),
    (Object, "wtme_id", stored("wt_id", StringProperty, "")),
    (Object, "wtme_exclude", stored("wt_exclude", BoolProperty, False)),
    (Object, "wt_custom_collision", PointerProperty(type=Object,
        poll=lambda self, obj: obj != self and obj.type == "MESH")),
    (Collection, "wtme_exclude", stored("wt_exclude", BoolProperty, False)),
    (Collection, "wtme_collision", choice("wt_collision", MODES)),
    (Scene, "wt_map", PointerProperty(type=WTMapSettings)),
)


class WTMAP_PT_sidebar(Panel):
    bl_label = "WT Map Exporter"
    bl_category = "WT CDK"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'

    def draw(self, context):
        layout = self.layout
        settings = context.scene.wt_map
        ru = settings.lang == "RU"
        def tr(a,b):
            return a if ru else b

        def section(key, title, collapsed=False):
            header, body = layout.panel("wtme_" + key, default_closed=collapsed)
            header.label(text=title, translate=False)
            if body:
                body.use_property_split = True
                body.use_property_decorate = False
            return body

        layout.row().prop(settings, "lang", expand=True, translate=False)
        box = section("project", tr("Проект", "Project Settings"))
        if box:
            for key, russian, english in [
                ("cdk", "Путь к CDK", "CDK Path"), ("name", "Имя карты", "Map Name"),
                ("root", "Папка", "Project Root"), ("version", "Версия CDK", "CDK Version"),
                ("template", "Шаблон", "Template"), ("scale", "Масштаб", "Scale"),
            ]:
                box.prop(settings, key, text=tr(russian, english), translate=False)
                if key == "root" and not settings.root:
                    box.label(text=tr("По умолчанию в папку CDK", "Defaults to the CDK folder"), icon='INFO', translate=False)
        box = section("export", tr("Параметры экспорта", "Export Settings"), True)
        if box:
            checks = box.column(align=True)
            checks.use_property_split = False
            for key, russian, english in FLAGS:
                checks.prop(settings, key, text=tr(russian, english), translate=False)
            box.separator()
            box.prop(settings, "size", text=tr("Сторона, м", "Side, m"), translate=False)
            box.prop(settings, "resolution", text=tr("Карта высот", "Heightmap"), translate=False)
            box.prop(settings, "land", text="LandClass")
        box = section("object", tr("Объект", "Object Settings"))
        obj = context.active_object
        if box and obj:
            box.label(text=obj.name, icon='OBJECT_DATA', translate=False)
            box.prop(obj, "wtme_exclude", text=tr("Исключить", "Exclude"), translate=False)
            if not obj.wtme_exclude:
                box.prop(obj, "wtme_type", text=tr("Тип", "Type"), translate=False)
                kind = obj.wtme_type
                if kind == "AUTO":
                    kind = {"MESH":"MESH", "CURVE":"SPLINE"}.get(obj.type, "SKIP")
                if kind in {"ASSET", "SPLINE"}:
                    box.prop(obj, "wtme_asset", text=tr("Ресурс CDK", "CDK Asset ID"), translate=False)
                if kind not in {"TERRAIN", "SKIP"}:
                    box.prop(obj, "wtme_id", text=tr("ID экземпляра", "Instance ID"), translate=False)
                if kind == "MESH":
                    box.prop(obj, "wtme_collision", text=tr("Коллизия", "Collision"), translate=False)
                    if obj.wtme_collision == "CUSTOM":
                        box.prop(obj, "wt_custom_collision", text=tr("Модель", "Mesh"), translate=False)
        elif box:
            box.label(text=tr("Выберите объект", "Select an object"), translate=False)
        box = section("collection", tr("Активная коллекция", "Active Collection"), True)
        if box:
            col = context.collection
            box.label(text=col.name, icon='OUTLINER_COLLECTION', translate=False)
            if col == context.scene.collection:
                box.label(text=tr("Выберите подколлекцию", "Select a child collection"), translate=False)
            else:
                box.prop(col, "wtme_exclude", text=tr("Исключить", "Exclude"), translate=False)
                box.prop(col, "wtme_collision", text=tr("Коллизия", "Collision"), translate=False)
        box = section("actions", tr("Действия", "Actions"))
        if box:
            buttons = box.column(align=True)
            for action, russian, english, icon in ACTIONS:
                row = buttons.row()
                if action == "FULL":
                    row.scale_y = 1.4
                row.operator("wtmap.run", text=tr(russian, english), icon=icon, translate=False).action = action
        if settings.status:
            note = layout.box().column(align=True)
            note.alert = settings.failed
            width = max(15, int(context.region.width / (7.5 * context.preferences.system.ui_scale)))
            for line in textwrap.wrap(settings.status, width=width)[:8]:
                note.label(text=line, translate=False)


CLASSES = (WTMapSettings, WTMAP_OT_run, WTMAP_PT_sidebar)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    for owner, name, prop in FIELDS:
        setattr(owner, name, prop)


def unregister():
    for owner, name, _ in reversed(FIELDS):
        delattr(owner, name)
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
