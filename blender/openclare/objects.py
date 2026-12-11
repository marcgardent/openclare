"""The objects the add-on works on: the one the panel is about, the original
of a result, and how the scale of an object bears on what is asked for."""


def shown_object(context):
    """The object the panel and its buttons are about: the one the
    Properties editor shows, or the active one where there is no such
    editor."""
    return getattr(context, "object", None) or context.active_object


def object_to_remesh(context):
    """The object the panel is about, if it is a mesh; None otherwise."""
    chosen = shown_object(context)
    return chosen if chosen is not None and chosen.type == "MESH" else None


def source_of(owner):
    """What `owner` was remeshed from, if it is a result of the add-on whose
    original is still there; None otherwise."""
    source = getattr(owner, "openclare_source", None) if owner is not None else None
    return source if source is not None and source.type == "MESH" else None


def models_of(owner):
    """Whether `owner` holds models of its remesh (see `shown`)."""
    return owner.openclare_draft is not None or owner.openclare_refined is not None


def poles_owner(owner):
    """The object whose poles the panel of `owner` shows: its original for a
    result of an earlier version, itself if it holds models of its remesh."""
    if owner is None:
        return None
    source = source_of(owner)
    return source if source is not None else owner if models_of(owner) else None


def is_source(context):
    """The object shown is one to remesh: a mesh that is not a result."""
    owner = object_to_remesh(context)
    return owner is not None and source_of(owner) is None


def scale_of(owner):
    """How long a unit of the mesh is in the scene."""
    return sum(abs(factor) for factor in owner.matrix_world.to_scale()) / 3.0 or 1.0


def stretch_of(owner):
    """The scale of `owner` along its own three axes when they differ: what its
    mesh is multiplied by before the engine sees it, for the quads to come out
    square in the scene, and divided by after. None when the scale is the same
    along all three, which only changes the sizes asked for (see
    `engine_settings_of`)."""
    import numpy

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
