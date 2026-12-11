"""openclare: automatic quad retopology, as a Blender add-on (Community
edition).

A panel in the Properties editor, on the tab of the mesh of an object
(Object Data), remeshes the object into quads with the settings it keeps.
The result is a new object, next to the original, which is left as it is;
shown, the same panel says what it was made from and how, and remeshes it
again. A toggle beside the angle of the hard edges shows in the 3D viewport
the edges the quads will follow, and those left out (see `preview`). Curves
drawn on the model, with the tools of the toolbar (see `draw`) or by hand,
give the result lines of edges, or of hard edges, along them. On a cage in
Edit Mode under a Catmull-Clark Subdivision Surface, the reflection check
lists and draws what will make a reflection pinch or wobble once it is
subdivided (see `reflection`).
"""

import os
import sys

import bpy

from . import (
    anchor, column, density, edit, errors, experimental, job, live_patches, loop_rows, loops, mirror, operators, overlay,
    panels, picker, poles, preview, reflection, settings, shown,
)
from .icons import free_icons, load_icons
from .legacy import adopt_preset, adopt_scene_settings, after_loading

ADDON_FOLDER = os.path.dirname(os.path.abspath(__file__))

CLASSES = (*settings.CLASSES, *density.CLASSES, *operators.CLASSES, *panels.CLASSES)

HANDLERS = (
    (bpy.app.handlers.load_post, after_loading),
)


def package_of(registered):
    """The add-on that registered the class `registered`."""
    module = sys.modules.get(registered.__module__)
    return getattr(module, "__package__", None) or registered.__module__


def register():
    # Another openclare is enabled (the PRO edition, or this add-on from a
    # second repository): registering over it would leave both half made.
    there = getattr(bpy.types, "OPENCLARE_PT_panel", None)
    if there is not None:
        raise RuntimeError(f"openclare is already enabled ({package_of(there)}): disable it first")
    load_icons()
    # Before any class is registered: Blender checks the methods it calls.
    errors.guard_package(__name__)
    errors.register()
    for cls in CLASSES:
        bpy.utils.register_class(cls)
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
    bpy.utils.register_preset_path(ADDON_FOLDER)
    # The file open now, when Blender lets it be read (a script, not the
    # start of Blender: there, the file is read after, and the handler does
    # it).
    try:
        for scene in bpy.data.scenes:
            adopt_scene_settings(scene)
        for owner in bpy.data.objects:
            adopt_preset(owner.openclare)
    except AttributeError:
        pass


def unregister():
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
    bpy.utils.unregister_preset_path(ADDON_FOLDER)
    for handlers, handler in HANDLERS:
        if handler in handlers:
            handlers.remove(handler)
    del bpy.types.Object.openclare_source
    del bpy.types.Object.openclare
    del bpy.types.Scene.openclare
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
    errors.unregister()
    free_icons()
