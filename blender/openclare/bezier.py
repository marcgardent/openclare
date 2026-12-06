"""A loop as a Bezier curve on a surface: a few control points (point, left
handle, right handle, corner), those of `fit`, and the line they make laid on
the surface (`lay`), which is what is drawn and what the engine takes.

The surface is a function `surface(point, facing=None)` that gives the nearest
point of it and the way it faces there, as two tuples; with `facing`, only of
what does not face away from it, so that a line on one side of a thin part
does not fall on the other side. Nothing here knows Blender.

Nearest points taken one by one tear a line: where it passes through the
volume, near the edge of a box, two neighbours can land on two faces, far
apart. `lay` walks along the curve from each control point, facing what the
point before faced, and closes every gap by halves over the surface; where
halving does not close it, it says the line is torn instead of making one up.

A control point moved takes its handles with it, turned as the surface turns
between the two places. A move goes by short steps in the plane the surface
has there, and no point's move depends on the way the line runs to its
neighbours: nothing can fold on itself point by point.
"""

import math

import numpy

from . import cut
from .fit import add, bezier, chord_parameters, dot, fit, handles, norm, placed_again, scale, sub, unit

# A walk of a move goes by steps of this part of the size of the object.
WALK = 0.02
DEPTH = 10
# Cuts of the mesh a line may take: each costs milliseconds on a sculpt, and
# the line is laid again at each move of the mouse.
BRIDGES = 4
AXES = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def turned(vector, before, after):
    """`vector` turned the least that takes the unit normal `before` to
    `after`; where they are opposite, as it is."""
    axis = cross(before, after)
    cosine = dot(before, after)
    if cosine < -0.999:
        return vector
    return add(add(scale(vector, cosine), cross(axis, vector)),
               scale(axis, dot(axis, vector) / (1.0 + cosine)))


def flat(vector, normal):
    """`vector` without its part along `normal`."""
    return sub(vector, scale(normal, dot(vector, normal)))


def pairs(curve, closed):
    """The segments of a curve: (control point, next control point)."""
    return list(zip(curve, curve[1:] + (curve[:1] if closed else [])))


def onto(point, before, surface, near):
    """The place of the surface under `point`, coming from the place `before`:
    the nearest one if the point is within `near` of it (on the surface, a
    tight fold may face the other way at once), else the nearest that does
    not face away from `before`."""
    free = surface(point)
    if norm(sub(free[0], point)) <= near:
        return free
    return surface(point, before[1])


def filled(a, b, surface, tolerance, gap, depth=DEPTH):
    """The points of the surface between two places of it, (point, facing):
    put in by halves where the stretch leaves the surface by more than
    `tolerance` or is longer than `gap`. None if halving does not make the
    stretch shorter: the line is torn there."""
    length = norm(sub(b[0], a[0]))
    middle = scale(add(a[0], b[0]), 0.5)
    facing = add(a[1], b[1])
    on = onto(middle, (a[0], unit(facing) if norm(facing) > 1e-6 else a[1]), surface, 4.0 * tolerance)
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


def section(positions, bounds, longest=4.0):
    """The way over the mesh between two places of it: `bridge` of `lay`. The
    mesh is cut by the plane through both and the way it faces there (or,
    if that finds no way, faces at the one or the other, or
    along an axis, as between two opposite faces), and the shorter
    side of the cut that holds both is taken. None if no cut holds both, or
    if the way is over `longest` times as long as the straight one."""

    def ways(a, b, upward):
        normal = cross(sub(b[0], a[0]), upward)
        if norm(normal) < 1e-9 * norm(sub(b[0], a[0])):
            return
        normal = numpy.asarray(unit(normal))
        triangles = cut.crossed(bounds, a[0], normal)
        for points, closed in cut.plane_loops(positions, triangles, a[0], normal):
            span = numpy.linalg.norm(points - numpy.asarray(a[0]), axis=1), numpy.linalg.norm(points - numpy.asarray(b[0]), axis=1)
            start, end = int(span[0].argmin()), int(span[1].argmin())
            # The nearest points of the cut are on the edges of the mesh: the
            # places are between two of them.
            reach = numpy.linalg.norm(numpy.diff(points, axis=0), axis=1).max() if len(points) > 1 else 0.0
            if span[0][start] > reach + 1e-9 or span[1][end] > reach + 1e-9:
                continue
            low, high = sorted((start, end))
            sides = [points[low:high + 1]]
            if closed:
                sides.append(numpy.concatenate([points[high:], points[:low + 1]])[::-1])
            for side in sides:
                yield (side if start == low else side[::-1])

    def bridge(a, b):
        straight = norm(sub(b[0], a[0]))
        best, length = None, longest * straight
        for group in ((add(a[1], b[1]),), (a[1], b[1]), AXES):
            for upward in group:
                for way in ways(a, b, upward):
                    whole = numpy.concatenate([[a[0]], way, [b[0]]])
                    size = numpy.linalg.norm(numpy.diff(whole, axis=0), axis=1).sum()
                    if size < length:
                        best, length = way, size
            if best is not None:
                return [tuple(map(float, point)) for point in best]
        return None

    return bridge


