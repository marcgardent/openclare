"""Curves written into a new overlay of a mesh from elsewhere than its tools:
those another module computed (`write_curves`, or `add_curves` in the
active overlay), or the edges of the mesh of
one source among those it declares (`hooks.convert_sources`, `write`). What
the edges are is the source's business: it gives the curves, as runs of
points, and the attributes they take."""

import bpy

from . import attributes, edit_session, hooks, loops, mirror, rollback


class Source:
    """What a source of curves is: its `key`, its `name` (that of the new
    overlay), what it is (`said`), the attributes of the curves it makes
    (name: value), `lines(owner, angle, **options)`, its curves, the options
    being those `write` is given: (points in the space of the object, closed)
    each."""

    def __init__(self, key, name, said, attributes, lines):
        self.key, self.name, self.said, self.attributes = key, name, said, dict(attributes)
        self.lines = lines


def source(key):
    return next((one for one in hooks.convert_sources() if one.key == key), None)


def write(owner, key, angle=None, **options):
    """Writes the curves of the source `key` of `owner` into a new overlay
    named after it; `options` go to the source, as its own. With a mirror,
    only the curves that reach the side drawn on: the mirror gives the
    others. Returns (the overlay, how many curves); no overlay is made for no
    curve."""
    chosen = source(key)
    lines = reaching(owner, chosen.lines(owner, angle, **options), loops.NO_OVERLAY)
    if not lines:
        return None, 0
    return write_curves(owner, chosen.name, [
        (f"{chosen.name} {k + 1}", points, closed, chosen.attributes) for k, (points, closed) in enumerate(lines)
    ]), len(lines)


def reaching(owner, lines, overlay, points_of=lambda line: line[0]):
    """The `lines` that reach the side of the mirror of `overlay` drawn on
    (`loops.NO_OVERLAY` for one not made yet), the mirror giving the others;
    all of them without a mirror."""
    axis = mirror.axis_of(owner, overlay)
    if axis is None:
        return list(lines)
    side, hair = mirror.drawn_side(owner, overlay), mirror.hair_of(owner)
    return [line for line in lines
            if (points_of(line)[:, axis] * side).max() > hair or abs(points_of(line)[:, axis]).max() <= hair]


def write_curves(owner, name, curves):
    """Writes `curves`, (name, points, closed, {its attributes}) each, into a
    new overlay of the mesh of `owner` named after `name`, the active one,
    and returns it. All of them, or no overlay is made."""
    mesh = owner.data
    active = mesh.oc1_overlays.active
    overlay = loops.add_layer(mesh, name)
    try:
        put_curves(owner, curves)
    except Exception:
        mesh.oc1_overlays.items.remove(len(mesh.oc1_overlays.items) - 1)
        loops.put(mesh.oc1_overlays, "active", active)
        raise
    hooks.overlay_written(owner, overlay)
    loops.redraw_views()
    return overlay


def add_curves(owner, curves):
    """Writes `curves`, as `write_curves` takes them, after those of the
    active overlay of the mesh of `owner`, which it has; a name of None is
    given by the overlay. All of them, or the overlay is left as it was."""
    with rollback.all_or_nothing(owner):
        put_curves(owner, curves)
    loops.redraw_views()


def put_curves(owner, curves):
    """The `curves` of `write_curves` written in the active overlay."""
    mesh = owner.data
    for called, points, closed, values in curves:
        marks = tuple(bool(values.get(one.name, False)) for one in attributes.marks())
        loop = loops.add(mesh, points, closed, marks, name=called)
        for attribute, value in values.items():
            if hasattr(loop, attribute):
                loops.put(loop, attribute, value)
        # Its control points, to be edited as a curve drawn; its line stays
        # on the edges.
        edit_session.give_points(bpy.context, owner, len(loops.layer(mesh).items) - 1)
