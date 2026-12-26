"""The two modules of the add-on put together: the curves drawn on a mesh
(`mesh_overlay`) and the remesh (`remesh`), which know nothing of each
other. This is the only package that imports both: it tells each, through
its hooks, what it needs of the other, and registers them in their order.

What it tells:

- the surface the tools read is the object's own shape, whatever model of
  its remesh it shows (`base.views`, from `remesh.shown`);
- the remesh of an object reads the curves of the Mesh Overlays its
  settings name, one after the other (`followed`; `remesh.curves`, from
  `mesh_overlay.loops`), and knows when a tool of the curves is the active
  one (the poles are not drawn then);
- the remesh knows the mirror of each overlay it reads, to warn when its
  own Symmetry is another (`remesh.curves.mirrors_of`);
- an object follows each overlay its mesh is given, under its new name
  once renamed (`overlay_added`, `overlay_renamed`);
- the curves carry the attributes the remesh reads, Remesh With, Locked,
  Sharp and Seam (`ATTRIBUTES`, declared to `mesh_overlay.attributes`);
- the curves of a result are those of its original, and have the rows of
  quads of the remesh drawn along them and said in their list
  (`mesh_overlay.hooks`);
- the curves are drawn outside their tool as the panel Openclare Inspect
  says, by their marks, and no longer once the model shown is applied
  (`inspect`);
- the edges the questions of Enable Remesh Project make curves of: the hard
  edges, the edges marked sharp (`SOURCES`, from `remesh.convert`), and the
  overlay written followed by the remesh;
- the curves of the computed overlay of an object (`remesh.computed`) are
  read as those of its Mesh Overlays, before them (`followed_items`), kept
  to the side their mirror is drawn on (`drawn_side`), and written into a new
  overlay by Apply (`curves.write`); a tool that presses one says so;
- the hard edges the snap of the curves and Pull to Hard Edges keep to: on
  an object with forms made, those the remesh finds on its forms
  (`hard_edges_of`), as Openclare Inspect shows them;
- a file is looked over as it is opened: what is damaged in its overlays is
  left out (`mesh_overlay.stored`), and data of openclare 0.x are said to
  be there, and left as they are (`base.old_data`).
"""

import math

import bpy
import numpy

from ..base import errors, icons, old_data, views
from ..base.icons import free_icons, load_icons
from ..mesh_overlay import (
    anchor, attributes, column, convert as overlay_convert, edit, hooks, loops, mirror, overlay,
    panels as curve_panels, stored, tool_state,
)
from ..remesh import (
    cage, computed, computed_drawn, convert, curves, density, density_drawn, experimental, forms, forms_sculpt, job, live_patches, loop_rows, operators, panels,
    picker, place, poles, preferences, preview, removal, rows_drawn, settings, setup, shown, watching,
)
from ..remesh.results import is_enabled
from . import from_edges
from . import inspect as inspect_panel

CLASSES = (*settings.CLASSES, *computed.CLASSES, *density.CLASSES, *operators.CLASSES, *setup.CLASSES,
           *removal.CLASSES, *panels.CLASSES)

# What the remesh reads of each curve, kept by the overlay as attributes of
# its curves under these names.
ATTRIBUTES = (
    # As a collection of the outliner has them: the checkbox that takes a
    # curve out of the remesh.
    attributes.Attribute(
        "use", "Remesh With",
        "The remesh follows this curve. Off, it is kept and drawn grey, and the remesh does without it",
        default=True, listed=True, off_said="left out",
    ),
    attributes.Attribute(
        "locked", "Follow",
        "Strict: the quads keep to this curve, and if it cannot be followed nothing is made and the curve is named. "
        "Loose: the quads follow it where they can, and let go of it elsewhere",
        default=True, states=("Strict", "Loose"),
    ),
    # A curve takes the colour of its last mark: a seam, else sharp.
    attributes.Attribute(
        "sharp", "Sharp", "The edges of the result along this curve are marked sharp",
        mark=True, icon=icons.known("EDGE_SHARP"), colour=(0.6, 0.25, 1.0, 1.0),
    ),
    attributes.Attribute(
        "seam", "Seam", "The edges of the result along this curve are marked as seams",
        mark=True, icon=icons.known("EDGE_SEAM"), colour=(1.0, 0.35, 0.2, 1.0),
    ),
)



# The edges of an object that can be made curves of a new overlay, with the
# marks of each kind.
SOURCES = [
    overlay_convert.Source(
        key, name, said, {"sharp": marks[0], "seam": marks[1], "locked": marks[2]},
        lambda owner, angle, key=key, **options: convert.lines_of(owner, key, angle, **options),
    )
    for key, name, said, marks in convert.SOURCES
]


