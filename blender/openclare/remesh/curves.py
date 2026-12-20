"""What the remesh reads of the curves drawn on a mesh, which it does not
own: the lines its quads are to have edges along. The curves are another
module of the add-on, which the remesh knows nothing of; `bridge` tells it
how to read them (`install`). With nothing installed, a mesh has no curve:
the remesh runs, and nothing is drawn along them.

The curves of an object are those of the Mesh Overlays its settings follow
(`OpenclareSettings.followed`), among those the mesh has, one overlay after
the other.

A curve, as the functions below give it, is a record with `points`,
`closed`, `use` (the remesh follows it), `mirror` (three booleans), and
the marks `sharp`, `seam`, `locked`.
"""

import numpy


def no_curves(_owner, _axis):
    return [], []


def no_names(_owner, _axis):
    return []


def none(*_args):
    return None


def no_items(_owner):
    return []


def no_points(_curve):
    return numpy.zeros((0, 3), numpy.float32)


def no_lines(_curve, _axis):
    return []


def false(*_args):
    return False


def plain_marks(_curve):
    return (False, False)


def white(_curve):
    return (1.0, 1.0, 1.0, 1.0)


HOOKS = {
    # The curves of the object `owner` as the engine takes them, with their
    # marks, the mirror across `axis` (0, 1, 2 or None) added: (curves,
    # marks).
    "loops_of": no_curves,
    # The name of each curve of `loops_of`, in the same order.
    "names_of": no_names,
    # The object whose curves are drawn, in `context`; None if none.
    "owner_shown": none,
    # The views drawn again.
    "redraw_views": none,
    # The curves of `owner`, in their order.
    "items": no_items,
    # The points of a curve, an array of n by 3.
    "points_of": no_points,
    # Whether the remesh follows a curve.
    "sent": false,
    # The lines a curve is drawn as across `axis`: (points, _, closed, _).
    "lines_of": no_lines,
    # Whether a curve is drawn.
    "visible": false,
    # The marks (sharp, seam) of a curve.
    "marks_of": plain_marks,
    # The colour a curve is drawn in, as four floats.
    "colour_of": white,
    # Whether a tool of the curves is the active tool.
    "tool_active": false,
    # The name and the axis (0, 1, 2 or None) of the mirror of each overlay
    # whose curves the remesh of an object follows.
    "mirrors_of": no_items,
    # The names of the overlays the remesh of an object follows.
    "followed": no_items,
    # Has the remesh of an object follow an overlay by its name, or no
    # longer: (owner, name, on).
    "follow": none,
    # Makes the edges of an object of a kind ("HARD", "SHARP", "SEAMS") the
    # curves of a new overlay, followed: (owner, kind, angle); how many.
    "convert": lambda *_args: 0,
    # Where the overlays of the mesh of an object are listed, for the
    # setting that names the one followed: (data, name of its collection);
    # None if the mesh has none.
    "overlays_of": none,
}
DEFAULTS = dict(HOOKS)


def install(**hooks):
    """Puts in the hooks given, by the names of `HOOKS`."""
    unknown = set(hooks) - set(HOOKS)
    if unknown:
        raise KeyError(f"no hook named {', '.join(sorted(unknown))}")
    HOOKS.update(hooks)


def reset():
    HOOKS.clear()
    HOOKS.update(DEFAULTS)


def loops_of(owner, axis):
    return HOOKS["loops_of"](owner, axis)


def names_of(owner, axis):
    return HOOKS["names_of"](owner, axis)


def owner_shown(context):
    return HOOKS["owner_shown"](context)


def redraw_views():
    HOOKS["redraw_views"]()


def items(owner):
    return HOOKS["items"](owner)


def points_of(curve):
    return HOOKS["points_of"](curve)


def sent(curve):
    return HOOKS["sent"](curve)


def lines_of(curve, axis):
    return HOOKS["lines_of"](curve, axis)


def visible(curve):
    return HOOKS["visible"](curve)


def marks_of(curve):
    return HOOKS["marks_of"](curve)


def colour_of(curve):
    return HOOKS["colour_of"](curve)


def tool_active(context):
    return HOOKS["tool_active"](context)


def mirrors_of(owner):
    return HOOKS["mirrors_of"](owner)


def followed(owner):
    return HOOKS["followed"](owner)


def follow(owner, name, on):
    return HOOKS["follow"](owner, name, on)


def convert(owner, kind, angle=None, without=()):
    return HOOKS["convert"](owner, kind, angle, without)


def overlays_of(owner):
    return HOOKS["overlays_of"](owner)