def lay(curve, closed, surface, step, tolerance, bridge=None):
    """The line of the curve on the surface, as points about `step` apart,
    and the indices of the segments it is torn in (empty if none). The points
    of a closed line do not repeat the first. `bridge`, if given, is the way
    over the surface between two places that halving could not join
    (`section`)."""
    line, torn, bridges = [], [], BRIDGES
    for index, (start, end) in enumerate(pairs(curve, closed)):
        segment = (start[0], start[2], end[1], end[0])
        length = sum(norm(sub(b, a)) for a, b in zip(segment, segment[1:]))
        count = min(max(math.ceil(length / step), 4), 128)
        at = surface(segment[0])
        walked = [at]
        for k in range(1, count + 1):
            at = onto(bezier(segment, k / count), at, surface, 4.0 * tolerance)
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
            if between is None and bridge is not None and bridges > 0:
                bridges -= 1
                between = bridge(a, b)
            ok = ok and between is not None
            line.extend(between or [])
            line.append(b[0])
        line.pop()
        if not ok:
            torn.append(index)
    if not closed and curve:
        line.append(surface(curve[-1][0])[0])
    return line, torn


def off_line(points, line, closed):
    """The largest distance from one of `points` to the line."""
    points, a = numpy.asarray(points, float), numpy.asarray(line, float)
    b = numpy.roll(a, -1, axis=0) if closed else a[1:]
    a = a if closed else a[:-1]
    along = b - a
    size = numpy.maximum((along ** 2).sum(axis=1), 1e-24)
    worst = 0.0
    for point in points:
        t = numpy.clip(((point - a) * along).sum(axis=1) / size, 0.0, 1.0)
        worst = max(worst, ((point - a - t[:, None] * along) ** 2).sum(axis=1).min())
    return math.sqrt(worst)


def fit_on(points, closed, surface, step, tolerance, bridge=None, tries=5, laid=None):
    """The curve of a stroke on the surface: `fit`, whose tolerance is halved
    until the line laid holds every point of the stroke within `tolerance`
    and is whole. The best curve found, and how far its line is. `laid`, if
    given, lays a curve instead of `lay`: laid(curve, closed) gives (line,
    torn), as the engine lays it on the surface as on a sheet of paper."""
    best, gap = None, math.inf
    asked = tolerance
    for _ in range(tries):
        # `fit` smooths the stroke, so its control points are near the surface.
        curve = [carried(control, surface(control[0]), surface) for control in fit(points, closed, asked)]
        line, torn = laid(curve, closed) if laid else lay(curve, closed, surface, step, 0.25 * tolerance, bridge)
        off = math.inf if torn or len(line) < 2 else off_line(points, line, closed)
        if best is None or off < gap:
            best, gap = curve, off
        if gap <= tolerance:
            break
        asked *= 0.5
    return best, gap


def walk(point, offset, surface, size):
    """Where `point` of the surface goes when moved by `offset`: by short
    steps, each in the plane of the surface where it is, so that it goes
    round the volume and not through it. The place, (point, facing)."""
    count = max(1, math.ceil(norm(offset) / (WALK * size)))
    at = surface(point)
    piece = scale(offset, 1.0 / count)
    for _ in range(count):
        at = surface(add(at[0], flat(piece, at[1])), at[1])
    return at


