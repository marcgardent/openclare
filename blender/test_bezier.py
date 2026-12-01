"""A loop as a Bezier curve on a surface, without Blender: on a sphere, a cube
and a thin plate whose nearest points are known, gestures by random drags,
checked for a line that is whole, on the surface and where it was asked to be.
Run with python3 blender/test_bezier.py (make test-trace)."""

import importlib
import math
import pathlib
import random
import sys
import types

import numpy

package = types.ModuleType("openclare")
package.__path__ = [str(pathlib.Path(__file__).resolve().parent / "openclare")]
sys.modules["openclare"] = package
bezier = importlib.import_module("openclare.bezier")
cut = importlib.import_module("openclare.cut")
add, sub, norm, scale = bezier.add, bezier.sub, bezier.norm, bezier.scale

STEP, TOLERANCE, SIZE = 0.04, 0.02, 2.0


def sphere(point, facing=None):
    place = bezier.unit(point)
    return place, place


def box(half):
    def surface(point, facing=None):
        best = None
        for axis in range(3):
            for sign in (-1.0, 1.0):
                normal = tuple(sign if k == axis else 0.0 for k in range(3))
                if facing is not None and bezier.dot(normal, facing) < -0.2:
                    continue
                place = tuple(sign * h if k == axis else min(max(x, -h), h) for k, (x, h) in enumerate(zip(point, half)))
                gap = norm(sub(point, place))
                if best is None or gap < best[0] - 1e-12:
                    best = gap, place, normal
        return best[1], best[2]
    return surface


cube = box((1.0, 1.0, 1.0))


def whole(name, curve, closed, surface, bridge=None):
    """The line laid: checked to be whole and on the surface all along."""
    line, torn = bezier.lay(curve, closed, surface, STEP, 0.25 * TOLERANCE, bridge)
    assert not torn, (name, torn)
    stretches = list(zip(line, line[1:] + (line[:1] if closed else [])))
    gap = max(norm(sub(a, b)) for a, b in stretches)
    off = max(norm(sub(surface(scale(add(a, b), 0.5))[0], scale(add(a, b), 0.5))) for a, b in stretches)
    assert gap < 4.0 * STEP and off <= TOLERANCE, (name, gap, off)
    return line


def ring(surface, count=200, tilt=0.4):
    return [surface((math.cos(a), math.sin(a), tilt * math.cos(a)))[0]
            for a in (2 * math.pi * k / count for k in range(count))]


surfaces = {"SPHERE": sphere, "CUBE": cube}
rings = {}
for name, surface in surfaces.items():
    stroke = ring(surface)
    curve, gap = bezier.fit_on(stroke, True, surface, STEP, TOLERANCE)
    print(f"{name}: {len(stroke)} points, {len(curve)} control points, farthest {gap:.4f}")
    assert gap <= TOLERANCE and len(curve) <= 12, (name, gap, len(curve))
    whole(name, curve, True, surface)
    rings[name] = curve

# Gestures: random drags by 15% of the size, and the same in short steps.
random.seed(7)
for name, curve in rings.items():
    surface = surfaces[name]
    for _ in range(60):
        drag = scale(bezier.unit(tuple(random.gauss(0, 1) for _ in range(3))), 0.3)
        k = random.randrange(len(curve))
        target = surface(add(curve[k][0], drag))[0]
        after = bezier.moved(curve, True, k, target, surface)
        assert norm(sub(after[k][0], target)) < 1e-9
        assert all(a[0] == b[0] for n, (a, b) in enumerate(zip(curve, after)) if n != k)
        whole(name + " move", after, True, surface)
        after = bezier.slid(curve, True, drag, surface, SIZE)
        assert all(norm(sub(surface(c[0])[0], c[0])) < 1e-9 for c in after)
        whole(name + " slide", after, True, surface)
        # Pulled in the middle of a segment, the curve goes there.
        segment = bezier.pairs(curve, True)[k]
        middle = surface(bezier.bezier((segment[0][0], segment[0][2], segment[1][1], segment[1][0]), 0.5))[0]
        target = surface(add(middle, scale(drag, 0.3)))[0]
        after = bezier.bent(curve, True, k, 0.5, target, surface)
        assert all(a[0] == b[0] for a, b in zip(curve, after))
        line = whole(name + " bend", after, True, surface)
        if name == "SPHERE":
            assert bezier.off_line([target], line, True) < TOLERANCE, bezier.off_line([target], line, True)

# A slide round the sphere keeps a ring in its plane, and shrinks it as it goes up.
equator = [(math.cos(a), math.sin(a), 0.0) for a in (2 * math.pi * k / 200 for k in range(200))]
curve, _ = bezier.fit_on(equator, True, sphere, STEP, TOLERANCE)
up = bezier.slid(curve, True, (0.0, 0.0, 0.5), sphere, SIZE)
heights = [point[2] for point in whole("UP", up, True, sphere)]
assert max(heights) - min(heights) < TOLERANCE and min(heights) > 0.4, (min(heights), max(heights))

