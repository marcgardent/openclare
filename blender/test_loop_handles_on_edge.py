"""The handles of a control point snapped to a hard edge (Edge Snap): they
keep their way, each on its own face, and a handle dragged onto the face
across the edge goes where the mouse is. At a point on an edge, a handle is
read in the face it goes into (`Surface::lying_along`), not in the first
face found, which across the edge shrank it or sent it elsewhere.

Every edge of a cube, crossed both ways, at three places along it.

Run with:
blender -b --factory-startup --python-exit-code 1 --python blender/test_loop_handles_on_edge.py"""

import itertools
import math
import pathlib
import sys

import bpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.base import bezier, mesh_surface  # noqa: E402

openclare.register()

for gone in list(bpy.data.objects):
    bpy.data.objects.remove(gone)
bpy.ops.mesh.primitive_cube_add(size=2.0)
cube = bpy.context.active_object
modifier = cube.modifiers.new("Subdivision", "SUBSURF")
modifier.subdivision_type, modifier.levels = "SIMPLE", 3
bpy.ops.object.modifier_apply(modifier="Subdivision")
surface = mesh_surface.surface_of(mesh_surface.surface_tree(bpy.context, cube))
paper = mesh_surface.paper_of(bpy.context, cube)
lay = mesh_surface.laying(bpy.context, cube, 0.02)

count = 0
for a, b in itertools.permutations(range(3), 2):
    other = 3 - a - b
    for side_a, side_b, along in itertools.product((1.0, -1.0), (1.0, -1.0), (-0.3, 0.0, 0.45)):
        def at(on_a, t):
            """The place `t` of the way to the edge on face a (x_a = side_a),
            or from the edge down face b (x_b = side_b)."""
            place = [0.0, 0.0, 0.0]
            place[other] = along
            place[a], place[b] = (side_a, t * side_b) if on_a else (t * side_a, side_b)
            return tuple(place)

        name = f"edge of faces {a}={side_a:+} and {b}={side_b:+}, at {along}"
        # A curve on face a, down face b; its middle point snapped to the edge.
        curve = [(at(True, -0.6), at(True, -0.8), at(True, -0.4), False),
                 (at(True, 0.7), at(True, 0.5), at(True, 0.9), False),
                 (at(False, 0.2), at(False, 0.4), at(False, 0.0), False)]
        snapped = bezier.moved(curve, False, 1, at(True, 1.0), surface)
        point, left, right, _ = snapped[1]
        back, ahead = (paper.exp(point, bezier.sub(handle, point)) for handle in (left, right))
        assert abs(back[a] - side_a) < 1e-5 and math.dist(back, point) > 0.1, f"{name}: left handle {back}"
        assert abs(ahead[b] - side_b) < 1e-5 and math.dist(ahead, point) > 0.1, f"{name}: right handle {ahead}"
        line, torn = lay(snapped, False)
        assert not torn and len(line) > 10, (name, torn, len(line), snapped)
        # The right handle dragged further down face b: it ends there.
        target = at(False, 0.7)
        dragged = bezier.handle_moved(snapped, False, 1, 2, bezier.add(point, paper.log(point, target)), surface)
        end = paper.exp(point, bezier.sub(dragged[1][2], point))
        assert math.dist(end, target) < 1e-3, f"{name}: the handle dragged went to {end}"
        count += 1
print(f"EDGES: on {count} points snapped to an edge of a cube, the handles keep their face and follow the mouse")

# A handle dragged always ends under the mouse: from a point on an edge, at
# a vertex of the mesh or between two, to places all round it on both faces.
worst, tried = 0.0, 0
for along in (0.0, 0.1, -0.3):
    point = (1.0, along, 1.0)
    for k in range(48):
        turn = 2.0 * math.pi * k / 48
        for reach in (0.05, 0.3):
            # Round the point, unfolded: y along the edge, the rest across
            # it, on the top face (z = 1) one way and down the side (x = 1).
            across = reach * math.cos(turn)
            target = (1.0 - across, along + reach * math.sin(turn), 1.0) if across > 0 else \
                (1.0, along + reach * math.sin(turn), 1.0 + across)
            if not -0.99 < target[1] < 0.99:
                continue
            curve = [((0.0, along, 1.0), (-0.2, along, 1.0), (0.2, along, 1.0), False),
                     (point, (0.8, along, 1.0), (1.0, along, 0.8), False),
                     ((1.0, along, 0.0), (1.0, along, 0.2), (1.0, along, -0.2), False)]
            for side in (1, 2):
                arm = paper.log(point, target)
                dragged = bezier.handle_moved(curve, False, 1, side, bezier.add(point, arm), surface)
                end = paper.exp(point, bezier.sub(dragged[1][side], point))
                worst = max(worst, math.dist(end, target))
                tried += 1
assert worst < 1e-3, f"a handle dragged ends {worst} from the mouse"
print(f"UNDER THE MOUSE: {tried} handles dragged round points on an edge, each ends within {worst:.1e} of the mouse")

# A handle is drawn along the surface: over the edge, its line goes round
# it, every point on the cube, from the control point to the end.
from openclare.mesh_overlay import loops, picking  # noqa: E402

stroke = [(0.0, -0.6 + 1.6 * t, 1.0) for t in (k / 20 for k in range(21))] + \
    [(0.0, 1.0, 1.0 - 0.8 * t) for t in (k / 20 for k in range(1, 21))]
loop = loops.add(cube.data, stroke, False, (False, False))
curve = [((0.0, 0.6, 1.0), (0.0, 0.3, 1.0), (0.0, 1.0, 1.1), False),
         ((0.0, 1.0, 0.4), (0.0, 1.0, 0.7), (0.0, 1.0, 0.1), False)]
loops.set_curve(loop, curve, lay(curve, False)[0], False)
ends = picking.handle_ends(bpy.context, cube, loop, range(len(loop.controls)))
lines = picking.handle_lines(bpy.context, cube, loop, ends)
over = lines[0][1]
assert math.dist(over[0], (0.0, 0.6, 1.0)) < 1e-6 and math.dist(over[-1], ends[0][1]) < 1e-6, over
assert all(max(abs(c) for c in place) > 1.0 - 1e-5 for place in over), "a handle's line leaves the cube"
assert any(place[2] < 0.99 for place in over) and any(place[1] < 0.99 for place in over), "it does not go round the edge"
assert picking.handle_lines(bpy.context, cube, loop, ends)[0][1] is over, "laid again for nothing"
print(f"HANDLE LINES: a handle over the edge is drawn round it, {len(over)} points on the cube")
