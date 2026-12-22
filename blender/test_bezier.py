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
bezier = importlib.import_module("openclare.base.bezier")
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


# A line laid by the nearest places of an analytic surface, halved where it
# leaves it: what the gestures here are checked against. The add-on lays its
# lines with the engine (`mesh_surface.laying`).
def onto(point, before, surface, near):
    """The place of the surface under `point`, coming from the place `before`:
    the nearest one if the point is within `near` of it (on the surface, a
    tight fold may face the other way at once), else the nearest that does
    not face away from `before`."""
    free = surface(point)
    if norm(sub(free[0], point)) <= near:
        return free
    return surface(point, before[1])


def filled(a, b, surface, tolerance, gap, depth=10):
    """The points of the surface between two places of it, (point, facing):
    put in by halves where the stretch leaves the surface by more than
    `tolerance` or is longer than `gap`. None if halving does not make the
    stretch shorter: the line is torn there."""
    length = norm(sub(b[0], a[0]))
    middle = scale(add(a[0], b[0]), 0.5)
    facing = add(a[1], b[1])
    on = onto(middle, (a[0], bezier.unit(facing) if norm(facing) > 1e-6 else a[1]), surface, 4.0 * tolerance)
    long = length > gap
    if not long and norm(sub(on[0], middle)) <= tolerance:
        return []
    longest = max(norm(sub(on[0], a[0])), norm(sub(b[0], on[0])))
    if depth == 0 or longest >= 0.95 * length:
        # A short stretch that stays a little off the surface is kept as it is.
        return None if long or norm(sub(on[0], middle)) > 4.0 * tolerance else []
    before = filled(a, on, surface, tolerance, gap, depth - 1)
    after = filled(on, b, surface, tolerance, gap, depth - 1)
    return None if before is None or after is None else before + [on] + after


def lay(curve, closed, surface, step, tolerance):
    """The line of the curve on the surface, as points about `step` apart,
    and the indices of the segments it is torn in (empty if none). The points
    of a closed line do not repeat the first."""
    line, torn = [], []
    for index, (start, end) in enumerate(bezier.pairs(curve, closed)):
        segment = (start[0], start[2], end[1], end[0])
        length = sum(norm(sub(b, a)) for a, b in zip(segment, segment[1:]))
        count = min(max(math.ceil(length / step), 4), 128)
        at = surface(segment[0])
        walked = [at]
        for k in range(1, count + 1):
            at = onto(bezier.bezier(segment, k / count), at, surface, 4.0 * tolerance)
            walked.append(at)
        # The walk must end where the next one starts.
        target = surface(segment[3])
        if norm(sub(walked[-1][0], target[0])) > step:
            walked.append(target)
        gap = 2.0 * max(length / count, 1e-12)
        ok = True
        line.append(walked[0][0])
        for a, b in zip(walked, walked[1:]):
            between = filled(a, b, surface, tolerance, gap)
            between = None if between is None else [place[0] for place in between]
            ok = ok and between is not None
            line.extend(between or [])
            line.append(b[0])
        line.pop()
        if not ok:
            torn.append(index)
    if not closed and curve:
        line.append(surface(curve[-1][0])[0])
    return line, torn


def laid_on(surface):
    return lambda curve, closed: lay(curve, closed, surface, STEP, 0.25 * TOLERANCE)


def whole(name, curve, closed, surface):
    """The line laid: checked to be whole and on the surface all along."""
    line, torn = lay(curve, closed, surface, STEP, 0.25 * TOLERANCE)
    assert not torn, (name, torn)
    stretches = list(zip(line, line[1:] + (line[:1] if closed else [])))
    gap = max(norm(sub(a, b)) for a, b in stretches)
    off = max(norm(sub(surface(scale(add(a, b), 0.5))[0], scale(add(a, b), 0.5))) for a, b in stretches)
    assert gap < 4.0 * STEP and off <= TOLERANCE, (name, gap, off)
    return line


def ring(surface, count=200, tilt=0.4):
    return [surface((math.cos(a), math.sin(a), tilt * math.cos(a)))[0]
            for a in (2 * math.pi * k / count for k in range(count))]