def overlay_written(owner, into):
    """Curves converted into an overlay: the remesh of `owner` follows it."""
    settings.follow(owner.oc1_settings, into.name, True)


def convert_into(owner, key, angle=None, without=(), **options):
    """The edges of `owner` of the source `key` made curves of a new overlay
    named after them, leaving out those of the sources `without`, with the
    `options` of the source; returns how many."""
    return overlay_convert.write(owner, key, angle=angle, without=without, **options)[1]


def sent(loop):
    """Whether the remesh follows `loop`: it has a line, and is not taken
    out of the remesh."""
    return loop.use and len(loop.points) >= 2


def remesh_marks(loop):
    """The marks of `loop` as the remesh takes them: (sharp, seam)."""
    return (loop.sharp, loop.seam)


def loops_of(mesh, axis=None, overlays=None):
    """The loops of `overlays` (the active overlay of `mesh` by default), one
    overlay after the other, as `sent_lines` gives them."""
    return sent_lines(items_of(mesh, overlays), axis)


def sent_lines(items, axis):
    """The loops `items` that the remesh follows, as the engine takes the
    curves, and their marks: for each loop its points in the space of the object, whether it
    closes, whether it is sharp and whether the quads may let go of it (not
    locked); alongside, its marks (sharp, seam). Each mirror of a loop
    follows it, as one more, and across the mirror of the object `axis`.
    Loops of fewer than two points, and those taken out of the remesh, are
    left out."""
    curves, marks = [], []
    for loop in items:
        if not sent(loop):
            continue
        for points, _, closed, _ in loops.lines_of(loop, axis):
            curves.append((points, closed, loop.sharp, not loop.locked))
            marks.append(remesh_marks(loop))
    return curves, marks


def names_of(mesh, axis=None, overlays=None):
    """The names of the loops that `loops_of` gives, in order."""
    return sent_names(items_of(mesh, overlays), axis)


def sent_names(items, axis):
    """The names of the lines that `sent_lines` gives, in order: a mirror is
    named after its loop and the axes it flips."""
    return [
        loop.name + (f" (with its mirror {''.join('XYZ'[k] for k in flip)})" if joined
                     else f" (mirror {''.join('XYZ'[k] for k in flip)})" if flip else "")
        for loop in items
        if sent(loop)
        for _, flip, _, joined in loops.lines_of(loop, axis)
    ]


def items_of(mesh, overlays=None):
    """The loops of `overlays`, one overlay after the other; of the active
    overlay of `mesh` if None."""
    return [loop for one in ([loops.layer(mesh)] if overlays is None else overlays) for loop in one.items]


def followed_items(owner):
    """The curves the remesh of `owner` follows: those of its computed
    overlay, then those of the Mesh Overlays."""
    return (computed.curves_of(owner) if computed.followed(owner) else []) + items_of(owner.data, followed(owner))


def drawn_side(owner):
    """The side of the mirror of `owner` a new overlay is drawn on: (axis,
    side, how near the plane is on it); None without a mirror."""
    axis = mirror.axis_of(owner, loops.NO_OVERLAY)
    return None if axis is None else (axis, mirror.drawn_side(owner, loops.NO_OVERLAY), mirror.hair_of(owner))


def users_of(mesh):
    """The objects whose mesh is `mesh`, but those of a library."""
    return [obj for obj in bpy.data.objects if obj.data == mesh and obj.library is None]


def followed(owner):
    """The Mesh Overlays whose curves the remesh of `owner` follows, named in
    its settings, in the order of the mesh; a name the mesh has no overlay
    of is passed over."""
    names = set(settings.followed_names(owner.oc1_settings))
    return [one for one in owner.data.oc1_overlays.items if one.name in names]


def overlays_of(owner):
    """Where the overlays of the mesh of `owner` are, for its setting that
    names those followed; None if it has none."""
    overlays = owner.data.oc1_overlays
    return (overlays, "items") if overlays.items else None


def mirrors_of(owner):
    """The name and the axis of the mirror (0, 1, 2 or None) of each overlay
    the remesh of `owner` follows."""
    found = [(one.name, mirror.axis_of(owner, one)) for one in followed(owner)]
    if computed.followed(owner):
        found.insert(0, (computed.NAME, mirror.axis_of(owner, loops.NO_OVERLAY)))
    return found


def overlay_added(mesh, made):
    """A new overlay of a mesh: followed by the objects of the mesh at once,
    as the curves drawn in it are meant for the remesh."""
    for obj in users_of(mesh):
        settings.follow(obj.oc1_settings, made.name, True)


def overlay_renamed(mesh, old, new):
    """An overlay renamed: followed under its new name."""
    for obj in users_of(mesh):
        settings.rename_followed(obj.oc1_settings, old, new)


