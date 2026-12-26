"""Curves written into a new overlay of a mesh from elsewhere than its tools:
those another module computed or made of edges (`write_curves`, or
`add_curves` in the active overlay), given as runs of points with the
attributes they take."""

import bpy

from . import attributes, edit_session, hooks, loops, mirror, rollback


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
