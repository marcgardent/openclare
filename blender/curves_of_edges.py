"""Curves made of the edges of an object, hard, marked sharp or marked as
seams, in a new Mesh Overlay: what the tests draw their curves with."""

import math

import numpy

from openclare.mesh_overlay import convert as overlay_convert, loops
from openclare.remesh import convert
from openclare.remesh.edges import marked_seams, marked_sharp

NAMES = {"HARD": "Hard Edges", "SHARP": "Marked Sharp", "SEAMS": "Marked Seams"}


def positions_of(mesh):
    positions = numpy.empty(3 * len(mesh.vertices), numpy.float32)
    mesh.vertices.foreach_get("co", positions)
    return positions.reshape(-1, 3)


def middles(positions, pairs):
    ends = positions[numpy.asarray(pairs, numpy.int64).reshape(-1, 2)]
    return numpy.round(0.5 * (ends[:, 0] + ends[:, 1]), 5)


def lines_of(owner, kind, angle=None, without=()):
    """The curves of the edges of `owner` of `kind`: (points, closed) each,
    leaving out those also marked as the kinds `without` say."""
    mesh = owner.data
    marked = {"SHARP": marked_sharp, "SEAMS": marked_seams}
    if kind == "HARD":
        positions, pairs, _ = convert.hard_edges(
            owner, __import__("bpy").context.evaluated_depsgraph_get(), convert.ANGLE if angle is None else angle)
    else:
        positions, pairs = positions_of(mesh), marked[kind](mesh)
    if pairs is None or not len(pairs):
        return []
    taken = set()
    for other in without:
        edges = marked[other](mesh)
        if other != kind and edges is not None:
            taken.update(map(tuple, middles(positions_of(mesh), edges).tolist()))
    if taken:
        keep = numpy.array([tuple(m) not in taken for m in middles(positions, pairs).tolist()], bool)
        pairs = numpy.asarray(pairs).reshape(-1, 2)[keep].ravel()
    return convert.runs(positions, pairs)


def write(owner, kind, angle=None, without=()):
    """Writes the curves of `lines_of` into a new overlay, locked, followed by
    the remesh; returns (the overlay, how many), (None, 0) for no curve."""
    values = {"sharp": kind == "SHARP", "seam": kind == "SEAMS", "locked": True}
    lines = overlay_convert.reaching(owner, lines_of(owner, kind, angle, without), loops.NO_OVERLAY)
    if not lines:
        return None, 0
    return overlay_convert.write_curves(owner, NAMES[kind], [
        (f"{NAMES[kind]} {k + 1}", points, closed, values) for k, (points, closed) in enumerate(lines)
    ]), len(lines)
