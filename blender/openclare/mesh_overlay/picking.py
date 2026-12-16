"""What a press takes on the curves of a mesh (`pick`), and where the
handles of a curve end on the surface (`handle_ends`)."""

import numpy

from ..base import mesh_surface, pixels
from . import loops


def handle_ends(context, owner, loop):
    """Where the two handles of each control point of `loop` end on the
    surface: walked from the point along the surface, so that they are drawn
    and taken on the model (docs/SURFACE_BEZIER.md)."""
    paper = mesh_surface.paper_of(context, owner)
    return [tuple(paper.exp(tuple(control.co), tuple(h - p for h, p in zip(getattr(control, side), control.co)))
                  for side in ("left", "right")) for control in loop.controls]


def pick(context, owner, mouse, what):
    """What a press at `mouse` takes, (kind, loop, control point), kind one
    of POINT, LEFT, RIGHT and LINE, those of `what`: the nearest of the first
    kind that has one near and not hidden. The handles are those of the loop
    edited last. None if there is none. The places are put on the screen all
    at once: the mouse is followed over many loops without a lag."""
    tree = mesh_surface.surface_tree(context, owner)
    items = owner.data.openclare_loops.items
    active = owner.data.openclare_loops.active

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
            controls = numpy.empty(3 * len(loop.controls), numpy.float32)
            loop.controls.foreach_get("co", controls)
            found += [("POINT", k, n) for n in range(len(loop.controls))]
            points.append(controls.reshape(-1, 3))
        found = nearest(found, numpy.concatenate(points) if points else [])
        if found is not None:
            return found
    if "HANDLE" in what and 0 <= active < len(items) and loops.visible(items[active]):
        closed, count = items[active].closed, len(items[active].controls)
        ends = handle_ends(context, owner, items[active])
        candidates = [((kind, active, n), ends[n][side]) for n in range(count)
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
