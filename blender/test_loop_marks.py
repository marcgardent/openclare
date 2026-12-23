"""The marks of the loops (Sharp, Seam) set on the loops of the
points chosen, from the menu Curve > Mark of the header of Select or Ctrl E,
as Blender's Edge menu sets them on the edges chosen.

Run with:
blender -b --factory-startup --python-exit-code 1 --python blender/test_loop_marks.py"""

import math
import pathlib
import sys

import bpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.mesh_overlay import attributes, draw, keyboard, selection  # noqa: E402
from openclare.mesh_overlay.loops import layer_to_write  # noqa: E402

openclare.register()
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4)
ball = bpy.context.active_object
for height in (-0.4, 0.0, 0.4):
    radius = math.sqrt(1.0 - height * height)
    draw.kept(bpy.context, ball, [(radius * math.cos(a), radius * math.sin(a), height)
                                  for a in (2 * math.pi * k / 90 for k in range(90))], True, (False, False), None, 0.02)
items = layer_to_write(ball.data).items
assert len(items) == 3 and all(len(loop.controls) >= 2 for loop in items), [(len(loop.controls), len(loop.points)) for loop in items]


def marks():
    return [(loop.sharp, loop.seam) for loop in items]


def mark(kind, clear=False):
    return bpy.ops.object.openclare_loops_mark(mark=kind, clear=clear)


# Nothing chosen: nothing marked.
selection.choose(ball, {})
assert mark("SHARP") == {"CANCELLED"} and marks() == [(False, False)] * 3

# A point of the first loop and two of the last: those two loops marked whole.
selection.choose(ball, {0: {1}, 2: {0, 2}})
assert mark("SHARP") == {"FINISHED"}
assert marks() == [(True, False), (False, False), (True, False)], marks()
assert mark("SEAM") == {"FINISHED"}
assert marks() == [(True, True), (False, False), (True, True)], marks()
# Cleared one by one, the others kept.
assert mark("SHARP", clear=True) == {"FINISHED"}
assert marks() == [(False, True), (False, False), (False, True)], marks()
assert mark("SEAM", clear=True) == {"FINISHED"}
assert marks() == [(False, False)] * 3

# The menu: Curve > Mark in the header of Select, and Ctrl E.
assert hasattr(bpy.types, "OPENCLARE_MT_loops_mark")
entries = [entry for entry in keyboard.OPENCLARE_TL_loops_keyboard.bl_keymap
           if entry[1] == {"type": "E", "value": "PRESS", "ctrl": True}]
assert entries and entries[0][0] == "wm.call_menu" and dict(entries[0][2]["properties"])["name"] == "OPENCLARE_MT_loops_mark"
# Blender's own icons of the marks, as in its Edge menu: names Blender knows.
known = bpy.types.UILayout.bl_rna.functions["operator"].parameters["icon"].enum_items.keys()
icons = {one.icon for one in attributes.marks()}
assert icons == ({"EDGE_SHARP", "EDGE_SEAM"} if "EDGE_SEAM" in known else {"NONE"}) and icons <= set(known), icons
print("LOOP MARKS OK")
