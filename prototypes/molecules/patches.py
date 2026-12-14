"""The molecules relaxed patch by patch on flattened pieces of the surface, with no geodesic
distance at all (Marc's variant, 2026-12-14).

1. The surface is cut into patches, the faces of a coarse mesh (on a low-poly source they could be
   its own faces). Molecules are spread at random in proportion to the area: each patch gets its
   share.
2. Face pass: each patch, with the patches around it, is unfolded flat once (least-squares
   conformal map); the molecules of that piece relax in the plane, and only those of the patch
   itself are kept. Every patch is an independent job.
3. Edge pass: the same on the union of two neighbouring patches, keeping the molecules near their
   common border.
4. Vertex pass: the same on the star of patches around a point where three or more meet, keeping
   the molecules near that point.
Each pass owns every molecule at most once, so its jobs can all run at the same time.
"""

import math

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra
from scipy.sparse import identity
from scipy.sparse.linalg import spsolve
from scipy.spatial import cKDTree

import molecules as m

FROZEN_GHOSTS = True


# ----------------------------------------------------------------------------------------------
# Patches


def build_patches(surface, count, rng):
    """Geodesic Voronoi regions of count seeds; returns the patch of each face."""
    seeds = m.geodesic_seeds_from(surface, count, rng, np.zeros(0, np.int64))
    _, _, sources = dijkstra(surface.graph, indices=seeds, min_only=True, return_predecessors=True)
    number = np.full(len(surface.vertices), -1)
    number[seeds] = np.arange(len(seeds))
    label = number[sources]  # patch number = position of its seed
    # a face goes to the patch most of its corners belong to (first corner breaks ties)
    corners = label[surface.faces]
    face_patch = corners[:, 0].copy()
    agree = corners[:, 1] == corners[:, 2]
    face_patch[agree] = corners[agree, 1]
    return face_patch


def vertex_patches(surface, face_patch):
    n = len(surface.vertices)
    sets = [set() for _ in range(n)]
    for f, tri in enumerate(surface.faces):
        p = int(face_patch[f])
        for v in tri:
            sets[v].add(p)
    return sets


# ----------------------------------------------------------------------------------------------
# Unfolding


