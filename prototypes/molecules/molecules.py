"""Molecules on a surface: points seeded by geodesic farthest-point sampling relax like the atoms of a
two-dimensional crystal, then the crystal is read back as a mesh.

Each point carries an orientation with k arms (k = 4 gives quads, k = 6 gives triangles, k = 0 is a
plain repulsive particle with no arms). Two points interact only when they are close along the surface
(a geodesic gate), so the material never bonds across a gap, such as between two fingers.

The prototype stands apart from the openclare engine: it reads an OBJ, writes an OBJ and a JSON of
measures, and nothing else.
"""

import json
import math
import time

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree


# ----------------------------------------------------------------------------------------------
# Surface


def load_obj(path):
    vertices, faces = [], []
    with open(path) as handle:
        for line in handle:
            if line.startswith("v "):
                vertices.append([float(x) for x in line.split()[1:4]])
            elif line.startswith("f "):
                corners = [int(token.split("/")[0]) for token in line.split()[1:]]
                corners = [c - 1 if c > 0 else len(vertices) + c for c in corners]
                for i in range(1, len(corners) - 1):
                    faces.append([corners[0], corners[i], corners[i + 1]])
    return np.array(vertices, float), np.array(faces, np.int64)


def subdivide_linear(vertices, faces):
    """Split every triangle in four at the edge midpoints, without moving anything."""
    edges = np.sort(np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]]), axis=1)
    unique, inverse = np.unique(edges, axis=0, return_inverse=True)
    midpoints = 0.5 * (vertices[unique[:, 0]] + vertices[unique[:, 1]])
    n, f = len(vertices), len(faces)
    m = n + inverse.reshape(3, f).T
    a, b, c = faces.T
    ab, bc, ca = m[:, 0], m[:, 1], m[:, 2]
    new_faces = np.concatenate(
        [np.stack(t, 1) for t in ([a, ab, ca], [ab, b, bc], [ca, bc, c], [ab, bc, ca])]
    )
    return np.vstack([vertices, midpoints]), new_faces


def icosphere(levels):
    t = (1 + 5 ** 0.5) / 2
    v = np.array(
        [[-1, t, 0], [1, t, 0], [-1, -t, 0], [1, -t, 0], [0, -1, t], [0, 1, t], [0, -1, -t],
         [0, 1, -t], [t, 0, -1], [t, 0, 1], [-t, 0, -1], [-t, 0, 1]], float)
    f = np.array(
        [[0, 11, 5], [0, 5, 1], [0, 1, 7], [0, 7, 10], [0, 10, 11], [1, 5, 9], [5, 11, 4],
         [11, 10, 2], [10, 7, 6], [7, 1, 8], [3, 9, 4], [3, 4, 2], [3, 2, 6], [3, 6, 8], [3, 8, 9],
         [4, 9, 5], [2, 4, 11], [6, 2, 10], [8, 6, 7], [9, 8, 1]])
    for _ in range(levels):
        v, f = subdivide_linear(v, f)
        v /= np.linalg.norm(v, axis=1, keepdims=True)
    return v, f


def torus(major=1.0, minor=0.4, nu=160, nv=64):
    u, w = np.meshgrid(np.arange(nu) * 2 * np.pi / nu, np.arange(nv) * 2 * np.pi / nv, indexing="ij")
    x = (major + minor * np.cos(w)) * np.cos(u)
    y = (major + minor * np.cos(w)) * np.sin(u)
    z = minor * np.sin(w)
    vertices = np.stack([x, y, z], -1).reshape(-1, 3)
    i, j = np.meshgrid(np.arange(nu), np.arange(nv), indexing="ij")
    a = i * nv + j
    b = ((i + 1) % nu) * nv + j
    c = ((i + 1) % nu) * nv + (j + 1) % nv
    d = i * nv + (j + 1) % nv
    faces = np.concatenate([np.stack([a, b, c], -1).reshape(-1, 3), np.stack([a, c, d], -1).reshape(-1, 3)])
    return vertices, faces


def hairpin(radius=0.2, gap=0.03, length=2.0, nu=320, nv=48):
    """A closed tube along a stadium: two long straight parts, side by side, almost touching (the gap
    is a fraction of a cell), far apart along the surface. Two fingers pressed together."""
    d = 2 * radius + gap  # distance between the axes of the straight parts
    straight, turn = length, math.pi * d / 2
    total = 2 * straight + 2 * turn
    s = np.arange(nu) * total / nu

    def centre(t):
        t = t % total
        if t < straight:
            return np.array([t - length / 2, -d / 2, 0]), np.array([1.0, 0, 0])
        t -= straight
        if t < turn:
            a = -math.pi / 2 + t / (d / 2)
            return np.array([length / 2 + d / 2 * math.cos(a), d / 2 * math.sin(a), 0]), np.array([-math.sin(a), math.cos(a), 0])
        t -= turn
        if t < straight:
            return np.array([length / 2 - t, d / 2, 0]), np.array([-1.0, 0, 0])
        t -= straight
        a = math.pi / 2 + t / (d / 2)
        return np.array([-length / 2 + d / 2 * math.cos(a), d / 2 * math.sin(a), 0]), np.array([-math.sin(a), math.cos(a), 0])

    vertices = []
    for t in s:
        c, tangent = centre(t)
        side = np.cross([0, 0, 1.0], tangent)
        for k in range(nv):
            phi = 2 * math.pi * k / nv
            vertices.append(c + radius * (math.cos(phi) * side + math.sin(phi) * np.array([0, 0, 1.0])))
    i, j = np.meshgrid(np.arange(nu), np.arange(nv), indexing="ij")
    a = i * nv + j
    b = ((i + 1) % nu) * nv + j
    c = ((i + 1) % nu) * nv + (j + 1) % nv
    e = i * nv + (j + 1) % nv
    faces = np.concatenate([np.stack([a, c, b], -1).reshape(-1, 3), np.stack([a, e, c], -1).reshape(-1, 3)])
    return np.array(vertices), faces


