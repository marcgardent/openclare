"""The curves drawn where the roll on the surface used to tear (issue #530):
a mesh split along its seams, as many imported ones are, and a dense bumpy
one, as a sculpt. Every curve drawn there is edited with the tools of the
curves, and a control point slid a little is laid: the vertices at the same
place are one sheet for the roll (`mesh_surface.welded`), and a miss of the
roll within half a step is no tear.

Run with:
blender -b --factory-startup --python-exit-code 1 --python blender/test_loop_torn_surface.py"""

import math
import pathlib
import sys

import bpy
import mathutils
import numpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.base import mesh_surface  # noqa: E402
from openclare.mesh_overlay import edit_session, loops  # noqa: E402

openclare.register()
STROKES = 30


def split_sphere():
    """A sphere cut in two along x = 0, its vertices there doubled."""
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32)
    ball = bpy.context.active_object
    for edge in ball.data.edges:
        edge.select = all(abs(ball.data.vertices[k].co.x) < 1e-4 for k in edge.vertices)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.edge_split(type="EDGE")
    bpy.ops.object.mode_set(mode="OBJECT")
    return ball


def bumpy():
    """A dense sphere with bumps and grain, as a sculpt: the walk jumps near
    its many vertices."""
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=6)
    ball = bpy.context.active_object
    grain = numpy.random.default_rng(1)
    for vertex in ball.data.vertices:
        way = vertex.co.normalized()
        bump = 0.03 * math.sin(9.0 * way.x) * math.cos(7.0 * way.y) + 0.004 * grain.standard_normal()
        vertex.co = vertex.co * (1.0 + bump)
    return ball


def strokes(owner, rng):
    """Arcs on the surface, as a hand would draw them, from all sides."""
    tree = mesh_surface.surface_tree(bpy.context, owner)
    for _ in range(STROKES):
        a = mathutils.Vector(rng.standard_normal(3)).normalized()
        b = (a + 0.8 * mathutils.Vector(rng.standard_normal(3))).normalized()
        points = []
        for t in numpy.linspace(0.0, 1.0, 40):
            way = a.slerp(b, t)
            place = tree.ray_cast(5.0 * way, -way)[0] or tree.find_nearest(5.0 * way)[0]
            points.append(tuple(place))
        yield points


for name, make in (("split along a seam", split_sphere), ("bumpy", bumpy)):
    for gone in list(bpy.data.objects):
        bpy.data.objects.remove(gone)
    owner = make()
    bpy.context.view_layer.update()
    overlay = loops.layer_to_write(owner.data)
    rng = numpy.random.default_rng(7)
    step = mesh_surface.step_of(owner)
    tree = mesh_surface.surface_tree(bpy.context, owner)
    for points in strokes(owner, rng):
        loop = loops.add(owner.data, points, False, (False, False))
        loops.made_curve(bpy.context, owner, loop, points, False, 0.5 * step)
    for k in range(STROKES):
        session = edit_session.Session(bpy.context, owner, k)
        assert session.curve, f"{name}: curve {k} has no control points to edit"
        curve = list(session.curve)
        point, left, right, corner = curve[len(curve) // 2]
        place = tree.find_nearest(mathutils.Vector(point) + 1.5 * step * mathutils.Vector(rng.standard_normal(3)))[0]
        shift = place - mathutils.Vector(point)
        curve[len(curve) // 2] = (tuple(place), tuple(mathutils.Vector(left) + shift),
                                  tuple(mathutils.Vector(right) + shift), corner)
        assert session.take(curve), f"{name}: curve {k} cannot be laid with a point slid"
        laid = overlay.items[k]
        assert len(laid.points) >= 2 and len(laid.controls) == len(curve)
        gap = max(tree.find_nearest(mathutils.Vector(p.co))[3] for p in laid.points)
        assert gap < 1e-3 * step, f"{name}: curve {k} is {gap} off the surface"
    print(f"{name.upper()}: the {STROKES} curves edited, a point of each slid and laid")
