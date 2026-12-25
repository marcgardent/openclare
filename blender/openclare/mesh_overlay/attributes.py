"""The attributes of the curves of an overlay, as a CurvesGeometry has
attributes: booleans each curve carries, which the overlay keeps but knows
none of by name. What reads them declares them (`declare`), before the
add-on registers its classes: `bridge` declares those of the remesh. With
none declared, a curve has none.

An attribute is one of three kinds:

- a mark (`mark`): set before a curve is drawn, in the header of the tools
  that draw, and on the curves chosen by the menu of the marks (Ctrl E);
  the curve is drawn in the colour of its marks. The marks, in their order
  of declaration, are the tuple `marks` of `loops.add`;
- listed (`listed`): a checkbox before the name of the curve in the list;
  off, the name is dimmed and says `off_said`, and the curve is drawn grey;
- else a setting, under the list with the curve chosen: a checkbox, or
  with `states`, two buttons side by side, the first for on.

Each is stored as the ID property of its name in the curve: declared again
under the same name, it reads what a file kept.
"""

from dataclasses import dataclass

import bpy


@dataclass(frozen=True)
class Attribute:
    name: str
    label: str
    description: str
    default: bool = False
    mark: bool = False
    # A mark: Blender's icon of it, the colour of a curve it is on, the word
    # its item of the menu of the marks goes by.
    icon: str = "NONE"
    colour: tuple = (1.0, 1.0, 1.0, 1.0)
    listed: bool = False
    # Listed: what the list says of a curve it is off on.
    off_said: str = ""
    # A setting drawn as two buttons: the words of on and of off.
    states: tuple = ()


# The attributes declared, by name, in their order of declaration.
DECLARED = {}
# The names of the attributes put in each class (`annotate`), to take them
# out again.
ANNOTATED = {}


def declare(*attributes):
    for attribute in attributes:
        DECLARED[attribute.name] = attribute


def clear():
    DECLARED.clear()


def marks():
    return [one for one in DECLARED.values() if one.mark]


def listed():
    return [one for one in DECLARED.values() if one.listed]


def settings():
    return [one for one in DECLARED.values() if not one.mark and not one.listed]


def names():
    return list(DECLARED)


def annotate(cls, update=None, marks_only=False):
    """The attributes declared (the marks alone with `marks_only`) made
    properties of `cls`, before it is registered; those declared before taken
    out."""
    annotations = cls.__dict__.get("__annotations__")
    if annotations is None:
        annotations = cls.__annotations__ = {}
    for name in ANNOTATED.pop(cls, ()):
        annotations.pop(name, None)
    chosen = marks() if marks_only else list(DECLARED.values())
    for one in chosen:
        kept = {"update": update} if update is not None else {}
        annotations[one.name] = bpy.props.BoolProperty(
            options=set(), name=one.label, description=one.description, default=one.default, **kept)
    ANNOTATED[cls] = [one.name for one in chosen]


def value(struct, attribute):
    """The value of `attribute` in `struct`: a curve, the settings of a tool,
    or a dictionary; its default where it is not."""
    if isinstance(struct, dict) or hasattr(struct, "to_dict"):
        return bool(struct.get(attribute.name, attribute.default))
    return bool(getattr(struct, attribute.name, attribute.default))


def marks_of(struct):
    """The marks of a curve (or of the settings of a tool), in their order
    of declaration."""
    return tuple(value(struct, one) for one in marks())


def colour(marked, plain):
    """The colour of a curve with the marks `marked` (as `marks_of` gives
    them): that of the last of its marks that is on, in the order of
    declaration; `plain` if none is."""
    found = plain
    for one, on in zip(marks(), marked):
        if on:
            found = one.colour
    return found


def in_use(curve):
    """Whether every listed attribute of `curve` is on."""
    return all(value(curve, one) for one in listed())


def off_said(curve):
    """What the list says of `curve` for its listed attributes that are off;
    empty if none is."""
    return ", ".join(one.off_said for one in listed() if not value(curve, one))


def draw_setting(layout, struct, attribute):
    """The setting `attribute` of `struct`: a checkbox, or its two states
    side by side."""
    if not attribute.states:
        layout.prop(struct, attribute.name)
        return
    row = layout.row(heading=attribute.label, align=True)
    on, off = attribute.states
    row.prop(struct, attribute.name, text=on, toggle=True)
    row.prop(struct, attribute.name, text=off, toggle=True, invert_checkbox=True)


def draw_marks(layout, struct, heading=None):
    """A checkbox for each mark of `struct`, with its icon."""
    column = layout.column(heading=heading) if heading else layout
    for one in marks():
        column.prop(struct, one.name, icon=one.icon)
