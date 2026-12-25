"""Edges of a mesh given as pairs of vertices: found in the mesh, marked
(sharp, seam, crease), and told apart by whether they lie along lines."""

from collections import defaultdict

import numpy


# Where a mesh keeps what is read of it whole, by name: (its attribute and
# the value read of it, their type, how many for each element, the elements and
# their documented property). The
# attribute is copied at once, the property read element by element, fifty
# times slower.
ARRAYS = {
    "positions": ("position", "vector", numpy.float32, 3, "vertices", "co"),
    "ends": (".edge_verts", "value", numpy.int32, 2, "edges", "vertices"),
    "sharp": ("sharp_edge", "value", numpy.bool_, 1, "edges", "use_edge_sharp"),
    "seam": ("uv_seam", "value", numpy.bool_, 1, "edges", "use_seam"),
    "corner_vertices": (".corner_vert", "value", numpy.int32, 1, "loops", "vertex_index"),
    "corner_edges": (".corner_edge", "value", numpy.int32, 1, "loops", "edge_index"),
    "materials": ("material_index", "value", numpy.int32, 1, "polygons", "material_index"),
}

# Those a mesh has no attribute for while no element has any.
MARKS = ("sharp", "seam", "materials")


def array_of(mesh, name):
    """One of `ARRAYS` of `mesh`, flat."""
    called, value, kind, width, collection, prop = ARRAYS[name]
    elements = getattr(mesh, collection)
    found = numpy.zeros(width * len(elements), kind)
    if not len(elements):
        return found
    attribute = mesh.attributes.get(called)
    if attribute is not None and len(attribute.data) == len(elements) and hasattr(attribute.data[0], value):
        attribute.data.foreach_get(value, found)
    elif name not in MARKS or attribute is not None:
        elements.foreach_get(prop, found)
    return found


def marked_sharp(mesh):
    """The edges of `mesh` marked sharp, two vertices each, as unsigned 32-bit
    numbers; None if there are none."""
    attribute = mesh.attributes.get("sharp_edge")
    if attribute is None or attribute.domain != "EDGE" or not len(mesh.edges):
        return None
    sharp = numpy.zeros(len(mesh.edges), bool)
    attribute.data.foreach_get("value", sharp)
    if not sharp.any():
        return None
    ends = numpy.empty(2 * len(mesh.edges), numpy.int32)
    mesh.edges.foreach_get("vertices", ends)
    return ends.reshape(-1, 2)[sharp].astype(numpy.uint32).ravel()


def marked_seams(mesh):
    """The edges of `mesh` marked as seams, two vertices each, as unsigned
    32-bit numbers; None if there are none."""
    if not len(mesh.edges):
        return None
    seam = numpy.zeros(len(mesh.edges), bool)
    mesh.edges.foreach_get("use_seam", seam)
    if not seam.any():
        return None
    ends = numpy.empty(2 * len(mesh.edges), numpy.int32)
    mesh.edges.foreach_get("vertices", ends)
    return ends.reshape(-1, 2)[seam].astype(numpy.uint32).ravel()


def edges_between_materials(mesh, slots):
    """The numbers of the edges of `mesh` two faces of different materials
    meet at; `slots` says of each slot a number that two slots share when
    they hold the same material."""
    if len(slots) < 2 or not len(mesh.polygons):
        return numpy.zeros(0, numpy.int64)
    of_face, sizes = array_of(mesh, "materials"), numpy.empty(len(mesh.polygons), numpy.int32)
    if (of_face == of_face[0]).all():
        return numpy.zeros(0, numpy.int64)
    mesh.polygons.foreach_get("loop_total", sizes)
    # A face whose slot is not there has the last one, as Blender draws it.
    of_corner = numpy.repeat(numpy.asarray(slots)[numpy.clip(of_face, 0, len(slots) - 1)], sizes)
    edge = array_of(mesh, "corner_edges")
    order = numpy.argsort(edge, kind="stable")
    edge, material = edge[order], of_corner[order]
    return numpy.unique(edge[1:][(edge[1:] == edge[:-1]) & (material[1:] != material[:-1])])


