"""The Edge snap without Blender: a cube and a flat grid as arrays, seen
through a view matrix. Run with python3 blender/test_edge_snap.py (make
test-trace)."""

import importlib.util
import math
import pathlib

import numpy

HERE = pathlib.Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("edge_snap", HERE / "openclare" / "base" / "edge_snap.py")
edge_snap = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(edge_snap)


def mesh(positions, faces):
    """Edges, corners of faces (edge, face) and face normals of a mesh given
    by its faces, as Blender's arrays give them."""
    positions = numpy.asarray(positions, dtype=float)
    keys, edges, loop_edges, loop_faces, normals = {}, [], [], [], []
    for face_index, face in enumerate(faces):
        for a, b in zip(face, face[1:] + face[:1]):
            key = (min(a, b), max(a, b))
            if key not in keys:
                keys[key] = len(edges)
                edges.append(key)
            loop_edges.append(keys[key])
            loop_faces.append(face_index)
        p = positions[list(face)]
        normal = numpy.cross(p[1] - p[0], p[2] - p[0])
        normals.append(normal / numpy.linalg.norm(normal))
    return numpy.asarray(edges), loop_edges, loop_faces, numpy.asarray(normals)


CUBE = [(x, y, z) for x in (-1.0, 1.0) for y in (-1.0, 1.0) for z in (-1.0, 1.0)]
# Outward faces of the cube: vertex index = 4x + 2y + z, each 0 or 1.
CUBE_FACES = [[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]]


def subdivided_cube(n):
    """A cube of n x n quads a side: its inner edges are flat."""
    index, positions, faces = {}, [], []

    def vertex(p):
        key = tuple(round(c, 9) for c in p)
        if key not in index:
            index[key] = len(positions)
            positions.append(key)
        return index[key]

    for axis in range(3):
        for side in (-1.0, 1.0):
            u, v = [k for k in range(3) if k != axis]
            for i in range(n):
                for j in range(n):
                    corners = []
                    for di, dj in ((0, 0), (1, 0), (1, 1), (0, 1)):
                        p = [0.0, 0.0, 0.0]
                        p[axis] = side
                        p[u] = -1.0 + 2.0 * (i + di) / n
                        p[v] = -1.0 + 2.0 * (j + dj) / n
                        corners.append(vertex(p))
                    # Outward: the order flips with the side and the axis.
                    if (side > 0) != (axis == 1):
                        corners.reverse()
                    faces.append(corners)
    return positions, faces


def look_at(eye, target, size, fov=math.radians(50.0)):
    """The clip matrix of a perspective view from `eye` to `target`."""
    eye, target = numpy.asarray(eye, float), numpy.asarray(target, float)
    forward = target - eye
    forward /= numpy.linalg.norm(forward)
    right = numpy.cross(forward, (0.0, 0.0, 1.0))
    right /= numpy.linalg.norm(right)
    up = numpy.cross(right, forward)
    view = numpy.eye(4)
    view[0, :3], view[1, :3], view[2, :3] = right, up, -forward
    view[:3, 3] = -view[:3, :3] @ eye
    near, far, aspect = 0.1, 100.0, size[0] / size[1]
    f = 1.0 / math.tan(fov / 2.0)
    projection = numpy.zeros((4, 4))
    projection[0, 0], projection[1, 1] = f / aspect, f
    projection[2, 2], projection[2, 3] = (far + near) / (near - far), 2.0 * far * near / (near - far)
    projection[3, 2] = -1.0
    return projection @ view


SIZE = (800.0, 600.0)

# The cube: its twelve edges take the stroke, and only they.
edges, loop_edges, loop_faces, normals = mesh(CUBE, CUBE_FACES)
mask = edge_snap.feature_edges(edges, loop_edges, loop_faces, normals)
assert mask.sum() == 12, mask

