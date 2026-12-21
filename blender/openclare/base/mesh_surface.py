"""The surface of a mesh as the tools of the loops read it: the mesh as it
is seen (`seen_of`), its tree (`surface_tree`), its cut for Ring Loop
(`cut_surface`), its hard edges for the Edge snap (`hard_edges`), the
engine's surface the loops are laid on (`paper_of`, `laying`), and the step
of the object the tools measure by (`step_of`). Read once for each shape of
the object (`generations`) and kept in `SURFACE`. Nothing here needs a
window."""

import math
import threading

import mathutils
import numpy
from mathutils.bvhtree import BVHTree

from . import bezier, cut, edge_snap, engine, generations, views

# How far a loop of Ring Loop may pass from the surface under the line, as
# a share of the diagonal of the box of the object.
STEP_SHARE = 0.01
# What was read of the surface last: the key it was read for, its tree, for
# Ring Loop its `CutSurface`, for the Edge snap its `HardEdges`, and the
# engine's surface the loops are laid on (`paper_of`).
SURFACE = {"key": None, "tree": None, "cut": None, "edges": None, "edges_key": None, "paper": None}
# How many positions the key of the shape samples.
KEY_SAMPLES = 64


def shape_key(owner, mesh):
    """What tells the shape of `owner` changed, its evaluated mesh being
    `mesh`, at no cost on a big mesh: the changes of shape counted by the
    preview, the sizes of the mesh, and a few of its positions."""
    count = len(mesh.vertices)
    sample = tuple(tuple(mesh.vertices[index].co) for index in range(0, count, max(1, count // KEY_SAMPLES)))
    return owner.name, count, len(mesh.polygons), generations.generation_of(owner.name), sample


def seen_of(owner, depsgraph):
    """What the loops of `owner` lie on: in Edit Mode its own mesh, brought
    up to date from the edit mesh by whoever reads it then (`anchor.seen`),
    for the evaluated one keeps the shape from before the edit; otherwise
    its shape as it is seen (`views.evaluated`)."""
    if owner.mode == "EDIT":
        return owner
    return views.evaluated(owner, depsgraph)


def surface_tree(context, owner):
    """The BVH tree of `owner` as it is seen, in its own space; built again
    only when its shape changed."""
    depsgraph = context.evaluated_depsgraph_get()
    seen = seen_of(owner, depsgraph)
    key = shape_key(owner, seen.data)
    if SURFACE["key"] != key or SURFACE["tree"] is None:
        # While a model of its remesh is shown, the object's own mesh.
        tree = BVHTree.FromObject(owner, depsgraph) if seen is not owner else tree_of(owner.data)
        SURFACE.update(key=key, tree=tree, cut=None, edges=None, edges_key=None, paper=None)
    return SURFACE["tree"]


def tree_of(mesh):
    """The BVH tree of `mesh`, its faces indexed as in it."""
    positions = numpy.empty(3 * len(mesh.vertices), numpy.float64)
    mesh.vertices.foreach_get("co", positions)
    corners = numpy.empty(len(mesh.loops), numpy.int64)
    mesh.loops.foreach_get("vertex_index", corners)
    starts = numpy.empty(len(mesh.polygons), numpy.int64)
    mesh.polygons.foreach_get("loop_start", starts)
    faces = numpy.split(corners, starts[1:]) if len(starts) else []
    return BVHTree.FromPolygons(positions.reshape(-1, 3).tolist(), [face.tolist() for face in faces])


class CutSurface:
    """What Ring Loop cuts: positions (64-bit floats) and triangles, and the
    spheres round the triangles (`cut.bounds`), made the first time they are
    needed, in whichever thread needs them first: on a big mesh, the thread
    of the cut, while the mouse moves on."""

    def __init__(self, positions, triangles, polygons=None):
        self.positions, self.triangles = positions, triangles
        # The face of the mesh each triangle is of, in order (`anchor`).
        self.polygons = polygons
        self.bounds, self.lock = None, threading.Lock()

    def spheres(self):
        with self.lock:
            if self.bounds is None:
                self.bounds = cut.bounds(self.positions, self.triangles)
        return self.bounds


def cut_surface(context, owner):
    """The `CutSurface` of `owner` as it is seen: read once per shape, with
    the tree."""
    surface_tree(context, owner)
    if SURFACE["cut"] is None:
        mesh = seen_of(owner, context.evaluated_depsgraph_get()).data
        positions = numpy.empty(3 * len(mesh.vertices), numpy.float32)
        mesh.vertices.foreach_get("co", positions)
        mesh.calc_loop_triangles()
        triangles = numpy.empty(3 * len(mesh.loop_triangles), numpy.int32)
        mesh.loop_triangles.foreach_get("vertices", triangles)
        polygons = numpy.empty(len(mesh.loop_triangles), numpy.int32)
        mesh.loop_triangles.foreach_get("polygon_index", polygons)
        SURFACE["cut"] = CutSurface(positions.reshape(-1, 3).astype(numpy.float64), triangles.reshape(-1, 3), polygons)
    return SURFACE["cut"]


def welded(positions, triangles):
    """`positions` and `triangles` with the vertices at the very same place
    made one: a mesh split along its seams, as many imported ones are, is
    then one sheet that a curve rolls across, not pieces whose borders stop
    it. The triangles keep their order."""
    if not len(positions):
        return positions, triangles
    kept, index = numpy.unique(positions, axis=0, return_inverse=True)
    if len(kept) == len(positions):
        return positions, triangles
    return kept, index.reshape(-1)[triangles]


def paper_of(context, owner):
    """The engine's surface of `owner` as it is seen (`engine.Surface`), on
    which a loop is laid as on a sheet of paper: taken in once per shape,
    with the tree."""
    surface = cut_surface(context, owner)
    if SURFACE["paper"] is None:
        positions, triangles = welded(surface.positions, surface.triangles)
        positions = numpy.ascontiguousarray(positions, numpy.float32).reshape(-1)
        triangles = numpy.ascontiguousarray(triangles, numpy.uint32).reshape(-1)
        SURFACE["paper"] = engine.Surface(positions.ctypes.data, len(positions) // 3, triangles.ctypes.data, len(triangles) // 3)
    return SURFACE["paper"]


def laying(context, owner, step):
    """How a curve is laid on `owner`: lay(curve, closed) gives (line, torn).
    Rolled on the surface by the engine, as on a sheet of paper; torn where
    that cannot be done (across a hole of the mesh or between two of its
    pieces, which no walk on it crosses)."""
    paper = paper_of(context, owner)

    def lay(curve, closed):
        return paper.lay(curve, closed, step)

    return lay


def cut_loops(surface, point, normal):
    """The loops the plane cuts on `surface` (`cut_surface`), from the
    triangles it may cross only."""
    near = cut.crossed(surface.spheres(), point, normal)
    return cut.plane_loops(surface.positions, near, point, normal)


# How many times a point is raised toward the side asked for, farther each
# time, before the nearest place is taken whichever way it faces.
RAISES = 6


def surface_of(tree):
    """The surface of `bezier` from a BVH tree. A nearest place that faces
    away from the side asked for is looked for again from the point raised
    toward that side, so that only a few nearest places are asked of the
    tree, however dense it is."""

    def surface(point, facing=None):
        place, normal, _, gap = tree.find_nearest(mathutils.Vector(point))
        if place is None:
            return tuple(point), tuple(facing or (0.0, 0.0, 1.0))
        if facing is not None and normal.dot(mathutils.Vector(facing)) < -0.2:
            side = mathutils.Vector(facing)
            rise = max(gap, 1e-9)
            for _ in range(RAISES):
                other, way, _, _ = tree.find_nearest(mathutils.Vector(point) + side * rise)
                if way.dot(side) >= -0.2:
                    return tuple(other), tuple(way)
                rise *= 2.0
        return tuple(place), tuple(normal)

    return surface


def step_of(owner):
    """A hundredth of the size of `owner`, in its space."""
    corners = [mathutils.Vector(corner) for corner in owner.bound_box]
    diagonal = max((a - b).length for a in corners for b in corners)
    return max(diagonal * STEP_SHARE, 1e-6)


class HardEdges:
    """The edges of `owner` as it is seen, modifiers applied, that the snap
    to hard edges and Pull to Hard Edges keep to: the positions, in the
    space of `owner`, and the pairs of vertices of those edges. They are the
    edges where the mesh folds (`edge_snap.feature_edges`), or, when `given`
    gives some, those it gives in place of the folds, as the hard edges
    found on the forms of a sculpt; the edges marked sharp and the borders
    always."""

    def __init__(self, context, owner, given=None):
        depsgraph = context.evaluated_depsgraph_get()
        evaluated = views.evaluated(owner, depsgraph)
        mesh = evaluated.to_mesh()
        try:
            positions = numpy.empty(3 * len(mesh.vertices))
            mesh.vertices.foreach_get("co", positions)
            edges = numpy.empty(2 * len(mesh.edges), dtype=numpy.int32)
            mesh.edges.foreach_get("vertices", edges)
            loop_edges = numpy.empty(len(mesh.loops), dtype=numpy.int32)
            mesh.loops.foreach_get("edge_index", loop_edges)
            totals = numpy.empty(len(mesh.polygons), dtype=numpy.int32)
            mesh.polygons.foreach_get("loop_total", totals)
            starts = numpy.empty(len(mesh.polygons), dtype=numpy.int32)
            mesh.polygons.foreach_get("loop_start", starts)
            # The face of each corner: the corners of a face follow its start.
            loop_faces = numpy.zeros(len(mesh.loops), dtype=numpy.int64)
            loop_faces[numpy.repeat(starts, totals) + _within(totals)] = numpy.repeat(
                numpy.arange(len(mesh.polygons)), totals)
            normals = numpy.empty(3 * len(mesh.polygons))
            mesh.polygons.foreach_get("normal", normals)
            sharp = None
            attribute = mesh.attributes.get("sharp_edge")
            if attribute is not None and attribute.domain == "EDGE" and attribute.data_type == "BOOLEAN":
                sharp = numpy.zeros(len(mesh.edges), dtype=bool)
                attribute.data.foreach_get("value", sharp)
            edges = edges.reshape(-1, 2)
            # With edges given, the folds are theirs: only the marks and the
            # borders are read here.
            angle = math.pi if given is not None else edge_snap.EDGE_ANGLE
            mask = edge_snap.feature_edges(edges, loop_edges, loop_faces, normals.reshape(-1, 3), sharp, angle)
            positions = positions.reshape(-1, 3)
            edges = edges[mask]
        finally:
            evaluated.to_mesh_clear()
        if given is not None:
            more, pairs = given
            more = numpy.asarray(more, dtype=float).reshape(-1, 3)
            pairs = numpy.asarray(pairs, dtype=numpy.int64).reshape(-1, 2)
            edges = numpy.concatenate([edges.astype(numpy.int64), pairs + len(positions)])
            positions = numpy.concatenate([positions, more])
        self.positions = positions
        self.edges = edges
        self.corners = edge_snap.corners(self.edges)


def _within(totals):
    """For each corner of the faces of `totals` corners, its place in its face."""
    starts = numpy.repeat(numpy.cumsum(totals) - totals, totals)
    return numpy.arange(int(totals.sum())) - starts


def hard_edges(context, owner, given=None):
    """The `HardEdges` of `owner`, read again only when its shape changed or
    what `given` gives did. `given(owner)` gives None, or (key, find):
    find() gives hard edges found otherwise, (positions, pairs) in the space
    of `owner`, which take the place of the folds of its mesh; `key` says
    what they were found on. A find that fails leaves the folds."""
    surface_tree(context, owner)
    offered = given(owner) if given is not None else None
    key = None if offered is None else offered[0]
    if SURFACE["edges"] is None or SURFACE["edges_key"] != key:
        found = None
        if offered is not None:
            try:
                found = offered[1]()
            except engine.EngineError:
                found = None
        SURFACE["edges"] = HardEdges(context, owner, found)
        SURFACE["edges_key"] = key
    return SURFACE["edges"]