def carried(control, place, surface):
    """The control point put at a place of the surface, its handles turned as
    the surface turns from where it was."""
    point, left, right, corner = control
    facing = surface(point)[1]
    return (place[0], add(place[0], turned(sub(left, point), facing, place[1])),
            add(place[0], turned(sub(right, point), facing, place[1])), corner)


def rescaled(before, after, closed):
    """The handles of `after` made longer or shorter as their segment is, from
    `before` to `after`: a ring that gets smaller does not bulge."""
    out = [list(control) for control in after]
    count = len(after)
    for k in range(count if closed else count - 1):
        n = (k + 1) % count
        was = norm(sub(before[n][0], before[k][0]))
        ratio = norm(sub(after[n][0], after[k][0])) / was if was > 1e-12 else 1.0
        out[k][2] = add(after[k][0], scale(sub(after[k][2], after[k][0]), ratio))
        out[n][1] = add(after[n][0], scale(sub(after[n][1], after[n][0]), ratio))
    return [tuple(control) for control in out]


def moved(curve, closed, index, target, surface):
    """The curve with one control point taken to a place of the surface."""
    place = surface(target)
    after = list(curve)
    after[index] = carried(curve[index], place, surface)
    return rescaled(curve, after, closed)


# The types of the handles of a control point, as Blender's (V in Edit Mode).
HANDLE_TYPES = ("AUTOMATIC", "VECTOR", "ALIGNED", "FREE")


def typed(curve, closed, index, kind):
    """The curve with the handles of control point `index` of type `kind`,
    one of HANDLE_TYPES: Automatic, smooth, along the way from the point
    before to the point after, a third of each segment long; Vector, each
    straight at its neighbour, a third of the way, a corner; Aligned, in
    line, each keeping its length; Free, each its own, a corner. The handle
    of an open end that goes nowhere points away from the other one."""
    count = len(curve)
    point, left, right, _ = curve[index]
    before = curve[index - 1][0] if closed or index > 0 else None
    after = curve[(index + 1) % count][0] if closed or index < count - 1 else None
    if count < 2:
        return list(curve)

    def toward(other, part):
        return add(point, scale(sub(other, point), part))

    if kind == "VECTOR":
        new_left = toward(before, 1.0 / 3.0) if before is not None else sub(point, sub(toward(after, 1.0 / 3.0), point))
        new_right = toward(after, 1.0 / 3.0) if after is not None else sub(point, sub(new_left, point))
        control = (point, new_left, new_right, True)
    elif kind == "AUTOMATIC":
        way = sub(after if after is not None else point, before if before is not None else point)
        direction = unit(way) if norm(way) > 1e-12 else unit(sub(right, left))
        reach_left = norm(sub(point, before)) / 3.0 if before is not None else norm(sub(after, point)) / 3.0
        reach_right = norm(sub(after, point)) / 3.0 if after is not None else reach_left
        control = (point, sub(point, scale(direction, reach_left)), add(point, scale(direction, reach_right)), False)
    elif kind == "ALIGNED":
        way = sub(right, left)
        if norm(way) < 1e-12:
            return list(curve)
        direction = unit(way)
        control = (point, sub(point, scale(direction, norm(sub(left, point)))),
                   add(point, scale(direction, norm(sub(right, point)))), False)
    else:
        control = (point, left, right, True)
    out = list(curve)
    out[index] = control
    return out


def axis_of(curve, closed, surface, samples=8):
    """The way a closed loop that goes round a volume slides: the normal of
    its plane, to which the surface it lies on is parallel nearly all round.
    None for an open loop, and for one on one side of a surface, as round an
    eye, which slides any way."""
    if not closed:
        return None
    points = [place for place in (surface(bezier((a[0], a[2], b[1], b[0]), k / samples))
                                  for a, b in pairs(curve, True) for k in range(samples))]
    middle = scale(tuple(map(sum, zip(*(point for point, _ in points)))), 1.0 / len(points))
    area, facing = (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)
    for (a, normal), (b, _) in zip(points, points[1:] + points[:1]):
        area, facing = add(area, cross(sub(a, middle), sub(b, middle))), add(facing, normal)
    if norm(area) < 1e-12 or norm(facing) > 0.5 * len(points):
        return None
    return unit(area)