def cube(n=40):
    """A cube of side 2 whose faces are fine grids of triangles (sharp edges, known answer)."""
    vertices, faces = [], []
    grid = np.linspace(-1, 1, n + 1)
    for axis in range(3):
        for sign in (-1, 1):
            base = len(vertices)
            for a in grid:
                for b in grid:
                    p = [0.0, 0.0, 0.0]
                    p[axis] = sign
                    p[(axis + 1) % 3] = a
                    p[(axis + 2) % 3] = b
                    vertices.append(p)
            for i in range(n):
                for j in range(n):
                    q = [base + i * (n + 1) + j, base + (i + 1) * (n + 1) + j,
                         base + (i + 1) * (n + 1) + j + 1, base + i * (n + 1) + j + 1]
                    if sign < 0:
                        q = q[::-1]
                    faces.append([q[0], q[1], q[2]])
                    faces.append([q[0], q[2], q[3]])
    vertices = np.array(vertices)
    faces = np.array(faces)
    # weld the seams between the six grids
    keys = np.round(vertices * 1e6).astype(np.int64)
    _, first, inverse = np.unique(keys, axis=0, return_index=True, return_inverse=True)
    return vertices[first], inverse.reshape(-1)[faces]


class Surface:
    def __init__(self, vertices, faces):
        self.vertices = vertices
        self.faces = faces
        a, b, c = (vertices[faces[:, i]] for i in range(3))
        cross = np.cross(b - a, c - a)
        self.face_areas = 0.5 * np.linalg.norm(cross, axis=1)
        self.area = self.face_areas.sum()
        self.face_normals = cross / np.maximum(2 * self.face_areas[:, None], 1e-30)
        normals = np.zeros_like(vertices)
        for i in range(3):
            np.add.at(normals, faces[:, i], cross)
        self.vertex_normals = normals / np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-30)
        # graph of the edges, for geodesic distances
        e = np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]])
        e = np.unique(np.sort(e, axis=1), axis=0)
        length = np.linalg.norm(vertices[e[:, 0]] - vertices[e[:, 1]], axis=1)
        n = len(vertices)
        self.graph = coo_matrix(
            (np.concatenate([length, length]), (np.concatenate([e[:, 0], e[:, 1]]), np.concatenate([e[:, 1], e[:, 0]]))),
            shape=(n, n)).tocsr()
        self.mean_edge = length.mean()
        # faces around each face (sharing a vertex), padded with -1, for walking on the surface
        vertex_faces = [[] for _ in range(n)]
        for f, tri in enumerate(faces):
            for v in tri:
                vertex_faces[v].append(f)
        rings = []
        for tri in faces:
            ring = set()
            for v in tri:
                ring.update(vertex_faces[v])
            rings.append(sorted(ring))
        width = max(len(r) for r in rings)
        self.face_ring = np.full((len(faces), width), -1, np.int64)
        for f, r in enumerate(rings):
            self.face_ring[f, : len(r)] = r
        self.centroid_tree = cKDTree((a + b + c) / 3)

    def closest(self, points, faces):
        """Closest points on the given triangles; returns points, barycentrics, squared distances."""
        tri = self.faces[faces]
        return closest_on_triangles(points, self.vertices[tri[..., 0]], self.vertices[tri[..., 1]],
                                    self.vertices[tri[..., 2]])

    def locate(self, points):
        """Faces of points near the surface, from scratch (k nearest centroids)."""
        _, candidates = self.centroid_tree.query(points, k=min(16, len(self.faces)))
        return self._best(points, candidates)

    def walk(self, points, faces, passes=4):
        """Project points that moved a little onto the surface, walking from their former faces."""
        for _ in range(passes):
            candidates = self.face_ring[faces]
            new_faces, projected, bary = self._best(points, candidates)
            if np.array_equal(new_faces, faces):
                break
            faces = new_faces
        return faces, projected, bary

    def _best(self, points, candidates):
        valid = candidates >= 0
        safe = np.where(valid, candidates, 0)
        p = np.broadcast_to(points[:, None, :], safe.shape + (3,))
        q, bary, d2 = self.closest(p.reshape(-1, 3), safe.reshape(-1))
        d2 = d2.reshape(safe.shape)
        d2[~valid] = np.inf
        best = np.argmin(d2, axis=1)
        rows = np.arange(len(points))
        q = q.reshape(safe.shape + (3,))[rows, best]
        bary = bary.reshape(safe.shape + (3,))[rows, best]
        return safe[rows, best], q, bary

    def normal_at(self, faces, bary):
        tri = self.faces[faces]
        n = (self.vertex_normals[tri] * bary[..., None]).sum(1)
        return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-30)

    def anchor(self, faces, bary):
        return self.faces[faces, np.argmax(bary, axis=1)]


