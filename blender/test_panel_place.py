"""Where the panel of openclare is, as the preferences choose: with the
modifiers, where an object openclare is not used on shows an entry of the
menu Add Modifier and nothing else; on the tab of the mesh; or in the
sidebar of the 3D viewport. The panels hung under it, another add-on's too,
go along.

Run with (no screen needed):
blender -b --factory-startup --python-exit-code 1 --python blender/test_panel_place.py"""

import pathlib
import sys
from types import SimpleNamespace

import bpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.remesh import extend, panels, place, setup  # noqa: E402

BLOCKS = ("input", "engine", "output", "go", "poles")
TOP = ("add", "forms", "density", "computed", "panel")


class PRO_PT_hung(bpy.types.Panel):
    """A panel another add-on hangs under openclare's."""

    bl_label = "Hung"
    bl_idname = "PRO_PT_hung"
    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "data"
    bl_parent_id = "OPENCLARE_PT_panel"
    bl_order = 5

    def draw(self, context):
        pass


class Menu:
    """A menu that notes the buttons drawn on it."""

    def __init__(self):
        self.drawn, self.layout = [], self

    def separator(self):
        pass

    def operator(self, name, text, **_):
        self.drawn.append((name, text))
        return SimpleNamespace()


def panel(name):
    return getattr(bpy.types, f"OPENCLARE_PT_{name}")


def entry():
    """What the menu Add Modifier has of openclare for the active object."""
    menu = Menu()
    panels.draw_menu_entry(menu, bpy.context)
    return menu.drawn


ENTRY = [("object.openclare_add_forms", "Forms"), ("object.openclare_add_computed", "Computed Mesh Overlay"),
         ("object.openclare_setup", "openclare"), ("object.openclare_setup", "Setup Wizard")]
# openclare used, what is left to add.
LEFT = ENTRY[:2]


def expect_all_at(space, region, context, category):
    for cls in (*(panel(name) for name in (*TOP, *BLOCKS)), PRO_PT_hung):
        assert cls.is_registered, cls
        said = tuple(getattr(cls, name, "") for name in ("bl_space_type", "bl_region_type"))
        assert said == (space, region), (cls, said)
    assert panel("panel").bl_context == context and getattr(panel("panel"), "bl_category", "") == category
    assert [panel(name).bl_order for name in BLOCKS[:4]] == [0, 1, 2, 3] and PRO_PT_hung.bl_order == 5
    assert panel("mesh_overlays").bl_context == "data" and panel("inspect").bl_space_type == "VIEW_3D"
    # Under openclare's own panel in the sidebar.
    assert panel("inspect").bl_order > getattr(panel("panel"), "bl_order", 0)


def expect_at(where):
    expect_all_at(*{
        place.MODIFIERS: ("PROPERTIES", "WINDOW", "modifier", ""),
        place.DATA: ("PROPERTIES", "WINDOW", "data", ""),
        place.SIDEBAR: ("VIEW_3D", "UI", "", "openclare"),
    }[where])


def choose(where):
    """As the preference does, which the add-on registered by a script has
    not."""
    place.chosen = lambda: where
    place.apply()


openclare.register()
bpy.utils.register_class(PRO_PT_hung)
owner = bpy.context.object
in_menu = [draw for draw in bpy.types.OBJECT_MT_modifier_add._dyn_ui_initialize() if draw is panels.draw_menu_entry]
assert len(in_menu) == 1
assert panel("panel").bl_context == "modifier"

# With the modifiers: the entry of the menu, until the object uses openclare.
assert not panel("panel").poll(bpy.context) and entry() == ENTRY
setup.restart(owner)
assert panel("panel").poll(bpy.context) and entry() == LEFT, "the questions are asked in the panel"
setup.close()
assert not panel("panel").poll(bpy.context) and entry() == ENTRY
assert bpy.ops.object.openclare_setup(wizard=False) == {"FINISHED"}
assert panel("panel").poll(bpy.context) and entry() == LEFT
bpy.ops.mesh.primitive_cube_add()
assert not panel("panel").poll(bpy.context) and entry() == ENTRY, "each object has its own"

# An extension hangs panels for any mesh: the panel stays for them.
extension = extend.Extension()
extend.add(extension)
assert panel("panel").poll(bpy.context)
extend.remove(extension)

# No mesh, nothing.
bpy.ops.object.empty_add()
assert not panel("panel").poll(bpy.context) and not entry()

# Elsewhere: always the panel, no entry in the menu, and everything hung
# under it goes along; from any place to any other.
bpy.context.view_layer.objects.active = owner
before = owner.oc1_settings.quads
for where in (place.DATA, place.SIDEBAR, place.MODIFIERS, place.SIDEBAR, place.DATA, place.DATA, place.MODIFIERS):
    choose(where)
    expect_at(where)
    bpy.context.view_layer.objects.active = owner
    assert panel("panel").poll(bpy.context) and panel("input").poll(bpy.context)
    bpy.ops.mesh.primitive_cube_add()
    assert not panel("panel").poll(bpy.context)
    assert panel("add").poll(bpy.context) == (where != place.MODIFIERS)
    assert entry() == (ENTRY if where == place.MODIFIERS else [])
assert owner.oc1_settings.quads == before and owner.oc1_settings.project_enabled

# Unregistered from anywhere, the classes are as they were written: the
# add-ons register again, the one that hangs its panel after this one.
for where in (place.DATA, place.SIDEBAR):
    choose(where)
    bpy.utils.unregister_class(PRO_PT_hung)
    openclare.unregister()
    assert not hasattr(bpy.types, "OPENCLARE_PT_panel")
    assert panels.draw_menu_entry not in bpy.types.OBJECT_MT_modifier_add._dyn_ui_initialize()
    assert (PRO_PT_hung.bl_space_type, PRO_PT_hung.bl_context) == ("PROPERTIES", "data")
    assert "bl_context" not in panels.OPENCLARE_PT_panel.__dict__
    openclare.register()
    bpy.utils.register_class(PRO_PT_hung)
    expect_all_at("PROPERTIES", "WINDOW", "modifier", "")
bpy.utils.unregister_class(PRO_PT_hung)
openclare.unregister()
print("PANEL PLACE OK")