def slid(curve, closed, offset, surface, size):
    """The whole curve moved by `offset` along the surface."""
    after = [carried(control, walk(control[0], offset, surface, size), surface) for control in curve]
    return rescaled(curve, after, closed)


def bent(curve, closed, index, t, target, surface, rounds=8):
    """The curve with segment `index` pulled so that its line goes through
    `target` at parameter `t`: the two handles of the segment move, in the
    plane of the surface at their control points; the control points stay,
    and at one that is no corner the handle on the other side stays in line
    with the one that moved."""
    count = len(curve)
    n = (index + 1) % count
    t = min(max(t, 0.1), 0.9)
    wa, wb = 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t * t
    out = [list(control) for control in curve]
    normals = surface(curve[index][0])[1], surface(curve[n][0])[1]
    for _ in range(rounds):
        segment = (out[index][0], out[index][2], out[n][1], out[n][0])
        missing = sub(target, surface(bezier(segment, t))[0])
        for k, side, weight, normal in ((index, 2, wa, normals[0]), (n, 1, wb, normals[1])):
            shift = scale(missing, weight / (wa * wa + wb * wb))
            out[k][side] = add(out[k][side], shift if out[k][3] else flat(shift, normal))
    for k, side in ((index, 2), (n, 1)):
        other = 3 - side
        if not out[k][3]:
            length = norm(sub(out[k][other], out[k][0]))
            way = sub(out[k][0], out[k][side])
            if norm(way) > 1e-12:
                out[k][other] = add(out[k][0], scale(unit(way), length))
    return [tuple(control) for control in out]


def handle_moved(curve, closed, index, side, target, surface):
    """The curve with a handle taken to `target` (`side` 1 its left one, 2
    its right one), in the plane of the surface at its control point; at one
    that is no corner the other handle stays in line, as long as it was."""
    out = [list(control) for control in curve]
    point, _, _, corner = curve[index]
    arm = sub(target, point)
    if not corner:
        arm = flat(arm, surface(point)[1])
    if norm(arm) < 1e-12:
        return curve
    out[index][side] = add(point, arm)
    if not corner:
        other = 3 - side
        out[index][other] = sub(point, scale(unit(arm), norm(sub(curve[index][other], point))))
    return [tuple(control) for control in out]


def nearest_on(curve, closed, point, surface, samples=32):
    """Where on the curve the place of its line nearest `point` is: the
    segment, the parameter along it, and the distance."""
    best = (0, 0.5, math.inf)
    for index, (start, end) in enumerate(pairs(curve, closed)):
        segment = (start[0], start[2], end[1], end[0])
        at = surface(segment[0])
        for k in range(samples + 1):
            at = surface(bezier(segment, k / samples), at[1])
            gap = norm(sub(at[0], point))
            if gap < best[2]:
                best = (index, k / samples, gap)
    return best


def added(curve, closed, index, t, surface):
    """The curve with a control point put in segment `index` at `t`, where
    its line is: the two halves of the segment (de Casteljau), the new point
    carried to the surface with its handles."""
    n = (index + 1) % len(curve)
    start, end = curve[index], curve[n]
    a, b, c = (add(p, scale(sub(q, p), t)) for p, q in ((start[0], start[2]), (start[2], end[1]), (end[1], end[0])))
    d, e = add(a, scale(sub(b, a), t)), add(b, scale(sub(c, b), t))
    middle = add(d, scale(sub(e, d), t))
    place = surface(middle)
    offset = sub(place[0], middle)
    out = list(curve)
    out[index] = (start[0], start[1], a, start[3])
    if n == index:
        return curve
    out[n] = (end[0], c, end[2], end[3])
    out.insert(index + 1, (place[0], add(d, offset), add(e, offset), False))
    return out


def pieces(count, closed, indices):
    """What is left of a curve of `count` control points once the points
    `indices` are deleted with their segments: the runs of points left, each
    a list of indices in order, an open curve each. A closed curve opens at
    the first point deleted; a run under two points goes."""
    gone = {index % count for index in indices}
    if not gone:
        return [list(range(count))]
    start = min(gone) if closed else -1
    order = [(start + 1 + step) % count for step in range(count - 1)] if closed else range(count)
    runs, run = [], []
    for index in order:
        if index in gone:
            runs.append(run)
            run = []
        else:
            run.append(index)
    runs.append(run)
    return [run for run in runs if len(run) >= 2]