# A line as sparse as the edges of a box is filled in before it is fitted:
# the ring round the top of the cube is a curve of its four corners. A handle
# along an edge of the cube is on two faces, and is not turned off the edge.
top = [(-1.0, -1.0, 1.0), (1.0, -1.0, 1.0), (1.0, 1.0, 1.0), (-1.0, 1.0, 1.0)]
spaced = bezier.spaced(top, True, STEP)
assert set(top) <= set(spaced)
assert max(norm(sub(a, b)) for a, b in zip(spaced, spaced[1:] + spaced[:1])) <= STEP + 1e-9
assert bezier.spaced(top, False, STEP)[-1] == top[-1]
curve = [bezier.settled(control, cube) for control in bezier.fit(spaced, True, TOLERANCE)]
assert sorted(control[0] for control in curve) == sorted(top) and all(control[3] for control in curve), curve
for point, left, right, _ in curve:
    for handle in (left, right):
        assert sorted(1.0 - abs(x) for x in handle)[1] < 1e-9, (point, handle)
print("EDGES: the ring round the top of a cube is a curve of its four corners, its handles along the edges")

surfaces = {"SPHERE": sphere, "CUBE": cube}
rings = {}
for name, surface in surfaces.items():
    stroke = ring(surface)
    curve, gap = bezier.fit_on(stroke, True, surface, TOLERANCE, laid_on(surface))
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
curve, _ = bezier.fit_on(equator, True, sphere, TOLERANCE, laid_on(sphere))
up = bezier.slid(curve, True, (0.0, 0.0, 0.5), sphere, SIZE)
heights = [point[2] for point in whole("UP", up, True, sphere)]
assert max(heights) - min(heights) < TOLERANCE and min(heights) > 0.4, (min(heights), max(heights))

# A ring round the sphere slides along its axis; one round its pole, and an open
# loop, any way.
assert abs(abs(bezier.axis_of(curve, True, sphere)[2]) - 1.0) < 1e-6
assert bezier.axis_of(curve, False, sphere) is None
cap = bezier.fit_on([sphere((0.3 * math.cos(a), 0.3 * math.sin(a), 1.0))[0] for a in (2 * math.pi * k / 100 for k in range(100))],
                    True, sphere, TOLERANCE, laid_on(sphere))[0]
assert bezier.axis_of(cap, True, sphere) is None

# Moving a control point there and back gives the curve back: nothing drifts.
curve = rings["SPHERE"]
there = bezier.moved(curve, True, 0, sphere(add(curve[0][0], (0.1, 0.1, 0.1)))[0], sphere)
back = bezier.moved(there, True, 0, curve[0][0], sphere)
for a, b in zip(curve, back):
    assert max(norm(sub(x, y)) for x, y in zip(a[:3], b[:3])) < 1e-6

# A control point of the sphere moved keeps its handles in the plane there, as
# long as its segments; pulled, so do the handles on either side of a segment.
circle = bezier.fit_on(ring(sphere), True, sphere, TOLERANCE, laid_on(sphere))[0]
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
line, torn = lay(dips, False, plate, STEP, 0.25 * 0.004)
assert not torn and min(point[2] for point in line) > 0.0, min(point[2] for point in line)

# A control point put in changes nothing of the line; taken out again, the
# line comes back (dissolved). Fewer than two are never left.
for name, curve in rings.items():
    surface = surfaces[name]
    before = whole(name, curve, True, surface)
    for k in range(len(curve)):
        more = bezier.added(curve, True, k, 0.4, surface)
        assert len(more) == len(curve) + 1
        assert bezier.off_line(before, whole(name + " added", more, True, surface), True) < TOLERANCE
        less = bezier.dissolved(more, True, {k + 1 if k + 1 < len(more) else 0})
        assert len(less) == len(curve)
        gap = bezier.off_line(before, whole(name + " back", less, True, surface), True)
        assert gap < (TOLERANCE if name == "SPHERE" else 0.05), (name, gap)
assert bezier.dissolved(rings["SPHERE"][:2], True, {0}) is None
arc = bezier.fit_on([sphere((math.cos(a), math.sin(a), 0.2))[0] for a in (0.02 * k for k in range(100))], False, sphere,
                    TOLERANCE, laid_on(sphere))[0]