# Moving a control point there and back gives the curve back: nothing drifts.
curve = rings["SPHERE"]
there = bezier.moved(curve, True, 0, sphere(add(curve[0][0], (0.1, 0.1, 0.1)))[0], sphere)
back = bezier.moved(there, True, 0, curve[0][0], sphere)
for a, b in zip(curve, back):
    assert max(norm(sub(x, y)) for x, y in zip(a[:3], b[:3])) < 1e-6

# A control point of the sphere moved keeps its handles in the plane there, as
# long as its segments; pulled, so do the handles on either side of a segment.
circle = bezier.fit_on(ring(sphere), True, sphere, STEP, TOLERANCE)[0]
for k in range(len(circle)):
    place = sphere(add(circle[k][0], (0.2, 0.1, 0.2)))[0]
    after = bezier.moved(circle, True, k, place, sphere)
    n = (k + 1) % len(circle)
    ratio = norm(sub(after[n][0], after[k][0])) / norm(sub(circle[n][0], circle[k][0]))
    for control, side in ((after[k], 2), (after[n], 1)):
        before = circle[k] if side == 2 else circle[n]
        assert abs(norm(sub(control[side], control[0])) - ratio * norm(sub(before[side], before[0]))) < 1e-6
    was, now = (sub(c[2], c[0]) for c in (circle[k], after[k]))
    assert abs(bezier.dot(bezier.unit(now), place) - bezier.dot(bezier.unit(was), circle[k][0])) < 1e-6
    target = sphere(add(circle[n][0], (0.1, 0.3, 0.2)))[0]
    pulled = bezier.bent(circle, True, k, 0.5, target, sphere)
    for control, before, side in ((pulled[k], circle[k], 2), (pulled[n], circle[n], 1)):
        assert abs(bezier.dot(sub(control[side], control[0]), control[0])
                   - bezier.dot(sub(before[side], before[0]), before[0])) < 1e-6

# A walk pushed into the volume near an edge stays where it is.
place, facing = bezier.walk((1.0, 0.99, 0.0), (-0.04, 0.0, 0.0), cube, SIZE)
assert norm(sub(place, (1.0, 0.99, 0.0))) < 1e-9 and facing == (1.0, 0.0, 0.0), (place, facing)

# A line on one side of a thin plate, whose curve dips below its middle, stays on that side.
plate = box((1.0, 1.0, 0.02))
dips = [((-0.5, 0.0, 0.02), (-0.5, 0.0, 0.02), (-0.2, 0.0, -0.1), True),
        ((0.5, 0.0, 0.02), (0.2, 0.0, -0.1), (0.5, 0.0, 0.02), True)]
line, torn = bezier.lay(dips, False, plate, STEP, 0.25 * 0.004)
assert not torn and min(point[2] for point in line) > 0.0, min(point[2] for point in line)

# Where halving cannot close a line, it is said torn; the cut of the mesh joins it.
corners = numpy.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], float)
quads = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
triangles = numpy.array([t for a, b, c, d in quads for t in ((a, b, c), (a, c, d))])
bridge = bezier.section(corners, cut.bounds(corners, triangles))
way = bridge(((1.0, 0.1, 0.9), (1.0, 0.0, 0.0)), ((-1.0, 0.1, 0.9), (-1.0, 0.0, 0.0)))
assert way is not None and all(norm(sub(cube(point)[0], point)) < 1e-9 for point in way)
# It goes over the near side (z = 1), not the long way round under the cube.
assert min(point[2] for point in way) > 0.8, way


def two_sheets(point, facing=None):
    """Two planes a unit apart, which no line joins."""
    z = 0.0 if point[2] < 0.5 else 1.0
    return (point[0], point[1], z), (0.0, 0.0, 1.0)


apart = [((0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.3, 0.0, 0.3), True), ((1.0, 0.0, 1.0), (0.7, 0.0, 0.7), (1.0, 0.0, 1.0), True)]
line, torn = bezier.lay(apart, False, two_sheets, STEP, 0.25 * TOLERANCE)
assert torn == [0] and len(line) < 2000, (torn, len(line))



def slot(point, facing=None):
    """Two walls facing up, 0.07 apart, with nothing between them."""
    x = 0.0 if point[0] < 0.035 else 0.07
    return (x, point[1], point[2]), (0.0, 0.0, 1.0)


across = [((0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.02, 0.16, 0.0), True), ((0.07, 0.5, 0.0), (0.05, 0.33, 0.0), (0.07, 0.5, 0.0), True)]
line, torn = bezier.lay(across, False, slot, STEP, 0.25 * TOLERANCE)
assert torn == [0], torn

# The cuts of one line are bounded.
asked = []
many = [((float(k % 2), 0.1 * k, 0.0),) * 3 + (True,) for k in range(20)]
bezier.lay(many, False, lambda p, f=None: ((0.0 if p[0] < 0.5 else 1.0, p[1], p[2]), (0.0, 0.0, 1.0)),
           STEP, 0.25 * TOLERANCE, lambda a, b: asked.append(1))
assert len(asked) == bezier.BRIDGES, len(asked)

print("bezier: all good")
