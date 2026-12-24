"""The control points chosen (docs/MESH_OVERLAY.md OUT-05): for each mesh, the points of
its loops that the keys of the Loops tool act on, kept while Blender runs,
not in the file."""

from . import loops

# The points chosen, for each mesh: {index of the loop: indices of points}.
CHOSEN = {}


def chosen(owner):
    """The points chosen of `owner`, those that still are; none while the
    overlay is hidden, whose curves no tool takes (docs/MESH_OVERLAY.md CAL-06):
    they are chosen again once it is shown."""
    if loops.hidden_said(owner.data):
        return {}
    items = loops.layer(owner.data).items
    found = CHOSEN.get(owner.data.as_pointer(), {})
    kept = {k: {n for n in points if n < len(items[k].controls)} for k, points in found.items() if k < len(items)}
    kept = {k: points for k, points in kept.items() if points}
    CHOSEN[owner.data.as_pointer()] = kept
    return kept


def choose(owner, found):
    CHOSEN[owner.data.as_pointer()] = {k: set(points) for k, points in found.items() if points}
    loops.redraw_views()


def is_chosen(owner, k, n):
    return n in CHOSEN.get(owner.data.as_pointer(), {}).get(k, ())


def is_pinned(control):
    return bool(control.pin_kind or control.mirror_axis)


def chosen_ids(owner):
    """The ids of the points chosen."""
    items = loops.layer(owner.data).items
    return {items[k].controls[n].id for k, points in chosen(owner).items() for n in points}


def choose_ids(owner, ids):
    """The points of the ids `ids` still there chosen, and no other, the loop
    of the first of them the active one: what a gesture creates becomes the
    selection (docs/MESH_OVERLAY.md)."""
    project = loops.layer(owner.data)
    found = {}
    for k, loop in enumerate(project.items):
        points = {n for n, control in enumerate(loop.controls) if control.id in ids}
        if points:
            found[k] = points
    if found:
        k = project.active if project.active in found else min(found)
        loops.put(project, "active", k)
        loops.put(project, "control", min(found[k]))
    choose(owner, found)


def keep_ids(owner, ids):
    """The points of the ids `ids` still there chosen, wherever they are now:
    the choice kept when the loops they are of were cut."""
    choose(owner, {k: {n for n, control in enumerate(loop.controls) if control.id in ids}
                   for k, loop in enumerate(loops.layer(owner.data).items)})


def filtered(owner, found, kind):
    """The points `found` ({loop: points}) as the filter `kind` takes them
    (docs/MESH_OVERLAY.md OUT-05): as they are (POINTS), each loop touched whole
    (CURVES), or the pinned ones only (PINS)."""
    items = loops.layer(owner.data).items
    if kind == "CURVES":
        return {k: set(range(len(items[k].controls))) for k, points in found.items() if points}
    if kind == "PINS":
        return {k: {n for n in points if is_pinned(items[k].controls[n])} for k, points in found.items()}
    return found


def click_choose(owner, found, mode, now=None):
    """The choice after a click on `found` (kind, loop, point): the point,
    or the whole loop for its line, put alone (SET), added (EXTEND), taken
    away (SUBTRACT), or switched (TOGGLE, Shift)."""
    kind, k, n = found
    now = ({} if mode == "SET" else chosen(owner)) if now is None else now
    project = loops.layer(owner.data)
    loops.put(project, "active", k)
    taken = {n} if kind == "POINT" else set(range(len(project.items[k].controls)))
    points = now.setdefault(k, set())
    if mode == "SUBTRACT" or mode == "TOGGLE" and taken <= points:
        points -= taken
    else:
        points |= taken
        if kind == "POINT":
            loops.put(project, "control", n)
    choose(owner, now)


def one_chosen(owner):
    """The one control point chosen, (loop, index), or None."""
    found = chosen(owner)
    if len(found) != 1:
        return None
    (k, points), = found.items()
    return (k, next(iter(points))) if len(points) == 1 else None
