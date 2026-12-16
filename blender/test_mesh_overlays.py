"""The overlays of a mesh (`Mesh.mesh_overlays`): several per mesh, the
tools drawing in the active one, each with its own mirror; and the curves
of a file of before the overlays (`Mesh.openclare_loops`) moved to an
overlay named "Overlay" when the file is opened, mirrored as the remesh's
Symmetry was.

Run with:
blender -b --factory-startup --python-exit-code 1 --python blender/test_mesh_overlays.py"""

import math
import pathlib
import sys
import tempfile

import bpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.mesh_overlay import draw, loops, mirror  # noqa: E402

openclare.register()


def ring(height, count=90):
    radius = math.sqrt(1.0 - height * height)
    return [(radius * math.cos(a), radius * math.sin(a), height) for a in (2 * math.pi * k / count for k in range(count))]


bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4)
ball = bpy.context.active_object
overlays = ball.data.mesh_overlays

# A mesh starts with no overlay: read, it has no curve; written, it refuses.
assert len(overlays.items) == 0 and loops.layer(ball.data) is loops.NO_OVERLAY
assert not loops.layer(ball.data).items and loops.owner_shown(bpy.context) is None
try:
    loops.put(loops.layer(ball.data), "active", 0)
    raise AssertionError("wrote in no overlay")
except TypeError:
    pass

# The first curve drawn makes the first overlay, named "Overlay".
draw.kept(bpy.context, ball, ring(0.0), True, (False, False), None, 0.02)
assert [one.name for one in overlays.items] == ["Overlay"] and overlays.active == 0
first = loops.layer(ball.data)
assert len(first.items) == 1 and loops.overlay_of(first.items[0]) == first

# A second overlay, made active: the tools draw in it, the first keeps its own.
with bpy.context.temp_override(object=ball, active_object=ball):
    assert bpy.ops.object.mesh_overlay_add() == {"FINISHED"}
assert [one.name for one in overlays.items] == ["Overlay", "Overlay.001"] and overlays.active == 1
assert not loops.layer(ball.data).items
draw.kept(bpy.context, ball, ring(0.4), True, (True, False), None, 0.02)
draw.kept(bpy.context, ball, ring(-0.4), True, (False, True), None, 0.02)
second = loops.layer(ball.data)
assert len(second.items) == 2 and len(overlays.items[0].items) == 1
assert loops.overlay_of(second.items[1]) == second

# The remesh reads the active overlay.
curves, marks = loops.loops_of(ball.data)
assert len(curves) == 2 and marks == [(True, False), (False, True)], marks
overlays.active = 0
curves, marks = loops.loops_of(ball.data)
assert len(curves) == 1 and marks == [(False, False)], marks

# Each overlay has its own mirror.
mirror.toggle(ball, "X")
assert mirror.axis_of(ball) == 0 and overlays.items[0].mirror == "X" and overlays.items[1].mirror == "NONE"
assert mirror.axis_of(ball, overlays.items[1]) is None
overlays.active = 1
assert mirror.axis_of(ball) is None
mirror.toggle(ball, "Z")
assert mirror.axis_of(ball) == 2 and overlays.items[0].mirror == "X"
mirror.toggle(ball, "Z")
assert mirror.axis_of(ball) is None

# Hidden, an overlay is not drawn; the others are.
overlays.items[0].show = False
assert loops.shown_layers(ball.data) == [overlays.items[1]]
overlays.items[0].show = True

# The active overlay removed: the one before it becomes active.
with bpy.context.temp_override(object=ball, active_object=ball):
    assert bpy.ops.object.mesh_overlay_remove() == {"FINISHED"}
assert [one.name for one in overlays.items] == ["Overlay"] and overlays.active == 0
assert len(loops.layer(ball.data).items) == 1
print("OVERLAYS: two overlays, each drawn in while active, each with its mirror")

# A file of before the overlays: its curves under Mesh.openclare_loops, the
# remesh's Symmetry across Y. Opened, they are an overlay "Overlay" of their
# own, mirrored across Y; the old property is gone.
bpy.ops.mesh.primitive_uv_sphere_add(location=(4.0, 0.0, 0.0))
old = bpy.context.active_object
old.openclare.symmetry = "Y"
old.data["openclare_loops"] = {
    "items": [
        {"name": "Loop 1", "closed": True, "sharp": True, "points": [{"co": point} for point in ring(0.2)]},
        {"name": "Loop 2", "closed": False, "seam": True, "points": [{"co": point} for point in ring(-0.2)[:20]]},
    ],
    "active": 1,
    "next_id": 7,
}
old.data.name = "Before"
path = pathlib.Path(tempfile.mkdtemp()) / "before.blend"
bpy.ops.wm.save_as_mainfile(filepath=str(path))
bpy.ops.wm.open_mainfile(filepath=str(path))
mesh = bpy.data.meshes["Before"]
assert "openclare_loops" not in mesh, mesh.keys()
moved = mesh.mesh_overlays
assert [one.name for one in moved.items] == ["Overlay"] and moved.active == 0
overlay = moved.items[0]
assert [loop.name for loop in overlay.items] == ["Loop 1", "Loop 2"]
assert overlay.items[0].closed and overlay.items[0].sharp and not overlay.items[0].seam
assert not overlay.items[1].closed and overlay.items[1].seam and len(overlay.items[1].points) == 20
assert overlay.active == 1 and overlay.next_id == 7 and overlay.mirror == "Y", (overlay.active, overlay.next_id, overlay.mirror)
assert abs(overlay.items[0].points[0].co[2] - 0.2) < 1e-6
# A mesh of the overlays keeps them as they were.
assert [len(one.items) for one in bpy.data.meshes["Icosphere"].mesh_overlays.items] == [1]
print("MIGRATION: the curves of a file of before are the overlay \"Overlay\", mirrored as the remesh was")
