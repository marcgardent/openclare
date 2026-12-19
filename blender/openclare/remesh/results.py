"""The objects of a remesh: what a result was made from, whether an object
holds models of its remesh, whose poles a panel shows."""

from ..base.objects import object_to_remesh
from . import shown


def source_of(owner):
    """What `owner` was remeshed from, if it is a result of the add-on whose
    original is still there; None otherwise."""
    source = getattr(owner, "openclare_source", None) if owner is not None else None
    return source if source is not None and source.type == "MESH" else None


def models_of(owner):
    """Whether `owner` holds models of its remesh (see `shown`)."""
    return (owner.openclare_draft is not None or owner.openclare_refined is not None) and not shown.applied(owner)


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


def is_enabled(owner):
    """The object is set up for a remesh (Enable Remesh Project), or already
    holds models of one: its settings are shown."""
    # Applying the modifier of the models ends the project: its screen is the first again.
    return owner is not None and not shown.applied(owner) and (owner.openclare.project_enabled or models_of(owner))