class Domain:
    """A piece of the surface unfolded flat by a least-squares conformal map (LSCM)."""

    def __init__(self, surface, faces):
        faces = largest_piece(surface, np.sort(faces))
        self.faces = faces
        tri = surface.faces[self.faces]
        self.vertices, local = np.unique(tri.ravel(), return_inverse=True)
        local = local.reshape(-1, 3)
        p = surface.vertices[tri]
        self.uv = lscm(p, local, len(self.vertices))
        u = self.uv[local]
        # orientation: most triangles must keep the sign of the surface
        signed = 0.5 * ((u[:, 1, 0] - u[:, 0, 0]) * (u[:, 2, 1] - u[:, 0, 1])
                        - (u[:, 2, 0] - u[:, 0, 0]) * (u[:, 1, 1] - u[:, 0, 1]))
        if (signed < 0).sum() > len(signed) / 2:
            self.uv[:, 1] *= -1
            u = self.uv[local]
            signed = -signed
        self.folded = int((signed <= 0).sum())
        area3 = surface.face_areas[self.faces]
        # scale the map so that its total area is the surface's
        factor = math.sqrt(area3.sum() / max(np.abs(signed).sum(), 1e-30))
        self.uv *= factor
        u = self.uv[local]
        self.local = local
        # per triangle: 3D -> 2D and 2D -> 3D linear maps, and the local length scale
        e3 = np.stack([p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]], 2)  # (F, 3, 2)
        e2 = np.stack([u[:, 1] - u[:, 0], u[:, 2] - u[:, 0]], 2)  # (F, 2, 2)
        self.to_plane = e2 @ np.linalg.pinv(e3)  # (F, 2, 3)
        det = e2[:, 0, 0] * e2[:, 1, 1] - e2[:, 0, 1] * e2[:, 1, 0]
        det = np.where(np.abs(det) < 1e-30, 1e-30, det)
        inverse = np.stack([np.stack([e2[:, 1, 1], -e2[:, 0, 1]], 1), np.stack([-e2[:, 1, 0], e2[:, 0, 0]], 1)], 1) / det[:, None, None]
        self.to_space = e3 @ inverse  # (F, 3, 2)
        area2 = 0.5 * np.abs(det)
        self.scale = np.sqrt(area3 / np.maximum(area2, 1e-30))  # 3D length per 2D length
        self.tree = cKDTree(u.mean(1))

    def index(self, faces):
        """Local index of global faces (-1 when outside)."""
        k = np.searchsorted(self.faces, faces)
        k = np.minimum(k, len(self.faces) - 1)
        return np.where(self.faces[k] == faces, k, -1)

    def to_2d(self, local_faces, bary):
        return (self.uv[self.local[local_faces]] * bary[..., None]).sum(1)

    def locate(self, points):
        """Triangle of the flat piece holding each 2D point, and barycentrics (clamped inside)."""
        _, candidates = self.tree.query(points, k=min(8, len(self.faces)))
        candidates = np.atleast_2d(candidates)
        u = self.uv[self.local[candidates]]  # (n, k, 3, 2)
        a, b, c = u[..., 0, :], u[..., 1, :], u[..., 2, :]
        v0, v1, v2 = b - a, c - a, points[:, None, :] - a
        d00, d01, d11 = (v0 * v0).sum(-1), (v0 * v1).sum(-1), (v1 * v1).sum(-1)
        d20, d21 = (v2 * v0).sum(-1), (v2 * v1).sum(-1)
        den = d00 * d11 - d01 * d01
        den = np.where(np.abs(den) < 1e-30, 1e-30, den)
        bv = (d11 * d20 - d01 * d21) / den
        bw = (d00 * d21 - d01 * d20) / den
        bary = np.stack([1 - bv - bw, bv, bw], -1)
        best = np.argmax(bary.min(-1), axis=1)
        rows = np.arange(len(points))
        bary = np.clip(bary[rows, best], 0, None)
        bary /= bary.sum(1, keepdims=True)
        return candidates[rows, best], bary


def largest_piece(surface, faces):
    """The faces of the largest edge-connected piece (a patch may leave a few stray faces)."""
    from scipy.sparse.csgraph import connected_components

    tri = surface.faces[faces]
    e = np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]])
    e = np.sort(e, axis=1)
    owner = np.tile(np.arange(len(faces)), 3)
    order = np.lexsort((e[:, 1], e[:, 0]))
    e, owner = e[order], owner[order]
    same = np.all(e[1:] == e[:-1], axis=1)
    a, b = owner[:-1][same], owner[1:][same]
    graph = coo_matrix((np.ones(len(a)), (a, b)), shape=(len(faces), len(faces)))
    _, label = connected_components(graph, directed=False)
    return faces[label == np.bincount(label).argmax()]


