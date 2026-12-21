"""Pull to Hard Edges: a brush that pulls the part of a curve under it
onto the hard edges of the mesh (`edge_snap.feature_edges`, or those the
remesh finds on the forms), a share of the way at each dab, as a brush of
Sculpt Mode does.

The curve is read as a line of samples, a few per radius of the brush. Each
sample within the brush goes toward the point of the hard edges nearest to
it, by the strength of the brush times a falloff that is 1 at the centre and
0 at the rim; a sample that comes within `land` of that point is put on it.
The segments that moved are fitted again as one run (`fit.fit`), which turns
where the line turns: where the samples went onto two edges that meet, the
run gets a corner there. The control points outside the brush keep their
place, their id and the handle on their outer side; a pinned control point
(`held`) keeps its place too and cuts the run in two. Nothing here knows
Blender: points are tuples, edges pairs of indices into an array of
positions, all in the space of the object.
"""

import math

import numpy

from .bezier import carried
from .fit import add, bezier, fit, norm, scale, sub, unit

# The samples of the line, as many per radius of the brush.
SAMPLES_PER_RADIUS = 10
# The samples of one segment, at least and at most.
FEWEST, MOST = 4, 400


def falloff(distances, radius):
    """The weight of points at `distances` from the centre of a brush of
    `radius`: 1 at the centre, 0 at the rim and beyond, smooth at both."""
    x = numpy.clip(numpy.asarray(distances, float) / radius, 0.0, 1.0)
    return (1.0 - x * x) ** 2


