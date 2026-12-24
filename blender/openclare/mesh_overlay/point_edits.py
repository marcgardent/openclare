"""What the keys of the Loops tool do to the control points chosen and to
their loops: delete, dissolve and split them, delete a loop, put a point
alone (docs/MESH_OVERLAY.md). Nothing here needs a window."""

from ..base import bezier
from . import edit_session, loops, pin_cycles, pins, selection, tool_state


def delete_loops(owner, indices):
    project = loops.layer(owner.data)
    for index in sorted(indices, reverse=True):
        pin_cycles.forget_loop(project, index)
        project.items.remove(index)
        if project.active > index or project.active >= len(project.items):
            loops.put(project, "active", project.active - 1)


def take_away(context, action):
    """The control points chosen taken away from their loops by
    `action(context, owner, k, points, session)`, which says whether loop `k`
    stays; a loop left with fewer than two, or all chosen, goes.
    {"FINISHED"} or {"CANCELLED"}."""
    owner = tool_state.target(context)
    if owner is None:
        return {"CANCELLED"}
    found = selection.chosen(owner)
    if not found:
        return {"CANCELLED"}
    found = {k: points for k, points in edit_session.settled_sides(context, owner, found).items() if points}
    gone = []
    for k, points in found.items():
        session = edit_session.Session(context, owner, k)
        if not session.curve or not action(context, owner, k, points, session):
            gone.append(k)
    if gone:
        delete_loops(owner, gone)
    loops.put(loops.layer(owner.data), "control", -1)
    selection.choose(owner, {})
    return {"FINISHED"}


def dissolve_points(context, owner, k, points, session):
    """Loop `k` without its control points `points`, its line kept
    (`bezier.dissolved`): whether it stays."""
    curve = bezier.dissolved(session.curve, session.closed, points)
    return bool(curve) and len(curve) >= 2 and session.take(curve)


def rebuilt(context, owner, k, session, runs, origin=None, whole=False):
    """Loop `k` made the pieces `runs` of its curve, lists of indices of
    its control points in order, each an open loop: the first stays loop
    `k`, the others are new loops after the last, with its settings. A point
    keeps its id and pins in the first piece it is in; one also in a later
    piece (where a loop is split) is a new point there. `origin`, if given,
    says which control point of the loop each point of the curve was (an
    index, or None for one put in since); by default, the same index.
    `whole` as for `Session.take`.
    Whether loop `k` stays."""
    curve = session.curve
    origin = list(range(len(curve))) if origin is None else origin
    project = loops.layer(owner.data)
    claimed = {origin[n] for n in runs[0] if origin[n] is not None}
    for run in runs[1:]:
        piece = [curve[n] for n in run]
        # Adding to the collection moves its items: each looked up again.
        loops.add(owner.data, [control[0] for control in piece], False, loops.marks_of(project.items[k]))
        index = len(project.items) - 1
        new, old = project.items[index], project.items[k]
        for name in loops.handed_on():
            loops.put(new, name, getattr(old, name))
        with edit_session.quiet():
            if not edit_session.Session(context, owner, index).take(piece, whole=whole):
                project.items.remove(index)
                continue
        made, old = project.items[index], project.items[k]
        for n, control in zip(run, made.controls):
            was = origin[n]
            if was is None or was in claimed:
                continue
            claimed.add(was)
            for name in loops.KEPT:
                setattr(control, name, getattr(old.controls[was], name))
            # The id and its pin are the new loop's now: not gone from `k`.
            old.controls[was].id = 0
            pin_cycles.unpin(old.controls[was])
    session.closed = False
    first, seen = runs[0], set()
    kept = []
    for n in first:
        kept.append(None if n in seen else origin[n])
        seen.add(n)
    return session.take([curve[n] for n in first], kept=kept, whole=whole)


def delete_points(context, owner, k, points, session):
    """Loop `k` without its control points `points` and the segments on
    either side of them (docs/MESH_OVERLAY.md SUP-01 to SUP-04): an open loop cut in pieces, a
    closed one opened; a piece under two points goes, each point left
    keeping its pins (`rebuilt`). Whether loop `k` stays."""
    runs = bezier.pieces(len(session.curve), session.closed, points)
    return bool(runs) and rebuilt(context, owner, k, session, runs)


def split_points(context, owner, k, points, session):
    """Loop `k` split at its control points `points` (docs/MESH_OVERLAY.md SUP-08 to SUP-11):
    the pinned ones unpinned, the loop cut at the others that are not ends,
    the point in both pieces; a closed loop opened there. Nothing moves.
    (unpinned, cuts made)."""
    controls = loops.layer(owner.data).items[k].controls
    pinned = {n for n in points if controls[n].pin_kind or controls[n].mirror_axis}
    unpinned = pins.unpin_chosen(owner, {k: pinned}) if pinned else 0
    count, closed = len(session.curve), session.closed
    cuts = {n for n in points - pinned if closed or 0 < n < count - 1}
    if not cuts:
        return unpinned, 0
    session = edit_session.Session(context, owner, k)
    if not rebuilt(context, owner, k, session, bezier.split_runs(count, closed, cuts)):
        return unpinned, 0
    return unpinned, len(cuts)


def split_said(unpinned, cuts):
    """The words of a split, or None for nothing done."""
    said = []
    if unpinned:
        said.append(f"unpinned {unpinned} point{'s' if unpinned != 1 else ''}")
    if cuts:
        said.append(f"split at {cuts} point{'s' if cuts != 1 else ''}")
    return "; ".join(said).capitalize() if said else None


def split_chosen(context, owner, found):
    """`split_points` on each loop of `found` ({loop: points}): the words of
    what was done, or None. The points split are chosen, both of each cut."""
    project = loops.layer(owner.data)
    items = project.items
    loops.give_ids(project)
    found = edit_session.settled_sides(context, owner, found)
    split = {items[k].controls[n].id for k, points in found.items() for n in points}
    first_new = project.next_id
    unpinned = cuts = 0
    for k, points in sorted(found.items()):
        session = edit_session.Session(context, owner, k)
        if not session.curve:
            continue
        one, two = split_points(context, owner, k, set(points), session)
        unpinned, cuts = unpinned + one, cuts + two
    said = split_said(unpinned, cuts)
    if said is not None:
        selection.choose_ids(owner, split | set(range(first_new, loops.layer(owner.data).next_id)))
    loops.redraw_views()
    return said


def lone_point(owner, place):
    """A new loop of one point at `place`: its index; raises Refused in a
    hidden overlay."""
    pins.refuse_hidden(owner)
    place = tuple(place)
    loop = loops.add(owner.data, [place], False, (False, False))
    control = loop.controls.add()
    control.co = control.left = control.right = place
    loops.give_ids(loops.layer(owner.data), (loop,))
    return len(loops.layer(owner.data).items) - 1
