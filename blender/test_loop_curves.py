"""The loops as Bezier curves in Blender: Draw Loop and Ring Loop keep a
curve of few control points and its line on the surface, laid by the engine
as on a sheet of paper (docs/SURFACE_BEZIER.md; the library of
blender/openclare/lib, made by make addon); a stroke that cannot be one is
kept as drawn; the handles end on the model; and the surface read from a BVH
tree keeps to one side of a thin plate.
Run with blender -b --factory-startup --python-exit-code 1 --python blender/test_loop_curves.py"""

import importlib
import math
import pathlib
import sys
import tempfile

import bpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
openclare = importlib.import_module("openclare")
for module in ("loops", "draw"):
    importlib.import_module("openclare.mesh_overlay." + module)
from openclare.base import bezier, generations, mesh_surface, pixels  # noqa: E402
from openclare.mesh_overlay import picking  # noqa: E402
from openclare.mesh_overlay import draw, edit, edit_session, keyboard, loops, point_edits, selection  # noqa: E402
from openclare.mesh_overlay import attributes  # noqa: E402
from openclare.mesh_overlay.loops import layer_to_write  # noqa: E402

# The overlay alone, without the remesh: the marks are those its user
# declares (`attributes`), here two as the remesh's.
attributes.declare(attributes.Attribute("sharp", "Sharp", "", mark=True),
                   attributes.Attribute("seam", "Seam", "", mark=True))
loops.register()


def owner_of(add, **arguments):
    add(**arguments)
    return bpy.context.active_object


def latitude(height, count=360):
    radius = math.sqrt(1.0 - height * height)
    return [(radius * math.cos(a), radius * math.sin(a), height) for a in (2 * math.pi * k / count for k in range(count))]


def on_surface(owner, loop):
    tree = mesh_surface.surface_tree(bpy.context, owner)
    points = [tuple(map(float, point)) for point in loops.points_of(loop)]
    stretches = list(zip(points, points[1:] + (points[:1] if loop.closed else [])))
    return max((tree.find_nearest(bezier.scale(bezier.add(a, b), 0.5))[3]) for a, b in stretches)


ball = owner_of(bpy.ops.mesh.primitive_ico_sphere_add, subdivisions=5)
project = layer_to_write(ball.data)
marks = (True, False)

# A ring: closed, few control points, marks kept, on the surface.
draw.kept(bpy.context, ball, latitude(0.2), True, marks, None, 0.02)
assert len(project.items) == 1
ring = project.items[0]
assert ring.closed and 2 <= len(ring.controls) <= 8, len(ring.controls)
assert loops.marks_of(ring) == marks and on_surface(ball, ring) < 0.02, on_surface(ball, ring)
assert bezier.off_line(latitude(0.2), [tuple(map(float, p)) for p in loops.points_of(ring)], True) < 0.04

# An open stroke, taken up again and closed: one loop, its marks its own.
draw.kept(bpy.context, ball, latitude(-0.3)[:120], False, (False, True), None, 0.02)
arc = project.items[1]
assert not arc.closed and 2 <= len(arc.controls) <= 6
ends = (tuple(map(float, loops.points_of(arc)[0])), tuple(map(float, loops.points_of(arc)[-1])))
assert bezier.norm(bezier.sub(ends[0], latitude(-0.3)[0])) < 0.04 and bezier.norm(bezier.sub(ends[1], latitude(-0.3)[119])) < 0.04
draw.kept(bpy.context, ball, latitude(-0.3), True, marks, 1, 0.02)
assert len(project.items) == 2 and arc.closed and loops.marks_of(arc) == (False, True)
# The curve is read back as it was stored.
assert [len(c) for c in loops.curve_of(arc)] == [4] * len(arc.controls)
line, torn = mesh_surface.paper_of(bpy.context, ball).lay(loops.curve_of(arc), True, 0.04)
assert not torn and bezier.off_line(line, [tuple(map(float, p)) for p in loops.points_of(arc)], True) < 1e-3

# Points set by hand have no curve; a stroke that cannot be laid is kept as drawn.
loops.set_points(arc, latitude(-0.3), True)
assert not arc.controls
far = [(5.0 + 0.1 * k, 0.0, 0.0) for k in range(20)]
draw.kept(bpy.context, ball, far, False, marks, None, 0.02)
assert len(project.items[2].points) == 20 and not project.items[2].controls

