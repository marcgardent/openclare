"""The two modules of the add-on put together: the curves drawn on a mesh
(`mesh_overlay`) and the remesh (`remesh`), which know nothing of each
other. This is the only package that imports both: it tells each, through
its hooks, what it needs of the other, and registers them in their order.

What it tells:

- the surface the tools read is the object's own shape, whatever model of
  its remesh it shows (`base.views`, from `remesh.shown`);
- the remesh of an object reads the curves of the Mesh Overlay its settings
  name (`followed`; `remesh.curves`, from `mesh_overlay.loops`), and knows
  when a tool of the curves is the active one (the poles are not drawn
  then);
- the remesh knows the mirror of the overlay it reads, to warn when its own
  Symmetry is another (`remesh.curves.mirror_of`);
- an object follows the first overlay its mesh is given, and the new name
  of the overlay it follows (`overlay_added`, `overlay_renamed`);
- the curves carry the attributes the remesh reads, Remesh With, Locked,
  Sharp and Seam (`ATTRIBUTES`, declared to `mesh_overlay.attributes`);
- the curves of a result are those of its original, and have the rows of
  quads of the remesh drawn along them and said in their list
  (`mesh_overlay.hooks`);
- the curves are drawn outside their tool as the panel Openclare Inspect
  says, by their marks, and no longer once the model shown is applied
  (`inspect`);
- the curves of a file of before the overlays go to an overlay of their
  own, mirrored as the remesh's Symmetry was, and followed by the objects
  of the mesh (`migrate_overlays`).
"""

import bpy

from ..base import errors, views
from ..base.icons import free_icons, load_icons
from ..mesh_overlay import (
    anchor, attributes, column, edit, hooks, loops, mirror, overlay, panels as curve_panels, tool_state,
)
from ..remesh import (
    curves, density, experimental, job, live_patches, loop_rows, operators, panels, picker, poles, preview,
    rows_drawn, settings, setup, shown,
)
from ..remesh.legacy import adopt_preset, adopt_scene_settings, after_loading
from . import inspect as inspect_panel

CLASSES = (*settings.CLASSES, *density.CLASSES, *operators.CLASSES, *setup.CLASSES, *panels.CLASSES)

# What the remesh reads of each curve, kept by the overlay as attributes of
# its curves under these names, which files of before kept them by.
ATTRIBUTES = (
    # As a collection of the outliner has them: the checkbox that takes a
    # curve out of the remesh.
    attributes.Attribute(
        "use", "Remesh With",
        "The remesh follows this curve. Off, it is kept and drawn grey, and the remesh does without it",
        default=True, listed=True, off_said="left out",
    ),
    attributes.Attribute(
        "locked", "Locked",
        "The quads keep to this curve: hard edges found by their angle give way to it, and if it still cannot be "
        "followed nothing is made. Off, the quads may let go of it where they cannot follow it",
        default=True,
    ),
    # A curve takes the colour of its last mark: a seam, else sharp.
    attributes.Attribute(
        "sharp", "Sharp", "The edges of the result along this curve are marked sharp",
        mark=True, icon="EDGE_SHARP", colour=(0.6, 0.25, 1.0, 1.0),
    ),
    attributes.Attribute(
        "seam", "Seam", "The edges of the result along this curve are marked as seams",
        mark=True, icon="EDGE_SEAM", colour=(1.0, 0.35, 0.2, 1.0),
    ),
)



def sent(loop):
    """Whether the remesh follows `loop`: it has a line, and is not taken
    out of the remesh."""
    return loop.use and len(loop.points) >= 2


def remesh_marks(loop):
    """The marks of `loop` as the remesh takes them: (sharp, seam)."""
    return (loop.sharp, loop.seam)


def loops_of(mesh, axis=None, overlay=None):
    """The loops of `overlay` (the active overlay of `mesh` by default) as
    the engine takes the curves, and their marks: for each loop its points
    in the space of the object, whether it closes, whether it is sharp and
    whether the quads may let go of it (not locked); alongside, its marks
    (sharp, seam). Each mirror of a loop follows it, as one more, and across
    the mirror of the object `axis`. Loops of fewer than two points, and
    those taken out of the remesh, are left out."""
    curves, marks = [], []
    for loop in (loops.layer(mesh) if overlay is None else overlay).items:
        if not sent(loop):
            continue
        for points, _, closed, _ in loops.lines_of(loop, axis):
            curves.append((points, closed, loop.sharp, not loop.locked))
            marks.append(remesh_marks(loop))
    return curves, marks


def names_of(mesh, axis=None, overlay=None):
    """The names of the loops that `loops_of` gives, in order: a mirror is
    named after its loop and the axes it flips."""
    return [
        loop.name + (f" (with its mirror {''.join('XYZ'[k] for k in flip)})" if joined
                     else f" (mirror {''.join('XYZ'[k] for k in flip)})" if flip else "")
        for loop in (loops.layer(mesh) if overlay is None else overlay).items
        if sent(loop)
        for _, flip, _, joined in loops.lines_of(loop, axis)
    ]


def users_of(mesh):
    """The objects whose mesh is `mesh`, but those of a library."""
    return [obj for obj in bpy.data.objects if obj.data == mesh and obj.library is None]


def followed(owner):
    """The Mesh Overlay whose curves the remesh of `owner` follows, named in
    its settings; one with no curve if its mesh has none of that name."""
    found = owner.data.mesh_overlays.items.get(owner.openclare.overlay) if owner.openclare.overlay else None
    return loops.NO_OVERLAY if found is None else found