arc = bezier.added(arc, False, 0, 0.5, sphere)
assert len(bezier.dissolved(arc, False, {0})) == len(arc) - 1

# A handle dragged: in the plane of the surface, the other one in line and as long.
curve = bezier.fit_on(ring(sphere, tilt=0.0), True, sphere, TOLERANCE, laid_on(sphere))[0]
after = bezier.handle_moved(curve, True, 0, 2, add(curve[0][2], (0.1, 0.2, 0.3)), sphere)
normal = sphere(curve[0][0])[1]
right, left = sub(after[0][2], after[0][0]), sub(after[0][1], after[0][0])
assert abs(bezier.dot(right, normal)) < 1e-9
assert norm(add(bezier.unit(right), bezier.unit(left))) < 1e-9
assert abs(norm(left) - norm(sub(curve[0][1], curve[0][0]))) < 1e-9
# At a corner each handle goes alone.
corner = [(p, l, r, True) for p, l, r, _ in curve]
after = bezier.handle_moved(corner, True, 0, 2, add(corner[0][2], (0.1, 0.2, 0.3)), sphere)
assert after[0][1] == corner[0][1] and norm(sub(after[0][2], add(corner[0][2], (0.1, 0.2, 0.3)))) < 1e-9

# The place of the line under a point is found again.
index, t, gap = bezier.nearest_on(curve, True, sphere(bezier.bezier((curve[0][0], curve[0][2], curve[1][1], curve[1][0]), 0.5))[0], sphere)
assert index == 0 and abs(t - 0.5) < 0.05 and gap < 0.02

# Simplified: fewer points, on the surface, the line not far.
rich = bezier.fit_on(ring(sphere, tilt=0.4), True, sphere, 1e-5, laid_on(sphere))[0]
poor = bezier.simplified(rich, True, sphere, 1e-4, 0.2, laid_on(sphere))
assert poor is not None and 2 <= len(poor) < len(rich), (len(rich), poor and len(poor))
assert bezier.off_line(whole("SIMPLIFIED", poor, True, sphere), lay(rich, True, sphere, STEP, 0.005)[0], True) < 0.05

# The types of the handles, as Blender's V: a bent open curve of three
# points, its middle one set each way.
bent = [((0.0, 0.0, 0.0), (-0.2, 0.0, 0.0), (0.2, 0.1, 0.0), False),
        ((1.0, 0.0, 0.0), (0.7, -0.3, 0.0), (1.4, 0.5, 0.0), False),
        ((1.0, 1.0, 0.0), (1.0, 0.8, 0.0), (1.0, 1.2, 0.0), False)]
vector = bezier.typed(bent, False, 1, "VECTOR")[1]
assert vector[3] and numpy.allclose(vector[1], (2.0 / 3.0, 0.0, 0.0)) and numpy.allclose(vector[2], (1.0, 1.0 / 3.0, 0.0)), vector
auto = bezier.typed(bent, False, 1, "AUTOMATIC")[1]
way = numpy.subtract(auto[2], auto[1])
assert not auto[3] and numpy.allclose(numpy.cross(way, (0.0, 1.0, 0.0) - numpy.array((-1.0, 0.0, 0.0))), 0.0), auto
assert numpy.isclose(numpy.linalg.norm(numpy.subtract(auto[1], auto[0])), 1.0 / 3.0), auto
aligned = bezier.typed(bent, False, 1, "ALIGNED")[1]
left, right = numpy.subtract(aligned[1], aligned[0]), numpy.subtract(aligned[2], aligned[0])
assert not aligned[3] and numpy.isclose(numpy.dot(left, right), -numpy.linalg.norm(left) * numpy.linalg.norm(right))
assert numpy.isclose(numpy.linalg.norm(left), numpy.linalg.norm((-0.3, -0.3))) and numpy.isclose(numpy.linalg.norm(right), numpy.linalg.norm((0.4, 0.5)))
free = bezier.typed(vector and bezier.typed(bent, False, 1, "AUTOMATIC"), False, 1, "FREE")[1]
assert free[3] and free[1:3] == auto[1:3]
# An open end: Vector points its lone handle at its neighbour, the other away.
end = bezier.typed(bent, False, 0, "VECTOR")[0]
assert numpy.allclose(end[2], (1.0 / 3.0, 0.0, 0.0)) and numpy.allclose(end[1], (-1.0 / 3.0, 0.0, 0.0)), end
# The other control points are left as they were.
assert bezier.typed(bent, False, 1, "VECTOR")[0] == bent[0] and bezier.typed(bent, False, 1, "VECTOR")[2] == bent[2]

