"""The settings of files saved by earlier versions, given the form they have
now: once, as a file is read (`after_loading`) or the add-on enabled."""

import bpy

from ..base import errors
from .results import source_of
from .settings import SHAPES, fill_largest, set_smallest


# Settings that are not copied from one object to another: what is shown,
# the object files of 0.1 named in the settings of their scene, and the
# overlays followed, of the object's own mesh. Settings shown twice, read
# and written through another: not kept.
SHOWN_TWICE = {"smallest_quad", "quads_ratio"}
NOT_COPIED = {"rna_type", "name", "source", "overlay", "followed"} | SHOWN_TWICE


def copy_settings(given, taken):
    """Gives `taken` the settings of `given`. The preset named by settings
    of 0.1 goes with them, and is turned into its values."""
    names = [p.identifier for p in given.bl_rna.properties if p.identifier not in NOT_COPIED]
    for name in names:
        if name != "preset" or given.is_property_set("preset"):
            setattr(taken, name, getattr(given, name))
    adopt_preset(taken)


def adopt_scene_settings(scene):
    """Files of 0.1 kept one set of settings in the scene: the object it
    named, or failing that each mesh object that has none of its own and is
    not a result, takes them. Done once: the scene then keeps nothing."""
    legacy = scene.openclare
    names = [p.identifier for p in legacy.bl_rna.properties if p.identifier not in {"rna_type", "name", "followed"} | SHOWN_TWICE]
    if not any(legacy.is_property_set(name) for name in names):
        return
    named = legacy.source if legacy.source is not None and legacy.source.type == "MESH" else None
    takers = [named] if named is not None else [
        candidate for candidate in scene.objects
        if candidate.type == "MESH" and source_of(candidate) is None
        and not any(candidate.openclare.is_property_set(name) for name in names)
    ]
    for taker in takers:
        copy_settings(legacy, taker.openclare)
    if named is not None and scene.view_layers:
        # What was remeshed whichever object was active: made so.
        scene.view_layers[0].objects.active = named
    for name in names:
        legacy.property_unset(name)


def adopt_smallest(settings):
    """Files of 0.40 and before kept the Smallest as a length, 0 for an eighth of the
    Largest: it becomes its share of the Largest."""
    length = settings.get("smallest_quad")
    if not isinstance(length, float):
        return
    del settings["smallest_quad"]
    if length > 0.0:
        set_smallest(settings, length)


def adopt_preset(settings):
    """Settings of 0.1 that named a preset: given the values of its shape,
    but for the adaptive size, which they kept of their own; the name is
    then forgotten."""
    if not settings.is_property_set("preset"):
        return
    for name, value in SHAPES[settings.preset].items():
        if name != "adaptive_size":
            setattr(settings, name, value)
    settings.property_unset("preset")


@bpy.app.handlers.persistent
@errors.guarded
def after_loading(*_):
    """Another file: its settings of 0.1 are adopted."""
    for scene in bpy.data.scenes:
        adopt_scene_settings(scene)
    for owner in bpy.data.objects:
        adopt_preset(owner.openclare)
        adopt_smallest(owner.openclare)
        fill_largest(owner.openclare)