def closest_on_triangles(p, a, b, c):
    """Ericson's closest point on a triangle, vectorised; earlier regions win."""
    dot = lambda x, y: np.einsum("ij,ij->i", x, y)
    ab, ac, ap = b - a, c - a, p - a
    d1, d2 = dot(ab, ap), dot(ac, ap)
    bp = p - b
    d3, d4 = dot(ab, bp), dot(ac, bp)
    cp = p - c
    d5, d6 = dot(ab, cp), dot(ac, cp)
    va, vb, vc = d3 * d6 - d5 * d4, d5 * d2 - d1 * d6, d1 * d4 - d3 * d2
    with np.errstate(divide="ignore", invalid="ignore"):
        denom = va + vb + vc
        v = np.where(denom != 0, vb / denom, 1 / 3)
        w = np.where(denom != 0, vc / denom, 1 / 3)
        bary = np.stack([1 - v - w, v, w], 1)
        t = (d4 - d3) / ((d4 - d3) + (d5 - d6))
        m = (va <= 0) & (d4 - d3 >= 0) & (d5 - d6 >= 0)
        bary[m] = np.stack([np.zeros(m.sum()), 1 - t[m], t[m]], 1)
        t = d2 / (d2 - d6)
        m = (vb <= 0) & (d2 >= 0) & (d6 <= 0)
        bary[m] = np.stack([1 - t[m], np.zeros(m.sum()), t[m]], 1)
        m = (d6 >= 0) & (d5 <= d6)
        bary[m] = [0, 0, 1]
        t = d1 / (d1 - d3)
        m = (vc <= 0) & (d1 >= 0) & (d3 <= 0)
        bary[m] = np.stack([1 - t[m], t[m], np.zeros(m.sum())], 1)
        m = (d3 >= 0) & (d4 <= d3)
        bary[m] = [0, 1, 0]
        m = (d1 <= 0) & (d2 <= 0)
        bary[m] = [1, 0, 0]
    bary = np.nan_to_num(bary, nan=1 / 3)
    q = bary[:, :1] * a + bary[:, 1:2] * b + bary[:, 2:] * c
    return q, bary, ((p - q) ** 2).sum(1)


# ----------------------------------------------------------------------------------------------
# Neighbours


def neighbour_pairs(points, anchors, surface, radius, geodesic, slack=1.3, chunk=256):
    """Unordered pairs closer than radius in space and, if geodesic, along the surface too."""
    pairs = cKDTree(points).query_pairs(radius, output_type="ndarray")
    if not geodesic or len(pairs) == 0:
        return pairs
    keep = np.zeros(len(pairs), bool)
    order = np.argsort(pairs[:, 0], kind="stable")
    pairs = pairs[order]
    starts = np.searchsorted(pairs[:, 0], np.arange(len(points) + 1))
    for lo in range(0, len(points), chunk):
        hi = min(lo + chunk, len(points))
        a, b = starts[lo], starts[hi]
        if a == b:
            continue
        sources = anchors[lo:hi]
        unique_sources, row = np.unique(sources, return_inverse=True)
        distance = dijkstra(surface.graph, indices=unique_sources, limit=radius * slack + 2 * surface.mean_edge)
        i, j = pairs[a:b, 0], pairs[a:b, 1]
        d = distance[row[i - lo], anchors[j]]
        keep[a:b] = d <= radius * slack + 2 * surface.mean_edge
    return pairs[keep]


# ----------------------------------------------------------------------------------------------
# Relaxation


def frame_vectors(tangent, normal, arms):
    """The k arm directions of each point, in 3D (arms >= 1)."""
    bitangent = np.cross(normal, tangent)
    angles = 2 * np.pi * np.arange(arms) / arms
    return np.cos(angles)[None, :, None] * tangent[:, None, :] + np.sin(angles)[None, :, None] * bitangent[:, None, :]


def smooth_orientation(tangent, normal, pairs, arms, fixed, mix=1.0):
    """One extrinsic smoothing pass of the k-arm orientation (Instant Meshes style, on particles).
    Points marked fixed (on sharp edges, corners) keep theirs and pass it on."""
    if arms == 0 or len(pairs) == 0:
        return tangent
    total = tangent.copy()
    i, j = pairs[:, 0], pairs[:, 1]
    for src, dst in ((j, i), (i, j)):
        reps = frame_vectors(tangent[src], normal[src], arms)
        score = np.einsum("pkd,pd->pk", reps, tangent[dst])
        best = reps[np.arange(len(src)), np.argmax(score, axis=1)]
        weight = np.where(fixed[src], 4.0, 1.0)[:, None] * mix
        np.add.at(total, dst, weight * best)
    total -= (total * normal).sum(1, keepdims=True) * normal
    norm = np.linalg.norm(total, axis=1, keepdims=True)
    smoothed = np.where(norm > 1e-12, total / np.maximum(norm, 1e-30), tangent)
    return np.where(fixed[:, None], tangent, smoothed)


SQUARE = np.array([[1.0, 0.0], [0.0, 1.0]])
HEXAGONAL = np.array([[1.0, 0.5], [0.0, math.sqrt(3) / 2]])
_OFFSETS = np.array([[a, b] for a in (-1, 0, 1) for b in (-1, 0, 1)], float)


def nearest_node(q, basis):
    """Nearest node of the lattice spanned by the columns of basis, the origin excepted."""
    c = np.round(q @ np.linalg.inv(basis).T)
    candidates = c[:, None, :] + _OFFSETS[None]
    nodes = candidates @ basis.T
    distance = ((nodes - q[:, None, :]) ** 2).sum(-1)
    distance[np.abs(candidates).sum(-1) == 0] = np.inf
    return nodes[np.arange(len(q)), np.argmin(distance, axis=1)]