# The curve goes in the file, and comes back.
kept = loops.curve_of(ring)
path = str(pathlib.Path(tempfile.mkdtemp()) / "loops.blend")
bpy.ops.wm.save_as_mainfile(filepath=path)
bpy.ops.wm.open_mainfile(filepath=path)
assert loops.curve_of(layer_to_write(bpy.data.objects["Icosphere"].data).items[0]) == kept

# The line on one side of a thin plate stays on that side.
plate = owner_of(bpy.ops.mesh.primitive_cube_add)
plate.scale = (1.0, 1.0, 0.02)
bpy.ops.object.transform_apply(scale=True)
surface = mesh_surface.surface_of(mesh_surface.surface_tree(bpy.context, plate))
place, facing = surface((0.1, 0.1, -0.015), (0.0, 0.0, 1.0))
assert facing[2] > 0.9 and place[2] > 0.0, (place, facing)
assert surface((0.1, 0.1, -0.015))[1][2] < -0.9

# The tools that edit a loop, as their mouse drives them.
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5)
ball = bpy.context.active_object
items = layer_to_write(ball.data).items
draw.kept(bpy.context, ball, latitude(0.0), True, marks, None, 0.02)
loop = items[0]


def state():
    return [tuple(map(float, point)) for point in loops.points_of(loop)], loops.curve_of(loop)


def unit(point):
    return bezier.unit(point)


first = state()
session = edit_session.Session(bpy.context, ball, 0)
# A control point goes under the mouse; put back, the loop is as it was.
drag = edit.Drag(session, "POINT", 0, session.curve[0][0], "EDIT")
goal = unit(bezier.add(session.curve[0][0], (0.0, 0.0, 0.3)))
for k in range(1, 6):
    assert drag.to(unit(bezier.add(first[1][0][0], (0.0, 0.0, 0.06 * k))))
assert bezier.norm(bezier.sub(loops.curve_of(loop)[0][0], goal)) < 0.01, loops.curve_of(loop)[0][0]
assert on_surface(ball, loop) < 0.02
session.put_back()
assert state() == first
# Dragged there and back: nothing drifts.
drag = edit.Drag(session, "POINT", 0, session.start[0][0], "EDIT")
for height in (0.1, 0.2, 0.3, 0.2, 0.1, 0.0):
    drag.to(unit(bezier.add(first[1][0][0], (0.0, 0.0, height))))
