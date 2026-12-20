"""The T-mesh of the last remesh of the object shown, drawn over it in the
3D viewport while the checkbox Patches of Openclare Inspect is on
(`base.inspect`): its rectangles, the patches the quads are laid in, each
filled in a soft colour, with their borders and the cuts of the layout, as
the run showed them while it went (`watching`). Kept from the last run that
made its mesh, while Blender runs: a file opened again has none until the
next remesh."""

import bpy
from mathutils import Matrix

from ..base import errors, inspect
from . import results, watching


def is_on(context=None):
    """Whether the T-mesh is drawn: Openclare Inspect shows the patches."""
    return inspect.of(context).patches


def laid_for(context):
    """The run kept for the object shown (`watching.LAID`): the active one,
    or the object the active result was made from; None if none is kept."""
    active = context.active_object
    if active is None:
        return None, None
    owner = results.source_of(active) or active
    return owner, watching.LAID.get(owner.name)


@errors.guarded
def draw_tmesh():
    context = bpy.context
    # Not over the shapes of a run under way.
    if not is_on(context) or watching.drawing():
        return
    owner, laid = laid_for(context)
    if laid is None or not owner.visible_get():
        return
    region, space = context.region, context.region_data
    if space is None:
        return
    laid.draw_shapes(laid.laid, Matrix(owner.matrix_world), (region.width, region.height), space.view_distance)


def summary(context=None):
    """What the panel says of the T-mesh while it is to be drawn and the
    object shown has none kept; None otherwise."""
    if not is_on(context):
        return None
    _, laid = laid_for(context or bpy.context)
    if laid is None:
        return "Patches: remesh the object to see its T-mesh"
    return None


handles = []


def register():
    handles.append(bpy.types.SpaceView3D.draw_handler_add(draw_tmesh, (), "WINDOW", "POST_VIEW"))


def unregister():
    while handles:
        bpy.types.SpaceView3D.draw_handler_remove(handles.pop(), "WINDOW")
    watching.LAID.clear()