def looked_over():
    """The open file looked over, once: what cannot be used of its overlays
    taken out and said, and the data of openclare 0.x said to be there."""
    stored.look_over(bpy.data.meshes)
    if old_data.found():
        print(old_data.MESSAGE)
        # After the file is read: its windows are not there before.
        bpy.app.timers.register(say_old_data, first_interval=OLD_SAID_AFTER)


def say_old_data():
    anchor.say(bpy.context, old_data.MESSAGE, OLD_SAID_FOR)


@bpy.app.handlers.persistent
@errors.guarded
def after_loading(*_):
    """Another file."""
    looked_over()


@bpy.app.handlers.persistent
@errors.guarded
def forget_closed_file(*_):
    """Another file: what the panel held of the one before goes. Its timers
    are gone with it, but not what they would have cleared."""
    setup.forget()
    convert.forget()
    computed.forget()
    density.forget()
    loop_rows.forget()
    watching.stop()


def adopt_open_file():
    """The file open when the add-on is enabled, taken over as one being
    read is."""
    looked_over()


HANDLERS = (
    (bpy.app.handlers.load_post, forget_closed_file),
    (bpy.app.handlers.load_post, after_loading),
)

# How long after a file is opened the data of openclare 0.x are said, and
# for how long they stay in the status bar, in seconds.
OLD_SAID_AFTER = 0.5
OLD_SAID_FOR = 20.0

# The rows of quads along the curves, as the panel of the curves last asked
# for them (`list_header`), for the rows of its list (`curve_said`).
LISTED = {"rows": []}


def original_of(obj):
    """The object `obj` was remeshed from, whose curves it shows."""
    return getattr(obj, "oc1_source", None)


def list_header(layout, owner):
    """Above the list of the curves: how the size of the quads along them
    was found; the rows kept for the list. Nothing without a Remesh Project
    on `owner`."""
    LISTED["rows"] = loop_rows.quads_shown(owner) or []
    if not is_enabled(owner):
        return
    field = loop_rows.QUADS["field"]
    if field is not None and loop_rows.QUADS["field_key"] == loop_rows.field_key(owner):
        layout.label(text=field.said())


def curve_said(owner, loop, index):
    """In the row of a curve: the quads along it, and whether some cannot be
    laid; nothing for a curve of an overlay the remesh does not follow."""
    if loops.overlay_of(loop).name not in settings.followed_names(owner.oc1_settings):
        return (False, None)
    # The rows are those of the curves of every overlay followed, in turn,
    # after those computed.
    offset = len(computed.of(owner).curves) if computed.followed(owner) else 0
    for one in followed(owner):
        if one.name == loops.overlay_of(loop).name:
            break
        offset += len(one.items)
    rows = LISTED["rows"]
    quads = rows[offset + index] if offset + index < len(rows) else None
    return loop_rows.red(quads), loop_rows.row_text(quads)


def hard_edges_of(owner):
    """The hard edges the snap of the curves keeps to on `owner`, as
    `mesh_overlay.hooks` takes them: on its forms, if they are made, at the
    angle of its Hard Edges, kept and left out alike (on the forms, the grain
    the quads leave out is gone already); None without forms, for the folds
    of the mesh. Forms not made are not made here: a stroke does not wait
    minutes."""
    holder = forms.held(owner)
    if holder is None:
        return None
    angle = owner.oc1_settings.hard_edge_angle
    key = (holder.name, holder.get(forms.KEY), holder.data.as_pointer(), len(holder.data.vertices),
           bool(holder.get(forms.SCULPTED)), forms.made_at(owner), round(math.degrees(angle), 4))

    def find():
        search, _ = convert.search_of(owner, bpy.context.evaluated_depsgraph_get(), angle)
        kept, left_out, positions = search()
        pairs = [numpy.asarray(one, numpy.int64).reshape(-1, 2) for one in (kept, left_out)
                 if one is not None and len(one)]
        return positions, numpy.concatenate(pairs) if pairs else numpy.zeros((0, 2), numpy.int64)

    return key, find


