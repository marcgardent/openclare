"""Where the edges of a computed overlay are sought (`search_of`, `runs`, for
`computed`), and the hard edges of an object, found by their angle at the size
of the quads the settings ask for now. The edges are joined into runs
(`edges.chains_of`), one curve each."""

import math

import bpy
import numpy

from ..base import engine
from ..base.objects import stretch_of
from . import forms, shown
from .edges import chains_of
from .request import engine_input, engine_settings_of
from .settings import BASE_PRESET

def runs(positions, pairs, cuts=()):
    """The edges given as `pairs` of vertices at `positions`, joined into
    runs, cut at the vertices `cuts` too: (points, closed) each."""
    if pairs is None or not len(pairs):
        return []
    return [(positions[run].copy(), closed) for run, closed in chains_of(pairs, cuts) if len(run) >= 2]


# The angle of the hard edges when none is given: that of the presets.
ANGLE = math.radians(30.0)


def search_of(owner, depsgraph, angle=ANGLE, on_forms=True):
    """The search of the hard edges of `owner` sharper than `angle` (in
    radians) the quads asked for now would follow, read from the object
    with its modifiers, or from its forms when it has a Detail Size
    (`forms`), unless `on_forms` is false: (find, forms given), `find()` giving the edges kept and those
    left out as too small for the quads, as pairs of vertices at positions
    it gives too, in the space of the object: those of the forms are where
    they land on the source. Read here, on Blender's thread; `find` may run
    on another: what it reads is copied. The forms given are None, or those
    the search made, to hold once it is done (`forms.hold`)."""
    given = forms.given_of(owner, depsgraph) if on_forms else None
    if given is not None:
        # The density is painted on the source, not on its forms.
        settings, _ = engine_settings_of(owner, None, None, weights=False)
        settings["edge_angle"] = round(math.degrees(angle), 4)

        def find_on_forms():
            finder, positions = forms.finder_of(given)
            kept, left_out = finder.find(BASE_PRESET, settings)
            return kept, left_out, positions

        return find_on_forms, given
    evaluated = shown.evaluated(owner, depsgraph)
    source = evaluated.to_mesh()
    try:
        settings, density = engine_settings_of(owner, evaluated, source)
        settings["edge_angle"] = round(math.degrees(angle), 4)
        stretch = stretch_of(owner)
        given = engine_input(source, BASE_PRESET, settings, density, copy=True, stretch=stretch)
    finally:
        evaluated.to_mesh_clear()
    vertices, triangles, corners = given.counts
    positions = given.kept[0].reshape(-1, 3)
    if stretch is not None:
        positions = positions / stretch

    def find():
        # Here, not before: what the engine works out of a large mesh takes
        # seconds.
        finder = engine.HardEdgeFinder(
            given.addresses[0], vertices, given.addresses[1], triangles, given.addresses[2], corners)
        return (*finder.find(BASE_PRESET, settings, density), positions)

    return find, None


def hard_edges(owner, depsgraph, angle=ANGLE):
    """The hard edges of `owner` sharper than `angle` (in radians) the quads
    asked for now would follow, and those left out as too small for them:
    (positions, kept pairs, left out pairs), on the object with its
    modifiers, or on its forms laid back on it, in the space of the object.
    Forms made for it are held."""
    find, made = search_of(owner, depsgraph, angle)
    kept, left_out, positions = find()
    if made is not None and made.made:
        forms.hold(owner, made, show=False)
    return positions, kept, left_out
