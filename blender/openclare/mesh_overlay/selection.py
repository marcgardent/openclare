"""The control points chosen (docs/MESH_OVERLAY.md OUT-05): for each overlay, the points of
its loops that the keys of the Loops tool act on, kept while Blender runs,
not in the file."""

from . import loops

# The points chosen, for each overlay (`key`): {index of the loop: indices of points}.
CHOSEN = {}


def key(owner):
    """The overlay of `owner` worked in, as `CHOSEN` knows it: the numbers of
    its loops and points say nothing in another one. By its name too, so that
    an overlay that takes the index of one removed is not taken for it."""
    return owner.data.as_pointer(), loops.layer_index(owner.data), loops.layer(owner.data).name


def forget(mesh):
    """Nothing chosen in the overlay of `mesh` just made, though one of its
    index and name was removed."""
    CHOSEN.pop((mesh.as_pointer(), loops.layer_index(mesh), loops.layer(mesh).name), None)


def kept(owner):
    """The points chosen of `owner` as they are kept, hidden or not."""
    return {k: set(points) for k, points in CHOSEN.get(key(owner), {}).items()}


loops.NEW_OVERLAY.append(forget)


def chosen(owner):
    """The points chosen of `owner`, those that still are; none while the
    overlay is hidden, whose curves no tool takes (docs/MESH_OVERLAY.md CAL-06):
    they are chosen again once it is shown."""
    if loops.hidden_said(owner.data):
        return {}
    items = loops.layer(owner.data).items
    found = CHOSEN.get(key(owner), {})
    still = {k: {n for n in points if n < len(items[k].controls)} for k, points in found.items() if k < len(items)}
    still = {k: points for k, points in still.items() if points}
    CHOSEN[key(owner)] = still
    return still


def choose(owner, found):
    CHOSEN[key(owner)] = {k: set(points) for k, points in found.items() if points}
    loops.redraw_views()


def is_chosen(owner, k, n):
    return n in CHOSEN.get(key(owner), {}).get(k, ())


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