def install_hooks():
    attributes.declare(*ATTRIBUTES)
    views.install(
        evaluated=shown.evaluated,
        written_models=shown.written_models,
        choice=shown.choice,
        shows_models=lambda owner: not shown.applied(owner),
        modifiers=lambda owner: [one.name for one in owner.modifiers if one != shown.modifier_of(owner)],
    )
    hooks.install(
        source_of=original_of,
        drawn_on_curves=[rows_drawn.draw_along_curves],
        curve_said=curve_said,
        list_header=list_header,
        overlay_added=overlay_added,
        overlay_renamed=overlay_renamed,
        mirror_followed=settings.symmetry_axis,
        ended=inspect_panel.ended,
        curve_inspected=inspect_panel.curve_inspected,
        curve_band=inspect_panel.curve_band,
        convert_sources=SOURCES,
        overlay_written=overlay_written,
        click_said=computed_drawn.click_said,
        hard_edges_of=hard_edges_of,
        experimental_shown=lambda: experimental.shown(experimental.ALPHA),
    )
    curves.install(
        loops_of=lambda owner, axis: sent_lines(followed_items(owner), axis),
        names_of=lambda owner, axis: sent_names(followed_items(owner), axis),
        followed=lambda owner: [one.name for one in followed(owner)],
        follow=lambda owner, name, on: settings.follow(owner.oc1_settings, name, on),
        convert=convert_into,
        write=lambda owner, name, made: overlay_convert.write_curves(owner, name, made).name,
        drawn_side=drawn_side,
        owner_shown=loops.owner_shown,
        redraw_views=loops.redraw_views,
        items=followed_items,
        every_item=lambda owner: computed.curves_of(owner) + items_of(owner.data, list(owner.data.oc1_overlays.items)),
        points_of=loops.points_of,
        sent=sent,
        lines_of=loops.lines_of,
        # No row of quads is drawn along a computed curve.
        visible=lambda curve: not isinstance(curve, computed.Curve) and loops.visible(curve),
        marks_of=remesh_marks,
        colour_of=lambda curve: overlay.curve_colour(loops.marks_of(curve)),
        tool_active=lambda context: tool_state.loop_tool(context) is not None,
        mirrors_of=mirrors_of,
        overlays_of=overlays_of,
    )


def remove_hooks():
    attributes.clear()
    curves.reset()
    hooks.reset()
    views.reset()


def register(package, folder):
    """Registers the add-on whose root package is `package`, in `folder`
    (where its presets are)."""
    load_icons()
    # Before any class is registered: Blender checks the methods it calls.
    errors.guard_package(package)
    errors.register()
    install_hooks()
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    panels.register()
    inspect_panel.register()
    curve_panels.register()
    picker.register()
    setup.register()
    preview.register()
    column.register()
    edit.register()
    mirror.register()
    poles.register()
    loops.register()
    overlay.register()
    computed_drawn.register()
    density_drawn.register()
    anchor.register()
    stored.register()
    shown.register()
    cage.register()
    forms_sculpt.register()
    live_patches.register()
    column.tools(True)
    preferences.register()
    experimental.register(poles.tools)
    place.register()
    computed.register()
    from_edges.register()
    bpy.types.Object.oc1_settings = bpy.props.PointerProperty(type=settings.OpenclareSettings)
    # The name the presets write the settings through, theirs and those the
    # user saved; nothing is kept in the file under it.
    bpy.types.Object.openclare = property(lambda self: self.oc1_settings)
    bpy.types.Object.oc1_source = bpy.props.PointerProperty(
        name="Original",
        description="The object this one was remeshed from: what Remesh Again remeshes",
        type=bpy.types.Object,
    )
    for handlers, handler in HANDLERS:
        handlers.append(handler)
    bpy.utils.register_preset_path(folder)
    # The file open now. Blender keeps it from being read while it enables an
    # add-on (the preferences, its own start): then a moment after, and a
    # file read meanwhile has its handlers.
    if hasattr(bpy.data, "objects"):
        adopt_open_file()
    else:
        bpy.app.timers.register(adopt_open_file, first_interval=0.0)


def unregister(folder):
    if job.RUNNING is not None:
        job.RUNNING.stop.set()
    if bpy.app.timers.is_registered(adopt_open_file):
        bpy.app.timers.unregister(adopt_open_file)
    experimental.unregister()
    preferences.unregister()
    column.tools(False)
    preview.unregister()
    edit.unregister()
    mirror.unregister()
    column.unregister()
    poles.unregister()
    stored.unregister()
    anchor.unregister()
    density_drawn.unregister()
    computed_drawn.unregister()
    overlay.unregister()
    loop_rows.unregister()
    loops.unregister()
    live_patches.unregister()
    forms_sculpt.unregister()
    cage.unregister()
    shown.unregister()
    setup.unregister()
    picker.unregister()
    bpy.utils.unregister_preset_path(folder)
    for handlers, handler in HANDLERS:
        if handler in handlers:
            handlers.remove(handler)
    del bpy.types.Object.oc1_source
    del bpy.types.Object.openclare
    del bpy.types.Object.oc1_settings
    from_edges.unregister()
    computed.unregister()
    curve_panels.unregister()
    inspect_panel.unregister()
    panels.unregister()
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
    place.unregister()
    errors.unregister()
    remove_hooks()
    free_icons()
