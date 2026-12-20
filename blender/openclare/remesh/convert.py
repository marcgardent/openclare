"""The edges of an object that Convert to Mesh Overlay makes curves of
(`lines_of`), each kind on its own: the hard edges, found by their angle at
the size of the quads the settings ask for now; the edges marked sharp; the
edges marked as seams. The edges are joined into runs (`edges.chains_of`),
one curve each. The curves are written by the overlay
(`mesh_overlay.convert`), which `bridge` gives these sources."""

import math

import bpy
import numpy

from ..base import engine
from ..base.objects import stretch_of
from . import shown
from .edges import chains_of, marked_seams, marked_sharp
from .request import engine_input, engine_settings_of
from .settings import BASE_PRESET

# The kinds of edges, as the popup lists them: (identifier, name, what it
# is, the marks of the curves made of them: sharp, seam, and whether they
# are locked). The curves hold as the edges they were made of held: those
# marked sharp locked, kept exactly whatever their angle; the hard edges
# and the seams free, the quads letting go of one where they cannot follow.
SOURCES = (
    ("HARD", "Hard Edges", "The edges sharper than the angle that the quads asked for now would follow: plain "
     "free curves, since the result carries only the Sharp marks the artist set", (False, False, False)),
    ("SHARP", "Marked Sharp", "The edges marked sharp: locked curves marked Sharp", (True, False, True)),
    ("SEAMS", "Marked Seams", "The edges marked as seams: free curves marked Seam", (False, True, False)),
)
MARKS = {key: marks[:2] for key, _, _, marks in SOURCES}
NAMES = {key: name for key, name, _, _ in SOURCES}
# The angle of the hard edges when none is given: that of the presets.
ANGLE = math.radians(30.0)


def runs(positions, pairs):
    """The edges given as `pairs` of vertices at `positions`, joined into
    runs: (points, closed) each."""
    if pairs is None or not len(pairs):
        return []
    return [(positions[run].copy(), closed) for run, closed in chains_of(pairs) if len(run) >= 2]


def positions_of(mesh):
    positions = numpy.empty(3 * len(mesh.vertices), numpy.float32)
    mesh.vertices.foreach_get("co", positions)
    return positions.reshape(-1, 3)


def hard_edges(owner, depsgraph, angle=ANGLE):
    """The hard edges of `owner` sharper than `angle` (in radians) the quads
    asked for now would follow, and those left out as too small for them:
    (positions, kept pairs, left out pairs), on the object with its
    modifiers, in the space of the object."""
    evaluated = shown.evaluated(owner, depsgraph)
    source = evaluated.to_mesh()
    try:
        settings, density = engine_settings_of(owner, evaluated, source)
        settings["edge_angle"] = round(math.degrees(angle), 4)
        stretch = stretch_of(owner)
        given = engine_input(source, BASE_PRESET, settings, density, copy=True, stretch=stretch)
        vertices, triangles, corners = given.counts
        finder = engine.HardEdgeFinder(
            given.addresses[0], vertices, given.addresses[1], triangles, given.addresses[2], corners
        )
        kept, left_out = finder.find(BASE_PRESET, settings, density)
        positions = given.kept[0].reshape(-1, 3)
        if stretch is not None:
            positions = positions / stretch
        return positions, kept, left_out
    finally:
        evaluated.to_mesh_clear()


def marked_of(mesh, kind):
    """The edges of `mesh` marked as `kind` says ("SHARP" or "SEAMS"), two
    vertices each; None if there are none."""
    return marked_sharp(mesh) if kind == "SHARP" else marked_seams(mesh)


def middles(positions, pairs):
    """The middles of the edges given as `pairs` of vertices at `positions`,
    rounded so that one edge read on two meshes gives the same."""
    ends = positions[numpy.asarray(pairs, numpy.int64).reshape(-1, 2)]
    return numpy.round(0.5 * (ends[:, 0] + ends[:, 1]), 5)


def apart_from(positions, pairs, mesh, without):
    """The edges `pairs` at `positions` but those that are also among the
    edges of `mesh` marked as the kinds `without` say: two curves along one
    edge would pull the quads two ways."""
    if pairs is None or not len(pairs) or not without:
        return pairs
    taken = set()
    for kind in without:
        marked = marked_of(mesh, kind)
        if marked is not None:
            taken.update(map(tuple, middles(positions_of(mesh), marked).tolist()))
    if not taken:
        return pairs
    keep = numpy.array([tuple(m) not in taken for m in middles(positions, pairs).tolist()], bool)
    return numpy.asarray(pairs).reshape(-1, 2)[keep].ravel()


def lines_of(owner, kind, angle=None, depsgraph=None, without=()):
    """The curves Convert to Mesh Overlay makes of the edges of `owner` of
    `kind` ("HARD", "SHARP" or "SEAMS"): (points, closed) each, in the space
    of the object, leaving out the edges also marked as the kinds `without`
    say. The hard edges are those sharper than `angle`; the marked edges
    are read on its own mesh, as the remesh read its marks."""
    mesh = owner.data
    if kind == "HARD":
        positions, kept, _ = hard_edges(owner, depsgraph or bpy.context.evaluated_depsgraph_get(),
                                        ANGLE if angle is None else angle)
        return runs(positions, apart_from(positions, kept, mesh, without))
    positions = positions_of(mesh)
    pairs = marked_of(mesh, kind)
    return runs(positions, apart_from(positions, pairs, mesh, [one for one in without if one != kind]))