def bond_forces(points, normal, tangent, pairs, spacing, arms, kind, lattice_weight=1.0,
                repulsion_weight=2.0):
    """Forces (in units of spacing) and torques between molecules.

    Per ordered pair (i, j), with q the position of j seen from i, in the frame of i (lengths in
    units of spacing, approximate logarithmic map: projected on the tangent plane, length kept):
        E = repulsion_weight * (1 - r/c)^2                   r < c        (pressure: even density)
          + lattice_weight * w(r) * |q - node(q)|^2 / 2                   (arms: the crystal)
    node(q) is the nearest node of the molecule's own little lattice (square for 4 arms, hexagonal
    for 6), the origin excepted; w(r) is 1 up to 1.2 and fades out at 1.6. Each molecule pulls its
    neighbours onto the nodes of a grid that turns with it; the grid is its orientation. Without
    arms (k = 0) only a plain repulsion acts, which packs points in triangles.
    """
    force = np.zeros_like(points)
    torque = np.zeros(len(points))
    if len(pairs) == 0:
        return force, torque, 0.0
    cutoff = 1.6 if arms else 1.3
    weight_rep = repulsion_weight if arms else 1.0
    basis = SQUARE if arms == 4 else HEXAGONAL
    energy = 0.0
    bitangent = np.cross(normal, tangent)
    for i, j in ((pairs[:, 0], pairs[:, 1]), (pairs[:, 1], pairs[:, 0])):
        d = (points[j] - points[i]) / spacing
        length = np.linalg.norm(d, axis=1)
        dt = d - (d * normal[i]).sum(1, keepdims=True) * normal[i]
        dt *= (length / np.maximum(np.linalg.norm(dt, axis=1), 1e-12))[:, None]
        x = (dt * tangent[i]).sum(1)
        y = (dt * bitangent[i]).sum(1)
        r = np.maximum(np.hypot(x, y), 1e-9)
        inside = r < cutoff
        e = np.where(inside, (1 - r / cutoff) ** 2, 0) * 0.5 * weight_rep
        drep = np.where(inside, -2 * (1 - r / cutoff) / cutoff, 0) * 0.5 * weight_rep
        gx, gy = drep * x / r, drep * y / r
        if arms:
            q = np.stack([x, y], 1)
            node = nearest_node(q, basis)
            u = np.clip((r - 1.2) / 0.4, 0, 1)
            w = (1 - u * u * (3 - 2 * u)) * lattice_weight
            # a corner has no plane of its own: it lends no lattice to its neighbours
            w = np.where(kind[i] == 2, 0, w)
            delta = q - node
            e = e + 0.5 * w * (delta ** 2).sum(1)
            gx += w * delta[:, 0]
            gy += w * delta[:, 1]
            # turning the frame of i by +t moves q by (y, -x) t
            np.add.at(torque, i, w * (delta[:, 0] * y - delta[:, 1] * x))
        energy += e.sum()
        g3 = gx[:, None] * tangent[i] + gy[:, None] * bitangent[i]
        np.add.at(force, j, -g3)
        np.add.at(force, i, g3)
    return force, torque, energy


def rotate_in_plane(tangent, normal, angle):
    bitangent = np.cross(normal, tangent)
    return np.cos(angle)[:, None] * tangent + np.sin(angle)[:, None] * bitangent


# ----------------------------------------------------------------------------------------------
# Affinity with the sharp edges and corners of the source


class Features:
    """Sharp edges (dihedral angle above a threshold) and corners (three or more sharp edges, or
    the end of a sharp line). Molecules seeded there stay there: on a corner they do not move, on a
    sharp edge they slide along it with one arm along the edge."""

    def __init__(self, surface, angle_degrees=40.0):
        faces = surface.faces
        e = np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]])
        owner = np.tile(np.arange(len(faces)), 3)
        key = np.sort(e, axis=1)
        order = np.lexsort((key[:, 1], key[:, 0]))
        key, owner = key[order], owner[order]
        same = np.all(key[1:] == key[:-1], axis=1)
        a, b = np.where(same)[0], np.where(same)[0] + 1
        cosine = (surface.face_normals[owner[a]] * surface.face_normals[owner[b]]).sum(1)
        sharp = cosine < math.cos(math.radians(angle_degrees))
        self.edges = key[a][sharp]
        bisector = surface.face_normals[owner[a]][sharp] + surface.face_normals[owner[b]][sharp]
        self.normals = bisector / np.maximum(np.linalg.norm(bisector, axis=1, keepdims=True), 1e-30)
        n = len(surface.vertices)
        degree = np.bincount(self.edges.ravel(), minlength=n)
        self.corners = np.where((degree >= 3) | (degree == 1))[0]
        self.vertices = surface.vertices
        if len(self.edges):
            length = np.linalg.norm(self.vertices[self.edges[:, 0]] - self.vertices[self.edges[:, 1]], axis=1)
            self.graph = coo_matrix(
                (np.concatenate([length, length]),
                 (np.concatenate([self.edges[:, 0], self.edges[:, 1]]), np.concatenate([self.edges[:, 1], self.edges[:, 0]]))),
                shape=(n, n)).tocsr()
            self.length = length.sum()
            self.tree = cKDTree(0.5 * (self.vertices[self.edges[:, 0]] + self.vertices[self.edges[:, 1]]))
        else:
            self.length = 0.0

    def __bool__(self):
        return len(self.edges) > 0

    def chains(self):
        """The sharp lines cut at the corners: lists of vertices (closed loops repeat their start)."""
        adjacency = [[] for _ in range(len(self.vertices))]
        for e, (u, v) in enumerate(self.edges):
            adjacency[u].append((v, e))
            adjacency[v].append((u, e))
        used = np.zeros(len(self.edges), bool)
        corner = np.zeros(len(self.vertices), bool)
        corner[self.corners] = True
        chains = []
        starts = list(self.corners) + list(np.unique(self.edges.ravel()))
        for start in starts:
            for nxt, e in adjacency[start]:
                if used[e]:
                    continue
                chain, prev, cur = [start], start, nxt
                used[e] = True
                while True:
                    chain.append(cur)
                    if corner[cur] or cur == start:
                        break
                    step = [(w, f) for w, f in adjacency[cur] if not used[f]]
                    if not step:
                        break
                    used[step[0][1]] = True
                    prev, cur = cur, step[0][0]
                chains.append(chain)
        return chains

    def seeds(self, spacing):
        """Corners, then on each sharp line between corners round(length / spacing) segments of
        equal length: the lines get the count of molecules the lattice wants."""
        points, corner_flags, anchors = [], [], []
        for c in self.corners:
            points.append(self.vertices[c])
            corner_flags.append(True)
            anchors.append(c)
        for chain in self.chains():
            p = self.vertices[chain]
            step = np.linalg.norm(p[1:] - p[:-1], axis=1)
            arc = np.concatenate([[0], np.cumsum(step)])
            length = arc[-1]
            closed = chain[0] == chain[-1]
            segments = max(3 if closed else 1, int(round(length / spacing)))
            interior = range(0 if closed and chain[0] not in set(self.corners) else 1, segments)
            for k in interior:
                t = length * k / segments
                m = min(int(np.searchsorted(arc, t, side="right")) - 1, len(chain) - 2)
                f = (t - arc[m]) / max(step[m], 1e-30)
                points.append(p[m] + f * (p[m + 1] - p[m]))
                corner_flags.append(False)
                anchors.append(chain[m] if f < 0.5 else chain[m + 1])
        return np.array(points).reshape(-1, 3), np.array(corner_flags, bool), np.array(anchors, np.int64)

    def project(self, points):
        """Closest points on the sharp edges, with the edge direction and bisector normal there."""
        _, candidates = self.tree.query(points, k=min(6, len(self.edges)))
        candidates = np.atleast_2d(candidates)
        a = self.vertices[self.edges[candidates, 0]]
        b = self.vertices[self.edges[candidates, 1]]
        ab = b - a
        t = np.clip(((points[:, None, :] - a) * ab).sum(-1) / np.maximum((ab * ab).sum(-1), 1e-30), 0, 1)
        q = a + t[..., None] * ab
        best = np.argmin(((q - points[:, None, :]) ** 2).sum(-1), axis=1)
        rows = np.arange(len(points))
        edge = candidates[rows, best]
        direction = ab[rows, best]
        direction /= np.linalg.norm(direction, axis=1, keepdims=True)
        anchor = np.where(t[rows, best] < 0.5, self.edges[edge, 0], self.edges[edge, 1])
        return q[rows, best], direction, self.normals[edge], anchor