def nearest_on_edges(points, starts, ends):
    """For each of `points` (n, 3), the point of the segments from `starts`
    to `ends` (m, 3) nearest to it, and how far it is: ((n, 3), (n,))."""
    points = numpy.asarray(points, float).reshape(-1, 3)
    if not len(starts):
        return numpy.zeros_like(points), numpy.full(len(points), numpy.inf)
    along = ends - starts
    size = numpy.maximum((along * along).sum(axis=1), 1e-30)
    found = numpy.empty_like(points)
    gaps = numpy.empty(len(points))
    # By slices of points, so that a sculpt's many edges take little memory.
    step = max(1, 2_000_000 // max(1, len(starts)))
    for begin in range(0, len(points), step):
        chunk = points[begin:begin + step]
        t = numpy.clip(numpy.einsum("pmk,mk->pm", chunk[:, None, :] - starts[None], along) / size, 0.0, 1.0)
        on = starts[None] + t[..., None] * along[None]
        gap = numpy.linalg.norm(chunk[:, None, :] - on, axis=2)
        best = gap.argmin(axis=1)
        rows = numpy.arange(len(chunk))
        found[begin:begin + step] = on[rows, best]
        gaps[begin:begin + step] = gap[rows, best]
    return found, gaps


def edges_near(positions, pairs, centre, reach):
    """The edges (pairs of indices into `positions`) that pass within
    `reach` of `centre`: their starts and ends, (m, 3) each."""
    positions = numpy.asarray(positions, float).reshape(-1, 3)
    pairs = numpy.asarray(pairs, numpy.int64).reshape(-1, 2)
    if not len(pairs):
        empty = numpy.zeros((0, 3))
        return empty, empty
    starts, ends = positions[pairs[:, 0]], positions[pairs[:, 1]]
    along = ends - starts
    size = numpy.maximum((along * along).sum(axis=1), 1e-30)
    t = numpy.clip(((numpy.asarray(centre, float) - starts) * along).sum(axis=1) / size, 0.0, 1.0)
    gaps = numpy.linalg.norm(starts + t[:, None] * along - numpy.asarray(centre, float), axis=1)
    near = gaps <= reach
    return starts[near], ends[near]


def segment_of(curve, k):
    """The four points of segment `k` of `curve`."""
    a, b = curve[k], curve[(k + 1) % len(curve)]
    return (a[0], a[2], b[1], b[0])


def sampled(segment, step):
    """Points along `segment`, from its start to its end, about `step` apart."""
    p0, p1, p2, p3 = segment
    length = norm(sub(p1, p0)) + norm(sub(p2, p1)) + norm(sub(p3, p2))
    count = min(MOST, max(FEWEST, math.ceil(length / step)))
    return numpy.array([bezier(segment, k / count) for k in range(count + 1)])


def pulled(curve, closed, held, positions, pairs, centre, radius, strength, tolerance, land=None, surface=None):
    """The curve after one dab of the brush at `centre` (radius `radius`,
    `strength` from 0 to 1): (curve, kept), kept giving for each control
    point the index in `curve` of the one it is, or None for a new one; None
    if nothing moved. `held` says which control points stay where they are
    (pinned); `positions` and `pairs` are the hard edges; `tolerance` that of
    the fit; `surface`, if given, carries new control points onto the
    surface (`bezier.carried`)."""
    count = len(curve)
    if count < 2:
        return None
    centre = numpy.asarray(centre, float)
    land = 0.05 * radius if land is None else land
    starts, ends = edges_near(positions, pairs, centre, 2.0 * radius)
    if not len(starts):
        return None
    held = [bool(h) for h in held] + [False] * (count - len(held))
    segments = count if closed else count - 1
    step = radius / SAMPLES_PER_RADIUS
    lines, weights = [], []
    for k in range(segments):
        line = sampled(segment_of(curve, k), step)
        weight = strength * falloff(numpy.linalg.norm(line - centre, axis=1), radius)
        # A pinned point does not move: its end of the segment stays.
        if held[k]:
            weight[0] = 0.0
        if held[(k + 1) % count]:
            weight[-1] = 0.0
        lines.append(line)
        weights.append(weight)
    touched = [bool((w > 0.0).any()) for w in weights]
    if not any(touched):
        return None
    # The moves: each sample within the brush toward the hard edge nearest
    # to it, if one is within the brush's radius of it.
    moved_any = False
    for k in range(segments):
        if not touched[k]:
            continue
        line, weight = lines[k], weights[k]
        inside = numpy.flatnonzero(weight > 0.0)
        targets, gaps = nearest_on_edges(line[inside], starts, ends)
        reach = gaps <= radius
        inside, targets, gaps = inside[reach], targets[reach], gaps[reach]
        if not len(inside):
            touched[k] = False
            continue
        new = line[inside] + weight[inside, None] * (targets - line[inside])
        landed = numpy.linalg.norm(new - targets, axis=1) <= land
        new[landed] = targets[landed]
        if numpy.abs(new - line[inside]).max() > 1e-12:
            moved_any = True
        line[inside] = new
    if not moved_any:
        return None
    # The control points the fit makes again: those not pinned whose every
    # segment moved. The others stay, and bound the runs fitted again.
    remade = [not held[i] and all(touched[s] for s in segments_at(i, count, closed)) for i in range(count)]
    if closed and all(remade):
        points = numpy.concatenate([line[:-1] for line in lines])
        whole = carried_all(fit([tuple(map(float, p)) for p in points], True, tolerance), surface)
        return (whole, [None] * len(whole)) if len(whole) >= 2 else None
    return spliced(curve, closed, lines, touched, remade, tolerance, surface)


def segments_at(i, count, closed):
    """The segments that meet at control point `i`: one at an open end."""
    before = (i - 1) % count if closed or i > 0 else None
    after = i if closed or i < count - 1 else None
    return [s for s in (before, after) if s is not None]


def carried_all(controls, surface):
    if surface is None:
        return list(controls)
    return [carried(control, surface(control[0]), surface) for control in controls]


def spliced(curve, closed, lines, touched, remade, tolerance, surface):
    """The curve with each run of moved segments fitted again between the
    control points that stay: (curve, kept)."""
    count = len(curve)
    segments = len(lines)
    kept_points = {i: list(curve[i]) for i in range(count) if not remade[i]}
    ends = {}  # an open end made again: its new control point
    after = {i: [] for i in range(count)}
    # The runs, walked from a control point that stays (a closed curve has
    # one, or it was fitted whole).
    first = 0 if not closed else next(i for i in range(count) if not remade[i])
    k = 0
    order = [(first + j) % count for j in range(segments)]
    while k < len(order):
        s = order[k]
        if not touched[s]:
            k += 1
            continue
        run = [s]
        while k + len(run) < len(order) and touched[order[k + len(run)]] and remade[(run[-1] + 1) % count]:
            run.append(order[k + len(run)])
        k += len(run)
        start, end = run[0], (run[-1] + 1) % count
        points = numpy.concatenate([lines[one][:-1] for one in run] + [lines[run[-1]][-1:]])
        # A control point that stays is where the run starts or ends.
        if start in kept_points:
            points[0] = kept_points[start][0]
        if end in kept_points:
            points[-1] = kept_points[end][0]
        fitted = carried_all(fit([tuple(map(float, p)) for p in points], False, tolerance), surface)
        if len(fitted) < 2:
            return None
        if start in kept_points:
            control = kept_points[start]
            control[2] = smooth_side(control, fitted[0][2], 1)
        else:
            ends[start] = fitted[0]
        if end in kept_points:
            control = kept_points[end]
            control[1] = smooth_side(control, fitted[-1][1], 2)
        else:
            ends[end] = fitted[-1]
        after[start] = [tuple(control) for control in fitted[1:-1]]
    out, kept = [], []
    for i in range(count):
        if i in kept_points:
            out.append(tuple(kept_points[i]))
            kept.append(i)
        elif i in ends:
            out.append(tuple(ends[i]))
            kept.append(None)
        else:
            continue
        out.extend(after[i])
        kept.extend([None] * len(after[i]))
    return out, kept


def smooth_side(control, handle, other):
    """The handle of `control` on the side of a run fitted again: the one
    the fit gives, in line with the handle on the other side (`other`, 1 left
    or 2 right) unless the point is a corner."""
    point, corner = control[0], control[3]
    arm = sub(handle, point)
    if corner or norm(arm) < 1e-12:
        return handle
    away = sub(control[other], point)
    if norm(away) < 1e-12:
        return handle
    return add(point, scale(unit(away), -norm(arm)))
