"""Probe (not the add-on): a Bezier segment defined on the surface itself (development).

The four points of a segment are places of the surface: its two control
points and its two handles. The segment is a planar Bezier in the tangent
plane at its start, rolled onto the surface without slipping: walked by
short steps, each the step of the planar curve expressed in a frame carried
along the walk (discrete parallel transport). Where the walk misses the end,
the end and the handle there are corrected in the plane of the start (shooting),
so that the segment ends on its control point and leaves it along its handle:
the curve stays on the surface by construction, nothing is projected from
the volume, and no stretch can tear.
"""

import math
import sys
import pathlib
import importlib
import types

ROOT = pathlib.Path(__file__).resolve().parents[2]
package = types.ModuleType("openclare")
package.__path__ = [str(ROOT / "blender" / "openclare")]
sys.modules["openclare"] = package
bezier = importlib.import_module("openclare.bezier")
add, sub, scale, dot, norm, unit = bezier.add, bezier.sub, bezier.scale, bezier.dot, bezier.norm, bezier.unit
cross, turned, flat = bezier.cross, bezier.turned, bezier.flat


def frame(normal, hint=None):
    """Two unit tangent vectors at a place facing `normal`."""
    for guess in ([hint] if hint else []) + [(1.0, 0.0, 0.0), (0.0, 1.0, 0.0)]:
        first = flat(guess, normal)
        if norm(first) > 1e-6:
            first = unit(first)
            return first, cross(normal, first)


def log(place, target, surface):
    """The tangent vector at `place` (point, normal) toward the place `target`
    of the surface, as long as the way there: the chord laid in the tangent
    plane; where the chord leaves along the normal (the target is behind a
    fold), toward the surface under the middle of the chord, as long as the
    two halves."""
    point, normal = place
    chord = sub(target, point)
    length = norm(chord)
    if length < 1e-12:
        return (0.0, 0.0, 0.0)
    way = flat(chord, normal)
    if norm(way) >= 0.5 * length:
        return scale(unit(way), length)
    middle = surface(scale(add(point, target), 0.5))[0]
    way = flat(sub(middle, point), normal)
    if norm(way) < 1e-12:
        return (0.0, 0.0, 0.0)
    return scale(unit(way), norm(sub(middle, point)) + norm(sub(target, middle)))


def stepped(point, normal, move, f1, surface, rounds=4):
    """One step of a walk: the place reached by `move` (in the tangent plane
    at `point`) and the frame vector `f1` carried there. Past a convex edge
    the nearest place is the edge itself, which faces either way: the part of
    the move lost there goes on in the plane facing from the edge toward
    where the move went, and on the face found there."""
    target = add(point, move)
    place = surface(target, normal)
    for _ in range(rounds):
        f1 = turned(f1, normal, place[1])
        normal = place[1]
        lost = sub(target, place[0])
        if norm(lost) < 0.02 * norm(move) + 1e-12:
            break
        between = unit(lost)
        if dot(between, normal) > 0.999:
            break
        rest = turned(lost, normal, between)
        f1 = turned(f1, normal, between)
        normal = between
        move = flat(rest, between)
        target = add(place[0], move)
        place = surface(target, between)
    f1 = unit(flat(turned(f1, normal, place[1]), place[1]))
    return place, f1


def roll(start, controls, surface, step):
    """The planar segment `controls` (four tangent vectors at `start`, the
    first zero) rolled onto the surface from `start` (point, normal). The
    places walked, and the frame carried to the last one."""
    point, normal = start
    e1, e2 = frame(normal)
    length = sum(norm(sub(b, a)) for a, b in zip(controls, controls[1:]))
    count = min(max(math.ceil(length / step), 8), 512)
    f1, f2 = e1, e2
    places = [start]
    before = controls[0]
    for k in range(1, count + 1):
        now = bezier.bezier(controls, k / count)
        delta = sub(now, before)
        before = now
        u, v = dot(delta, e1), dot(delta, e2)
        move = add(scale(f1, u), scale(f2, v))
        point, normal = places[-1]
        place, f1 = stepped(point, normal, flat(move, normal), f1, surface)
        f2 = cross(place[1], f1)
        places.append(place)
    return places, (e1, e2), (f1, f2)


def develop(p0, h1, h2, p3, surface, step, rounds=6, tolerance=None):
    """The line of a segment whose four points are on the surface: the places
    from p0 to p3, and how far its end was from p3 before it was put there."""
    tolerance = tolerance or 0.01 * step
    start, end = surface(p0), surface(p3)
    a = log(start, h1, surface)
    q3 = log(start, p3, surface)
    b = log(end, h2, surface)
    q2 = add(q3, turned(b, end[1], start[1]))
    miss = math.inf
    for _ in range(rounds):
        places, (e1, e2), (f1, f2) = roll(start, ((0.0, 0.0, 0.0), a, q2, q3), surface, step)
        last = places[-1]
        gone = log(last, p3, surface)
        miss = norm(gone)
        # Back to the plane of the start, through the frame carried.
        back = lambda v: add(scale(e1, dot(v, f1)), scale(e2, dot(v, f2)))
        q3 = add(q3, back(gone))
        q2 = add(q3, back(flat(b, last[1])))
        if miss < tolerance:
            break
    places[-1] = end
    return [place[0] for place in places], miss


def on_surface(points, surface):
    """How far the points are from the surface, and the longest stretch."""
    off = max(norm(sub(surface(p)[0], p)) for p in points)
    gap = max(norm(sub(b, a)) for a, b in zip(points, points[1:]))
    return off, gap