def cut_runs(count, closed, gone, cuts):
    """What is left of a curve of `count` control points once the points
    `gone` are taken away and the segments `cuts` cut (segment n runs from
    point n to the next): the runs of points left, each a list of indices in
    order, an open curve each. A closed curve opens at the first point gone,
    or else after the first segment cut; a run under two points goes."""
    gone = {index % count for index in gone}
    cuts = {index % count for index in cuts} if closed else {index for index in cuts if 0 <= index < count - 1}
    if not gone and not cuts:
        return [list(range(count))]
    if closed:
        start = min(gone) if gone else min(cuts)
        order = [(start + 1 + step) % count for step in range(count)]
    else:
        order = range(count)
    runs, run = [], []
    for index in order:
        if index in gone:
            runs.append(run)
            run = []
            continue
        run.append(index)
        if index in cuts:
            runs.append(run)
            run = []
    runs.append(run)
    return [run for run in runs if len(run) >= 2]


def split_runs(count, closed, indices):
    """The pieces of a curve of `count` control points split at the points
    `indices` (not the ends of an open curve): each a list of indices in
    order, the point of a split ending one piece and starting the next. A
    closed curve opens at the first; split at one point only, it is one
    piece from that point round to itself."""
    cuts = sorted({index % count for index in indices if closed or 0 < index % count < count - 1})
    if not cuts:
        return [list(range(count))]
    if not closed:
        bounds = [0] + cuts + [count - 1]
        return [list(range(a, b + 1)) for a, b in zip(bounds, bounds[1:])]
    runs = []
    for a, b in zip(cuts, cuts[1:] + [cuts[0] + count]):
        runs.append([n % count for n in range(a, b + 1)])
    return runs


def dissolved(curve, closed, indices, samples=16, rounds=40):
    """The curve without the control points `indices`, its line kept as it
    was, as Blender's Dissolve Vertices (Ctrl X on curves): each run of points
    taken away between two points left becomes one segment, whose two handles
    keep their way and take the lengths that fit the old line best (`fit`).
    A run at an end of an open curve is cut off. None if too few are left."""
    count = len(curve)
    gone = {index % count for index in indices}
    kept = [index for index in range(count) if index not in gone]
    if len(kept) < 2 or not gone:
        return None if len(kept) < 2 else list(curve)
    out = {index: list(curve[index]) for index in kept}
    spans = list(zip(kept, kept[1:]))
    if closed:
        spans.append((kept[-1], kept[0]))
    for a, b in spans:
        if (b - a) % count == 1:
            continue
        run = [a]
        while run[-1] != b:
            run.append((run[-1] + 1) % count)
        line = [curve[a][0]]
        for one, two in zip(run, run[1:]):
            segment = (curve[one][0], curve[one][2], curve[two][1], curve[two][0])
            line.extend(bezier(segment, step / samples) for step in range(1, samples + 1))
        start, end = sub(curve[a][2], curve[a][0]), sub(curve[b][1], curve[b][0])
        start = unit(start) if norm(start) > 1e-12 else unit(sub(line[1], line[0]))
        end = unit(end) if norm(end) > 1e-12 else unit(sub(line[-2], line[-1]))
        parameters = chord_parameters(line)
        for _ in range(rounds):
            segment = handles(line, parameters, start, end)
            parameters = placed_again(line, parameters, segment)
        out[a][2], out[b][1] = segment[1], segment[2]
    return [tuple(out[index]) for index in kept]


def simplified(curve, closed, surface, step, tolerance, farthest, bridge=None, laid=None):
    """A curve of fewer control points along the line of `curve`: the first
    found as the tolerance grows from `tolerance` to `farthest`; None if
    there is none. `laid` as for `fit_on`."""
    if laid is None:
        def laid(curve, closed):
            return lay(curve, closed, surface, step, 0.25 * tolerance, bridge)
    line, torn = laid(curve, closed)
    asked = tolerance
    while not torn and asked <= farthest:
        fewer = [carried(control, surface(control[0]), surface) for control in fit(line, closed, asked)]
        if 2 <= len(fewer) < len(curve) and not laid(fewer, closed)[1]:
            return fewer
        asked *= 1.5
    return None
