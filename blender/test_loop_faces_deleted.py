"""What is drawn on faces goes with them, as a drawing on a sheet goes with
a piece cut out of it (docs/MESH_OVERLAY.md FAC-03, Marc, 11 December 2026): each point
of a loop knows the number of its face (`anchor.FACE`), and goes when that
face is deleted, however it is deleted and however small or large the hole,
while faces cut, dissolved or merged take no point away.

Run with blender -b --factory-startup --python-exit-code 1 --python blender/test_loop_faces_deleted.py"""

import math
import pathlib
import sys

import bmesh
import bpy
import numpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.mesh_overlay import anchor, draw, loops  # noqa: E402
from openclare.mesh_overlay.loops import layer_to_write  # noqa: E402

openclare.register()


def looks():
    bpy.context.view_layer.update()
    for _ in range(3):
        anchor.step(bpy.context)
    bpy.context.view_layer.update()
    for _ in range(3):
        anchor.step(bpy.context)


def edit(owner, change):
    """`change`(bmesh) done in Edit Mode, the loops looked at there, then
    back in Object Mode."""
    bpy.context.view_layer.objects.active = owner
    bpy.ops.object.mode_set(mode="EDIT")
    looks()
    mesh = bmesh.from_edit_mesh(owner.data)
    change(mesh)
    bmesh.update_edit_mesh(owner.data)
    looks()
    bpy.ops.object.mode_set(mode="OBJECT")
    looks()


def fresh(maker):
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    maker()
    return bpy.context.active_object


def ring(z=0.0, radius=1.0, count=240):
    return [(radius * math.cos(2 * math.pi * k / count), radius * math.sin(2 * math.pi * k / count), z)
            for k in range(count)]


def drawn(owner, points, closed=True):
    draw.kept(bpy.context, owner, points, closed, (False, False), None, 0.02)
    looks()
    loop = layer_to_write(owner.data).items[-1]
    assert loop.anchored, "the loop was not anchored"
    faces = [point.anchor_face for point in loop.points] + [control.anchor_face for control in loop.controls]
    assert min(faces) > 0, "a point does not know its face"
    return loop


def near(face, centre, radius):
    return numpy.linalg.norm(numpy.array(face.calc_center_median()) - centre) < radius


# A narrow hole: two faces of the sphere under the ring, far narrower than
# the two hundredths of its size the rim used to need.
ball = fresh(lambda: bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32))
loop = drawn(ball, ring())
under = numpy.array((math.cos(2.0), math.sin(2.0), 0.0))


def narrow(mesh):
    doomed = sorted(mesh.faces, key=lambda face: numpy.linalg.norm(numpy.array(face.calc_center_median()) - under))[:2]
    bmesh.ops.delete(mesh, geom=doomed, context="FACES")


edit(ball, narrow)
items = layer_to_write(ball.data).items
assert len(items) == 1 and not items[0].closed, "a narrow hole did not cut the ring"
line = loops.points_of(items[0])
assert numpy.linalg.norm(line - under, axis=1).min() > 0.02, "the ring still runs over the narrow hole"
print(f"FACES narrow hole: the ring opened, {len(items[0].controls)} control points")

# A whole part deleted: a loop on the second of two balls joined; the first
# ball is near, so its surface would take the loop if its faces did not go.
ball = fresh(lambda: bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16))
bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, location=(2.2, 0.0, 0.0))
bpy.ops.object.select_all(action="SELECT")
bpy.context.view_layer.objects.active = ball
bpy.ops.object.join()
drawn(ball, ring(radius=1.0), True)
drawn(ball, [(2.2 + x, y, z) for x, y, z in ring(0.3, math.sqrt(1 - 0.09))], True)
edit(ball, lambda mesh: bmesh.ops.delete(mesh, geom=[f for f in mesh.faces if f.calc_center_median().x > 1.1],
                                        context="FACES"))
items = layer_to_write(ball.data).items
assert len(items) == 1, f"the loop on the part deleted stayed ({len(items)} loops)"
assert loops.points_of(items[0])[:, 0].max() < 1.1
print("FACES whole part: the loop on the ball deleted went, the other stayed")

# A thin plate: a loop on its top; the top faces under it deleted, the
# bottom ones a hair below, nearer than a rim would be.
plate = fresh(lambda: bpy.ops.mesh.primitive_cube_add())
plate.scale = (1.0, 1.0, 0.004)
bpy.ops.object.transform_apply(scale=True)
bpy.context.view_layer.objects.active = plate
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.mesh.subdivide(number_cuts=15)
bpy.ops.object.mode_set(mode="OBJECT")
drawn(plate, [(-0.8 + 1.6 * k / 80, 0.0, 0.004) for k in range(81)], False)
edit(plate, lambda mesh: bmesh.ops.delete(
    mesh, geom=[f for f in mesh.faces if f.calc_center_median().z > 0.002 and abs(f.calc_center_median().x) < 0.3],
    context="FACES"))
items = layer_to_write(plate.data).items
assert len(items) == 2, f"the line on the plate was not cut in two ({len(items)} loops)"
for item in items:
    xs = loops.points_of(item)[:, 0]
    assert numpy.abs(xs).min() > 0.2, "a piece of the line runs over the faces deleted"
    assert (loops.points_of(item)[:, 2] > 0.0).all(), "a piece of the line fell on the bottom of the plate"
print("FACES thin plate: the line cut in two, nothing laid on the bottom")

# Faces cut (Subdivide) or merged (Dissolve) take nothing away.
ball = fresh(lambda: bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16))
loop = drawn(ball, ring())
controls = len(loop.controls)
edit(ball, lambda mesh: bmesh.ops.subdivide_edges(mesh, edges=mesh.edges[:], cuts=1, use_grid_fill=True))
items = layer_to_write(ball.data).items
edit(ball, lambda mesh: bmesh.ops.dissolve_faces(mesh, faces=[f for f in mesh.faces if near(f, (0.0, -1.0, 0.0), 0.4)]))
items = layer_to_write(ball.data).items
assert len(items) == 1 and items[0].closed and len(items[0].controls) == controls, "a cut or a dissolve took points"
print("FACES subdivide and dissolve: the ring kept whole")

openclare.unregister()
print("FACES OK")
