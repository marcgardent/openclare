"""Live Patches: the patches the loops close, filled with quads by the
engine at each change of the loops, drawn over the object, and made a mesh
by Make Mesh (docs/DRAW_ON_MESH.md, G1 and G3).

Run with (no screen needed):
scripts/blender-hidden.sh -b --factory-startup --python-exit-code 1 --python blender/test_live_patches.py"""

import math
import pathlib
import sys

import bpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.mesh_overlay import loops  # noqa: E402
from openclare.remesh import live_patches  # noqa: E402
from openclare.mesh_overlay.loops import layer_to_write  # noqa: E402

openclare.register()

for one in list(bpy.data.objects):
    bpy.data.objects.remove(one)
bpy.ops.mesh.primitive_grid_add(x_subdivisions=16, y_subdivisions=16, size=2.0)
owner = bpy.context.active_object
owner.openclare.target = "SIZE"
owner.openclare.largest_quad = 0.1


def line(a, b, steps=36):
    return [tuple(a[i] + (b[i] - a[i]) * k / steps for i in range(3)) for k in range(steps + 1)]


# A hash: four strokes that close one square of 0.8 by 0.8.
for a, b in (((-0.9, -0.4, 0), (0.9, -0.4, 0)), ((-0.9, 0.4, 0), (0.9, 0.4, 0)),
             ((-0.4, -0.9, 0), (-0.4, 0.9, 0)), ((0.4, -0.9, 0), (0.4, 0.9, 0))):
    loops.add(owner.data, line(a, b), False, (False, False))

assert live_patches.status_text() is None, "said while off"
bpy.context.scene.openclare_inspect.patches = True
assert live_patches.shown(owner) is None and live_patches.STATE["pending"]
live_patches.refresh()
patched = live_patches.shown(owner)
assert patched is not None, live_patches.STATE["error"]
assert len(patched.states) == 1 and patched.states[0] == 0 and patched.sides[0] == 4, (patched.states, patched.sides)
assert len(patched.quads) == 64 and len(patched.positions) == 81, (len(patched.quads), len(patched.positions))
said = live_patches.status_text()
assert said.startswith("Live Patches: 1 filled, 64 quads"), said
# The same loops: nothing filled again.
seconds = live_patches.STATE["seconds"]
live_patches.STATE["seconds"] = -1.0
live_patches.refresh()
assert live_patches.STATE["seconds"] == -1.0, "filled again without a change"
live_patches.STATE["seconds"] = seconds

# A loop moved: filled again, at once. The square is now 0.8 by 1.0.
loops.set_points(layer_to_write(owner.data).items[1], line((-0.9, 0.6, 0), (0.9, 0.6, 0)), False)
assert live_patches.shown(owner) is patched, "the patches of before stay shown until filled again"
live_patches.refresh()
patched = live_patches.shown(owner)
assert len(patched.quads) == 8 * 10, len(patched.quads)

# A seven-sided patch is found and left empty, its border drawn red.
seven = [(0.7 * math.cos(k * 2 * math.pi / 7), 0.7 * math.sin(k * 2 * math.pi / 7), 0)
         for k in range(7)]
for item in range(len(layer_to_write(owner.data).items) - 1, -1, -1):
    layer_to_write(owner.data).items.remove(item)
points = [p for k in range(7) for p in line(seven[k], seven[(k + 1) % 7], 12)[:-1]]
loops.add(owner.data, points, True, (False, False))
live_patches.refresh()
patched = live_patches.shown(owner)
assert list(patched.states) == [1] and not len(patched.quads), patched.states
assert "more than six sides" in live_patches.status_text(), live_patches.status_text()
assert [len(borders) for borders in patched.borders] == [1], [len(borders) for borders in patched.borders]

# Two concentric circles: a disk inside, and a ring between them filled with
# rows of quads, no pole; no quad covered twice.
for item in range(len(layer_to_write(owner.data).items) - 1, -1, -1):
    layer_to_write(owner.data).items.remove(item)
for radius in (0.3, 0.7):
    loops.add(owner.data, [(radius * math.cos(k * 2 * math.pi / 64), radius * math.sin(k * 2 * math.pi / 64), 0)
                           for k in range(64)], True, (False, False))
live_patches.refresh()
patched = live_patches.shown(owner)
assert list(patched.states) == [0, 0], (list(patched.states), live_patches.STATE["error"])
assert sorted(len(borders) for borders in patched.borders) == [1, 2], "a disk, then a ring of two borders"
quads = [patched.positions[list(quad)] for quad in patched.quads]
area = sum(0.5 * abs(sum(q[i][0] * q[(i + 1) % 4][1] - q[(i + 1) % 4][0] * q[i][1] for i in range(4)))
           for q in quads)
assert abs(area - math.pi * 0.49) < 0.03 * math.pi * 0.49, area

# Back to the square: Make Mesh makes an object of its quads, in the place
# of the object.
for item in range(len(layer_to_write(owner.data).items) - 1, -1, -1):
    layer_to_write(owner.data).items.remove(item)
loops.add(owner.data, [p for a, b in (((-0.4, -0.4, 0), (0.4, -0.4, 0)), ((0.4, -0.4, 0), (0.4, 0.4, 0)),
                                      ((0.4, 0.4, 0), (-0.4, 0.4, 0)), ((-0.4, 0.4, 0), (-0.4, -0.4, 0)))
                       for p in line(a, b, 16)[:-1]], True, (False, False))
owner.location = (3.0, 0.0, 0.0)
bpy.context.view_layer.update()
assert bpy.ops.openclare.patches_to_mesh() == {"FINISHED"}
made = bpy.data.objects[f"{owner.name} Patches"]
assert len(made.data.polygons) == 64 and all(len(face.vertices) == 4 for face in made.data.polygons)
assert tuple(made.location) == (3.0, 0.0, 0.0)
assert bpy.context.active_object is owner, "the object drawn on stays the active one"

bpy.context.scene.openclare_inspect.patches = False
assert live_patches.status_text() is None
# Experimental: with the experimental features hidden, the checkbox does nothing.
from openclare.remesh import experimental  # noqa: E402

bpy.context.scene.openclare_inspect.patches = True
experimental.assumed = False
assert not live_patches.is_on() and live_patches.status_text() is None, "runs while experimental features are hidden"
experimental.assumed = True
assert live_patches.is_on()
bpy.context.scene.openclare_inspect.patches = False
openclare.unregister()
print("LIVE PATCHES OK")
