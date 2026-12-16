"""The two modules of the add-on put together: the curves drawn on a mesh
(`mesh_overlay`) and the remesh (`remesh`), which know nothing of each
other. This is the only package that imports both: it tells each, through
its hooks, what it needs of the other, and registers them in their order.

What it tells:

- the surface the tools read is the object's own shape, whatever model of
  its remesh it shows (`base.views`, from `remesh.shown`);
- the remesh reads the curves of a mesh (`remesh.curves`, from
  `mesh_overlay.loops`), and knows when a tool of the curves is the active
  one (the poles are not drawn then);
- the remesh knows the mirror of the overlay it reads, to warn when its own
  Symmetry is another (`remesh.curves.mirror_of`);
- the curves of a result are those of its original, and have the rows of
  quads of the remesh drawn along them and said in their list
  (`mesh_overlay.hooks`);
- the curves of a file of before the overlays go to an overlay of their
  own, mirrored as the remesh's Symmetry was (`migrate_overlays`).
"""

import bpy

from ..base import errors, views
from ..base.icons import free_icons, load_icons
from ..mesh_overlay import anchor, column, edit, hooks, loops, mirror, overlay, panels as curve_panels, tool_state
from ..remesh import (
    curves, density, experimental, job, live_patches, loop_rows, operators, panels, picker, poles, preview,
    reflection, rows_drawn, settings, shown,
)
from ..remesh.legacy import adopt_preset, adopt_scene_settings, after_loading

CLASSES = (*settings.CLASSES, *density.CLASSES, *operators.CLASSES, *panels.CLASSES)



def migrate_overlays():
    """The curves of the meshes of a file of before the overlays moved to an
    overlay of their own (`loops.migrate`), mirrored as the remesh's Symmetry
    of an object of the mesh was: then one setting mirrored both."""
    for mesh in bpy.data.meshes:
        made = loops.migrate(mesh)
        if made is None:
            continue
        users = [obj for obj in bpy.data.objects if obj.data == mesh]
        axis = settings.symmetry_axis(users[0]) if users else None
        if axis is not None:
            made.mirror = "XYZ"[axis]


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


def curve_said(_owner, _loop, index):
    """In the row of a curve: the quads along it, and whether some cannot be
    laid."""
    rows = LISTED["rows"]
    quads = rows[index] if index < len(rows) else None
    return loop_rows.red(quads), loop_rows.row_text(quads)


def install_hooks():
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
    )
    curves.install(
        loops_of=loops.loops_of,
        names_of=loops.names_of,
        owner_shown=loops.owner_shown,
        redraw_views=loops.redraw_views,
        items=lambda owner: loops.layer(owner.data).items,
        points_of=loops.points_of,
        sent=loops.sent,
        lines_of=loops.lines_of,
        visible=loops.visible,
        marks_of=loops.marks_of,
        colour_of=lambda curve: overlay.curve_colour(*loops.marks_of(curve)),
        tool_active=lambda context: tool_state.loop_tool(context) is not None,
        mirror_of=mirror.axis_of,
    )


def remove_hooks():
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
    curve_panels.register()
    picker.register()
    preview.register()
    column.register()
    edit.register()
    mirror.register()
    poles.register()
    loops.register()
    overlay.register()
    anchor.register()
    reflection.register()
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
    reflection.unregister()
    live_patches.unregister()
    shown.unregister()
    picker.unregister()
    bpy.utils.unregister_preset_path(folder)
    for handlers, handler in HANDLERS:
        if handler in handlers:
            handlers.remove(handler)
    del bpy.types.Object.openclare_source
    del bpy.types.Object.openclare
    del bpy.types.Scene.openclare
    curve_panels.unregister()
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
    errors.unregister()
    remove_hooks()
    free_icons()