def branches_of(pairs, marks=None):
    """The vertices where the edges given as `pairs` of vertices do not go on
    two by two, or, with the `marks` of each edge, go on with others."""
    if not len(pairs):
        return set()
    ends = numpy.asarray(pairs, numpy.int64).ravel()
    order = numpy.argsort(ends, kind="stable")
    vertices, first, count = numpy.unique(ends[order], return_index=True, return_counts=True)
    cut = count != 2
    if marks is not None:
        kind = numpy.repeat(numpy.asarray(marks) @ numpy.array((1, 2)), 2)[order]
        after = numpy.minimum(first + 1, len(kind) - 1)
        cut |= kind[first] != kind[after]
    return set(vertices[cut].tolist())


def chains_of(pairs, cuts=()):
    """The edges given as `pairs` of vertices, joined into runs: each a list
    of vertices and whether it closes on itself. A run ends where the edges
    branch or stop, and at the vertices `cuts`; a ring of edges that never
    branches closes."""
    pairs = numpy.asarray(pairs, numpy.int64).reshape(-1, 2)
    around = defaultdict(list)
    for index, (a, b) in enumerate(pairs):
        around[int(a)].append(index)
        around[int(b)].append(index)
    used = numpy.zeros(len(pairs), bool)

    def walk(start, edge):
        run, at = [start], start
        while True:
            used[edge] = True
            a, b = pairs[edge]
            at = int(b if a == at else a)
            run.append(at)
            if at == start or len(around[at]) != 2 or at in cuts:
                return run
            edge = next((e for e in around[at] if not used[e]), None)
            if edge is None:
                return run

    runs = []
    # From the ends and the branches first, then round what is left: rings.
    for vertex in [v for v, edges in around.items() if len(edges) != 2 or v in cuts] + list(around):
        for edge in around[vertex]:
            if not used[edge]:
                run = walk(vertex, edge)
                closed = len(run) > 2 and run[-1] == run[0]
                runs.append((run[:-1] if closed else run, closed))
    return runs


def edge_keys(mesh, pairs):
    """One number per edge, whichever way round its two vertices are given:
    for the edges of `mesh`, and for those given as `pairs` of vertices."""
    ends = numpy.empty(2 * len(mesh.edges), numpy.int64)
    mesh.edges.foreach_get("vertices", ends)
    ends = numpy.sort(ends.reshape(-1, 2), axis=1)
    wanted = numpy.sort(pairs.astype(numpy.int64).reshape(-1, 2), axis=1)
    count = len(mesh.vertices)
    return ends[:, 0] * count + ends[:, 1], wanted[:, 0] * count + wanted[:, 1]


def flag_edges(mesh, attribute, pairs):
    """Sets the boolean `attribute` of the edges of `mesh` on those given as
    `pairs` of vertices, off on the others."""
    of_mesh, wanted = edge_keys(mesh, pairs)
    flags = numpy.isin(of_mesh, wanted)
    mesh.edges.foreach_set(attribute, flags)
    return int(flags.sum())


def crease_edges(mesh, pairs, weights):
    """Gives the edges of `mesh` given as `pairs` of vertices their crease
    `weights`, what a Subdivision Surface modifier reads; the others get 0."""
    of_mesh, wanted = edge_keys(mesh, pairs)
    order = numpy.argsort(wanted)
    found = numpy.searchsorted(wanted[order], of_mesh)
    found[found >= len(wanted)] = 0
    values = numpy.zeros(len(of_mesh), numpy.float32)
    if len(wanted):
        match = wanted[order][found] == of_mesh
        values[match] = weights[order][found[match]]
    attribute = mesh.attributes.get("crease_edge") or mesh.attributes.new("crease_edge", "FLOAT", "EDGE")
    attribute.data.foreach_set("value", values)
    return int((values > 0).sum())