def lscm(p, local, n):
    """Least-squares conformal map of triangles p (F, 3, 3) on n vertices; two farthest vertices
    pinned."""
    e1 = p[:, 1] - p[:, 0]
    normal = np.cross(e1, p[:, 2] - p[:, 0])
    area = 0.5 * np.linalg.norm(normal, axis=1)
    e1 /= np.maximum(np.linalg.norm(e1, axis=1, keepdims=True), 1e-30)
    e2 = np.cross(normal / np.maximum(2 * area[:, None], 1e-30), e1)
    x = np.stack([((p[:, k] - p[:, 0]) * e1).sum(1) for k in range(3)], 1)
    y = np.stack([((p[:, k] - p[:, 0]) * e2).sum(1) for k in range(3)], 1)
    weight = 1 / np.sqrt(np.maximum(2 * area, 1e-30))
    rows, cols, vals = [], [], []
    t = np.arange(len(p))
    for j in range(3):
        a = (x[:, (j + 2) % 3] - x[:, (j + 1) % 3]) * weight
        b = (y[:, (j + 2) % 3] - y[:, (j + 1) % 3]) * weight
        s, tt = local[:, j], local[:, j] + n
        # real part: a s - b t ; imaginary part: b s + a t
        rows += [2 * t, 2 * t, 2 * t + 1, 2 * t + 1]
        cols += [s, tt, s, tt]
        vals += [a, -b, b, a]
    matrix = coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))),
                        shape=(2 * len(p), 2 * n)).tocsc()
    # pin the two vertices farthest apart (approximately)
    position = np.zeros((n, 3))
    position[local.ravel()] = p.reshape(-1, 3)
    first = int(np.argmax(((position - position.mean(0)) ** 2).sum(1)))
    second = int(np.argmax(((position - position[first]) ** 2).sum(1)))
    pinned = np.array([first, second, first + n, second + n])
    values = np.array([0.0, np.linalg.norm(position[second] - position[first]), 0.0, 0.0])
    free = np.setdiff1d(np.arange(2 * n), pinned)
    rhs = -matrix[:, pinned] @ values
    a = matrix[:, free]
    # normal equations, solved directly; a tiny pull towards zero keeps a loose island solvable
    normal_matrix = (a.T @ a + 1e-9 * identity(a.shape[1])).tocsc()
    solution = spsolve(normal_matrix, a.T @ rhs)
    full = np.zeros(2 * n)
    full[free] = solution
    full[pinned] = values
    return np.stack([full[:n], full[n:]], 1)


# ----------------------------------------------------------------------------------------------
# A flat job


def flat_forces(q, theta, scale, pairs, spacing, arms, kind):
    """bond_forces of molecules.py on a flat piece: q (n, 2) positions, theta orientations."""
    force = np.zeros_like(q)
    torque = np.zeros(len(q))
    if len(pairs) == 0:
        return force, torque
    cutoff = 1.6 if arms else 1.3
    weight_rep = 2.0 if arms else 1.0
    basis = m.SQUARE if arms == 4 else m.HEXAGONAL
    for i, j in ((pairs[:, 0], pairs[:, 1]), (pairs[:, 1], pairs[:, 0])):
        s = 0.5 * (scale[i] + scale[j])
        d = (q[j] - q[i]) * (s / spacing)[:, None]
        c, sn = np.cos(theta[i]), np.sin(theta[i])
        x = c * d[:, 0] + sn * d[:, 1]
        y = -sn * d[:, 0] + c * d[:, 1]
        r = np.maximum(np.hypot(x, y), 1e-9)
        inside = r < cutoff
        drep = np.where(inside, -2 * (1 - r / cutoff) / cutoff, 0) * 0.5 * weight_rep
        gx, gy = drep * x / r, drep * y / r
        if arms:
            local = np.stack([x, y], 1)
            delta = local - m.nearest_node(local, basis)
            u = np.clip((r - 1.2) / 0.4, 0, 1)
            w = 1 - u * u * (3 - 2 * u)
            w = np.where(kind[i] == 2, 0, w)
            gx += w * delta[:, 0]
            gy += w * delta[:, 1]
            np.add.at(torque, i, w * (delta[:, 0] * y - delta[:, 1] * x))
        # back to the plane's axes (still in units of spacing)
        g = np.stack([c * gx - sn * gy, sn * gx + c * gy], 1)
        np.add.at(force, j, -g)
        np.add.at(force, i, g)
    return force, torque


