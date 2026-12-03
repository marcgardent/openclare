"""Measures of the development (develop.py) against known answers, and the
line laid today (bezier.lay) on the same segments."""

import math
import random
import time

from develop import bezier, develop, on_surface, add, sub, scale, norm, unit, dot, flat, log

STEP = 0.02


def sphere(point, facing=None):
    place = unit(point)
    return place, place


def box(half):
    def surface(point, facing=None):
        best = None
        for axis in range(3):
            for sign in (-1.0, 1.0):
                normal = tuple(sign if k == axis else 0.0 for k in range(3))
                if facing is not None and dot(normal, facing) < -0.2:
                    continue
                place = tuple(sign * h if k == axis else min(max(x, -h), h) for k, (x, h) in enumerate(zip(point, half)))
                gap = norm(sub(point, place))
                if best is None or gap < best[0] - 1e-12:
                    best = gap, place, normal
        return best[1], best[2]
    return surface


cube = box((1.0, 1.0, 1.0))


def plane(point, facing=None):
    return (point[0], point[1], 0.0), (0.0, 0.0, 1.0)


def nearest_to(points, curve):
    """The largest distance from a point of `points` to the polyline `curve`."""
    worst = 0.0
    for p in points:
        best = math.inf
        for a, b in zip(curve, curve[1:]):
            ab = sub(b, a)
            t = max(0.0, min(1.0, dot(sub(p, a), ab) / max(dot(ab, ab), 1e-24)))
            best = min(best, norm(sub(p, add(a, scale(ab, t)))))
        worst = max(worst, best)
    return worst


def today(p0, h1, h2, p3, surface):
    """The line of today: the 3D Bezier laid by nearest points."""
    line, torn = bezier.lay([(p0, p0, h1, False), (p3, h2, p3, False)], False, surface, STEP, 0.25 * 0.02 * 0.5)
    return line, torn


print("1. Plane: the development is the planar Bezier itself")
worst = 0.0
random.seed(1)
for _ in range(50):
    p = [(random.uniform(-1, 1), random.uniform(-1, 1), 0.0) for _ in range(4)]
    line, miss = develop(*p, plane, STEP)
    exact = [bezier.bezier(p, k / 400) for k in range(401)]
    worst = max(worst, nearest_to(line, exact), nearest_to(exact[::10], line))
print(f"   50 random segments, farthest from the exact curve: {worst:.2e}")


def fold(X, Y):
    """The net of the top (z = 1) and the side x = 1 of the cube, folded."""
    return (X, Y, 1.0) if X <= 1.0 else (1.0, Y, 1.0 - (X - 1.0))


def unfold(point):
    x, y, z = point
    return (x, y) if abs(z - 1.0) < 1e-9 and x < 1.0 - 1e-12 else (1.0 + (1.0 - z), y)


print("2. Cube, from the top over the edge to the side: against the exact unfolded curve")
worst_now, worst_new, torn_now = 0.0, 0.0, 0
random.seed(2)
for _ in range(50):
    p0 = (random.uniform(-0.5, 0.8), random.uniform(-0.8, 0.8), 1.0)
    h1 = (min(p0[0] + random.uniform(0.1, 0.3), 0.95), p0[1] + random.uniform(-0.3, 0.3), 1.0)
    p3 = (1.0, random.uniform(-0.8, 0.8), random.uniform(-0.5, 0.8))
    h2 = (1.0, p3[1] + random.uniform(-0.3, 0.3), min(p3[2] + random.uniform(0.1, 0.3), 0.95))
    net = [unfold(q) for q in (p0, h1, h2, p3)]
    exact = [fold(*bezier.bezier(net, k / 400)) for k in range(401)]
    line, miss = develop(p0, h1, h2, p3, cube, STEP)
    worst_new = max(worst_new, nearest_to(line, exact), nearest_to(exact[::10], line))
    now, torn = today(p0, h1, h2, p3, cube)
    torn_now += bool(torn)
    worst_now = max(worst_now, nearest_to(now, exact), nearest_to(exact[::10], now))
print(f"   development: farthest {worst_new:.4f}   today: farthest {worst_now:.4f}, torn {torn_now}/50")

print("3. Cube, from one side over the top to the opposite side (today: a cut of the mesh)")
p0, p3 = (1.0, 0.1, 0.6), (-1.0, 0.1, 0.6)
h1, h2 = (1.0, 0.1, 0.9), (-1.0, 0.1, 0.9)
line, miss = develop(p0, h1, h2, p3, cube, STEP)
off, gap = on_surface(line, cube)
print(f"   development: highest z {max(p[2] for p in line):.3f}, off the surface {off:.1e}, longest stretch {gap:.4f}, miss {miss:.1e}")
now, torn = today(p0, h1, h2, p3, cube)
print(f"   today: torn {torn}")

print("4. Sphere: random segments, ends and handles on it")
random.seed(3)
off_all, gap_all, misses, turn = 0.0, 0.0, [], 0.0
spent = 0.0
for _ in range(100):
    p0 = unit(tuple(random.gauss(0, 1) for _ in range(3)))
    p3 = unit(add(p0, scale(unit(tuple(random.gauss(0, 1) for _ in range(3))), random.uniform(0.3, 1.5))))
    h1 = unit(add(p0, scale(unit(tuple(random.gauss(0, 1) for _ in range(3))), 0.3)))
    h2 = unit(add(p3, scale(unit(tuple(random.gauss(0, 1) for _ in range(3))), 0.3)))
    began = time.perf_counter()
    line, miss = develop(p0, h1, h2, p3, sphere, STEP)
    spent += time.perf_counter() - began
    off, gap = on_surface(line, sphere)
    off_all, gap_all = max(off_all, off), max(gap_all, gap)
    misses.append(miss)
    # Leaves p3 along its handle (G1 with the next segment): angle at the end.
    arrive = unit(flat(sub(line[-2], line[-1]), p3))
    want = unit(flat(sub(h2, p3), p3))
    leave = unit(flat(sub(line[1], line[0]), p0))
    want0 = unit(flat(sub(h1, p0), p0))
    turn = max(turn, math.degrees(math.acos(max(-1, min(1, dot(arrive, want))))),
               math.degrees(math.acos(max(-1, min(1, dot(leave, want0))))))
misses.sort()
print(f"   off the surface {off_all:.1e}, longest stretch {gap_all:.4f} (step {STEP}),"
      f" end missed before put: median {misses[50]:.1e} worst {misses[-1]:.1e},"
      f" worst angle to a handle {turn:.1f} deg, {1000 * spent / 100:.1f} ms a segment")