# Dissolve (Ctrl X, docs/MESH_OVERLAY.md DOM-15 1c): a cubic cut in three by de
# Casteljau, its two inner points dissolved, is the cubic again; Delete
# (`pieces`) cuts the curve there instead.
def split(segment, t):
    p0, p1, p2, p3 = (numpy.array(point) for point in segment)
    a, b, c = p0 + t * (p1 - p0), p1 + t * (p2 - p1), p2 + t * (p3 - p2)
    d, e = a + t * (b - a), b + t * (c - b)
    f = d + t * (e - d)
    return (p0, a, d, f), (f, e, c, p3)


whole_cubic = ((0.0, 0.0, 0.0), (0.3, 0.8, 0.0), (1.2, 0.9, 0.2), (1.5, 0.0, 0.1))
first_part, rest = split(whole_cubic, 0.3)
second_part, third_part = split(rest, 0.5)
three = [tuple(map(float, point)) for point in (first_part[0], first_part[3], second_part[3], third_part[3])]
handles_in = [first_part[0], first_part[2], second_part[2], third_part[2]]
handles_out = [first_part[1], second_part[1], third_part[1], third_part[3]]
cut_curve = [(three[k], tuple(map(float, handles_in[k])), tuple(map(float, handles_out[k])), False) for k in range(4)]
back = bezier.dissolved(cut_curve, False, {1, 2})
assert len(back) == 2 and numpy.allclose(back[0][2], whole_cubic[1], atol=1e-3) and numpy.allclose(
    back[1][1], whole_cubic[2], atol=1e-3), back
assert back[0][0] == cut_curve[0][0] and back[0][1] == cut_curve[0][1] and back[1][2] == cut_curve[3][2]
assert bezier.pieces(4, False, {1}) == [[2, 3]] and bezier.pieces(6, False, {2}) == [[0, 1], [3, 4, 5]]
assert bezier.pieces(6, True, {2}) == [[3, 4, 5, 0, 1]] and bezier.pieces(6, True, {1, 4}) == [[2, 3], [5, 0]]
assert bezier.pieces(3, True, {0}) == [[1, 2]] and bezier.pieces(3, False, {1}) == []
# Split (Y, DOM-20): the point of a split ends one piece and starts the next;
# an end of an open curve does not split it; a closed one opens there.
assert bezier.split_runs(5, False, {2}) == [[0, 1, 2], [2, 3, 4]]
assert bezier.split_runs(5, False, {0, 4}) == [[0, 1, 2, 3, 4]]
assert bezier.split_runs(5, False, {1, 3}) == [[0, 1], [1, 2, 3], [3, 4]]
assert bezier.split_runs(4, True, {1}) == [[1, 2, 3, 0, 1]]
assert bezier.split_runs(6, True, {4, 1}) == [[1, 2, 3, 4], [4, 5, 0, 1]]
# An end dissolved is cut off, the rest as it was; too few left: None.
assert bezier.dissolved(cut_curve, False, {0}) == cut_curve[1:]
assert bezier.dissolved(cut_curve, False, {0, 1, 2}) is None
# A closed ring of eight on a circle, every other point dissolved: four
# points left, the line still the circle's.
ring_of = [((math.cos(a), math.sin(a), 0.0), (math.cos(a) + 0.2652 * math.sin(a), math.sin(a) - 0.2652 * math.cos(a), 0.0),
            (math.cos(a) - 0.2652 * math.sin(a), math.sin(a) + 0.2652 * math.cos(a), 0.0), False)
           for a in (2 * math.pi * k / 8 for k in range(8))]
four = bezier.dissolved(ring_of, True, {1, 3, 5, 7})
assert len(four) == 4
for one, two in bezier.pairs(four, True):
    for t in (0.25, 0.5, 0.75):
        assert abs(norm(bezier.bezier((one[0], one[2], two[1], two[0]), t)) - 1.0) < 2e-3

print("bezier: all good")