def overlays_of(owner):
    """Where the overlays of the mesh of `owner` are, for its setting that
    names the one followed; None if it has none."""
    overlays = owner.data.mesh_overlays
    return (overlays, "items") if overlays.items else None


def overlay_added(mesh, made):
    """The first overlay of a mesh: followed by the objects of the mesh that
    follow none."""
    for obj in users_of(mesh):
        if not obj.openclare.overlay:
            obj.openclare.overlay = made.name


def overlay_renamed(mesh, old, new):
    """An overlay renamed: followed under its new name."""
    for obj in users_of(mesh):
        if obj.openclare.overlay == old:
            obj.openclare.overlay = new


def migrate_overlays():
    """The curves of the meshes of a file of before the overlays moved to an
    overlay of their own (`loops.migrate`), mirrored as the remesh's Symmetry
    of an object of the mesh was: then one setting mirrored both. An object
    that follows no overlay while its mesh has some follows the active one."""
    for mesh in bpy.data.meshes:
        made = loops.migrate(mesh)
        users = users_of(mesh)
        if made is not None and users:
            axis = settings.symmetry_axis(users[0])
            if axis is not None:
                made.mirror = "XYZ"[axis]
        active = loops.layer(mesh)
        for obj in users:
            if not obj.openclare.overlay and active is not loops.NO_OVERLAY:
                obj.openclare.overlay = active.name


@bpy.app.handlers.persistent
@errors.guarded
def overlays_after_loading(*_):
    """Another file: the curves of a file of before the overlays moved."""
    migrate_overlays()


HANDLERS = (
    (bpy.app.handlers.load_post, after_loading),
    (bpy.app.handlers.load_post, overlays_after_loading),
)

# The rows of quads along the curves, as the panel of the curves last asked
# for them (`list_header`), for the rows of its list (`curve_said`).
LISTED = {"rows": []}


def original_of(obj):
    """The object `obj` was remeshed from, whose curves it shows."""
    return getattr(obj, "openclare_source", None)


def list_header(layout, owner):
    """Above the list of the curves: how the size of the quads along them
    was found; the rows kept for the list."""
    LISTED["rows"] = loop_rows.quads_shown(owner) or []
    field = loop_rows.QUADS["field"]
    if field is not None and loop_rows.QUADS["field_key"] == loop_rows.field_key(owner):
        layout.label(text=field.said())


def curve_said(owner, loop, index):
    """In the row of a curve: the quads along it, and whether some cannot be
    laid; nothing for a curve of an overlay the remesh does not follow."""
    if loops.overlay_of(loop).name != owner.openclare.overlay:
        return (False, None)
    rows = LISTED["rows"]
    quads = rows[index] if index < len(rows) else None
    return loop_rows.red(quads), loop_rows.row_text(quads)


def install_hooks():
    attributes.declare(*ATTRIBUTES)
    views.install(
        evaluated=shown.evaluated,
        written_models=shown.written_models,
        choice=shown.choice,
        shows_models=lambda owner: shown.modifier_of(owner) is not None,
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
    )
    curves.install(
        loops_of=lambda owner, axis: loops_of(owner.data, axis, followed(owner)),
        names_of=lambda owner, axis: names_of(owner.data, axis, followed(owner)),
        owner_shown=loops.owner_shown,
        redraw_views=loops.redraw_views,
        items=lambda owner: followed(owner).items,
        points_of=loops.points_of,
        sent=sent,
        lines_of=loops.lines_of,
        visible=loops.visible,
        marks_of=remesh_marks,
        colour_of=lambda curve: overlay.curve_colour(loops.marks_of(curve)),
        tool_active=lambda context: tool_state.loop_tool(context) is not None,
        mirror_of=lambda owner: mirror.axis_of(owner, followed(owner)),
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
    anchor.register()
    shown.register()
    live_patches.register()
    column.tools(True)
    experimental.register(poles.tools)
    bpy.types.Object.openclare = bpy.props.PointerProperty(type=settings.OpenclareSettings)
    # Where files of 0.1 kept the settings: read once, then given to objects.
    bpy.types.Scene.openclare = bpy.props.PointerProperty(type=settings.OpenclareSettings)
    bpy.types.Object.openclare_source = bpy.props.PointerProperty(
        name="Original",
        description="The object this one was remeshed from: what Remesh Again remeshes",
        type=bpy.types.Object,
    )
    for handlers, handler in HANDLERS:
        handlers.append(handler)
    bpy.utils.register_preset_path(folder)
    # The file open now, when Blender lets it be read (a script, not the
    # start of Blender: there, the file is read after, and the handler does
    # it).
    try:
        for scene in bpy.data.scenes:
            adopt_scene_settings(scene)
        for owner in bpy.data.objects:
            adopt_preset(owner.openclare)
        migrate_overlays()
    except AttributeError:
        pass


def unregister(folder):
    if job.RUNNING is not None:
        job.RUNNING.stop.set()
    experimental.unregister()
    column.tools(False)
    preview.unregister()
    edit.unregister()
    mirror.unregister()
    column.unregister()
    poles.unregister()
    anchor.unregister()
    overlay.unregister()
    loop_rows.unregister()
    loops.unregister()
    live_patches.unregister()
    shown.unregister()
    setup.unregister()
    picker.unregister()
    bpy.utils.unregister_preset_path(folder)
    for handlers, handler in HANDLERS:
        if handler in handlers:
            handlers.remove(handler)
    del bpy.types.Object.openclare_source
    del bpy.types.Object.openclare
    del bpy.types.Scene.openclare
    curve_panels.unregister()
    inspect_panel.unregister()
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
    errors.unregister()
    remove_hooks()
    free_icons()