def mark_curve_edges(mesh, curve_edges, marks, report, sharp_edges=True):
    """Gives the edges of `mesh` along each curve the marks of that curve:
    `curve_edges` as the engine gives them (the edges, and the index of the
    curve of each), `marks` the (sharp, seam) of each curve; the Sharp marks
    only if `sharp_edges`, as Carry Sharp says. They add to the marks
    there."""
    pairs, which = curve_edges
    if not len(which):
        return
    sharp, seam = (numpy.array([m[k] for m in marks], numpy.float32)[which] for k in range(2))
    of_mesh, wanted = edge_keys(mesh, pairs)
    order = numpy.argsort(of_mesh)
    found = order[numpy.searchsorted(of_mesh[order], wanted)]
    for attribute, key, on in (("use_edge_sharp", "curve_sharp_edges", (sharp > 0) & sharp_edges),
                               ("use_seam", "curve_seams", seam > 0)):
        if on.any():
            flags = numpy.zeros(len(mesh.edges), bool)
            mesh.edges.foreach_get(attribute, flags)
            flags[found[on]] = True
            mesh.edges.foreach_set(attribute, flags)
            report[key] = int(on.sum())


def segments_of(mesh, pairs):
    """The edges of `mesh` given as `pairs` of vertices, as their two ends:
    an array of 64-bit floats, two points of three each per edge."""
    positions = numpy.empty(3 * len(mesh.vertices), numpy.float32)
    mesh.vertices.foreach_get("co", positions)
    return positions.reshape(-1, 3).astype(numpy.float64)[pairs.astype(numpy.int64).reshape(-1, 2)]


def along_lines(edges, lines):
    """Which of `edges` lie along `lines`, both as `segments_of` gives them:
    an edge does when its ends and its middle are within a tenth of its
    length of the lines. The edges of a quad mesh along a line of the
    original have their ends on it; one that only meets it at a corner has
    its middle half its length off."""
    found = numpy.zeros(len(edges), bool)
    if not len(edges) or lines is None or not len(lines):
        return found
    lengths = numpy.linalg.norm(edges[:, 1] - edges[:, 0], axis=1)
    cell = float(numpy.median(lengths)) or 1.0
    # The lines, by the cells of a grid they pass through: sampled every
    # half cell, and looked up round each cell of an edge.
    cells = {}
    for k, (a, b) in enumerate(lines):
        steps = max(1, int(numpy.ceil(2.0 * numpy.linalg.norm(b - a) / cell)))
        for t in numpy.linspace(0.0, 1.0, steps + 1):
            cells.setdefault(tuple(numpy.floor((a + t * (b - a)) / cell).astype(int)), set()).add(k)
    around = [(i, j, k) for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (-1, 0, 1)]

    def distance(points, near):
        a, b = lines[near, 0], lines[near, 1]
        along = b - a
        t = numpy.einsum("pnk,nk->pn", points[:, None, :] - a[None], along) / numpy.maximum(
            numpy.einsum("nk,nk->n", along, along), 1e-30
        )
        closest = a[None] + numpy.clip(t, 0.0, 1.0)[..., None] * along[None]
        return numpy.linalg.norm(points[:, None, :] - closest, axis=2).min(axis=1)

    for e, (a, b) in enumerate(edges):
        middle = 0.5 * (a + b)
        at = numpy.floor(middle / cell).astype(int)
        near = set()
        for offset in around:
            near |= cells.get((at[0] + offset[0], at[1] + offset[1], at[2] + offset[2]), set())
        if near:
            gaps = distance(numpy.array([a, middle, b]), numpy.fromiter(near, numpy.int64))
            found[e] = bool((gaps <= 0.1 * lengths[e]).all())
    return found


def marked_lines(source):
    """The edges of `source` marked sharp, as `segments_of` gives them, in
    the space of the object (before `stretch`); None if there are none."""
    pairs = marked_sharp(source)
    return None if pairs is None else segments_of(source, pairs)
