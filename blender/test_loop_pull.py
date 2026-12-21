"""Pull to Hard Edges in Blender (blender/openclare/mesh_overlay/pull.py):
a curve drawn on the top of a cube near one of its edges, pulled by dabs of
the brush along that edge, lands on it where the brush went and stays where
it did not; Esc puts it back.

Run with blender -b --factory-startup --python-exit-code 1 --python blender/test_loop_pull.py"""

import importlib
import pathlib
import sys

import bmesh
import bpy
import numpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
openclare = importlib.import_module("openclare")
from openclare.base import mesh_surface  # noqa: E402
from openclare.mesh_overlay import draw, loops, pull  # noqa: E402
from openclare.mesh_overlay.loops import layer_to_write  # noqa: E402

loops.register()
context = bpy.context

for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj)
mesh = bpy.data.meshes.new("Cube")
made = bmesh.new()
bmesh.ops.create_cube(made, size=2.0)
bmesh.ops.subdivide_edges(made, edges=made.edges[:], cuts=7, use_grid_fill=True)
made.to_mesh(mesh)
made.free()
cube = bpy.data.objects.new("Cube", mesh)
context.collection.objects.link(cube)
context.view_layer.objects.active = cube
cube.select_set(True)
context.view_layer.update()

items = layer_to_write(cube.data).items
stroke = [(float(x), 0.8, 1.0) for x in numpy.linspace(-0.9, 0.9, 91)]
draw.kept(context, cube, stroke, False, (False, False), None, 0.01)
assert len(items) == 1 and len(items[0].controls) >= 2


def line():
    return loops.points_of(items[0]).astype(float)


before = line()
edges = mesh_surface.hard_edges(context, cube)
assert len(edges.edges) == 12 * 8, len(edges.edges)

# Esc: the curve put back as it was.
sessions = {}
assert pull.pull_curves(context, cube, sessions, edges, (0.0, 0.9, 1.0), 0.4, 0.5)
assert numpy.abs(line()[:, 1] - 0.8).max() > 0.02
for session in sessions.values():
    session.put_back()
assert numpy.abs(line() - before).max() < 1e-6
print("ESC the curve pulled is put back")

sessions = {}
for _ in range(4):
    for x in numpy.linspace(-0.3, 0.3, 7):
        pull.pull_curves(context, cube, sessions, edges, (float(x), 0.9, 1.0), 0.4, 0.5)
after = line()
middle = after[numpy.abs(after[:, 0]) < 0.25]
assert len(middle) and numpy.abs(middle[:, 1] - 1.0).max() < 0.02, numpy.abs(middle[:, 1] - 1.0).max()
assert numpy.abs(after[:, 2] - 1.0).max() < 0.02, "the curve left the top of the cube"
ends = after[numpy.abs(after[:, 0]) > 0.85]
assert numpy.abs(ends[:, 1] - 0.8).max() < 0.01, numpy.abs(ends[:, 1] - 0.8).max()
print(f"PULLED onto the edge where the brush went, {len(items[0].controls)} control points; the ends stay")

# A curve far from the brush is left alone.
far = [(float(x), -0.5, 1.0) for x in numpy.linspace(-0.5, 0.5, 41)]
draw.kept(context, cube, far, False, (False, False), None, 0.01)
other = loops.points_of(items[1]).copy()
pull.pull_curves(context, cube, {}, edges, (0.0, 0.9, 1.0), 0.4, 0.5)
assert numpy.abs(loops.points_of(items[1]) - other).max() < 1e-9
print("FAR a curve out of the brush does not move")
print("PULL all checks passed")
