"""What a press takes on the curves of a mesh (`pick`, `take`), where the handles
of a curve end on the surface (`handle_ends`), and the way to each end
along it (`handle_lines`)."""

import math

import numpy

from ..base import mesh_surface, pixels
from . import edit_session, loops, selection


def handle_ends(context, owner, loop, points):
    """Where the two handles of the control points `points` (indices) of
    `loop` end on the surface: walked from the point along the surface, so
    that they are drawn and taken on the model (docs/SURFACE_BEZIER.md).
    {index: (left, right)}."""
    if not points:
        return {}
    paper = mesh_surface.paper_of(context, owner)
    ends = {}
    for n in points:
        control = loop.controls[n]
        ends[n] = tuple(paper.exp(tuple(control.co), tuple(h - p for h, p in zip(getattr(control, side), control.co)))
                        for side in ("left", "right"))
    return ends


# How finely the line of a handle is laid on the surface, in steps of the
# object (`mesh_surface.step_of`).
HANDLE_STEP = 0.25
# The lines of the handles drawn, each for the shape, the point and the end
# it was laid for: laid again only when one of them changes.
HANDLE_LINES = {}
HANDLE_KEPT = 4000


def handle_lines(context, owner, loop, ends):
    """The line of each handle in `ends` (`handle_ends`) of `loop` on the
    surface, from its control point to its end: the straight way there on the
    surface, a geodesic, as the end is reached by a straight walk. {index:
    [left, right]}, each a list of points, None where there is no end."""
    lines, lay = {}, None
    if len(HANDLE_LINES) > HANDLE_KEPT:
        HANDLE_LINES.clear()
    for n, pair in ends.items():
        point = tuple(loop.controls[n].co)
        sides = []
        for end in pair:
            if end is None or math.dist(end, point) <= 1e-12:
                sides.append(None)
                continue
            key = (owner.name, mesh_surface.SURFACE["key"], point, tuple(end))
            line = HANDLE_LINES.get(key)
            if line is None:
                lay = lay or mesh_surface.laying(context, owner, HANDLE_STEP * mesh_surface.step_of(owner))
                line, torn = lay([(point, point, point, True), (tuple(end), tuple(end), tuple(end), True)], False)
                line = HANDLE_LINES[key] = line if not torn and len(line) >= 2 else [point, tuple(end)]
            sides.append(line)
        lines[n] = sides
    return lines


def points_shown(loop):
    """The places of the control points of `loop`, an array of n by 3; of an
    open loop that has none yet (one an older version converted, a stroke kept
    as drawn), its two ends, which `take` makes its first and last ones."""
    if not len(loop.controls) and not loop.closed and len(loop.points) >= 2:
        return loops.points_of(loop)[[0, -1]]
    places = numpy.empty(3 * len(loop.controls), numpy.float32)
    loop.controls.foreach_get("co", places)
    return places.reshape(-1, 3)


def take(context, owner, mouse, what):
    """What a press at `mouse` takes, as `pick` finds it, to be edited: a
    loop with no control points yet is given its own, its line left as it is
    (`edit_session.give_points`), and its end taken is the first or the last
    of them. A loop no curve holds is taken by its line alone."""
    found = pick(context, owner, mouse, what)
    if found is None:
        return None
    kind, k, n = found
    loop = loops.layer(owner.data).items[k]
    if len(loop.controls):
        return found
    if not edit_session.give_points(context, owner, k):
        return ("LINE", k, -1) if "LINE" in what else None
    return (kind, k, len(loop.controls) - 1 if n > 0 else n)


def pick(context, owner, mouse, what):
    """What a press at `mouse` takes, (kind, loop, control point), kind one
    of POINT, LEFT, RIGHT and LINE, those of `what`: the nearest of the first
    kind that has one near and not hidden. The points of a loop that has none
    yet are its ends (`points_shown`). The handles are those of the points
    chosen. None if there is none. The places are put on the screen all
    at once: the mouse is followed over many loops without a lag."""
    if loops.hidden_said(owner.data):
        return None  # no tool takes the curves of a hidden overlay (CAL-06)
    tree = mesh_surface.surface_tree(context, owner)
    items = loops.layer(owner.data).items

    def nearest(found, points):
        if not len(found):
            return None
        at = pixels.screen_of(context, owner, points)
        gap = numpy.hypot(at[:, 0] - mouse[0], at[:, 1] - mouse[1])
        near = numpy.flatnonzero(gap <= pixels.PICK)
        for index in near[numpy.argsort(gap[near], kind="stable")]:
            if pixels.seen(context, owner, tree, tuple(map(float, points[index]))):
                return found[index]
        return None

    if "POINT" in what:
        found, points = [], []
        for k, loop in enumerate(items):
            if not loops.visible(loop):
                continue
            points.append(points_shown(loop))
            found += [("POINT", k, n) for n in range(len(points[-1]))]
        found = nearest(found, numpy.concatenate(points) if points else [])
        if found is not None:
            return found
    if "HANDLE" in what:
        candidates = []
        for k, points in selection.chosen(owner).items():
            if not loops.visible(items[k]):
                continue
            closed, count = items[k].closed, len(items[k].controls)
            ends = handle_ends(context, owner, items[k], sorted(points))
            candidates += [((kind, k, n), ends[n][side]) for n in ends
                           for side, kind in ((0, "LEFT"), (1, "RIGHT"))
                           if ends[n][side] is not None and (closed or (n, kind) not in ((0, "LEFT"), (count - 1, "RIGHT")))]
        found = nearest([one for one, _ in candidates], numpy.array([end for _, end in candidates]))
        if found is not None:
            return found
    if "LINE" in what:
        # The line between its points too, at quarters: a straight one has few.
        found, lines = [], []
        quarters = numpy.array((0.0, 0.25, 0.5, 0.75))[None, :, None]
        for k, loop in enumerate(items):
            if not loops.visible(loop):
                continue
            points = loops.points_of(loop).astype(numpy.float64)
            starts = points if loop.closed else points[:-1]
            ends = numpy.roll(points, -1, axis=0) if loop.closed else points[1:]
            between = (starts[:, None, :] + quarters * (ends - starts)[:, None, :]).reshape(-1, 3)
            found += [("LINE", k, -1)] * len(between)
            lines.append(between)
        return nearest(found, numpy.concatenate(lines) if lines else [])
    return None