# A cube of 4 x 4 quads a side: the edges of the box, 12 x 4, and none of
# the flat ones inside the faces.
positions, faces = subdivided_cube(4)
edges4, loop_edges4, loop_faces4, normals4 = mesh(positions, faces)
mask4 = edge_snap.feature_edges(edges4, loop_edges4, loop_faces4, normals4)
assert mask4.sum() == 48, mask4.sum()
for a, b in edges4[mask4]:
    pa, pb = numpy.asarray(positions[a]), numpy.asarray(positions[b])
    # On an edge of the box: two coordinates at +-1 for both ends.
    assert (numpy.abs(numpy.abs(pa) - 1.0) < 1e-9).sum() >= 2 and (numpy.abs(numpy.abs(pb) - 1.0) < 1e-9).sum() >= 2

# Marked sharp: a flat edge takes the stroke too. A border always does.
flat = int(numpy.flatnonzero(~mask4)[0])
sharp = numpy.zeros(len(edges4), bool)
sharp[flat] = True
assert edge_snap.feature_edges(edges4, loop_edges4, loop_faces4, normals4, sharp)[flat]
grid_edges, grid_loop_edges, grid_loop_faces, grid_normals = mesh(
    [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], [[0, 1, 2, 3]])
assert edge_snap.feature_edges(grid_edges, grid_loop_edges, grid_loop_faces, grid_normals).all()

# Seen from a corner, a point of the screen near the middle of an edge
# snaps onto that edge, and the point is on it in 3D.
matrix = look_at((4.0, 3.0, 2.5), (0.0, 0.0, 0.0), SIZE)
pixels, w = edge_snap.to_screen(CUBE, matrix, SIZE)
assert (w > 0).all()
top_front = [k for k, (a, b) in enumerate(edges) if {a, b} == {5, 7}][0]  # x = 1, z = 1, y from -1 to 1
middle = (pixels[5] + pixels[7]) / 2.0
mouse = middle + numpy.array([3.0, -4.0])
found = edge_snap.nearest_edges(CUBE, edges[mask], matrix, SIZE, mouse, 15.0)
assert found and found[0][0] == top_front, found
point = numpy.asarray(found[0][1])
assert abs(point[0] - 1.0) < 1e-9 and abs(point[2] - 1.0) < 1e-9 and -1.0 <= point[1] <= 1.0, point
# Perspective: the point is where the edge is seen under the mouse, not at
# the same share of it as on the screen.
seen = edge_snap.to_screen([point], matrix, SIZE)[0][0]
direction = (pixels[7] - pixels[5]) / numpy.linalg.norm(pixels[7] - pixels[5])
foot = pixels[5] + numpy.dot(mouse - pixels[5], direction) * direction
assert numpy.linalg.norm(seen - foot) < 1e-6, (seen, foot)

# Too far from every edge: nothing.
assert edge_snap.nearest_edges(CUBE, edges[mask], matrix, SIZE, (5.0, 5.0), 15.0) == []

# An edge behind the eye is left out.
behind = look_at((0.0, 0.0, 0.0), (5.0, 0.0, 0.0), SIZE)
assert edge_snap.nearest_edges([(-1, 0, 0), (-2, 0, 0)], [(0, 1)], behind, SIZE, (400.0, 300.0), 1e6) == []

# The corner of two edges is their shared vertex; none for the same edge,
# for edges apart, or from nothing.
assert edge_snap.corner((5, 7), (7, 3)) == 7
assert edge_snap.corner((5, 7), (7, 5)) is None
assert edge_snap.corner((5, 7), (0, 1)) is None
assert edge_snap.corner(None, (0, 1)) is None

# The corners of the hard edges: the eight of the cube, and of the cube cut
# in four too (the vertices in the middle of its edges are not corners).
assert sorted(edge_snap.corners(edges[mask])) == list(range(8))
assert len(edge_snap.corners(edges4[mask4])) == 8
assert sorted(edge_snap.corners([(0, 1)])) == [0, 1]
# Near the corner 7 on the screen: it, not the edges, within the radius.
near = edge_snap.nearest_corner(CUBE, edge_snap.corners(edges[mask]), matrix, SIZE, pixels[7] + (5.0, 2.0), 15.0)
assert near and near[0][0] == 7, near
assert edge_snap.nearest_corner(CUBE, edge_snap.corners(edges[mask]), matrix, SIZE, middle, 15.0) == []

print("edge snap: ok")