def run_job(surface, domain, state, owned_test, iterations, temperature, rng, arms):
    """Relax the molecules lying on the domain in its plane; return (indices, new faces, bary,
    tangents) of the molecules the job owns."""
    local_faces = domain.index(state["faces"])
    inside = np.where(local_faces >= 0)[0]
    if len(inside) == 0:
        return None
    lf = local_faces[inside]
    q = domain.to_2d(lf, state["bary"][inside])
    t2 = np.einsum("fij,fj->fi", domain.to_plane[lf], state["tangent"][inside])
    theta = np.arctan2(t2[:, 1], t2[:, 0])
    scale = domain.scale[lf]
    kind = state["kind"][inside]
    owned = owned_test(inside)
    if not owned.any():
        return None
    # the molecules the job does not own stay put while it runs (ghosts): free, they would spread
    # into the empty space past the piece's outer edge and drag the owned ones with them
    fixed = (kind > 0) | (~owned if FROZEN_GHOSTS else np.zeros(len(owned), bool))
    spacing = state["spacing"]
    reach = (1.6 if arms else 1.3) * spacing / max(scale.min(), 1e-9)
    for it in range(iterations):
        if it % 8 == 0:
            pairs = cKDTree(q).query_pairs(reach, output_type="ndarray")
        if arms and len(pairs):
            # orientation smoothing, intrinsic in the plane
            z = np.exp(1j * arms * theta)
            total = z.copy()
            np.add.at(total, pairs[:, 0], 0.5 * z[pairs[:, 1]])
            np.add.at(total, pairs[:, 1], 0.5 * z[pairs[:, 0]])
            theta = np.where(fixed, theta, np.angle(total) / arms)
        force, torque = flat_forces(q, theta, scale, pairs, spacing, arms, kind)
        move = 0.2 * force * (spacing / scale)[:, None]
        size = np.linalg.norm(move, axis=1, keepdims=True)
        cap = 0.1 * spacing / scale[:, None]
        move *= np.minimum(1, cap / np.maximum(size, 1e-30))
        noise = rng.normal(size=q.shape) * temperature * (spacing / scale)[:, None]
        move = np.where(fixed[:, None], 0, move + noise)
        q = q + move
        if arms:
            theta = np.where(fixed, theta, theta + np.clip(-0.05 * torque, -0.2, 0.2))
    keep = owned & (kind == 0)
    new_local, bary = domain.locate(q[keep])
    t3 = np.einsum("fij,fj->fi", domain.to_space[new_local], np.stack([np.cos(theta[keep]), np.sin(theta[keep])], 1))
    return inside[keep], domain.faces[new_local], bary, t3


# ----------------------------------------------------------------------------------------------
# The three passes


