"""The tools write the loops without Blender taking it for a change of the
mesh: a loop drawn, a point dragged, a click that chooses a point, the
anchors written by the timer, a pin. Set as attributes with an update
function, or by foreach_set, the properties of the loops tag the geometry of
the mesh, and Blender evaluates the object again at the next frame: a
quarter of a second for a Multires of 700,000 faces, at each move of the
mouse (bench/dom_profile.py). Here no write evaluates the object, and what
the tools read stays what it was written.

Run with blender -b --factory-startup --python-exit-code 1 --python blender/test_loop_quiet_writes.py"""

import math
import pathlib
import sys

import bpy
import numpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.base import generations, mesh_surface  # noqa: E402
from openclare.mesh_overlay import anchor, draw, edit, edit_session, loops, pins, selection  # noqa: E402
from openclare.mesh_overlay.loops import layer_to_write  # noqa: E402

openclare.register()

UPDATES = []


def told(_scene, depsgraph):
    for update in depsgraph.updates:
        if update.is_updated_geometry and isinstance(update.id, (bpy.types.Object, bpy.types.Mesh)):
            UPDATES.append(update.id.name)


bpy.app.handlers.depsgraph_update_post.append(told)


def quiet(what):
    """Blender brought up to date: nothing of the mesh evaluated again."""
    UPDATES.clear()
    bpy.context.evaluated_depsgraph_get()
    assert not UPDATES, f"{what}: the mesh was evaluated again ({UPDATES})"
    print(f"QUIET: {what}")


def latitude(height, count=120):
    radius = math.sqrt(1.0 - height * height)
    return [(radius * math.cos(a), radius * math.sin(a), height) for a in (2 * math.pi * k / count for k in range(count))]


def meridian(count=60):
    return [(math.sin(a), 0.0, math.cos(a)) for a in (math.pi * (0.15 + 0.7 * k / (count - 1)) for k in range(count))]


bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5)
ball = bpy.context.active_object
project = layer_to_write(ball.data)
step = mesh_surface.step_of(ball)
bpy.context.evaluated_depsgraph_get()

draw.kept(bpy.context, ball, latitude(0.0), True, (False, False), None, 0.5 * step)
draw.kept(bpy.context, ball, meridian(), False, (True, False), None, 0.5 * step)
quiet("two loops drawn")
assert len(project.items) == 2 and project.items[0].closed and not project.items[1].closed
assert project.items[1].sharp and not project.items[1].seam
assert all(len(loop.controls) >= 2 for loop in project.items)

# A control point of the latitude dragged, as Edit Loop does at each move.
session = edit_session.Session(bpy.context, ball, 0)
before = loops.points_of(project.items[0]).copy()
target = tuple(c * 1.0 for c in session.curve[0][0])
target = (target[0], target[1], target[2] + 0.1)
drag = edit.Drag(session, "POINT", 0, session.curve[0][0], "EDIT")
assert drag.to(session.surface(target)[0], exact=True), "the point could not be dragged"
quiet("a point dragged")
after = loops.points_of(project.items[0])
assert after.shape != before.shape or numpy.abs(after - before).max() > 1e-3, "the loop did not move"
assert project.items[0].closed

# A click that chooses a point: the active loop and point are written.
selection.click_choose(ball, ("POINT", 1, 1), "SET")
quiet("a click chose a point")
assert project.active == 1 and project.control == 1, (project.active, project.control)
assert selection.chosen(ball) == {1: {1}}

# The timer anchors the loops written: their points keep their anchors.
for _ in range(3):
    anchor.step(bpy.context)
quiet("the loops anchored")
assert all(loop.anchored for loop in project.items), [loop.anchored for loop in project.items]
weights = numpy.empty(2 * len(project.items[0].points), numpy.float32)
project.items[0].points.foreach_get("anchor_weights", weights)
assert weights.any(), "no anchor written"
positions = numpy.empty(3 * len(ball.data.vertices))
ball.data.vertices.foreach_get("co", positions)
vertices = numpy.empty(3 * len(project.items[0].points), numpy.int32)
project.items[0].points.foreach_get("anchor_vertices", vertices)
on = anchor.located(vertices.reshape(-1, 3), weights.reshape(-1, 2), positions.reshape(-1, 3))
assert numpy.abs(on - loops.points_of(project.items[0])).max() < 1e-4, "the anchors are not where the points are"

# The two loops crossing are pinned where they cross; the pin holds when one
# of them is dragged.
places = pins.soft_pins(ball)
assert places, "the latitude and the meridian do not cross"
lines = [0, 1]
place = places[0]
pins.pin_together(bpy.context, ball, [], lines, place)
quiet("a crossing pinned")
pinned = [(k, n) for k, loop in enumerate(project.items) for n, c in enumerate(loop.controls) if c.pin_kind]
assert len(pinned) == 2 and {k for k, _ in pinned} == {0, 1}, pinned
assert not pins.soft_pins(ball) or all(math.dist(p, place) > step for p in pins.soft_pins(ball))
(k, n), (j, m) = pinned
session = edit_session.Session(bpy.context, ball, k)
drag = edit.Drag(session, "POINT", n, session.curve[n][0], "EDIT")
moved = tuple(project.items[k].controls[n].co)
moved = session.surface((moved[0] + 0.05, moved[1] + 0.05, moved[2] + 0.05))[0]
assert drag.to(moved, exact=True)
quiet("a pinned point dragged")
gap = math.dist(project.items[k].controls[n].co, project.items[j].controls[m].co)
assert gap < 1e-3 * step + 1e-6, f"the pin did not hold: {gap}"

# A loop marked from the panel is set as an attribute: Blender is told, as
# no change of shape; what was read of the surface is kept. A true change of
# the mesh after it reads the surface again.
assert generations.shape_changed in bpy.app.handlers.depsgraph_update_post
bpy.context.evaluated_depsgraph_get()
tree = mesh_surface.surface_tree(bpy.context, ball)
project.items[1].seam = True
bpy.context.evaluated_depsgraph_get()
assert mesh_surface.surface_tree(bpy.context, ball) is tree, "a mark of a loop read the surface again"
loops.set_points(project.items[0], latitude(0.2), True)
bpy.context.evaluated_depsgraph_get()
ball.data.vertices[1].co.z += 0.01
ball.data.update()
bpy.context.evaluated_depsgraph_get()
assert mesh_surface.surface_tree(bpy.context, ball) is not tree, "a change of the mesh after a write was not seen"
print("QUIET: a mark set from the panel is no change of shape; a true one after a write is")

print("QUIET WRITES OK")