# ----------------------------------------------------------------------------------------------
# Relaxation


def geodesic_seeds_from(surface, count, rng, initial):
    """Farthest-point sampling along the surface, starting from given seeds (may be empty)."""
    if len(initial):
        distance = dijkstra(surface.graph, indices=initial, min_only=True)
        seeds = []
    else:
        first = int(rng.integers(len(surface.vertices)))
        distance = dijkstra(surface.graph, indices=first)
        seeds = [first]
    while len(seeds) < count:
        far = int(np.argmax(distance))
        seeds.append(far)
        update = dijkstra(surface.graph, indices=far, limit=float(distance[far]))
        np.minimum(distance, update, out=distance)
    return np.array(seeds, np.int64)


def relax(surface, count, arms, geodesic=True, iterations=600, seed=1, features=None, log=print,
          lattice_weight=1.0, repulsion_weight=2.0, temperature=0.05, seeding="geodesic"):
    """Seed, then anneal. kind: 0 free molecule, 1 on a sharp line, 2 on a corner."""
    rng = np.random.default_rng(seed)
    state = seed_state(surface, count, arms, rng, features, seeding)
    anneal(surface, state, features, iterations, temperature, geodesic, rng, log, lattice_weight,
           repulsion_weight, orientation_passes=60)
    return state


def random_points(surface, count, rng):
    """Points spread at random in proportion to the area: each face gets its share."""
    face = rng.choice(len(surface.faces), size=count, p=surface.face_areas / surface.area)
    u, v = rng.random(count), rng.random(count)
    flip = u + v > 1
    u[flip], v[flip] = 1 - u[flip], 1 - v[flip]
    tri = surface.vertices[surface.faces[face]]
    return tri[:, 0] + u[:, None] * (tri[:, 1] - tri[:, 0]) + v[:, None] * (tri[:, 2] - tri[:, 0])


def collapsed_vertices(surface, count, rng, kept):
    """The vertices of the source, merged while two are closer than a radius (the kept points,
    corners and sharp lines, win), the radius chosen so that about count remain. Marc's 'vertex
    pass'. On a source coarser than the lattice, long edges and large faces would get extra points
    (split); the sources here are subdivided to three vertices per molecule, so merging suffices."""
    tree = cKDTree(surface.vertices)
    order = rng.permutation(len(surface.vertices))

    def thin(radius):
        removed = np.zeros(len(surface.vertices), bool)
        if len(kept):
            for ball in tree.query_ball_point(kept, radius):
                removed[ball] = True
        chosen = []
        balls = tree.query_ball_point(surface.vertices[order], radius)
        for v, ball in zip(order, balls):
            if not removed[v]:
                chosen.append(v)
                removed[ball] = True
        return np.array(chosen, np.int64)

    low, high = 0.3, 2.0
    spacing = math.sqrt(surface.area / max(count, 1))
    for _ in range(14):
        middle = 0.5 * (low + high)
        n = len(thin(middle * spacing))
        if n > count:
            low = middle
        else:
            high = middle
    return thin(high * spacing)


def seed_state(surface, count, arms, rng, features=None, seeding="geodesic"):
    # lattice spacing from the area: a square cell is h^2, a hexagonal cell sqrt(3)/2 h^2
    cell = {4: 1.0, 6: math.sqrt(3) / 2, 0: math.sqrt(3) / 2}[arms]
    spacing = math.sqrt(surface.area / (count * cell))
    start = time.time()
    if features:
        feature_points, is_corner, feature_anchors = features.seeds(spacing)
    else:
        feature_points, is_corner, feature_anchors = np.zeros((0, 3)), np.zeros(0, bool), np.zeros(0, np.int64)
    if seeding == "geodesic":
        free = geodesic_seeds_from(surface, count - len(feature_points), rng, feature_anchors)
        free_points = surface.vertices[free]
    elif seeding == "collapse":
        free = collapsed_vertices(surface, count - len(feature_points), rng, feature_points)
        free_points = surface.vertices[free]
    else:
        free_points = random_points(surface, count - len(feature_points), rng)
        free = -np.ones(len(free_points), np.int64)
    kind = np.concatenate([np.where(is_corner, 2, 1), np.zeros(len(free), int)]).astype(int)
    faces, points, bary = surface.locate(np.vstack([feature_points, free_points]))
    points[kind > 0] = feature_points  # exactly on the sharp lines
    state = dict(points=points, faces=faces, bary=bary, kind=kind, spacing=spacing, arms=arms,
                 corner_vertex=np.concatenate([np.where(is_corner, feature_anchors, -1), -np.ones(len(free), np.int64)]),
                 seeds=np.concatenate([feature_anchors, free]), history=[], timings={})
    state["normal"] = surface.normal_at(faces, bary)
    state["anchors"] = surface.anchor(faces, bary)
    state["anchors"][kind > 0] = feature_anchors
    tangent = rng.normal(size=points.shape)
    state["tangent"] = tangent
    _pin(surface, features, state)
    state["timings"]["seeding"] = time.time() - start
    return state


