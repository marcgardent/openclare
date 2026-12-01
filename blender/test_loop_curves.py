"""The loops as Bezier curves in Blender, without the engine: Draw Loop and
Ring Loop keep a curve of few control points and its line on the surface; a
stroke that cannot be one is kept as drawn; and the surface read from a BVH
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
    importlib.import_module("openclare." + module)
from openclare import bezier, draw, loops  # noqa: E402

loops.register()


def owner_of(add, **arguments):
    add(**arguments)
    return bpy.context.active_object


def latitude(height, count=360):
    radius = math.sqrt(1.0 - height * height)
    return [(radius * math.cos(a), radius * math.sin(a), height) for a in (2 * math.pi * k / count for k in range(count))]


def on_surface(owner, loop):
    tree = draw.surface_tree(bpy.context, owner)
    points = [tuple(map(float, point)) for point in loops.points_of(loop)]
    stretches = list(zip(points, points[1:] + (points[:1] if loop.closed else [])))
    return max((tree.find_nearest(bezier.scale(bezier.add(a, b), 0.5))[3]) for a, b in stretches)


ball = owner_of(bpy.ops.mesh.primitive_ico_sphere_add, subdivisions=5)
project = ball.data.openclare_loops
marks = (True, 0.5, False)

# A ring: closed, few control points, marks kept, on the surface.
draw.kept(bpy.context, ball, latitude(0.2), True, marks, None, True, 0.02)
assert len(project.items) == 1
ring = project.items[0]
assert ring.closed and 2 <= len(ring.controls) <= 8, len(ring.controls)
assert loops.marks_of(ring) == marks and on_surface(ball, ring) < 0.02, on_surface(ball, ring)
assert bezier.off_line(latitude(0.2), [tuple(map(float, p)) for p in loops.points_of(ring)], True) < 0.04

# An open stroke, taken up again and closed: one loop, its marks its own.
draw.kept(bpy.context, ball, latitude(-0.3)[:120], False, (False, 0.0, True), None, True, 0.02)
arc = project.items[1]
assert not arc.closed and 2 <= len(arc.controls) <= 6
ends = (tuple(map(float, loops.points_of(arc)[0])), tuple(map(float, loops.points_of(arc)[-1])))
assert bezier.norm(bezier.sub(ends[0], latitude(-0.3)[0])) < 0.04 and bezier.norm(bezier.sub(ends[1], latitude(-0.3)[119])) < 0.04
draw.kept(bpy.context, ball, latitude(-0.3), True, marks, 1, True, 0.02)
assert len(project.items) == 2 and arc.closed and loops.marks_of(arc) == (False, 0.0, True)
# The curve is read back as it was stored.
assert [len(c) for c in loops.curve_of(arc)] == [4] * len(arc.controls)
line, torn = bezier.lay(loops.curve_of(arc), True, draw.surface_of(draw.surface_tree(bpy.context, ball)), 0.04, 0.005)
assert not torn and bezier.off_line(line, [tuple(map(float, p)) for p in loops.points_of(arc)], True) < 1e-3

# Points set by hand have no curve; a stroke that cannot be laid is kept as drawn.
loops.set_points(arc, latitude(-0.3), True)
assert not arc.controls
far = [(5.0 + 0.1 * k, 0.0, 0.0) for k in range(20)]
draw.kept(bpy.context, ball, far, False, marks, None, True, 0.02)
assert len(project.items[2].points) == 20 and not project.items[2].controls

# The curve goes in the file, and comes back.
kept = loops.curve_of(ring)
path = str(pathlib.Path(tempfile.mkdtemp()) / "loops.blend")
bpy.ops.wm.save_as_mainfile(filepath=path)
bpy.ops.wm.open_mainfile(filepath=path)
assert loops.curve_of(bpy.data.objects["Icosphere"].data.openclare_loops.items[0]) == kept

# The line on one side of a thin plate stays on that side.
plate = owner_of(bpy.ops.mesh.primitive_cube_add)
plate.scale = (1.0, 1.0, 0.02)
bpy.ops.object.transform_apply(scale=True)
surface = draw.surface_of(draw.surface_tree(bpy.context, plate))
place, facing = surface((0.1, 0.1, -0.015), (0.0, 0.0, 1.0))
assert facing[2] > 0.9 and place[2] > 0.0, (place, facing)
assert surface((0.1, 0.1, -0.015))[1][2] < -0.9

# Where the mesh is cut to join a line, its surface is read.
cube = owner_of(bpy.ops.mesh.primitive_cube_add)
way = draw.bridge_of(bpy.context, cube)(((1.0, 0.1, 0.9), (1.0, 0.0, 0.0)), ((-1.0, 0.1, 0.9), (-1.0, 0.0, 0.0)))
assert way and min(point[2] for point in way) > 0.8

print("LOOP CURVES all checks passed")
