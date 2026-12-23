"""A point extruded with E follows the mouse, and the curve is at each move the
one Ctrl+click would have given there (docs/MESH_OVERLAY.md EXT-04): the
handle of the point it was extruded from is aimed at it. Left aimed where the
new point first was, that handle went into the face across a hard edge, and
the line of a curve pinned on the edge left its pin on the wrong side and came
back over the edge somewhere else at each move (Marc, 23 December 2026).

A curve round the hard edges of the top of a cube; from a point in the middle
of an edge, and from an end of an open curve.

Run with:
blender -b --factory-startup --python-exit-code 1 --python blender/test_loop_extrude_follow.py"""

import math
import pathlib
import sys
import types

import bpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.base import bezier, mesh_surface  # noqa: E402
from openclare.mesh_overlay import edit_session, keyboard, loops, moving, pins  # noqa: E402

openclare.register()
context = bpy.context

for gone in list(bpy.data.objects):
    bpy.data.objects.remove(gone)
bpy.ops.mesh.primitive_cube_add(size=2.0)
cube = context.active_object
modifier = cube.modifiers.new("Subdivision", "SUBSURF")
modifier.subdivision_type, modifier.levels = "SIMPLE", 3
bpy.ops.object.modifier_apply(modifier="Subdivision")
lay = mesh_surface.laying(context, cube, mesh_surface.step_of(cube))
surface = mesh_surface.surface_of(mesh_surface.surface_tree(context, cube))


def add(places, closed, corner):
    """A curve of straight segments through `places`."""
    curve = [(place, place, place, corner) for place in places]
    for n in range(len(curve)):
        curve = bezier.typed(curve, closed, n, "VECTOR" if corner else "AUTOMATIC")
    line, torn = lay(curve, closed)
    assert not torn
    loop = loops.add(cube.data, line, closed, (False, False))
    loops.set_curve(loop, curve, line, closed)
    return len(loops.layer(cube.data).items) - 1


def follow(k, n, mice):
    """Loop `k`'s point `n`, just extruded, led by the mouse through `mice`,
    places of the cube: what the modal of E does at each move."""
    session = edit_session.Session(context, cube, k)
    session.start = session.curve
    led = moving.Moving(context, cube, {})
    led.sessions = [(session, {n: (0.0, 0.0)})]
    operator = types.SimpleNamespace(owner=cube, moving=led, handles=None,
                                     kind="MOVE", follow=True, middle=(0.0, 0.0), start=(0.0, 0.0))
    under, screen_hit = [None], keyboard.pixels.hit
    keyboard.pixels.hit = lambda *_: under[0]
    try:
        for under[0] in mice:
            assert keyboard.OPENCLARE_OT_loops_transform.apply(operator, context, (0.0, 0.0)), under[0]
            yield under[0]
    finally:
        keyboard.pixels.hit = screen_hit


def shape(k):
    loop = loops.layer(cube.data).items[k]
    return loops.curve_of(loop), [tuple(map(float, point)) for point in loops.points_of(loop)]


def length(line):
    return sum(math.dist(a, b) for a, b in zip(line, line[1:]))


def clear():
    loops.layer_to_write(cube.data).items.clear()


SQUARE = [(1.0, 1.0, 1.0), (0.0, 1.0, 1.0), (-1.0, 1.0, 1.0), (-1.0, -1.0, 1.0), (1.0, -1.0, 1.0)]
# Down the side under the edge, then over the top, then down again.
WAY = [(0.05 * n, 1.0, 1.0 - 0.1 * n) for n in range(1, 9)] + [(0.1 * n, 1.0 - 0.1 * n, 1.0) for n in range(1, 9)] + \
    [(-0.05 * n, 1.0, 1.0 - 0.1 * n) for n in range(8, 0, -1)]


def compare(name, places, closed, corner, n, mice):
    """E from point `n` of the curve through `places`, led through `mice`: at
    each, the curve Ctrl+click makes there."""
    wanted = []
    for place in mice:
        clear()
        k, new = pins.extrude(context, cube, add(places, closed, corner), n, place)
        wanted.append(shape(k))
    clear()
    k, new = pins.extrude(context, cube, add(places, closed, corner), n)
    source = 1 if new == 0 else new - 1
    pin = shape(k)[0][source][0]
    for place, (curve, line) in zip(follow(k, new, mice), wanted):
        now, now_line = shape(k)
        assert math.dist(now[source][0], pin) < 1e-6, f"{name}: the point extruded from moved, at {place}"
        for one, two in zip(now, curve):
            gap = max(math.dist(a, b) for a, b in zip(one[:3], two[:3]))
            assert gap < 1e-4, f"{name}: led to {place}, {one}, not {two} as Ctrl+click makes"
        assert abs(length(now_line) - length(line)) < 1e-3, f"{name}: at {place}, {length(now_line)} long, not {length(line)}"
    print(f"EXTRUDE: {name}, led to {len(mice)} places, the curve is the one of Ctrl+click at each")


compare("a new curve pinned on a hard edge", SQUARE, True, True, 1, WAY)
compare("a curve going on from its last point", [(-0.6, 0.3, 1.0), (0.0, 0.5, 1.0)], False, False, 1, WAY)
compare("a curve going on from its first point", [(0.0, 0.5, 1.0), (-0.6, 0.3, 1.0)], False, False, 0, WAY)
