"""The side of the mirror the curves are drawn on (docs/MESH_OVERLAY.md MIR-03 to
MIR-08): the mirror set to none follows the remesh's Symmetry or a Mirror
modifier until it is turned off; the side drawn on is set, or by itself the
side holding most of the curves, else most of the mesh as modelled, else +;
nothing is drawn on the other side, which holds the images; the tint of the
side drawn on covers exactly half of a sphere.

Run with:
blender -b --factory-startup --python-exit-code 1 --python blender/test_mirror_side.py"""

import math
import pathlib
import sys

import bpy
import numpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.base import mesh_surface  # noqa: E402
from openclare.mesh_overlay import draw, loops, mirror, pins  # noqa: E402

openclare.register()


def ring(x_centre, count=60, radius=0.3):
    """A ring on the unit sphere round the point (x_centre, -..., 0)."""
    y = -math.sqrt(max(1.0 - x_centre * x_centre - radius * radius, 0.0))
    points = [(x_centre + radius * math.cos(a), y, radius * math.sin(a))
              for a in (2 * math.pi * k / count for k in range(count))]
    return [tuple(numpy.array(point) / numpy.linalg.norm(point)) for point in points]


def area(corners):
    corners = numpy.asarray(corners, numpy.float64).reshape(-1, 3, 3)
    return 0.5 * numpy.linalg.norm(numpy.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0]), axis=1).sum()


bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32)
ball = bpy.context.active_object
overlay = loops.layer_to_write(ball.data)
assert mirror.axis_of(ball) is None and mirror.drawn_side(ball) is None

# Set to none, the mirror follows a Mirror modifier, then the remesh's
# Symmetry before it.
modifier = ball.modifiers.new("Mirror", "MIRROR")
modifier.use_axis = (False, True, False)
assert mirror.axis_of(ball) == 1, mirror.axis_of(ball)
ball.oc1_settings.symmetry = "Z"
assert mirror.axis_of(ball) == 2, mirror.axis_of(ball)
ball.oc1_settings.symmetry = "NONE"
modifier.show_viewport = False
assert mirror.axis_of(ball) is None
modifier.show_viewport = True
# Turned off by its lit button, it follows no more; on again, it is set.
mirror.toggle(ball, "Y")
assert overlay.mirror == "NONE" and not overlay.mirror_follow and mirror.axis_of(ball) is None
mirror.toggle(ball, "Y")
assert overlay.mirror == "Y" and overlay.mirror_follow and mirror.axis_of(ball) == 1
ball.modifiers.remove(modifier)
mirror.toggle(ball, "X")
assert mirror.axis_of(ball) == 0
print("FOLLOW: a mirror set to none follows the Mirror modifier and the Symmetry, until turned off")

# The side drawn on: + on an even mesh with no curve.
assert overlay.mirror_side == "AUTO" and mirror.drawn_side(ball) == 1 and mirror.side_name(ball) == "+X"
assert mirror.on_image(ball, (-0.5, -0.8, 0.0)) and not mirror.on_image(ball, (0.5, -0.8, 0.0))
assert not mirror.on_image(ball, (0.0, -1.0, 0.0)), "the cut is on no side"
# Nothing is drawn on the other side: a stroke there is dropped whole, one
# across the cut keeps its part on the side drawn on, whichever end it starts.
left = ring(-0.5)
assert mirror.clipped_stroke(bpy.context, ball, left, False) == []
assert mirror.clipped_stroke(bpy.context, ball, left, True) == []
across = [(x, -math.sqrt(1.0 - x * x - 0.01), 0.1) for x in numpy.linspace(-0.6, 0.6, 25)]
for stroke in (across, across[::-1]):
    pieces = mirror.clipped_stroke(bpy.context, ball, stroke, False)
    assert len(pieces) == 1 and all(point[0] >= -1e-3 for point in pieces[0][0]), pieces
# A ring on the other side makes its image, on the side drawn on.
assert draw.ring_made(bpy.context, ball, left, (False, False), 0.02, 0.02) == 0
assert all(control.co[0] > 0 for control in overlay.items[0].controls)
overlay.items.remove(0)
print("SIDE: + by itself; nothing drawn on the side of the images, a ring there made on +X")

