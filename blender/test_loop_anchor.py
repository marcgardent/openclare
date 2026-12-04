"""The loops anchored on the mesh (docs/DRAW_ON_MESH.md, milestone G0): a loop
keeps the triangle each of its points lies on and its place in it, and
follows a sculpt that keeps the faces without looking for nearest places;
its handles turn with their triangle; a change of the faces leaves it where
it was.

The sculpt is a twist of a sphere about its axis: the surface is the same
sphere, so nearest places would leave a loop where it was, while the twist
carries every point of the surface round. A loop that follows the twist was
moved by its anchors.

Run with blender -b --factory-startup --python-exit-code 1 --python blender/test_loop_anchor.py"""

import math
import pathlib
import sys

import bmesh
import bpy
import numpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare import anchor, draw, loops  # noqa: E402

openclare.register()

TURN = 0.6  # radians at the top, nothing at the bottom


def twisted(points):
    """`points` (n × 3) turned about z by an angle that grows with z."""
    points = numpy.asarray(points, numpy.float64)
    angle = TURN * (points[:, 2] + 1.0) / 2.0
    cos, sin = numpy.cos(angle), numpy.sin(angle)
    return numpy.stack([cos * points[:, 0] - sin * points[:, 1], sin * points[:, 0] + cos * points[:, 1], points[:, 2]], 1)


def latitude(height, count=360):
    radius = math.sqrt(1.0 - height * height)
    return [(radius * math.cos(a), radius * math.sin(a), height) for a in (2 * math.pi * k / count for k in range(count))]


def meridian(count=60):
    return [(math.sin(a), 0.0, math.cos(a)) for a in (math.pi * (0.15 + 0.7 * k / (count - 1)) for k in range(count))]


def looks():
    """Three looks of the timer: the shape and the writes seen, then acted on."""
    bpy.context.view_layer.update()
    for _ in range(3):
        anchor.step(bpy.context)


bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5)
ball = bpy.context.active_object
project = ball.data.openclare_loops

# A ring drawn as a curve (control points and handles), and a meridian kept
# as drawn (points only).
draw.kept(bpy.context, ball, latitude(0.3), True, (False, 0.0, False), None, 0.02)
ring = project.items[0]
side = loops.add(ball.data, meridian(), False, (False, 0.0, False))
assert len(ring.controls) >= 3 and not len(side.controls)
assert not ring.anchored and not side.anchored, "a loop written is anchored only by the timer"

looks()
assert ring.anchored and ring.anchored == side.anchored, "the timer did not anchor the loops"
key = ring.anchored
assert anchor.follow(bpy.context, ball) == 0, "a loop moved while the shape did not"
# Anchoring lays the points on their places: those drawn off the surface are on it now.
tree = draw.surface_tree(bpy.context, ball)
assert max(tree.find_nearest(tuple(point))[3] for point in loops.points_of(side)) < 1e-5

before_points = {loop.name: loops.points_of(loop).astype(numpy.float64) for loop in (ring, side)}
before_controls = [(numpy.array(c.co), numpy.array(c.left), numpy.array(c.right)) for c in ring.controls]

# The twist: every vertex moved, the faces the same.
mesh = ball.data
positions = numpy.empty(3 * len(mesh.vertices), numpy.float32)
mesh.vertices.foreach_get("co", positions)
mesh.vertices.foreach_set("co", twisted(positions.reshape(-1, 3)).astype(numpy.float32).reshape(-1))
mesh.update()
looks()
assert anchor.key_of(bpy.context, ball) == key, "the twist changed the topology key"

tree = draw.surface_tree(bpy.context, ball)
for loop in (ring, side):
    now = loops.points_of(loop).astype(numpy.float64)
    expected = twisted(before_points[loop.name])
    off = numpy.linalg.norm(now - expected, axis=1).max()
    gap = max(tree.find_nearest(tuple(point))[3] for point in now)
    print(f"ANCHOR {loop.name}: {len(now)} points, at most {off:.2e} from the twisted ones, {gap:.1e} off the surface")
    assert off < 2e-3, f"{loop.name} did not follow the twist ({off})"
    assert gap < 1e-5, f"{loop.name} left the surface ({gap})"
    # Nearest places would have left it where it was: the twist moved it.
    assert numpy.linalg.norm(now - before_points[loop.name], axis=1).max() > 0.1

worst = 0.0
for control, (co, left, right) in zip(ring.controls, before_controls):
    expected_co = twisted([co])[0]
    assert numpy.linalg.norm(numpy.array(control.co) - expected_co) < 2e-3
    for handle, old in ((control.left, left), (control.right, right)):
        new_vector = numpy.array(handle) - numpy.array(control.co)
        old_vector = twisted([co + 1e-4 * (old - co) / max(numpy.linalg.norm(old - co), 1e-12)])[0] - expected_co
        cos = new_vector @ old_vector / (numpy.linalg.norm(new_vector) * numpy.linalg.norm(old_vector))
        worst = max(worst, math.degrees(math.acos(min(1.0, cos))))
print(f"ANCHOR handles: turned with the twist within {worst:.2f} degrees")
assert worst < 3.0, f"a handle did not turn with its triangle ({worst} degrees)"

# Nothing moves while the shape stays the same.
followed = {loop.name: loops.points_of(loop).copy() for loop in (ring, side)}
looks()
assert all((loops.points_of(loop) == followed[loop.name]).all() for loop in (ring, side))

# Other faces: the loops are left where they are, and not anchored on them.
bm = bmesh.new()
bm.from_mesh(mesh)
bmesh.ops.subdivide_edges(bm, edges=bm.edges[:40], cuts=1)
bm.to_mesh(mesh)
bm.free()
mesh.update()
looks()
assert anchor.key_of(bpy.context, ball) != key, "the topology key missed a change of the faces"
assert all((loops.points_of(loop) == followed[loop.name]).all() for loop in (ring, side)), "moved on other faces"
assert ring.anchored == key, "a loop anchored on other faces was anchored again"

# A tool writing a loop at each move is not interrupted: the loop is
# anchored once the writes stop.
for _ in range(3):
    loops.set_points(side, meridian(), False)
    anchor.step(bpy.context)
    assert not side.anchored, "a loop was anchored while a tool was writing it"

# A loop written again is anchored again, on the faces as they are.
loops.set_points(side, meridian(), False)
assert not side.anchored
looks()
assert side.anchored == anchor.key_of(bpy.context, ball)

openclare.unregister()
print("ANCHOR OK")