def _pin(surface, features, state):
    """Molecules of sharp lines take the line's direction and bisector normal; corners stay put."""
    kind, points, normal, tangent = state["kind"], state["points"], state["normal"], state["tangent"]
    on_edge, on_corner = kind == 1, kind == 2
    if on_edge.any():
        q, direction, bisector, _ = features.project(points[on_edge])
        tangent[on_edge], normal[on_edge] = direction, bisector
    if on_corner.any():
        vertex = state["corner_vertex"][on_corner]
        points[on_corner] = surface.vertices[vertex]
        normal[on_corner] = surface.vertex_normals[vertex]
        state["anchors"][on_corner] = vertex
    tangent -= (tangent * normal).sum(1, keepdims=True) * normal
    tangent /= np.maximum(np.linalg.norm(tangent, axis=1, keepdims=True), 1e-30)


def anneal(surface, state, features, iterations, temperature, geodesic, rng, log=print,
           lattice_weight=1.0, repulsion_weight=2.0, orientation_passes=0):
    """Overdamped motion under the bond forces, with an agitation that cools down over the first
    60 % of the run. Molecules on sharp lines and corners were placed evenly and do not move."""
    arms, spacing, kind = state["arms"], state["spacing"], state["kind"]
    reach = 1.6 if arms else 1.3
    fixed = kind > 0
    start = time.time()
    pairs = neighbour_pairs(state["points"], state["anchors"], surface, reach * spacing, geodesic)
    for _ in range(orientation_passes):
        state["tangent"] = smooth_orientation(state["tangent"], state["normal"], pairs, arms, fixed)
    step_cap = 0.1
    count = len(state["points"])
    for it in range(iterations):
        points, normal = state["points"], state["normal"]
        if it % 8 == 0:
            pairs = neighbour_pairs(points, state["anchors"], surface, reach * spacing, geodesic)
        tangent = smooth_orientation(state["tangent"], normal, pairs, arms, fixed, mix=0.5)
        force, torque, energy = bond_forces(points, normal, tangent, pairs, spacing, arms, kind,
                                            lattice_weight, repulsion_weight)
        force -= (force * normal).sum(1, keepdims=True) * normal
        force[fixed] = 0
        move = 0.2 * force
        size = np.linalg.norm(move, axis=1, keepdims=True)
        move *= np.minimum(1, step_cap / np.maximum(size, 1e-12))
        agitation = temperature * max(0.0, 1 - it / (0.6 * iterations))
        noise = rng.normal(size=points.shape) * agitation
        noise -= (noise * normal).sum(1, keepdims=True) * normal
        noise[fixed] = 0
        points = points + (move + noise) * spacing
        if arms:
            turn = np.where(fixed, 0, np.clip(-0.05 * torque, -0.2, 0.2))
            tangent = rotate_in_plane(tangent, normal, turn)
        faces, points, bary = surface.walk(points, state["faces"])
        state.update(points=points, faces=faces, bary=bary, tangent=tangent,
                     normal=surface.normal_at(faces, bary), anchors=surface.anchor(faces, bary))
        _pin(surface, features, state)
        if it % 100 == 0 or it == iterations - 1:
            state["history"].append((it, energy / count))
            log(f"  it {it:4d}  energy/point {energy / count:.4f}  pairs {len(pairs)}")
    state["timings"]["relaxation"] = state["timings"].get("relaxation", 0) + time.time() - start
    state["pairs"] = neighbour_pairs(state["points"], state["anchors"], surface, 1.5 * spacing, geodesic)


def defect_score(faces, arms):
    """How far the faces are from the lattice: sum over faces of |sides - target|."""
    target = 4 if arms == 4 else 3
    return sum(abs(len(f) - target) for f in faces)


def _add(surface, features, state, positions):
    new_faces, projected, bary = surface.locate(positions)
    nearest = cKDTree(state["points"]).query(projected)[1]
    n = len(positions)
    state["points"] = np.vstack([state["points"], projected])
    state["faces"] = np.concatenate([state["faces"], new_faces])
    state["bary"] = np.vstack([state["bary"], bary])
    state["normal"] = np.vstack([state["normal"], surface.normal_at(new_faces, bary)])
    state["anchors"] = np.concatenate([state["anchors"], surface.anchor(new_faces, bary)])
    state["tangent"] = np.vstack([state["tangent"], state["tangent"][nearest]])
    state["kind"] = np.concatenate([state["kind"], np.zeros(n, int)])
    state["corner_vertex"] = np.concatenate([state["corner_vertex"], -np.ones(n, np.int64)])
    _pin(surface, features, state)


def _remove(state, which):
    keep = np.ones(len(state["points"]), bool)
    keep[which] = False
    keep |= state["kind"] > 0  # never remove a molecule of a sharp line
    for key in ("points", "faces", "bary", "normal", "anchors", "tangent", "kind", "corner_vertex"):
        state[key] = state[key][keep]