# Flipped: drawn on -X; a curve drawn there.
mirror.flip(ball)
assert overlay.mirror_side == "NEGATIVE" and mirror.drawn_side(ball) == -1 and mirror.side_name(ball) == "-X"
assert draw.ring_made(bpy.context, ball, left, (False, False), 0.02, 0.02) == 0
assert all(control.co[0] < 0 for control in overlay.items[0].controls)
# Extruding from it to the other side is refused.
try:
    pins.extrude(bpy.context, ball, 0, 0, (0.5, -0.8, 0.0))
    raise AssertionError("extruded onto the side of the images")
except pins.Refused as why:
    assert "-X" in str(why), why
# By itself again: the side holding the curves.
overlay.mirror_side = "AUTO"
assert mirror.drawn_side(ball) == -1
print("FLIP: the other side drawn on; by itself, the side holding the curves")

# A stroke let go near the cut whose end cannot be laid on it with a long
# handle turned square: laid with a shorter one, held there. Where it cannot
# be laid at all, the curve stays as drawn and nothing is said of it.
shares = []
real_clipped, real_laying = mirror.clipped, mesh_surface.laying


def clipped(session, curve, share=1.0, *others):
    shares.append(share)
    return real_clipped(session, curve, share, *others)


def laying(context, owner, step):
    lay = real_laying(context, owner, step)
    return lambda curve, closed: (lay(curve, closed)[0], [0]) if shares and shares[-1] == 1.0 else lay(curve, closed)


mirror.clipped, mesh_surface.laying = clipped, laying
near = [tuple(numpy.array(p) / numpy.linalg.norm(p)) for p in
        [(x, -math.sqrt(max(1.0 - x * x - 0.04, 0.0)), -0.2) for x in numpy.linspace(-0.6, -0.004, 30)]]
count = len(overlay.items)
said = draw.stroke_made(bpy.context, ball, near, False, (False, False), None, 0.01, 0.03)
mirror.clipped, mesh_surface.laying = real_clipped, real_laying
made = overlay.items[count]
end = made.controls[len(made.controls) - 1]
assert 1.0 in shares and 0.5 in shares, shares
assert mirror.is_held(end, 0) and abs(end.co[0]) < 1e-5, (tuple(end.co), said)
real_snap = pins.snap_ends


def refused(*_):
    raise pins.Refused("The curve cannot be laid with that point on the mirror")


pins.snap_ends = refused
higher = [(x, y, -z) for x, y, z in near]
said = draw.stroke_made(bpy.context, ball, higher, False, (False, False), None, 0.01, 0.03)
pins.snap_ends = real_snap
assert len(overlay.items) == count + 2 and "mirror" not in said, (len(overlay.items), count, said)
# A stroke ended twice, by its release then by an error after it, removes
# its handlers once.
class Ended:
    handles = ()


draw.OPENCLARE_OT_draw_loop.stop(Ended(), None)
print("NEAR THE CUT: a shorter square handle where a long one cannot be laid; else the curve as drawn, silently")

# A mesh modelled on one side (the half a Mirror modifier mirrors): that side.
bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16)
half = bpy.context.active_object
for vertex in half.data.vertices:
    vertex.co.x = -abs(vertex.co.x)
half.data.update()
half.modifiers.new("Mirror", "MIRROR")
assert mirror.axis_of(half) == 0 and mirror.drawn_side(half) == -1, mirror.drawn_side(half)
print("MODELLED: a half mesh with a Mirror modifier is drawn on its own side")

# The tint covers the side drawn on: half the sphere, clipped at the cut.
bpy.context.view_layer.objects.active = ball
surface = mesh_surface.cut_surface(bpy.context, ball)
whole = area(surface.positions[surface.triangles])
for side in (1, -1):
    corners = mirror.half_of(surface.positions, surface.triangles, 0, side)
    assert (corners[:, 0] * side >= -1e-6).all(), "the tint goes beyond the cut"
    assert abs(area(corners) - 0.5 * whole) < 1e-3 * whole, (area(corners), whole)
print("TINT: the side drawn on, half the sphere, clipped at the cut")
print("MIRROR SIDE OK")
