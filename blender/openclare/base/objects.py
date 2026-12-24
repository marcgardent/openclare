"""The objects the add-on works on: the one the panel is about, and how the
scale of an object bears on what is asked for. What an object was remeshed
from is the remesh's (`remesh.results`)."""

import bpy
import numpy


def shown_object(context):
    """The object the panel and its buttons are about: the one the
    Properties editor shows, or the active one where there is no such
    editor."""
    return getattr(context, "object", None) or context.active_object


def object_to_remesh(context):
    """The object the panel is about, if it is a mesh; None otherwise."""
    chosen = shown_object(context)
    return chosen if chosen is not None and chosen.type == "MESH" else None


def object_of(uid):
    """The object whose `session_uid` is `uid`, whatever it is named now;
    None if there is none. What is kept of an object beyond the call that
    reads it is kept by this number: a name changes, and another file may
    give it to another object."""
    return next((each for each in bpy.data.objects if each.session_uid == uid), None)


def scale_of(owner):
    """How long a unit of the mesh is in the scene."""
    return sum(abs(factor) for factor in owner.matrix_world.to_scale()) / 3.0 or 1.0


def stretch_of(owner):
    """The scale of `owner` along its own three axes when they differ: what its
    mesh is multiplied by before the engine sees it, for the quads to come out
    square in the scene, and divided by after. None when the scale is the same
    along all three, which only changes the sizes asked for (see
    `engine_settings_of`)."""
    scale = [abs(factor) for factor in owner.matrix_world.to_scale()]
    if max(scale) - min(scale) <= 1e-6 * max(scale):
        return None
    return numpy.array(scale, numpy.float32)


def select_only(context, chosen):
    """Makes `chosen` the only object selected, and the active one."""
    for other in context.selected_objects:
        other.select_set(False)
    chosen.select_set(True)
    context.view_layer.objects.active = chosen
