"""What another module of the add-on may plug into the curves, which know
nothing of it: told by `bridge`, which alone knows both. With nothing put
in, the curves stand alone: no object is the result of another, no mirror,
nothing drawn but the curves, the panel of the curves on its own.

- `source_of(obj)`: the object `obj` was made from, whose curves it shows;
  None for none.
- `mirror_axis(owner)`: the axis (0, 1, 2) of the plane the curves of
  `owner` are mirrored across, or None; `set_mirror_axis(owner, axis)` sets
  it (None for none).
- `drawn_on_curves`: functions called after the curves are drawn on the
  object worked on, with (owner, places, eye, backwards, perspective, lift,
  shader) as `overlay.draw_loops` has them.
- `curve_said(owner, loop, index)`: what a row of the list of the curves
  says of its curve after its name: (alarm, text), the alarm an icon of
  error, the text None for nothing.
- `list_header(layout, owner)`: what the panel of the curves shows above its
  list.
- `panel_parent`: the panel the panel of the curves is drawn in, by its
  bl_idname; None for a panel of its own.
"""


def no_source(_obj):
    return None


def no_mirror(_owner):
    return None


def mirror_not_set(_owner, _axis):
    raise RuntimeError("the curves have no mirror to set")


def nothing(*_args):
    return None


def nothing_said(*_args):
    return (False, None)


HOOKS = {
    "source_of": no_source,
    "mirror_axis": no_mirror,
    "set_mirror_axis": mirror_not_set,
    "drawn_on_curves": [],
    "curve_said": nothing_said,
    "list_header": nothing,
    "panel_parent": None,
}
DEFAULTS = dict(HOOKS, drawn_on_curves=[])


def install(**hooks):
    """Puts in the hooks given, by the names of `HOOKS`; before the classes
    of the curves are registered, for `panel_parent`."""
    unknown = set(hooks) - set(HOOKS)
    if unknown:
        raise KeyError(f"no hook named {', '.join(sorted(unknown))}")
    HOOKS.update(hooks)


def reset():
    HOOKS.clear()
    HOOKS.update(DEFAULTS, drawn_on_curves=[])


def source_of(obj):
    return HOOKS["source_of"](obj)


def mirror_axis(owner):
    return HOOKS["mirror_axis"](owner)


def has_mirror():
    """Whether the mirror can be set: someone told how."""
    return HOOKS["set_mirror_axis"] is not mirror_not_set


def set_mirror_axis(owner, axis):
    HOOKS["set_mirror_axis"](owner, axis)


def drawn_on_curves():
    return list(HOOKS["drawn_on_curves"])


def curve_said(owner, loop, index):
    return HOOKS["curve_said"](owner, loop, index)


def list_header(layout, owner):
    HOOKS["list_header"](layout, owner)


def panel_parent():
    return HOOKS["panel_parent"]
