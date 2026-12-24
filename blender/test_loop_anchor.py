"""The loops anchored on the mesh (docs/MESH_OVERLAY.md, ARR-01 to SUI-14): a loop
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
from openclare.base import bezier, mesh_surface  # noqa: E402
from openclare.mesh_overlay import anchor, draw, loops  # noqa: E402
from openclare.mesh_overlay.loops import layer_to_write  # noqa: E402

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
    # The loops written told to Blender, as a window would at once.
    bpy.context.view_layer.update()


bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5)
ball = bpy.context.active_object
project = layer_to_write(ball.data)

# A ring drawn as a curve (control points and handles), and a meridian kept
# as drawn (points only).
draw.kept(bpy.context, ball, latitude(0.3), True, (False, False), None, 0.02)
ring = project.items[0]
side = loops.add(ball.data, meridian(), False, (False, False))
assert len(ring.controls) >= 3 and not len(side.controls)
assert not ring.anchored and not side.anchored, "a loop written is anchored only by the timer"

looks()
assert ring.anchored and ring.anchored == side.anchored, "the timer did not anchor the loops"
key = ring.anchored
assert not anchor.follow(bpy.context, ball), "a loop moved while the shape did not"
# Anchoring lays the points on their places: those drawn off the surface are on it now.
tree = mesh_surface.surface_tree(bpy.context, ball)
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

tree = mesh_surface.surface_tree(bpy.context, ball)
for loop in (ring, side):
    now = loops.points_of(loop).astype(numpy.float64)
    expected = twisted(before_points[loop.name])
    if len(loop.controls):
        # The line between its control points is laid again on the surface
        # twisted (docs/MESH_OVERLAY.md SEG-02, SUI-02): not point for point.
        off = bezier.off_line(now, expected, True)
    else:
        off = numpy.linalg.norm(now - expected, axis=1).max()
    gap = max(tree.find_nearest(tuple(point))[3] for point in now)
    print(f"ANCHOR {loop.name}: {len(now)} points, at most {off:.2e} from the twisted ones, {gap:.1e} off the surface")
    assert off < 2e-3, f"{loop.name} did not follow the twist ({off})"
    assert gap < 1e-5, f"{loop.name} left the surface ({gap})"
    # Nearest places would have left it where it was: the twist moved it.
    assert numpy.linalg.norm(now[0] - before_points[loop.name][0]) > 0.1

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

# Other faces: the loops are anchored again on them, from where they are.
bm = bmesh.new()
bm.from_mesh(mesh)
bmesh.ops.subdivide_edges(bm, edges=bm.edges[:40], cuts=1)
bm.to_mesh(mesh)
bm.free()
mesh.update()
looks()
looks()
new_key = anchor.key_of(bpy.context, ball)
assert new_key != key, "the topology key missed a change of the faces"
assert ring.anchored == new_key and side.anchored == new_key, "a loop on other faces was not anchored again"
assert len(ring.controls) == len(before_controls), "a control point went though its faces stayed"
for loop in (ring, side):
    off = max(numpy.linalg.norm(followed[loop.name] - point, axis=1).min() for point in loops.points_of(loop))
    assert off < 0.05, f"{loop.name} moved when anchored again ({off})"

# Faces deleted under a control point of the ring and across the meridian:
# the curves are cut there (docs/MESH_OVERLAY.md FAC-03): the ring opened where its point
# went, the meridian in two pieces, each piece on the surface, editable, and
# each end of a piece on the rim of the hole, where its line left the
# surface (Marc, 10 December 2026), not back at the control point before.


def delete_faces(near, radius):
    bm = bmesh.new()
    bm.from_mesh(mesh)
    doomed = [face for face in bm.faces
              if min(numpy.linalg.norm(numpy.array(face.calc_center_median()) - at) for at in near) < radius]
    bmesh.ops.delete(bm, geom=doomed, context="FACES")
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    looks()
    looks()


def rim_gap(point):
    """How far `point` is from the rim of the holes: the open edges."""
    point = numpy.asarray(point, numpy.float64)
    best = math.inf
    for edge in mesh.edges:
        if edge_faces.get(edge.key, 0) != 1:
            continue
        a, b = (numpy.array(mesh.vertices[v].co, numpy.float64) for v in edge.vertices)
        t = numpy.clip((point - a) @ (b - a) / max((b - a) @ (b - a), 1e-30), 0.0, 1.0)
        best = min(best, numpy.linalg.norm(a + t * (b - a) - point))
    return best


def open_edges():
    counts = {}
    for polygon in mesh.polygons:
        for key in polygon.edge_keys:
            counts[key] = counts.get(key, 0) + 1
    return counts


def ends_on_rim(loop, cut_ends):
    """The ends of `loop` that a hole cut (`cut_ends`: first, last) lie on
    its rim."""
    line = loops.points_of(loop)
    ends = [line[0], line[-1]]
    return [rim_gap(end) for end, cut in zip(ends, cut_ends) if cut]


def on_surface(loop):
    tree = mesh_surface.surface_tree(bpy.context, ball)
    return max(tree.find_nearest(tuple(point))[3] for point in loops.points_of(loop)) < 1e-5


control = numpy.array(ring.controls[0].co)
middle = loops.points_of(side)[len(side.points) // 2].astype(numpy.float64)
counts = len(ring.controls), len(side.points)
delete_faces((control, middle), 0.2)
holed = anchor.key_of(bpy.context, ball)
ring, side = project.items[0], project.items[1]
assert len(project.items) == 3, f"the meridian was not cut in two ({len(project.items)} loops)"
assert all(loop.anchored == holed for loop in project.items), "a loop over a hole was not anchored again"
assert not ring.closed, "the ring was not opened where its point went"
# Its point over the hole gone, a point put at either rim of the hole.
assert len(ring.controls) == counts[0] + 1, f"the ring was not cut at the rim ({counts[0]} -> {len(ring.controls)})"
assert min(numpy.linalg.norm(numpy.array(c.co) - control) for c in ring.controls) > 0.15
edge_faces = open_edges()
step = mesh_surface.step_of(ball)
gaps = ends_on_rim(ring, (True, True))
assert max(gaps) < 0.1 * step, f"the ring does not end on the rim of the hole ({gaps}, step {step})"
pieces = [project.items[1], project.items[2]]
assert all(not len(piece.controls) and len(piece.points) >= 2 for piece in pieces)
left = sum(len(piece.points) for piece in pieces)
assert left < counts[1], "the points over the hole stayed"
# The two pieces on either side of the hole, none across it.
heights = sorted((loops.points_of(piece)[:, 2].min(), loops.points_of(piece)[:, 2].max()) for piece in pieces)
assert heights[0][1] < middle[2] < heights[1][0], f"a piece of the meridian crosses the hole ({heights})"
assert all(on_surface(loop) for loop in project.items), "a loop left off the surface"
# The meridian runs from the top down: the upper piece cut at its end, the
# lower one at its start.
lower, upper = sorted(pieces, key=lambda piece: loops.points_of(piece)[:, 2].min())
gaps += ends_on_rim(lower, (True, False)) + ends_on_rim(upper, (False, True))
assert max(gaps) < 0.1 * step, f"the meridian does not end on the rim of the hole ({gaps}, step {step})"
print(f"ANCHOR hole: the ring opened, {len(ring.controls)} control points from {counts[0]}; the meridian cut in two, "
      f"{left} of {counts[1]} points; every end on the rim, at most {max(gaps) / step:.3f} steps off")

# Faces deleted under a segment of the ring, between two of its control
# points: the ring is cut there too, though no control point went.
line = loops.points_of(ring).astype(numpy.float64)
at = [int(numpy.argmin(numpy.linalg.norm(line - numpy.array(c.co), axis=1))) for c in ring.controls]
under = line[(at[1] + at[2]) // 2]
before = len(project.items), len(ring.controls)
delete_faces((under,), 0.2)
assert all(numpy.linalg.norm(numpy.array(c.co) - under) > 0.1 for loop in project.items for c in loop.controls)
assert len(project.items) == before[0] + 1, f"the ring was not cut under its segment ({len(project.items)} loops)"
ring, cut_off = project.items[0], project.items[-1]
# No control point went; one put on each rim of the hole.
assert len(ring.controls) + len(cut_off.controls) == before[1] + 2, "a control point went with no face under it"
assert all(numpy.linalg.norm(loops.points_of(loop) - under, axis=1).min() > 0.1 for loop in (ring, cut_off)), \
    "a piece of the ring still runs over the hole"
edge_faces = open_edges()
gaps = [min(rim_gap(end) for end in (loops.points_of(loop)[0], loops.points_of(loop)[-1])) for loop in (ring, cut_off)]
assert max(gaps) < 0.1 * step, f"the ring cut under its segment does not end on the rim ({gaps})"
print(f"ANCHOR segment: the ring cut under its segment, {len(ring.controls)} and {len(cut_off.controls)} control points")

# A loop left with fewer than two points goes.
loops.add(ball.data, [(0.2 * math.cos(a), 0.2 * math.sin(a), -0.98) for a in (0.0, 2.0, 4.0)], True, (False, False))
looks()
assert project.items[-1].anchored
before = len(project.items)
bm = bmesh.new()
bm.from_mesh(mesh)
bmesh.ops.delete(bm, geom=[face for face in bm.faces if face.calc_center_median().z < -0.6], context="FACES")
bm.to_mesh(mesh)
bm.free()
mesh.update()
looks()
looks()
assert len(project.items) == before - 1, f"a loop with its faces all gone stayed ({len(project.items)} loops)"
assert all(loop.anchored == anchor.key_of(bpy.context, ball) for loop in project.items)
side = project.items[1]

# A new topology takes no point away, however far it moves the surface:
# a cube made round by a Subdivision applied, its corners drawn in.
bpy.ops.mesh.primitive_cube_add()
cube = bpy.context.active_object
belt = loops.add(cube.data, [(x, y, 0.0) for x, y in
                             [(-1 + k / 10, -1) for k in range(20)] + [(1, -1 + k / 10) for k in range(20)] +
                             [(1 - k / 10, 1) for k in range(20)] + [(-1, 1 - k / 10) for k in range(20)]],
                 True, (False, False))
looks()
assert belt.anchored
cube.modifiers.new("round", "SUBSURF").levels = 2
bpy.ops.object.modifier_apply(modifier="round")
looks()
looks()
corner = numpy.linalg.norm(loops.points_of(belt)[:, :2], axis=1).max()
print(f"ANCHOR new topology: the belt kept {len(belt.points)} of 80 points, its corners drawn in to {corner:.2f}")
assert len(belt.points) == 80, f"a new topology took points away ({len(belt.points)} of 80 left)"
assert belt.anchored == anchor.key_of(bpy.context, cube)
assert corner < 1.3, "the belt was not laid on the round cube"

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

# In Edit Mode, faces deleted cut a loop at the end of the action, without
# waiting for Object Mode (Marc, 10 December 2026).
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, location=(5.0, 0.0, 0.0))
edited = bpy.context.active_object
draw.kept(bpy.context, edited, latitude(0.0), True, (False, False), None, 0.02)
looks()
belt = layer_to_write(edited.data).items[0]
assert belt.anchored and belt.closed
controls = len(belt.controls)
bpy.ops.object.mode_set(mode="EDIT")
looks()
edit_mesh = bmesh.from_edit_mesh(edited.data)
gap = numpy.array((math.cos(1.9), math.sin(1.9), 0.0))
bmesh.ops.delete(edit_mesh, geom=[face for face in edit_mesh.faces
                                  if numpy.linalg.norm(numpy.array(face.calc_center_median()) - gap) < 0.3],
                 context="FACES")
bmesh.update_edit_mesh(edited.data)
looks()
looks()
belt = layer_to_write(edited.data).items[0]
assert edited.mode == "EDIT"
assert not belt.closed, "faces deleted in Edit Mode did not cut the loop there"
assert len(belt.controls) == controls + 2, f"the loop was not cut on the rim ({controls} -> {len(belt.controls)})"
mesh = edited.data
edge_faces = open_edges()
gaps = ends_on_rim(belt, (True, True))
assert max(gaps) < 0.1 * mesh_surface.step_of(edited), f"the loop cut in Edit Mode does not end on the rim ({gaps})"
bpy.ops.object.mode_set(mode="OBJECT")
looks()
assert len(layer_to_write(edited.data).items[0].controls) == controls + 2, "the loop changed again in Object Mode"
print(f"ANCHOR edit mode: the belt cut on the rim while editing, {controls} -> {controls + 2} control points")

openclare.unregister()
print("ANCHOR OK")
