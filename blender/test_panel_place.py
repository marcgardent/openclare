"""Where the panel of openclare is: with the modifiers, one line for an
object openclare is not used on, or on the tab of the mesh, as the
preferences choose; the panels hung under it, another add-on's too, go
along.

Run with (no screen needed):
blender -b --factory-startup --python-exit-code 1 --python blender/test_panel_place.py"""

import pathlib
import sys

import bpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.remesh import extend, place, setup  # noqa: E402

BLOCKS = ("input", "engine", "output", "go", "poles")


class PRO_PT_hung(bpy.types.Panel):
    """A panel another add-on hangs under openclare's."""

    bl_label = "Hung"
    bl_idname = "PRO_PT_hung"
    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "data"
    bl_parent_id = "OPENCLARE_PT_panel"

    def draw(self, context):
        pass


def panel(name):
    return getattr(bpy.types, f"OPENCLARE_PT_{name}")


def shown():
    """Which of the line and the panel is shown for the active object."""
    return panel("start").poll(bpy.context), panel("panel").poll(bpy.context)


def expect_all_in(context):
    for name in ("start", "panel", *BLOCKS):
        assert panel(name).is_registered and panel(name).bl_context == context, (name, context)
    assert PRO_PT_hung.is_registered
    assert panel("mesh_overlays").bl_context == "data"


def choose(where):
    """As the preference does, which a script has not."""
    place.chosen = lambda: where
    place.apply()


openclare.register()
bpy.utils.register_class(PRO_PT_hung)
owner = bpy.context.object
expect_all_in("modifier")

# With the modifiers: the line, until the object uses openclare.
assert shown() == (True, False)
setup.restart(owner)
assert shown() == (False, True), "the questions are asked in the panel"
setup.close()
assert shown() == (True, False)
setup.enable(owner, setup.default_answers())
assert shown() == (False, True)
bpy.ops.mesh.primitive_cube_add()
assert shown() == (True, False), "each object has its own"

# An extension hangs panels for any mesh: the panel stays for them.
extension = extend.Extension()
extend.add(extension)
assert shown() == (False, True)
extend.remove(extension)

# No mesh, nothing.
bpy.ops.object.empty_add()
assert shown() == (False, False)

# With the mesh: always the panel, and everything hung under it goes along.
bpy.context.view_layer.objects.active = owner
settings = owner.openclare.quads
choose(place.DATA)
expect_all_in("data")
assert shown() == (False, True) and panel("input").poll(bpy.context)
bpy.ops.mesh.primitive_cube_add()
assert shown() == (False, True)
choose(place.DATA)
expect_all_in("data")
choose(place.MODIFIERS)
expect_all_in("modifier")
assert shown() == (True, False) and owner.openclare.quads == settings and owner.openclare.project_enabled

# Unregistered from either place, and registered again with the modifiers.
choose(place.DATA)
bpy.utils.unregister_class(PRO_PT_hung)
openclare.unregister()
assert not hasattr(bpy.types, "OPENCLARE_PT_panel") and not hasattr(bpy.types, "OPENCLARE_PT_start")
place.chosen = lambda: place.MODIFIERS
openclare.register()
assert panel("panel").bl_context == "modifier"
openclare.unregister()
print("PANEL PLACE OK")