assert bezier.norm(bezier.sub(loops.curve_of(loop)[0][0], first[1][0][0])) < 1e-3
session.put_back()
# The line bends through the mouse.
middle = first[0][len(first[0]) // 4]
drag = edit.Drag(session, "LINE", -1, middle, "EDIT")
goal = unit(bezier.add(middle, (0.0, 0.0, 0.15)))
assert drag.to(goal)
assert bezier.off_line([goal], state()[0], True) < 0.03 and [c[0] for c in state()[1]] == [c[0] for c in first[1]]
session.put_back()
# The handles end on the model, and one dragged ends under the mouse there.
tree = mesh_surface.surface_tree(bpy.context, ball)
for left, right in picking.handle_ends(bpy.context, ball, loop, range(len(loop.controls))).values():
    assert tree.find_nearest(left)[3] < 1e-5 and tree.find_nearest(right)[3] < 1e-5
end = picking.handle_ends(bpy.context, ball, loop, [0])[0][1]
drag = edit.Drag(session, "RIGHT", 0, end, "EDIT")
goal = unit(bezier.add(end, (0.0, 0.0, 0.2)))
assert drag.to(goal) and state()[1] != first[1]
assert bezier.norm(bezier.sub(picking.handle_ends(bpy.context, ball, loop, [0])[0][1], goal)) < 0.01
session.put_back()
# The whole loop slides up, all of it.
drag = edit.Drag(session, "LINE", -1, middle, "SLIDE")
for k in range(1, 11):
    assert drag.to(unit(bezier.add(middle, (0.0, 0.0, 0.05 * k))))
heights = [point[2] for point in state()[0]]
# As far as the mouse went, not as far again at each move.
assert min(heights) > 0.3 and max(heights) < 0.6 and max(heights) - min(heights) < 0.15, (min(heights), max(heights))
session.put_back()
assert state() == first
# A handle that runs off the border of the mesh is drawn in by the engine: the
# segment is laid. Between two pieces of the mesh, or across a hole, no walk
# crosses: the segment is torn.
sheet = owner_of(bpy.ops.mesh.primitive_grid_add, x_subdivisions=8, y_subdivisions=8, size=2.0)
off = [((0.8, 0.0, 0.0), (0.8, 0.0, 0.0), (1.8, 0.0, 0.0), True), ((0.8, 0.5, 0.0), (1.8, 0.5, 0.0), (0.8, 0.5, 0.0), True)]
line, torn = mesh_surface.laying(bpy.context, sheet, 0.02)(off, False)
assert not torn and len(line) > 10 and all(abs(point[0]) <= 1.0 + 1e-6 for point in line), (torn, len(line))
pieces = owner_of(bpy.ops.mesh.primitive_grid_add, x_subdivisions=6, y_subdivisions=6, size=2.0)
upper = owner_of(bpy.ops.mesh.primitive_grid_add, x_subdivisions=6, y_subdivisions=6, size=2.0, location=(0.0, 0.0, 1.0))
bpy.ops.object.select_all(action="DESELECT")
pieces.select_set(True)
upper.select_set(True)
bpy.context.view_layer.objects.active = pieces
bpy.ops.object.join()
apart_pieces = [((0.0, 0.0, 0.0),) * 3 + (True,), ((0.2, 0.0, 1.0),) * 3 + (True,)]
assert mesh_surface.laying(bpy.context, pieces, 0.02)(apart_pieces, False)[1] == [0]
# A place where the line is torn: the loop stays as it was, and is not lost.
apart = edit_session.Session(bpy.context, ball, 0)
kept_before = state()
apart.lay = lambda curve, closed: ([], [0])
assert not apart.take(apart.curve) and state() == kept_before
bpy.context.view_layer.objects.active = ball
# Add, delete, simplify.
session = edit_session.Session(bpy.context, ball, 0)
count = len(loop.controls)
assert edit.clicked(session, "ADD", -1, middle) and len(loop.controls) == count + 1
session = edit_session.Session(bpy.context, ball, 0)
# On a control point there is one already.
assert not edit.clicked(session, "ADD", -1, session.curve[0][0]) and len(loop.controls) == count + 1
assert point_edits.dissolve_points(bpy.context, ball, 0, {0}, session) and len(loop.controls) == count
for _ in range(4):
    session = edit_session.Session(bpy.context, ball, 0)
    assert edit.clicked(session, "ADD", -1, loops.points_of(loop)[5 + 9 * _])
many = len(loop.controls)
session = edit_session.Session(bpy.context, ball, 0)
assert edit.clicked(session, "SIMPLIFY", -1, None) and 2 <= len(loop.controls) < many
assert on_surface(ball, loop) < 0.03
# A loop with no curve is fitted when it is edited.
loops.set_points(loop, latitude(0.0), True)
session = edit_session.Session(bpy.context, ball, 0)
assert 2 <= len(session.curve) <= 8 and not loop.controls
assert session.take(session.curve) and len(loop.controls) == len(session.curve)
# Each tool has one press of the mouse and no key of its own (docs/MESH_OVERLAY.md
# GES-04): the keys are those of the curves.
for tool in edit.TOOLS:
    assert all(set(entry[1]) == {"type", "value"} for entry in tool.bl_keymap), tool
    assert [entry[1]["type"] for entry in tool.bl_keymap].count("LEFTMOUSE") == 1, tool
assert [entry[1]["type"] for entry in edit.OPENCLARE_TL_loop_edit.bl_keymap] == ["LEFTMOUSE"]

# A loop written by the tools is no change of shape (Blender is not even told
# of it, `loops.put`): what was read of the surface is kept. A change of
# the mesh, even of a vertex the key of the shape does not sample, reads it
# again.
bpy.app.handlers.depsgraph_update_post.append(generations.shape_changed)
bpy.context.view_layer.update()
tree, paper = mesh_surface.surface_tree(bpy.context, ball), mesh_surface.paper_of(bpy.context, ball)
loops.set_points(loop, latitude(0.1), True)
bpy.context.view_layer.update()
assert mesh_surface.surface_tree(bpy.context, ball) is tree and mesh_surface.paper_of(bpy.context, ball) is paper
ball.data.vertices[1].co.z += 0.01
ball.data.update()
bpy.context.view_layer.update()
assert mesh_surface.surface_tree(bpy.context, ball) is not tree
bpy.app.handlers.depsgraph_update_post.remove(generations.shape_changed)

# What a press takes, the places put on the screen all at once: as each one
# is put there by Blender, and the nearest seen of the first kind near.
from bpy_extras import view3d_utils  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402


class View:
    # The eye at (-5, 0, 0), looking along x, in perspective.
    view_matrix = Matrix(((0, -1, 0, 0), (0, 0, 1, 0), (-1, 0, 0, -5), (0, 0, 0, 1)))
    perspective_matrix = Matrix(((2, 0, 0, 0), (0, 2.5, 0, 0), (0, 0, -1.002, -0.02), (0, 0, -1, 0))) @ view_matrix
    is_perspective, view_perspective = True, "PERSP"


class Region:
    width, height, data = 800, 640, View()


seen_from = type("Context", (), {"region": Region(), "region_data": View(), "evaluated_depsgraph_get": bpy.context.evaluated_depsgraph_get})()
session = edit_session.Session(bpy.context, ball, 0)
assert session.take(session.curve)
places = loops.points_of(loop)
screen = pixels.screen_of(seen_from, ball, places)
for place, at in zip(places, screen):
    blender = view3d_utils.location_3d_to_region_2d(Region(), View(), ball.matrix_world @ Vector(place))
    assert (blender is None) == (at[0] == float("inf")) and (blender is None or (blender - Vector(at)).length < 1e-3)
front = min(range(len(loop.controls)), key=lambda n: loop.controls[n].co.x)
mouse = tuple(pixels.screen_of(seen_from, ball, [loop.controls[front].co])[0])
assert picking.pick(seen_from, ball, mouse, edit.TAKES["EDIT"])[0] in ("POINT", "LEFT", "RIGHT")
assert picking.pick(seen_from, ball, mouse, ("POINT",)) == ("POINT", 0, front)
nearest = min(range(len(places)), key=lambda k: places[k][0])
mouse = tuple(screen[nearest])
assert picking.pick(seen_from, ball, mouse, ("LINE",)) == ("LINE", 0, -1)
assert picking.pick(seen_from, ball, (5.0, 5.0), edit.TAKES["EDIT"]) is None

# The keyboard mode of the Loops tool (keyboard.py): the screen moves of G,
# R and S; a point put after an end; the points chosen, kept while they are,
# deleted, a loop left with fewer than two going.
from openclare.mesh_overlay import keyboard, pins  # noqa: E402

assert keyboard.placed("MOVE", (10.0, 10.0), (0.0, 0.0), (5.0, 3.0), (2.0, 1.0)) == (13.0, 12.0)
turned = keyboard.placed("ROTATE", (10.0, 0.0), (0.0, 0.0), (0.0, 5.0), (5.0, 0.0))
assert abs(turned[0]) < 1e-9 and abs(turned[1] - 10.0) < 1e-9
assert keyboard.placed("SCALE", (10.0, 0.0), (0.0, 0.0), (8.0, 0.0), (4.0, 0.0)) == (20.0, 0.0)
curve = [((0.0, 0.0, 1.0),) * 3 + (False,), ((0.3, 0.0, 0.95),) * 3 + (False,)]
longer, new = pins.extended(curve, 1, (0.6, 0.0, 0.8))
assert new == 2 and len(longer) == 3 and longer[2][0] == (0.6, 0.0, 0.8)
assert bezier.norm(bezier.sub(longer[2][1], longer[2][0])) > 1e-6, "the new end has no handle"
before, new = pins.extended(curve, 0, (-0.3, 0.0, 0.95))
assert new == 0 and before[0][0] == (-0.3, 0.0, 0.95) and before[1][0] == (0.0, 0.0, 1.0)
keyboard.register()
bpy.ops.object.select_all(action="DESELECT")
ball.select_set(True)
bpy.context.view_layer.objects.active = ball
project = layer_to_write(ball.data)
count = len(project.items)
assert bpy.ops.object.openclare_loops_select_all(action="SELECT") == {"FINISHED"}
assert set(selection.chosen(ball)) == {k for k in range(count) if loops.visible(project.items[k]) and project.items[k].controls}
bpy.ops.object.openclare_loops_select_all(action="DESELECT")
assert selection.chosen(ball) == {}
session = edit_session.Session(bpy.context, ball, 0)
assert session.take(bezier.added(session.curve, session.closed, 0, 0.5, session.surface))
points = len(project.items[0].controls)
assert points >= 3
selection.choose(ball, {0: {0}, 99: {1}})
assert selection.chosen(ball) == {0: {0}}, "a loop that is no more is not chosen"
assert bpy.ops.object.openclare_loops_delete() == {"FINISHED"}
assert len(project.items) == count and len(project.items[0].controls) == points - 1 and selection.chosen(ball) == {}
selection.choose(ball, {0: set(range(len(project.items[0].controls)))})
assert bpy.ops.object.openclare_loops_delete() == {"FINISHED"} and len(project.items) == count - 1
keyboard.unregister()

print("LOOP CURVES all checks passed")
