"""What another module of the add-on may plug into the curves, which know
nothing of it: told by `bridge`, which alone knows both. With nothing put
in, the curves stand alone: no object is the result of another, nothing
drawn but the curves, nothing said in their list but their names.

- `source_of(obj)`: the object `obj` was made from, whose curves it shows;
  None for none.
- `drawn_on_curves`: functions called after the curves are drawn on the
  object worked on, with (owner, places, eye, backwards, perspective, lift,
  shader) as `overlay.draw_loops` has them, and `kept`: None while the
  Loops tool draws every curve, else whether a curve is drawn.
- `curve_said(owner, loop, index)`: what a row of the list of the curves
  says of its curve after its name: (alarm, text), the alarm an icon of
  error, the text None for nothing.
- `list_header(layout, owner)`: what the panel of the curves shows above its
  list.
- `overlay_added(mesh, overlay)`: a new overlay of `mesh`.
- `overlay_renamed(mesh, old, new)`: an overlay of `mesh` named `old` is now
  named `new`.
- `mirror_followed(owner)`: the axis (0, 1, 2) a mirror set to none follows
  for the object `owner` (the remesh's Symmetry), or None.
- `ended(owner)`: whether the project of `owner` ended (the model shown
  applied as its mesh): its curves and mirror are drawn by the Loops tool
  only, whatever Openclare Inspect says (`base.inspect`).
- `curve_inspected(loop)`: whether Openclare Inspect shows the curve `loop`
  outside the Loops tool, by its marks; the tool shows every curve.
- `curve_band(loop)`: a colour (four floats) the curve `loop` is drawn on
  a wide band of, under its line, to stand out; None for none.
- `convert_sources`: the edges of a mesh that can be made curves of a new
  overlay (`convert.Source`); with none, the edges of the mesh marked sharp
  or as seams are not known as anything.
- `overlay_written(owner, overlay)`: curves of `owner` were written into the
  new `overlay` from elsewhere than the tools (`convert`).
- `click_said(context, owner, mouse)`: what a press of a tool at `mouse`
  (pixels of the region) that took no curve of `owner` says, another
  module's curve being drawn there; None for nothing.
- `hard_edges_of(owner)`: the hard edges the snap and Pull to Hard Edges
  keep to in place of the folds of the mesh, as `mesh_surface.hard_edges`
  takes them: None for the folds, or (key, find).
- `experimental_shown()`: whether the Alpha experimental features are
  shown; the mode Pull to Hard Edges is one of them, drawn in the red of
  an alert.

The mirror of the curves is the overlay's own (`MeshOverlay.mirror`).
"""


def no_source(_obj):
    return None


def nothing(*_args):
    return None


def nothing_said(*_args):
    return (False, None)


def never(*_args):
    return False


def always(*_args):
    return True


HOOKS = {
    "source_of": no_source,
    "drawn_on_curves": [],
    "curve_said": nothing_said,
    "list_header": nothing,
    "overlay_added": nothing,
    "overlay_renamed": nothing,
    "mirror_followed": nothing,
    "ended": never,
    "curve_inspected": always,
    "curve_band": nothing,
    "convert_sources": [],
    "overlay_written": nothing,
    "click_said": nothing,
    "hard_edges_of": nothing,
    "experimental_shown": always,
}
DEFAULTS = dict(HOOKS, drawn_on_curves=[], convert_sources=[])


def install(**hooks):
    """Puts in the hooks given, by the names of `HOOKS`."""
    unknown = set(hooks) - set(HOOKS)
    if unknown:
        raise KeyError(f"no hook named {', '.join(sorted(unknown))}")
    HOOKS.update(hooks)


def reset():
    HOOKS.clear()
    HOOKS.update(DEFAULTS, drawn_on_curves=[], convert_sources=[])


def source_of(obj):
    return HOOKS["source_of"](obj)


def drawn_on_curves():
    return list(HOOKS["drawn_on_curves"])


def curve_said(owner, loop, index):
    return HOOKS["curve_said"](owner, loop, index)


def list_header(layout, owner):
    HOOKS["list_header"](layout, owner)


def overlay_added(mesh, overlay):
    HOOKS["overlay_added"](mesh, overlay)


def overlay_renamed(mesh, old, new):
    HOOKS["overlay_renamed"](mesh, old, new)


def mirror_followed(owner):
    return HOOKS["mirror_followed"](owner)


def ended(owner):
    return HOOKS["ended"](owner)


def curve_inspected(loop):
    return HOOKS["curve_inspected"](loop)


def curve_band(loop):
    return HOOKS["curve_band"](loop)


def convert_sources():
    return list(HOOKS["convert_sources"])


def overlay_written(owner, overlay):
    HOOKS["overlay_written"](owner, overlay)


def click_said(context, owner, mouse):
    return HOOKS["click_said"](context, owner, mouse)


def hard_edges_of(owner):
    return HOOKS["hard_edges_of"](owner)


def experimental_shown():
    return HOOKS["experimental_shown"]()


def edge_snap(properties):
    """Whether the snap of `properties` to the hard edges is on: checked."""
    return properties.edge_snap


def draw_edge_snap(layout, properties):
    """The checkbox Snap to Hard Edges and, when checked, its radius."""
    layout.prop(properties, "edge_snap")
    if properties.edge_snap:
        layout.prop(properties, "snap_radius")
