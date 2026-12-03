"""The Edge snap of Draw Curve and Draw Loop: the stroke kept on the hard
edges of the mesh, as on the edges of a cube, instead of on a crease the
rays find near the mouse (the Ridge and Valley snaps).

The edges a stroke may keep to are those where the mesh folds: the two faces
either side of the edge part by more than an angle, or the edge is marked
sharp, or it has a face on one side only (a border). Under the mouse, the
nearest of them on the screen, within the radius of the snap, takes the
point: the point of that edge seen nearest the mouse. Where the stroke passes
from an edge to another one that shares a vertex with it, it goes through
that vertex, so that it turns at the corner of the box instead of cutting
across the face. A corner of the edges (a vertex where other than two of them
meet, as the corner of a cube, or where one ends) seen within the radius
takes the point before any edge: a control point of a loop moved there lands
on the corner itself.

Nothing here knows Blender: the mesh is arrays, the view a matrix and the
size of the region in pixels. So the snap is tested without a window
(test_edge_snap.py).
"""

import math

import numpy

# How much the faces either side of an edge part, at least, for the edge to
# take the stroke: as Blender's Auto Smooth, 30 degrees.
EDGE_ANGLE = math.radians(30.0)


def feature_edges(edges, loop_edges, loop_faces, face_normals, sharp=None, angle=EDGE_ANGLE):
    """Which of `edges` (pairs of vertex indices, an array (E, 2)) take the
    stroke, as a mask of E: those whose faces part by more than `angle`
    (radians), those marked in `sharp` (a mask of E, or None), and the
    borders. `loop_edges` and `loop_faces` give, for each corner of a face,
    its edge and its face; `face_normals` the unit normal of each face."""
    count = len(edges)
    loop_edges = numpy.asarray(loop_edges, dtype=numpy.int64)
    loop_faces = numpy.asarray(loop_faces, dtype=numpy.int64)
    normals = numpy.asarray(face_normals, dtype=float).reshape(-1, 3)
    faces = numpy.bincount(loop_edges, minlength=count)[:count]
    # The faces of each edge, the first and the last met: an edge of two
    # faces has both.
    order = numpy.argsort(loop_edges, kind="stable")
    sorted_edges = loop_edges[order]
    starts = numpy.searchsorted(sorted_edges, numpy.arange(count), side="left")
    ends = numpy.searchsorted(sorted_edges, numpy.arange(count), side="right") - 1
    used = faces > 0
    first = numpy.zeros(count, dtype=numpy.int64)
    last = numpy.zeros(count, dtype=numpy.int64)
    first[used] = loop_faces[order[starts[used]]]
    last[used] = loop_faces[order[ends[used]]]
    cosine = numpy.einsum("ij,ij->i", normals[first], normals[last]) if len(normals) else numpy.ones(count)
    folded = (faces == 2) & (cosine < math.cos(angle))
    mask = folded | (faces == 1)
    if sharp is not None:
        mask |= numpy.asarray(sharp, dtype=bool)[:count]
    return mask


def to_screen(points, matrix, size):
    """`points` (N, 3) through `matrix` (4x4, from the space of the points to
    the clip space of the view) to pixels of a region of `size` (width,
    height): (pixels (N, 2), w (N,)); w is not positive behind the eye."""
    points = numpy.asarray(points, dtype=float).reshape(-1, 3)
    clip = numpy.hstack([points, numpy.ones((len(points), 1))]) @ numpy.asarray(matrix, dtype=float).T
    w = clip[:, 3]
    safe = numpy.where(numpy.abs(w) > 1e-12, w, 1e-12)
    pixels = numpy.empty((len(points), 2))
    pixels[:, 0] = (clip[:, 0] / safe + 1.0) * 0.5 * size[0]
    pixels[:, 1] = (clip[:, 1] / safe + 1.0) * 0.5 * size[1]
    return pixels, w


def nearest_edges(positions, edges, matrix, size, mouse, radius, most=4):
    """The edges seen within `radius` pixels of `mouse`, nearest first, at
    most `most`: a list of (index in `edges`, point of the edge seen nearest
    the mouse, as a tuple in the space of `positions`, distance in pixels).
    `edges` are pairs of indices into `positions`. The point is placed on the
    edge as the view sees it: in perspective, the middle of the edge on the
    screen is not its middle. Edges with an end behind the eye are left out."""
    edges = numpy.asarray(edges, dtype=numpy.int64).reshape(-1, 2)
    if not len(edges):
        return []
    positions = numpy.asarray(positions, dtype=float).reshape(-1, 3)
    pixels, w = to_screen(positions, matrix, size)
    a, b = pixels[edges[:, 0]], pixels[edges[:, 1]]
    wa, wb = w[edges[:, 0]], w[edges[:, 1]]
    along = b - a
    length = numpy.maximum(numpy.einsum("ij,ij->i", along, along), 1e-18)
    mouse = numpy.asarray(mouse, dtype=float)
    t = numpy.clip(numpy.einsum("ij,ij->i", mouse - a, along) / length, 0.0, 1.0)
    gap = numpy.linalg.norm(a + t[:, None] * along - mouse, axis=1)
    seen = (wa > 1e-9) & (wb > 1e-9) & (gap <= radius)
    found = []
    for index in numpy.flatnonzero(seen)[numpy.argsort(gap[seen], kind="stable")][:most]:
        # From the screen back to the edge: t on the screen is t / w over
        # the edge.
        s = t[index] / wb[index] / ((1.0 - t[index]) / wa[index] + t[index] / wb[index])
        start, end = positions[edges[index, 0]], positions[edges[index, 1]]
        found.append((int(index), tuple(float(x) for x in start + s * (end - start)), float(gap[index])))
    return found


def corners(edges):
    """The vertices where other than two of `edges` (pairs of vertex
    indices) meet: the corners of a box, the ends of a lone edge."""
    edges = numpy.asarray(edges, dtype=numpy.int64).reshape(-1)
    if not len(edges):
        return numpy.zeros(0, dtype=numpy.int64)
    vertices, degree = numpy.unique(edges, return_counts=True)
    return vertices[degree != 2]


def nearest_corner(positions, corners_, matrix, size, mouse, radius):
    """The corners (indices into `positions`) seen within `radius` pixels of
    `mouse`, nearest first: a list of (vertex, distance in pixels)."""
    corners_ = numpy.asarray(corners_, dtype=numpy.int64)
    if not len(corners_):
        return []
    pixels, w = to_screen(numpy.asarray(positions, dtype=float).reshape(-1, 3)[corners_], matrix, size)
    gap = numpy.linalg.norm(pixels - numpy.asarray(mouse, dtype=float), axis=1)
    near = numpy.flatnonzero((w > 1e-9) & (gap <= radius))
    return [(int(corners_[k]), float(gap[k])) for k in near[numpy.argsort(gap[near], kind="stable")]]


def corner(before, after):
    """The vertex the edges `before` and `after` (pairs of vertex indices, or
    None) share, where the stroke turns from the one to the other; None if
    they are the same edge, share none, or one is None."""
    if before is None or after is None:
        return None
    shared = set(before) & set(after)
    return shared.pop() if len(shared) == 1 else None