def heal(surface, state, faces, features, geodesic, rng, read_back, iterations=300, temperature=0.03,
         log=print):
    """The crystal exchanges molecules with a reservoir, one trial at a time, as an annealed
    material would through vacancies and interstitials:
      - a face much larger than a cell (7 sides or more for quads, 5 or more for triangles) lacks a
        molecule: one is added at its centre;
      - two odd faces close to each other (a dislocation) are tried both ways: a molecule added
        between them, or the molecule nearest to their middle taken away.
    Each trial is followed by a short anneal and kept only if the faces get closer to the lattice.
    Returns the faces and a log of the trials."""
    import copy

    arms = state["arms"]
    target = 4 if arms == 4 else 3
    large = 7 if arms == 4 else 5
    points = state["points"]
    score = defect_score(faces, arms)
    trials = []
    holes = [f for f in faces if large <= len(f) <= 16]
    odd = [f for f in faces if len(f) != target and len(f) < large]
    centres = np.array([points[f].mean(0) for f in odd]).reshape(-1, 3)
    pairs = []
    if len(odd) > 1:
        tree = cKDTree(centres)
        used = set()
        for a, b in sorted(tree.query_pairs(2.0 * state["spacing"]),
                           key=lambda ab: np.linalg.norm(centres[ab[0]] - centres[ab[1]])):
            if a not in used and b not in used:
                used.update((a, b))
                pairs.append(0.5 * (centres[a] + centres[b]))
    moves = []
    if holes:
        moves.append(("fill vacancies", "add", np.array([points[f].mean(0) for f in holes])))
    if pairs:
        moves.append(("dislocations: add", "add", np.array(pairs)))
        moves.append(("dislocations: remove", "remove", np.array(pairs)))
    for name, kind, where in moves:
        trial = copy.deepcopy(state)
        if kind == "add":
            _add(surface, features, trial, where)
        else:
            _remove(trial, cKDTree(trial["points"]).query(where)[1])
        anneal(surface, trial, features, iterations, temperature, geodesic, rng, log=lambda *_: None)
        _, trial_faces = read_back(trial)
        trial_score = defect_score(trial_faces, arms)
        accepted = trial_score < score
        trials.append(dict(move=name, molecules=len(where), score_before=score, score_after=trial_score,
                           accepted=bool(accepted)))
        log(f"  {name}: {len(where)} molecules, defects {score} -> {trial_score}, "
            f"{'kept' if accepted else 'undone'}")
        if accepted:
            state.clear()
            state.update(trial)
            faces, score = trial_faces, trial_score
    return faces, trials


# ----------------------------------------------------------------------------------------------
# Reading the crystal back as a mesh