class Scheme:
    def __init__(self, surface, state, atoms_per_patch=20, seed=1, passes=("faces", "edges", "vertices")):
        rng = np.random.default_rng(seed)
        count = len(state["points"])
        patches = max(4, int(round(count / atoms_per_patch)))
        self.face_patch = build_patches(surface, patches, rng)
        self.passes = passes
        sets = vertex_patches(surface, self.face_patch)
        adjacency = [set() for _ in range(patches)]
        border, junction = [], []
        for v, s in enumerate(sets):
            if len(s) > 1:
                border.append(v)
                for a in s:
                    adjacency[a].update(s - {a})
            if len(s) > 2:
                junction.append(v)
        self.adjacency = adjacency
        faces_of = [np.where(self.face_patch == p)[0] for p in range(patches)]
        self.domains = {"faces": [], "edges": [], "vertices": []}
        for p in range(patches):
            ring = [p] + sorted(adjacency[p])
            self.domains["faces"].append((p, Domain(surface, np.concatenate([faces_of[k] for k in ring]))))
        pairs = sorted({(a, b) for a in range(patches) for b in adjacency[a] if a < b})
        self.edge_index = {pq: k for k, pq in enumerate(pairs)}
        for a, b in pairs:
            # the two patches, and those touching both (at the ends of their common border): without
            # them the molecules near the ends would face a void
            around = [a, b] + sorted(adjacency[a] & adjacency[b])
            self.domains["edges"].append(((a, b), Domain(surface, np.concatenate([faces_of[k] for k in around]))))
        # one star per junction point; junctions closer than a spacing share a star
        junction = np.array(junction, np.int64)
        self.junctions = junction
        for v in junction:
            star = sorted(sets[v])
            self.domains["vertices"].append((int(v), Domain(surface, np.concatenate([faces_of[k] for k in star]))))
        self.folded = {k: sum(d.folded for _, d in v) for k, v in self.domains.items()}
        self.faces_total = {k: sum(len(d.faces) for _, d in v) for k, v in self.domains.items()}
        # distance of each vertex to the nearest patch border, and the patch across it
        h = state["spacing"]
        if border:
            dist, _, src = dijkstra(surface.graph, indices=np.array(border), min_only=True,
                                    return_predecessors=True)
        else:
            dist, src = np.full(len(surface.vertices), np.inf), np.zeros(len(surface.vertices), int)
        self.border_distance = dist
        vertex_label = np.full(len(surface.vertices), -1)
        vertex_label[surface.faces.ravel()] = np.repeat(self.face_patch, 3)
        self.other = np.full(len(surface.vertices), -1)
        for v in range(len(surface.vertices)):
            s = sets[src[v]] - {vertex_label[v]} if np.isfinite(dist[v]) else set()
            self.other[v] = min(s) if s else -1
        if len(junction):
            jd, _, jsrc = dijkstra(surface.graph, indices=junction, min_only=True, return_predecessors=True)
        else:
            jd, jsrc = np.full(len(surface.vertices), np.inf), np.zeros(len(surface.vertices), int)
        self.junction_distance, self.junction_of = jd, jsrc
        self.band = 1.5 * h

    def owner(self, pass_name, state):
        """For each molecule, the key of the job that owns it in this pass (None: no job)."""
        anchors = state["anchors"]
        patch = self.face_patch[state["faces"]]
        if pass_name == "faces":
            return patch
        if pass_name == "edges":
            other = self.other[anchors]
            near = (self.border_distance[anchors] < self.band) & (other >= 0)
            key = np.full(len(anchors), -1)
            for i in np.where(near)[0]:
                pq = (min(patch[i], other[i]), max(patch[i], other[i]))
                key[i] = self.edge_index.get(pq, -1)
            return key
        near = self.junction_distance[anchors] < self.band
        position = {int(v): k for k, v in enumerate(self.junctions)}
        key = np.full(len(anchors), -1)
        for i in np.where(near)[0]:
            key[i] = position.get(int(self.junction_of[anchors[i]]), -1)
        return key


def relax_by_patches(surface, state, scheme, rounds=40, local_iterations=25, temperature=0.15, seed=2,
                     log=print, features=None):
    rng = np.random.default_rng(seed)
    arms = state["arms"]
    for r in range(rounds):
        agitation = temperature * max(0.0, 1 - r / (0.6 * rounds))
        for pass_name in scheme.passes:
            key = scheme.owner(pass_name, state)
            results = []
            # all the jobs of a pass read the same state: they could run at the same time
            for k, (_, domain) in enumerate(scheme.domains[pass_name]):
                mine = key == k
                if not mine.any():
                    continue
                result = run_job(surface, domain, state, lambda inside, mine=mine: mine[inside],
                                 local_iterations, agitation, rng, arms)
                if result is not None:
                    results.append(result)
            for idx, faces, bary, t3 in results:
                state["faces"][idx] = faces
                state["bary"][idx] = bary
                state["tangent"][idx] = t3
            tri = surface.faces[state["faces"]]
            state["points"] = (surface.vertices[tri] * state["bary"][..., None]).sum(1)
            state["normal"] = surface.normal_at(state["faces"], state["bary"])
            state["anchors"] = surface.anchor(state["faces"], state["bary"])
            m._pin(surface, features, state)
        if r % 10 == 0 or r == rounds - 1:
            log(f"  round {r:3d}")
    state["pairs"] = m.neighbour_pairs(state["points"], state["anchors"], surface, 1.5 * state["spacing"], True)
    return state