def extract(state, arms=None, tolerance_degrees=None):
    """Bond each point to its nearest neighbour along each arm, keep mutual bonds, trace faces.

    Without arms (k = 0) the points get a six-arm orientation afterwards, by smoothing alone, and
    are read like the six-arm crystal. A corner bonds along its sharp lines instead of its arms.
    """
    arms = state["arms"] if arms is None else arms
    points, normal, tangent, pairs = state["points"], state["normal"], state["tangent"], state["pairs"]
    kind = state["kind"]
    h = state["spacing"]
    if arms == 0:
        arms = 6
        rng = np.random.default_rng(0)
        tangent = rng.normal(size=points.shape)
        tangent -= (tangent * normal).sum(1, keepdims=True) * normal
        tangent /= np.linalg.norm(tangent, axis=1, keepdims=True)
        for _ in range(100):
            tangent = smooth_orientation(tangent, normal, pairs, 6, np.zeros(len(points), bool))
    bitangent = np.cross(normal, tangent)
    i = np.concatenate([pairs[:, 0], pairs[:, 1]])
    j = np.concatenate([pairs[:, 1], pairs[:, 0]])
    d = points[j] - points[i]
    dt = d - (d * normal[i]).sum(1, keepdims=True) * normal[i]
    x, y = (dt * tangent[i]).sum(1), (dt * bitangent[i]).sum(1)
    r = np.linalg.norm(d, axis=1) / h
    phi = np.arctan2(y, x)
    tolerance = math.radians(tolerance_degrees or (35 if arms == 4 else 25))
    sector = np.round(phi / (2 * np.pi / arms)).astype(int) % arms
    off = np.abs(np.angle(np.exp(1j * (phi - sector * 2 * np.pi / arms))))
    ok = (off < tolerance) & (r < 1.5) & (kind[i] != 2)
    # along its sharp line, a molecule of the line bonds only to the line
    along = (sector == 0) | (sector == arms // 2)
    ok &= ~((kind[i] == 1) & along & (kind[j] == 0))
    # nearest neighbour per (point, arm)
    key = i * arms + sector
    idx = np.where(ok)[0]
    order = idx[np.lexsort((r[idx], key[idx]))]
    first = np.ones(len(order), bool)
    first[1:] = key[order][1:] != key[order][:-1]
    chosen = order[first]
    directed = set(zip(i[chosen].tolist(), j[chosen].tolist()))
    # corners: the nearest molecule along each sharp line leaving the corner
    for c in np.where(kind == 2)[0]:
        mask = (i == c) & (kind[j] >= 1) & (r < 1.5)
        taken = []
        for k in np.where(mask)[0][np.argsort(r[mask])]:
            u = d[k] / np.linalg.norm(d[k])
            if all(np.dot(u, v) < math.cos(math.radians(30)) for v in taken):
                taken.append(u)
                directed.add((int(c), int(j[k])))
    edges = {(a, b) for a, b in directed if a < b and (b, a) in directed}
    edges = np.array(sorted(edges), np.int64).reshape(-1, 2)
    return edges, trace_faces(points, normal, tangent, edges)


def extract_delaunay(state):
    """Triangles by local Delaunay consensus: each point triangulates its neighbours in its own
    tangent plane; a triangle is kept when its three corners all made it."""
    from scipy.spatial import Delaunay

    points, normal, pairs = state["points"], state["normal"], state["pairs"]
    n = len(points)
    neighbours = [[] for _ in range(n)]
    for a, b in pairs:
        neighbours[a].append(b)
        neighbours[b].append(a)
    votes = {}
    for v in range(n):
        ring = [v] + neighbours[v]
        if len(ring) < 3:
            continue
        nrm = normal[v]
        t = np.cross(nrm, [1.0, 0, 0])
        if np.linalg.norm(t) < 0.1:
            t = np.cross(nrm, [0, 1.0, 0])
        t /= np.linalg.norm(t)
        b = np.cross(nrm, t)
        d = points[ring] - points[v]
        flat = np.stack([d @ t, d @ b], 1)
        try:
            triangulation = Delaunay(flat)
        except Exception:
            continue
        for simplex in triangulation.simplices:
            if 0 in simplex:
                key = tuple(sorted(ring[k] for k in simplex))
                votes[key] = votes.get(key, 0) + 1
    triangles = [list(k) for k, c in votes.items() if c == 3]
    edges = set()
    for a, b, c in triangles:
        edges.update({tuple(sorted((a, b))), tuple(sorted((b, c))), tuple(sorted((a, c)))})
    return np.array(sorted(edges), np.int64).reshape(-1, 2), triangles


def trace_faces(points, normal, tangent, edges):
    """Faces of the graph embedded on the surface: sort edges by angle around each point, follow
    'next edge clockwise' from every half-edge."""
    n = len(points)
    bitangent = np.cross(normal, tangent)
    out = [[] for _ in range(n)]
    for a, b in edges:
        out[a].append(b)
        out[b].append(a)
    rotation = []
    for v in range(n):
        nb = out[v]
        if not nb:
            rotation.append([])
            continue
        d = points[nb] - points[v]
        ang = np.arctan2(d @ bitangent[v], d @ tangent[v])
        rotation.append([nb[k] for k in np.argsort(ang)])
    position = [{u: k for k, u in enumerate(rot)} for rot in rotation]
    seen = set()
    faces = []
    for a, b in edges:
        for start in ((a, b), (b, a)):
            if start in seen:
                continue
            face = []
            u, v = start
            while (u, v) not in seen and len(face) < 64:
                seen.add((u, v))
                face.append(u)
                rot = rotation[v]
                k = position[v][u]
                w = rot[(k - 1) % len(rot)]  # next clockwise around v keeps the face on the left
                u, v = v, w
            faces.append(face)
    return faces


# ----------------------------------------------------------------------------------------------
# Measures


def measure(surface, state, edges, faces, arms, geodesic_check=True, features=None):
    points = state["points"]
    h = state["spacing"]
    target = 4 if arms in (4,) else 3
    regular_valence = 4 if arms == 4 else 6
    sizes = np.array([len(f) for f in faces])
    face_area = []
    for f in faces:
        p = points[f]
        c = p.mean(0)
        a = 0.0
        for k in range(len(f)):
            a += 0.5 * np.linalg.norm(np.cross(p[k] - c, p[(k + 1) % len(f)] - c))
        face_area.append(a)
    face_area = np.array(face_area)
    # the outer face of a broken region can be huge: count area only for faces up to 12 sides
    small = sizes <= 12
    good = sizes == target
    valence = np.bincount(edges.ravel(), minlength=len(points))
    # corner angles of the good faces
    deviations = []
    ideal = 90 if target == 4 else 60
    for f in (f for f in faces if len(f) == target):
        p = points[f]
        for k in range(target):
            u = p[(k - 1) % target] - p[k]
            w = p[(k + 1) % target] - p[k]
            cosang = np.dot(u, w) / max(np.linalg.norm(u) * np.linalg.norm(w), 1e-30)
            deviations.append(abs(math.degrees(math.acos(np.clip(cosang, -1, 1))) - ideal))
    lengths = np.linalg.norm(points[edges[:, 0]] - points[edges[:, 1]], axis=1)
    # edges that jump across a gap: much longer along the surface than in space
    bridges = 0
    if geodesic_check and len(edges):
        anchors = state["anchors"]
        for lo in range(0, len(edges), 512):
            e = edges[lo:lo + 512]
            src, row = np.unique(anchors[e[:, 0]], return_inverse=True)
            dist = dijkstra(surface.graph, indices=src, limit=6 * h)
            g = dist[row, anchors[e[:, 1]]]
            bridges += int((g > 3 * h).sum())
    sharp = {}
    if features:
        kind = state["kind"]
        on_line = (kind[edges[:, 0]] > 0) & (kind[edges[:, 1]] > 0)
        sharp = dict(corners=int((kind == 2).sum()), edge_molecules=int((kind == 1).sum()),
                     sharp_length_covered=float(min(1.0, lengths[on_line].sum() / features.length)),
                     corner_valences=sorted(int(v) for v in np.bincount(edges.ravel(), minlength=len(points))[kind == 2]))
    histogram = {int(k): int(v) for k, v in zip(*np.unique(sizes, return_counts=True))}
    valence_histogram = {int(k): int(v) for k, v in zip(*np.unique(valence, return_counts=True))}
    covered = face_area[good].sum() / surface.area
    return dict(
        points=len(points),
        target_face_sides=target,
        faces_by_sides=histogram,
        good_faces=int(good.sum()),
        good_face_share=float(good.sum() / max(1, small.sum())),
        good_area_share=float(min(1.0, covered)),
        irregular_vertices=int((valence != regular_valence).sum()),
        valence_histogram=valence_histogram,
        corner_angle_deviation_mean=float(np.mean(deviations)) if deviations else None,
        edge_length_cv=float(lengths.std() / lengths.mean()) if len(lengths) else None,
        bridges=bridges,
        spacing=h,
        **sharp,
    )


def write_obj(path, points, faces):
    with open(path, "w") as out:
        for p in points:
            out.write(f"v {p[0]:.6f} {p[1]:.6f} {p[2]:.6f}\n")
        for f in faces:
            if len(f) <= 12:
                out.write("f " + " ".join(str(k + 1) for k in f) + "\n")


def save_json(path, data):
    with open(path, "w") as out:
        json.dump(data, out, indent=1)
