"""Vertices, then edges, then faces: molecules laid out element by element on a layout of patches,
read back as a mesh of quads only (Marc's ordering, 2026-12-14).

The surface is cut into patches, each a topological disk (on a low-poly source they would be its
own faces; here they are clusters of the fine triangles, bounded by the sharp edges when asked).
Then, in the order of the classical meshers, each element is settled between limits already fixed:

1. Vertex pass: one atom at every point where three or more patches meet (a junction), and at
   every sharp corner. Two junctions closer than a fraction of the spacing collapse into one atom;
   a sharp corner wins.
2. Edge pass: every border between two patches (a chain of source edges between two junctions)
   gets round(length / spacing) segments, evenly spaced. The counts are then fixed so that every
   patch has an even number of atoms on its boundary: odd patches are paired along paths of
   patches and the borders on the path get one segment more or less. An even boundary is what
   lets a disk be filled with quads only.
3. Face pass: every patch is unfolded flat on its own (least-squares conformal map), gets its
   budget of atoms from its area, and its atoms relax in the plane, the boundary atoms frozen.
   They are then triangulated (constrained Delaunay inside the boundary polygon) and the triangles
   paired into quads (greedy matching on the quality of the quad, then augmenting swaps). The
   triangles left over are even in number; they are paired along paths of faces, every edge
   crossed getting a midpoint, which turns the two triangles into quads and every quad crossed into
   a hexagon cut in two quads (the method of Blossom-Quad, Remacle et al. 2012). A smoothing in the
   plane ends the job.

Every job of a pass only reads what the previous passes settled, so the jobs of a pass can all run
at the same time; only the parity fix of the edge pass is a global step, on the small graph of the
patches. Every atom is anchored on the source (a source vertex, a point of a source edge, or a
triangle and its barycentrics): the vertices of the result lie on the source by construction.
"""

import math
import time
from collections import deque

import numpy as np
from matplotlib.path import Path
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.spatial import cKDTree

import molecules as m
import fields
import patches as flat
from cleanup import QuadCleanup

CLEANUP = True
GLOBAL_CLEANUP = True
GLIDE = 30
ADAPTIVE_LAYOUT = False
ATTEMPTS = 4  # fillings tried per patch; the one with the valences closest to ideal is kept
SQUARE_ITERATIONS = 150  # final fitting of every quad to its closest square, topology frozen
FIELD = True  # atoms take their arms from a smooth cross field of the source (fields.py)
LOCK_FOUR_CORNERED = False  # special case: plats with four sharp corners kept whole
SEEDING = "front"  # random: the budget drawn at random; front: rows grown from the boundary along the arms
BIRTH_DEATH = True  # during the relaxation, atoms too close merge and empty lattice places get an atom
RELAY = True  # a squeezed atom makes room far away: the push is relayed along its lattice line (make_room)
RELAY_HOPS = 60  # rounds a push may travel before it is given up
RELAY_STATS = dict(pushes=0, hops=0, longest=0)
BORDER_ROUNDS = 0  # rounds where pairs of neighbouring patches are relaxed again together, their common
                   # border freed: its atoms become free atoms, the push crosses it (mobile borders)
GRID_FILL = False  # a patch with four corners and equal opposite sides is filled as a plain grid

# ----------------------------------------------------------------------------------------------
# Half-edges of the source


class HalfEdges:
    def __init__(self, surface):
        faces = surface.faces
        n = len(surface.vertices)
        self.u = faces.ravel()
        self.v = faces[:, [1, 2, 0]].ravel()
        self.face = np.repeat(np.arange(len(faces)), 3)
        key = self.u * n + self.v
        order = np.argsort(key)
        twin_key = self.v * n + self.u
        k = np.searchsorted(key[order], twin_key)
        k = np.minimum(k, len(key) - 1)
        found = key[order][k] == twin_key
        self.twin = np.where(found, order[k], -1)
        self.n = n


def face_dual(surface, half, walls):
    """Graph of the faces, through the edges that are not walls; weight: centroid distance."""
    h = np.where((half.twin >= 0) & (np.arange(len(half.u)) < half.twin))[0]
    if walls is not None and len(walls):
        key = np.minimum(half.u[h], half.v[h]) * half.n + np.maximum(half.u[h], half.v[h])
        h = h[~np.isin(key, walls)]
    f, g = half.face[h], half.face[half.twin[h]]
    centroid = surface.vertices[surface.faces].mean(1)
    w = np.linalg.norm(centroid[f] - centroid[g], axis=1) + 1e-12
    n = len(surface.faces)
    return coo_matrix((np.concatenate([w, w]), (np.concatenate([f, g]), np.concatenate([g, f]))),
                      shape=(n, n)).tocsr()


# ----------------------------------------------------------------------------------------------
# Patches


def patch_check(surface, half, label, p, faces_of_p):
    """(is_disk, pinch_vertex or -1). A disk: Euler characteristic 1, one boundary loop, no
    vertex where the boundary touches itself."""
    hs = (faces_of_p[:, None] * 3 + np.arange(3)[None]).ravel()
    twin = half.twin[hs]
    outside = (twin < 0) | (label[half.face[np.maximum(twin, 0)]] != p)
    nb = int(outside.sum())
    F = len(faces_of_p)
    E = (3 * F + nb) // 2
    V = len(np.unique(surface.faces[faces_of_p]))
    if nb == 0:
        return False, -1
    bu, bv = half.u[hs][outside], half.v[hs][outside]
    out_degree = np.bincount(bu, minlength=half.n)
    pinch = np.where(out_degree > 1)[0]
    if len(pinch):
        return False, int(pinch[0])
    nxt = dict(zip(bu.tolist(), bv.tolist()))
    loops, seen = 0, set()
    for start in nxt:
        if start in seen:
            continue
        loops += 1
        x = start
        while x not in seen:
            seen.add(x)
            x = nxt[x]
    return (V - E + F == 1 and loops == 1), -1


def quad_regions(surface, half, comp, ncomp, corners):
    """Regions between sharp edges that are disks with exactly four sharp corners: each is kept as
    one patch, never split, so that it can be filled as a plain grid."""
    corner_set = set(int(c) for c in corners)
    locked = []
    if not corner_set:
        return locked
    for c in range(ncomp):
        fp = np.where(comp == c)[0]
        ok, _ = patch_check(surface, half, comp, c, fp)
        if ok and len(corner_set.intersection(np.unique(surface.faces[fp]).tolist())) == 4:
            locked.append(c)
    return locked


def build_layout(surface, half, count_patches, rng, walls=None, log=print, max_rounds=60, extra=(), corners=()):
    dual = face_dual(surface, half, walls)
    ncomp, comp = connected_components(dual, directed=False)
    seeds = [int(rng.choice(np.where(comp == c)[0])) for c in range(ncomp)] + [f for f in extra]
    distance = dijkstra(dual, indices=seeds, min_only=True)
    locked = quad_regions(surface, half, comp, ncomp, corners)
    if locked:
        in_locked = np.isin(comp, locked)
        distance[in_locked] = 0
        # the other patches share the rest of the surface by its area
        rest = surface.face_areas[~in_locked].sum() / surface.area
        count_patches = len(seeds) + max(0, int(round(rest * count_patches)) - (ncomp - len(locked)))
    while len(seeds) < count_patches:
        far = int(np.argmax(distance))
        seeds.append(far)
        np.minimum(distance, dijkstra(dual, indices=far, limit=float(distance[far])), out=distance)
    for round_ in range(max_rounds):
        distance, _, source = dijkstra(dual, indices=seeds, min_only=True, return_predecessors=True)
        position = {s: k for k, s in enumerate(seeds)}
        label = np.array([position[s] for s in source])
        bad = []
        for p in range(len(seeds)):
            fp = np.where(label == p)[0]
            ok, pinch = patch_check(surface, half, label, p, fp)
            if not ok:
                bad.append((p, fp, pinch))
        if not bad:
            return label, len(seeds), round_
        for p, fp, pinch in bad:
            if pinch >= 0:
                touching = fp[np.any(surface.faces[fp] == pinch, axis=1)]
                new = int(touching[np.argmax(distance[touching])])
            else:
                new = int(fp[np.argmax(distance[fp])])
            if new not in position:
                seeds.append(new)
                position[new] = len(seeds) - 1
        log(f"  layout round {round_}: {len(bad)} patches not disks, {len(seeds)} seeds")
    raise RuntimeError("could not cut the surface into disks")


def build_layout_adaptive(surface, half, spacing, cap_atoms, rng, walls=None, log=print, max_ratio=1.6,
                          max_rounds=80, extra=(), corners=()):
    """As few patches as possible: one per region between sharp edges, a patch split (a seed added
    at its farthest face) only while it is not a disk, holds more than cap_atoms atoms, or cannot
    be unfolded flat without stretching more than max_ratio (largest over smallest scale)."""
    dual = face_dual(surface, half, walls)
    ncomp, comp = connected_components(dual, directed=False)
    seeds = [int(rng.choice(np.where(comp == c)[0])) for c in range(ncomp)] + [f for f in extra]
    locked = set(quad_regions(surface, half, comp, ncomp, corners))
    checked = {}
    for round_ in range(max_rounds):
        distance, _, source = dijkstra(dual, indices=seeds, min_only=True, return_predecessors=True)
        position = {s: k for k, s in enumerate(seeds)}
        label = np.array([position[s] for s in source])
        new = []
        for p in range(len(seeds)):
            fp = np.where(label == p)[0]
            key = (seeds[p], len(fp), int(fp.sum()))
            if checked.get(key):
                continue
            ok, pinch = patch_check(surface, half, label, p, fp)
            reason = None
            if int(comp[seeds[p]]) in locked and (label[comp == comp[seeds[p]]] == p).all():
                checked[key] = True
                continue
            if not ok:
                reason = "not a disk"
            elif surface.face_areas[fp].sum() / spacing ** 2 > cap_atoms:
                reason = "too large"
            else:
                domain = flat.Domain(surface, fp)
                ratio = domain.scale.max() / max(domain.scale.min(), 1e-12)
                if domain.folded or ratio > max_ratio:
                    reason = "stretched"
            if reason is None:
                checked[key] = True
                continue
            if pinch >= 0:
                touching = fp[np.any(surface.faces[fp] == pinch, axis=1)]
                f = int(touching[np.argmax(distance[touching])])
            else:
                f = int(fp[np.argmax(distance[fp])])
            if f not in position:
                new.append(f)
        if not new:
            return label, len(seeds), round_
        seeds.extend(dict.fromkeys(new))
        log(f"  layout round {round_}: {len(new)} patches split, {len(seeds)} patches")
    raise RuntimeError("could not cut the surface into flat disks")


# ----------------------------------------------------------------------------------------------
# Chains: the borders between patches, between junctions


class Chain:
    __slots__ = ("verts", "left", "right", "length", "count", "atoms", "loop", "collapsed", "arc")


def build_chains(surface, half, label, corners):
    n = half.n
    tw = half.twin
    other = np.where(tw >= 0, label[half.face[np.maximum(tw, 0)]], -1)
    mine = label[half.face]
    border = mine != other
    # undirected border edges: keep the half-edge whose face is in the lower patch, or the only one
    keep = border & ((tw < 0) | (mine < other))
    bu, bv = half.u[keep], half.v[keep]
    adjacency = [[] for _ in range(n)]
    for k, (a, b) in enumerate(zip(bu.tolist(), bv.tolist())):
        adjacency[a].append((b, k))
        adjacency[b].append((a, k))
    degree = np.array([len(a) for a in adjacency])
    junction = degree >= 3
    on_border = degree > 0
    if corners is not None and len(corners):
        junction[corners[on_border[corners]]] = True
    # left/right patch of each directed border edge
    side = {}
    for h in np.where(border)[0]:
        side[(int(half.u[h]), int(half.v[h]))] = int(mine[h])
    used = np.zeros(len(bu), bool)
    chains = []

    def walk(start, nxt, e):
        verts, cur = [start], nxt
        used[e] = True
        while True:
            verts.append(cur)
            if junction[cur] or cur == start:
                break
            step = [(w, f) for w, f in adjacency[cur] if not used[f]]
            if not step:
                break
            used[step[0][1]] = True
            cur = step[0][0]
        c = Chain()
        c.verts = np.array(verts, np.int64)
        c.left = side.get((verts[0], verts[1]), -1)
        c.right = side.get((verts[1], verts[0]), -1)
        # a border drawn on the triangles zigzags: its length is measured on a smoothed copy, so that
        # the atoms are evenly spaced along the line it stands for
        p = smoothed_polyline(surface.vertices[c.verts])
        step_len = np.linalg.norm(p[1:] - p[:-1], axis=1)
        c.arc = np.concatenate([[0], np.cumsum(step_len)])
        c.length = float(c.arc[-1])
        c.loop = verts[0] == verts[-1]
        c.collapsed = False
        chains.append(c)

    for start in np.where(junction)[0]:
        for nxt, e in adjacency[start]:
            if not used[e]:
                walk(int(start), nxt, e)
    # closed borders with no junction: one of their vertices becomes one
    for e in range(len(bu)):
        if not used[e]:
            start = int(bu[e])
            junction[start] = True
            walk(start, int(bv[e]), e)
    return chains, junction


# ----------------------------------------------------------------------------------------------
# The three passes


def smoothed_polyline(p, passes=30):
    p = p.copy()
    if len(p) < 3:
        return p
    for _ in range(min(passes, 2 * len(p))):
        p[1:-1] = (p[:-2] + p[1:-1] + p[2:]) / 3
    return p


class UnionFind:
    def __init__(self):
        self.parent = {}

    def find(self, x):
        self.parent.setdefault(x, x)
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a, b, keep):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            root = ra if keep == a else rb
            self.parent[ra] = root
            self.parent[rb] = root


def quad_patch_sides(surface, half, label, patch_count, chains, chain_of_edge, junction, corners, walls):
    """Patches bounded only by sharp lines (or the source's border) with exactly four sharp corners:
    for each, its four sides as lists of chain numbers, in order around the patch."""
    corner_set = set(int(c) for c in corners)
    wall_set = set(walls.tolist()) if walls is not None else set()
    out = []
    if not corner_set:
        return out
    for p in range(patch_count):
        fp = np.where(label == p)[0]
        loop = boundary_loop(surface, half, label, p, fp, junction)
        at = [k for k, v in enumerate(loop) if v in corner_set]
        if len(at) != 4:
            continue
        sharp = all((min(a, b) * half.n + max(a, b)) in wall_set or chains[chain_of_edge[(min(a, b), max(a, b))][0]].right < 0
                    or chains[chain_of_edge[(min(a, b), max(a, b))][0]].left < 0
                    for a, b in zip(loop, loop[1:] + loop[:1]))
        if not sharp:
            continue
        sides = []
        for k in range(4):
            side = []
            i = at[k]
            while i != at[(k + 1) % 4]:
                a, b = loop[i], loop[(i + 1) % len(loop)]
                ci = chain_of_edge[(min(a, b), max(a, b))][0]
                if not side or side[-1] != ci:
                    side.append(ci)
                i = (i + 1) % len(loop)
            sides.append(side)
        out.append((p, sides))
    return out


def vertex_pass(chains, junction, corners, spacing, collapse=0.4):
    """One atom per junction; junctions joined by a chain shorter than collapse * spacing merge (a
    sharp corner keeps its place). Returns the atom (a source vertex) of each junction."""
    uf = UnionFind()
    is_corner = set(corners.tolist()) if corners is not None else set()
    merged = set()
    for c in sorted(chains, key=lambda c: c.length):
        a, b = int(c.verts[0]), int(c.verts[-1])
        if c.loop or c.length >= collapse * spacing:
            continue
        if a in merged or b in merged or (a in is_corner and b in is_corner):
            continue
        c.collapsed = True
        uf.union(a, b, keep=b if b in is_corner else a)
        merged.update((a, b))
    atom_of = {int(v): uf.find(int(v)) for v in np.where(junction)[0]}
    return atom_of


def edge_pass(chains, atom_of, patch_count, spacing, log=print, quad_sides=()):
    """Segment counts; opposite sides of the four-sided patches made equal; then parity: every patch
    gets an even number of boundary atoms, toggling chains away from the four-sided patches."""
    for c in chains:
        same_ends = atom_of[int(c.verts[0])] == atom_of[int(c.verts[-1])]
        c.count = 0 if c.collapsed else max(3 if same_ends else 1, int(round(c.length / spacing)))
    OUT = patch_count  # the outside of an open surface: no parity asked

    def minimum(c):
        return 3 if atom_of[int(c.verts[0])] == atom_of[int(c.verts[-1])] else 1

    # opposite sides equal: both sides brought to the count of their mean length
    for _ in range(8):
        changed = False
        for p, sides in quad_sides:
            for s0, s1 in ((sides[0], sides[2]), (sides[1], sides[3])):
                ideal = 0.5 * sum(chains[k].length for k in s0 + s1) / spacing
                target = max(len(s0), len(s1), int(round(ideal)))
                for side in (s0, s1):
                    while sum(chains[k].count for k in side) != target:
                        more = sum(chains[k].count for k in side) < target
                        if more:
                            k = max(side, key=lambda k: chains[k].length / spacing - chains[k].count)
                            chains[k].count += 1
                        else:
                            ok = [k for k in side if chains[k].count - 1 >= minimum(chains[k])]
                            if not ok:
                                break
                            k = max(ok, key=lambda k: chains[k].count - chains[k].length / spacing)
                            chains[k].count -= 1
                        changed = True
        if not changed:
            break
    protected = {k for _, sides in quad_sides for side in sides for k in side}

    def boundary_counts():
        b = np.zeros(patch_count + 1, int)
        for c in chains:
            for s in (c.left, c.right):
                b[s if s >= 0 else OUT] += c.count
        return b

    incident = [[] for _ in range(patch_count + 1)]
    for k, c in enumerate(chains):
        if c.collapsed:
            continue
        a = c.left if c.left >= 0 else OUT
        b = c.right if c.right >= 0 else OUT
        incident[a].append((k, b))
        incident[b].append((k, a))
    toggles = 0
    b = boundary_counts()
    odd = set(int(p) for p in np.where(b[:patch_count] % 2 == 1)[0])
    while odd:
        start = odd.pop()
        for avoid in (protected, set()):
            parent = {start: None}
            queue = deque([start])
            target = None
            while queue:
                x = queue.popleft()
                if x != start and (x in odd or x == OUT):
                    target = x
                    break
                for k, y in incident[x]:
                    if y not in parent and k not in avoid:
                        parent[y] = (x, k)
                        queue.append(y)
            if target is not None:
                break
        if target is None:
            raise RuntimeError("an odd patch with no partner")
        odd.discard(target)
        x = target
        while parent[x] is not None:
            x, k = parent[x]
            c = chains[k]
            ideal = c.length / spacing
            if c.count - 1 >= minimum(c) and c.count > ideal:
                c.count -= 1
            else:
                c.count += 1
            toggles += 1
    # at least four atoms per patch, and no two chains of one segment between the same atoms
    b = boundary_counts()
    for p in range(patch_count):
        while b[p] < 4:
            mine = [c for c in chains if p in (c.left, c.right) and not c.collapsed]
            c = max(mine, key=lambda c: c.length)
            c.count += 2
            b = boundary_counts()
    seen = {}
    for c in chains:
        if c.count == 1:
            key = tuple(sorted((atom_of[int(c.verts[0])], atom_of[int(c.verts[-1])])))
            if key in seen:
                c.count = 3
            seen[key] = True
    b = boundary_counts()
    assert not (b[:patch_count] % 2).any()
    return toggles


def place_chain_atoms(chains):
    """Interior atoms of each chain, evenly spaced by arc length: (u, v, t) on a source edge."""
    for c in chains:
        c.atoms = []
        for k in range(1, max(c.count, 0)):
            s = c.length * k / c.count
            i = min(int(np.searchsorted(c.arc, s, side="right")) - 1, len(c.verts) - 2)
            t = (s - c.arc[i]) / max(c.arc[i + 1] - c.arc[i], 1e-30)
            c.atoms.append((int(c.verts[i]), int(c.verts[i + 1]), float(t)))


# ----------------------------------------------------------------------------------------------
# Triangulation of a polygon with points inside (constrained Delaunay, small sizes)


def orient(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def incircle(a, b, c, d):
    m_ = np.array([[a[0] - d[0], a[1] - d[1], (a[0] - d[0]) ** 2 + (a[1] - d[1]) ** 2],
                   [b[0] - d[0], b[1] - d[1], (b[0] - d[0]) ** 2 + (b[1] - d[1]) ** 2],
                   [c[0] - d[0], c[1] - d[1], (c[0] - d[0]) ** 2 + (c[1] - d[1]) ** 2]])
    return np.linalg.det(m_)


class Triangulation:
    def __init__(self, P):
        self.P = P
        self.tris = []
        self.edge = {}

    def add(self, a, b, c):
        t = len(self.tris)
        self.tris.append((a, b, c))
        for x, y in ((a, b), (b, c), (c, a)):
            self.edge[(x, y)] = t
        return t

    def remove(self, t):
        a, b, c = self.tris[t]
        for x, y in ((a, b), (b, c), (c, a)):
            if self.edge.get((x, y)) == t:
                del self.edge[(x, y)]
        self.tris[t] = None

    def ear_clip(self, polygon):
        P = self.P
        idx = list(polygon)
        guard = 0
        while len(idx) > 3 and guard < 10000:
            guard += 1
            best, best_k = None, None
            for k in range(len(idx)):
                i0, i1, i2 = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
                area = orient(P[i0], P[i1], P[i2])
                if area <= 0:
                    continue
                inside = False
                for j in idx:
                    if j in (i0, i1, i2):
                        continue
                    if (orient(P[i0], P[i1], P[j]) >= 0 and orient(P[i1], P[i2], P[j]) >= 0
                            and orient(P[i2], P[i0], P[j]) >= 0):
                        inside = True
                        break
                if inside:
                    continue
                # prefer the ear with the largest smallest angle
                q = min_angle(P[i0], P[i1], P[i2])
                if best is None or q > best:
                    best, best_k = q, k
            if best_k is None:
                return False  # not a simple polygon
            k = best_k
            self.add(idx[k - 1], idx[k], idx[(k + 1) % len(idx)])
            idx.pop(k)
        if len(idx) == 3:
            if orient(P[idx[0]], P[idx[1]], P[idx[2]]) <= 0:
                return False
            self.add(*idx)
        return True

    def legalize(self, a, b, p):
        """Edge a-b of triangle (a, b, p): flip while the opposite vertex is inside the circle."""
        stack = [(a, b, p)]
        while stack:
            a, b, p = stack.pop()
            t1 = self.edge.get((a, b))
            t2 = self.edge.get((b, a))
            if t1 is None or t2 is None:
                continue
            d = [x for x in self.tris[t2] if x not in (a, b)][0]
            P = self.P
            if incircle(P[a], P[b], P[p], P[d]) > 1e-18:
                if orient(P[a], P[d], P[p]) <= 0 or orient(P[d], P[b], P[p]) <= 0:
                    continue
                self.remove(t1)
                self.remove(t2)
                self.add(a, d, p)
                self.add(d, b, p)
                stack.append((a, d, p))
                stack.append((d, b, p))

    def insert(self, i):
        P = self.P
        p = P[i]
        best, best_t = -np.inf, None
        for t, tri in enumerate(self.tris):
            if tri is None:
                continue
            a, b, c = tri
            area = orient(P[a], P[b], P[c])
            s = min(orient(P[a], P[b], p), orient(P[b], P[c], p), orient(P[c], P[a], p)) / max(area, 1e-300)
            if s > best:
                best, best_t = s, t
        if best_t is None or best < -1e-9:
            return False
        a, b, c = self.tris[best_t]
        if best < 1e-9:
            # on an edge: nudge the point towards the centroid of its triangle
            centre = (P[a] + P[b] + P[c]) / 3
            P[i] = p + 1e-6 * (centre - p) / max(np.linalg.norm(centre - p), 1e-30) * np.linalg.norm(P[a] - P[b])
        self.remove(best_t)
        self.add(a, b, i)
        self.add(b, c, i)
        self.add(c, a, i)
        for x, y in ((a, b), (b, c), (c, a)):
            self.legalize(x, y, i)
        return True

    def lawson(self, limit=20):
        for _ in range(limit):
            flipped = False
            for t, tri in enumerate(self.tris):
                if tri is None:
                    continue
                for x, y in ((tri[0], tri[1]), (tri[1], tri[2]), (tri[2], tri[0])):
                    if self.tris[t] is None:
                        break
                    p = [z for z in self.tris[t] if z not in (x, y)][0]
                    self.legalize(x, y, p)
                    if self.edge.get((x, y)) is None:
                        flipped = True
            if not flipped:
                break

    def triangles(self):
        return [t for t in self.tris if t is not None]


def min_angle(a, b, c):
    best = np.inf
    for p, q, r in ((a, b, c), (b, c, a), (c, a, b)):
        u, w = q - p, r - p
        cosang = np.dot(u, w) / max(np.linalg.norm(u) * np.linalg.norm(w), 1e-300)
        best = min(best, math.acos(max(-1, min(1, cosang))))
    return best


def polygon_is_simple(P, polygon):
    k = len(polygon)
    for i in range(k):
        a, b = P[polygon[i]], P[polygon[(i + 1) % k]]
        for j in range(i + 2, k):
            if i == 0 and j == k - 1:
                continue
            c, d = P[polygon[j]], P[polygon[(j + 1) % k]]
            if (orient(a, b, c) * orient(a, b, d) < 0) and (orient(c, d, a) * orient(c, d, b) < 0):
                return False
    return True


# ----------------------------------------------------------------------------------------------
# Quads from triangles


def quad_angles(P, quad):
    """Interior angles of a counter-clockwise polygon, in radians (above pi where it is concave)."""
    angles = []
    for k in range(len(quad)):
        p = P[quad[k]]
        u = P[quad[k - 1]] - p
        w = P[quad[(k + 1) % len(quad)]] - p
        ang = math.atan2(w[0] * u[1] - w[1] * u[0], np.dot(u, w))
        angles.append(ang + 2 * math.pi if ang < 0 else ang)
    return angles


def quad_quality(P, quad):
    """1 for a square-angled quad, 0 or less when an angle reaches 0 or 180 degrees."""
    angles = quad_angles(P, quad)
    if max(angles) >= math.pi * 0.98:
        return -1.0
    return 1 - max(abs(a - math.pi / 2) for a in angles) / (math.pi / 2)


def match_triangles(P, tris, theta, weight_alignment=0.5):
    """Greedy matching of triangles into quads on the quality of the quad, then swaps along
    augmenting paths of length three. Returns (quads, leftover triangles)."""
    edge = {}
    for t, (a, b, c) in enumerate(tris):
        for x, y in ((a, b), (b, c), (c, a)):
            edge[(x, y)] = t
    candidates = {}
    for (x, y), t1 in edge.items():
        t2 = edge.get((y, x))
        if t2 is None or t1 > t2:
            continue
        c = [z for z in tris[t1] if z not in (x, y)][0]
        d = [z for z in tris[t2] if z not in (x, y)][0]
        quad = (x, d, y, c)
        q = quad_quality(P, quad)
        if q <= 0:
            continue
        direction = P[y] - P[x]
        phi = math.atan2(direction[1], direction[0])
        th = 0.5 * (theta[x] + theta[y]) if abs(theta[x] - theta[y]) < math.pi / 4 else theta[x]
        diagonal = 0.5 * (1 - math.cos(4 * (phi - th)))
        candidates[(t1, t2)] = (q + weight_alignment * diagonal, quad)
    neighbours = [[] for _ in tris]
    for (t1, t2), (w, quad) in candidates.items():
        neighbours[t1].append((t2, w, quad))
        neighbours[t2].append((t1, w, quad))
    mate = [-1] * len(tris)
    for (t1, t2), (w, quad) in sorted(candidates.items(), key=lambda kv: -kv[1][0]):
        if mate[t1] < 0 and mate[t2] < 0:
            mate[t1], mate[t2] = t2, t1
    # augmenting paths: free t - u = v - free w  becomes  t = u - v = w
    changed = True
    while changed:
        changed = False
        for t in range(len(tris)):
            if mate[t] >= 0:
                continue
            done = False
            for u, _, _ in neighbours[t]:
                v = mate[u]
                if v < 0:
                    mate[t], mate[u] = u, t
                    done = True
                    break
                for w, _, _ in neighbours[v]:
                    if w != u and w != t and mate[w] < 0:
                        mate[t], mate[u] = u, t
                        mate[v], mate[w] = w, v
                        done = True
                        break
                if done:
                    break
            if done:
                changed = True
        # longer augmenting paths by breadth-first search (no blossom shrinking: may miss some)
        for t in range(len(tris)):
            if mate[t] >= 0:
                continue
            parent = {t: None}
            queue = deque([t])
            end = None
            while queue and end is None:
                x = queue.popleft()
                for u, _, _ in neighbours[x]:
                    if u in parent:
                        continue
                    if mate[u] < 0 and u != t:
                        parent[u] = x
                        end = u
                        break
                    v = mate[u]
                    if v < 0 or v in parent:
                        continue
                    parent[u] = x
                    parent[v] = u
                    queue.append(v)
            if end is not None:
                # flip the path: end - parent ... t
                x = end
                while x is not None:
                    y = parent[x]
                    nxt = parent[y] if y is not None else None
                    mate[x], mate[y] = y, x
                    x = nxt
                changed = True
    quads, left = [], []
    for t in range(len(tris)):
        if mate[t] < 0:
            left.append(list(tris[t]))
        elif t < mate[t]:
            quads.append(list(candidates[(t, mate[t])][1]))
    return quads, left


def best_hexagon_split(P, hexagon):
    best, best_split = -np.inf, None
    for k in range(3):
        h = hexagon[k:] + hexagon[:k]
        a, b = [h[0], h[1], h[2], h[3]], [h[3], h[4], h[5], h[0]]
        q = min(quad_quality(P, a), quad_quality(P, b))
        if q > best:
            best, best_split = q, [a, b]
    return best_split, best


def pair_leftovers(P, faces):
    """Pair the triangles left over along paths of faces; every edge crossed gets a midpoint.
    P is a list of 2D points (grows); faces a list of vertex lists (CCW). Returns faces, new
    points added, splits made."""
    added = 0
    hexagons_with_centre = 0
    while True:
        tri = [i for i, f in enumerate(faces) if len(f) == 3]
        if not tri:
            break
        edge = {}
        for i, f in enumerate(faces):
            for k in range(len(f)):
                edge[(f[k], f[(k + 1) % len(f)])] = i
        start = tri[0]
        parent = {start: None}
        queue = deque([start])
        target = None
        while queue:
            g = queue.popleft()
            if g != start and len(faces[g]) == 3:
                target = g
                break
            f = faces[g]
            for k in range(len(f)):
                a, b = f[k], f[(k + 1) % len(f)]
                h = edge.get((b, a))
                if h is not None and h not in parent:
                    parent[h] = (g, a, b)
                    queue.append(h)
        if target is None:
            raise RuntimeError("a lone triangle")
        x = target
        path = [target]
        while parent[x] is not None:
            g, a, b = parent[x]
            # split edge a-b (a->b in g, b->a in x)
            mid = len(P)
            P.append(0.5 * (P[a] + P[b]))
            added += 1
            fg = faces[g]
            k = next(k for k in range(len(fg)) if fg[k] == a and fg[(k + 1) % len(fg)] == b)
            fg.insert(k + 1, mid)
            fx = faces[x]
            k = next(k for k in range(len(fx)) if fx[k] == b and fx[(k + 1) % len(fx)] == a)
            fx.insert(k + 1, mid)
            x = g
            path.append(g)
        new_faces = []
        for i, f in enumerate(faces):
            if len(f) == 6:
                split, q = best_hexagon_split(P, f)
                if q <= 0:
                    # a centre and three quads
                    centre = len(P)
                    P.append(np.mean([P[v] for v in f], axis=0))
                    added += 1
                    hexagons_with_centre += 1
                    split = [[centre, f[0], f[1], f[2]], [centre, f[2], f[3], f[4]], [centre, f[4], f[5], f[0]]]
                new_faces.extend(split)
            else:
                new_faces.append(f)
        faces = new_faces
    return faces, added, hexagons_with_centre


def smooth(P, faces, fixed, iterations=20, step=0.5):
    """Laplacian smoothing of the free vertices in the plane; an iteration that would turn a face
    over (or make it concave) is undone and the smoothing stops."""
    P = np.array(P)
    n = len(P)
    nb = [set() for _ in range(n)]
    for f in faces:
        for k in range(len(f)):
            a, b = f[k], f[(k + 1) % len(f)]
            nb[a].add(b)
            nb[b].add(a)
    free = [v for v in range(n) if not fixed[v] and nb[v]]
    rows = np.repeat(free, [len(nb[v]) for v in free])
    cols = np.concatenate([list(nb[v]) for v in free]) if free else np.zeros(0, int)
    count = np.array([len(nb[v]) for v in free])
    faces_arr = np.array(faces)

    def concave(Q):
        p = Q[faces_arr]
        c = np.roll(p, -1, 1) - p
        d = np.roll(p, 1, 1) - p
        cross = c[..., 0] * d[..., 1] - c[..., 1] * d[..., 0]
        return int((cross <= 0).sum())

    base = concave(P)
    for _ in range(iterations):
        if not free:
            break
        mean = np.zeros((len(free), 2))
        np.add.at(mean, np.searchsorted(free, rows), P[cols])
        mean /= count[:, None]
        Q = P.copy()
        Q[free] = (1 - step) * P[free] + step * mean
        if concave(Q) > base:
            break
        P = Q
        base = concave(P)
    return P


def boundary_ideal(polygon):
    """Valence wanted at each boundary vertex of a patch: one quad per right angle, at least one."""
    B = len(polygon)
    ideal = np.zeros(B, int)
    for k in range(B):
        u = polygon[k - 1] - polygon[k]
        w = polygon[(k + 1) % B] - polygon[k]
        ang = math.atan2(w[0] * u[1] - w[1] * u[0], np.dot(u, w))
        ang = ang + 2 * math.pi if ang < 0 else ang
        ideal[k] = max(2, int(round(ang / (math.pi / 2))) + 1)
    return ideal


# ----------------------------------------------------------------------------------------------
# The face pass: one patch


def boundary_loop(surface, half, label, p, faces_of_p, junction):
    hs = (faces_of_p[:, None] * 3 + np.arange(3)[None]).ravel()
    twin = half.twin[hs]
    outside = (twin < 0) | (label[half.face[np.maximum(twin, 0)]] != p)
    bu, bv = half.u[hs][outside], half.v[hs][outside]
    nxt = dict(zip(bu.tolist(), bv.tolist()))
    start = next((v for v in nxt if junction[v]), next(iter(nxt)))
    loop = [start]
    x = nxt[start]
    while x != start:
        loop.append(x)
        x = nxt[x]
    return loop


def four_corners(P, threshold=math.radians(50)):
    """Indices of the four boundary atoms that turn the most, if exactly four turn by more than `threshold`."""
    a = P - np.roll(P, 1, 0)
    b = np.roll(P, -1, 0) - P
    turn = np.arctan2(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0], (a * b).sum(1))
    corners = np.where(turn > threshold)[0]
    if len(corners) != 4 or (np.abs(turn) > threshold).sum() != 4:
        return None
    return [int(c) for c in corners]


def grid_fill(P):
    """Fill a counter-clockwise boundary with four corners and equal opposite sides as an n x m grid.

    Returns (points, quads) with the boundary atoms first, in their order, or None."""
    B = len(P)
    corners = four_corners(P)
    if corners is None:
        return None
    sides = [[(corners[k] + i) % B for i in range((corners[(k + 1) % 4] - corners[k]) % B + 1)] for k in range(4)]
    n, m = len(sides[0]) - 1, len(sides[1]) - 1
    if len(sides[2]) - 1 != n or len(sides[3]) - 1 != m or n < 1 or m < 1:
        return None
    grid = np.full((n + 1, m + 1), -1)
    for i in range(n + 1):
        grid[i, 0] = sides[0][i]
        grid[i, m] = sides[2][n - i]
    for j in range(m + 1):
        grid[n, j] = sides[1][j]
        grid[0, j] = sides[3][m - j]
    points = [p for p in P]
    # transfinite interpolation, parameters by arc length along each side
    def params(side):
        d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P[side], axis=0), axis=1))])
        return d / max(d[-1], 1e-30)
    s0, s2 = params(sides[0]), params(sides[2])[::-1]
    s1, s3 = params(sides[1]), params(sides[3])[::-1]
    for i in range(1, n):
        for j in range(1, m):
            u = 0.5 * (s0[i] + (1 - s2[i]))
            v = 0.5 * (s1[j] + (1 - s3[j]))
            bottom, top = P[grid[i, 0]], P[grid[i, m]]
            left, right = P[grid[0, j]], P[grid[n, j]]
            q = ((1 - v) * bottom + v * top + (1 - u) * left + u * right
                 - (1 - u) * (1 - v) * P[grid[0, 0]] - u * (1 - v) * P[grid[n, 0]]
                 - u * v * P[grid[n, m]] - (1 - u) * v * P[grid[0, m]])
            grid[i, j] = len(points)
            points.append(q)
    points = np.array(points)
    quads = [[int(grid[i, j]), int(grid[i + 1, j]), int(grid[i + 1, j + 1]), int(grid[i, j + 1])]
             for i in range(n) for j in range(m)]
    # every quad must be counter-clockwise and convex, or the grid is folded
    for q in quads:
        c = points[q]
        for k in range(4):
            if orient(c[k - 1], c[k], c[(k + 1) % 4]) <= 0:
                return None
    return points, quads


def face_job(surface, half, label, p, junction, atom_of, chain_of_edge, chains, spacing, rng,
             iterations=1000, temperature=0.05, arms=4, check_only=False, field=None, seeds=None):
    """seeds: (global faces, barycentrics) of atoms already placed by an earlier round; they replace the
    front grown from the boundary (births still fill what they leave empty)."""
    fp = np.where(label == p)[0]
    domain = flat.Domain(surface, fp)
    uv_of = lambda v: domain.uv[np.searchsorted(domain.vertices, v)]
    loop = boundary_loop(surface, half, label, p, fp, junction)
    # boundary atoms in order: ('j', vertex, atom) or ('e', chain, index)
    refs, P = [], []
    k = 0
    L = len(loop)
    while k < L:
        v = loop[k]
        if junction[v]:
            refs.append(("j", atom_of[v]))
            P.append(uv_of(v))
        a, b = loop[k], loop[(k + 1) % L]
        ci, pos = chain_of_edge[(min(a, b), max(a, b))]
        c = chains[ci]
        forward = int(c.verts[pos]) == a
        # walk to the end of this chain
        steps = 1
        while not junction[loop[(k + steps) % L]]:
            steps += 1
        atoms = list(range(len(c.atoms)))
        if not forward:
            atoms = atoms[::-1]
        for ai in atoms:
            u, w, t = c.atoms[ai]
            refs.append(("e", ci, ai))
            P.append((1 - t) * uv_of(u) + t * uv_of(w))
        k += steps
    # collapsed junctions: consecutive duplicates
    keep = [i for i in range(len(refs)) if refs[i] != refs[i - 1]]
    refs = [refs[i] for i in keep]
    P = [P[i] for i in keep]
    B = len(refs)
    P = np.array(P, float)
    # three boundary atoms in a straight line leave no ear to cut: nudge the middle one inwards
    for k in range(len(P)):
        a, b, c = P[k - 1], P[k], P[(k + 1) % len(P)]
        side = np.linalg.norm(c - a)
        if abs(orient(a, b, c)) < 1e-6 * side * side:
            d = (c - a) / max(side, 1e-30)
            P[k] = b + 2e-3 * side * np.array([-d[1], d[0]])
    if check_only:
        hs = (fp[:, None] * 3 + np.arange(3)[None]).ravel()
        tw = half.twin[hs]
        outside = int(((tw < 0) | (label[half.face[np.maximum(tw, 0)]] != p)).sum())
        one_loop = outside == len(loop) and len(domain.faces) == len(fp)
        return one_loop and polygon_is_simple(P, list(range(len(P)))) and domain.folded == 0
    poly_path = Path(P)
    bscale = domain.scale[domain.locate(P)[0]]
    if field is not None:
        # the cross field carried into the unfolding: one angle per face of the patch
        d2 = np.einsum("fij,fj->fi", domain.to_plane, field[domain.faces])
        field_angle = np.arctan2(d2[:, 1], d2[:, 0])
    area = surface.face_areas[fp].sum()
    budget = max(0, int(round(area / spacing ** 2 - B / 2 + 1)))
    def locate_atoms(X):
        lf, _ = domain.locate(X)
        return domain.scale[lf], (field_angle[lf] if field is not None else None)

    def empty_place(site, site_scale, Q, ignore):
        """A lattice place is free when it is inside, 0.4 cell from the boundary and no atom other
        than those in ignore is within 0.7 cell."""
        if not poly_path.contains_point(site):
            return False
        if distance_to_polygon(site[None], P)[0] * site_scale <= 0.4 * spacing:
            return False
        d = np.linalg.norm(Q - site, axis=1) * site_scale
        d[list(ignore)] = np.inf
        return d.min() > 0.7 * spacing

    def relay(Q, theta, scale, fixed, start, direction, tree, hops):
        """The squeezed atom start pushes along its arm closest to direction; each atom pushed
        passes the push on to the atom on its own arm in the same direction, one hop per round,
        until one finds an empty lattice place ahead (the push is absorbed) or hits the boundary
        or a fixed atom (blocked). Returns the path and the empty place, or None."""
        path, u = [start], direction
        for _ in range(hops):
            h = path[-1]
            arms = theta[h] + np.arange(4) * np.pi / 2
            a = np.stack([np.cos(arms), np.sin(arms)], 1)
            u = a[np.argmax(a @ u)]
            cell = spacing / scale[h]
            site = Q[h] + cell * u
            near = [k for k in tree.query_ball_point(site, 0.45 * cell) if k not in path]
            if not near:
                return (path, site) if empty_place(site, scale[h], Q, path) else None
            nxt = min(near, key=lambda k: np.linalg.norm(Q[k] - site))
            if fixed[nxt]:
                return None
            path.append(nxt)
        return None

    def make_room(Q, theta, kind, scale):
        """Marc's rule (2026-12-15): when an atom has no room, the push goes far, not only to the
        neighbour. Two free atoms closer than 0.75 cell: one of them pushes along a lattice line,
        the push relayed from atom to atom, and if it reaches an empty place every atom of the line
        steps one place forward (the last one into the empty place, the squeezed one into the place
        of the first). Pairs are taken closest first; the shortest relay wins."""
        fixed = kind > 0
        moved = 0
        reach = 0.75 * spacing / max(scale.min(), 1e-9)
        for _ in range(len(Q)):
            tree = cKDTree(Q)
            pairs = [(np.linalg.norm(Q[i] - Q[j]) * 0.5 * (scale[i] + scale[j]), i, j) for i, j in tree.query_pairs(reach)]
            pairs = sorted(x for x in pairs if x[0] < 0.75 * spacing and not (fixed[x[1]] and fixed[x[2]]))
            done = False
            for _, i, j in pairs:
                best = None
                for s, t in ((i, j), (j, i)):
                    if fixed[s]:
                        continue
                    d = Q[s] - Q[t]
                    n = np.linalg.norm(d)
                    if n < 1e-12:
                        continue
                    r = relay(Q, theta, scale, fixed, s, d / n, tree, RELAY_HOPS)
                    if r is not None and (best is None or len(r[0]) < len(best[0])):
                        best = r
                if best is None:
                    continue
                path, site = best
                targets = np.vstack([Q[path[1:]], site[None]])
                Q[path] = targets
                moved += len(path)
                RELAY_STATS['pushes'] += 1; RELAY_STATS['hops'] += len(path)
                RELAY_STATS['longest'] = max(RELAY_STATS['longest'], len(path))
                done = True
                break
            if not done:
                break
        return Q, moved

    def birth_death(Q, theta, kind, scale, births=True):
        """Local rules with no count imposed: two atoms closer than 0.6 cell merge (a free atom
        next to a fixed one goes); a free atom closer than 0.35 cell to the boundary goes; every arm
        that points to an empty place of the lattice (no atom within 0.7 cell, inside, 0.4 cell
        from the boundary) gets an atom there. With RELAY, squeezed atoms first try to make room
        far away (make_room); only those that find none merge."""
        if RELAY:
            Q, _ = make_room(Q, theta, kind, scale)
        fixed = kind > 0
        alive = np.ones(len(Q), bool)
        tree = cKDTree(Q)
        for i, j in tree.query_pairs(0.6 * spacing / max(scale.min(), 1e-9)):
            if not (alive[i] and alive[j]):
                continue
            if np.linalg.norm(Q[i] - Q[j]) * 0.5 * (scale[i] + scale[j]) >= 0.6 * spacing:
                continue
            if fixed[i] and fixed[j]:
                continue
            if fixed[i] or fixed[j]:
                alive[j if fixed[i] else i] = False
            else:
                Q[i] = 0.5 * (Q[i] + Q[j])
                alive[j] = False
        free = np.where(~fixed & alive)[0]
        if len(free):
            alive[free[distance_to_polygon(Q[free], P) * scale[free] < 0.35 * spacing]] = False
        Q, theta, kind, scale = Q[alive], theta[alive], kind[alive], scale[alive]
        born = 0
        if births:
            k = np.arange(4) * np.pi / 2
            a = theta[:, None] + k[None]
            step = (spacing / scale)[:, None]
            sites = (Q[:, None, :] + step[..., None] * np.stack([np.cos(a), np.sin(a)], -1)).reshape(-1, 2)
            site_scale = np.repeat(scale, 4)
            ok = poly_path.contains_points(sites)
            ok &= distance_to_polygon(sites, P) * site_scale > 0.4 * spacing
            d, _ = cKDTree(Q).query(sites)
            ok &= d * site_scale > 0.7 * spacing
            sites, site_scale = sites[ok], site_scale[ok]
            accepted = []
            for q, sc in zip(sites, site_scale):
                if all(np.linalg.norm(q - r) * sc > 0.7 * spacing for r in accepted[-64:]):
                    if not accepted or cKDTree(np.array(accepted)).query(q)[0] * sc > 0.7 * spacing:
                        accepted.append(q)
            if accepted:
                new = np.array(accepted)
                sc, th = locate_atoms(new)
                if th is None:
                    th = theta[cKDTree(Q).query(new)[1]]
                Q = np.vstack([Q, new]); theta = np.concatenate([theta, th])
                kind = np.concatenate([kind, np.zeros(len(new), int)]); scale = np.concatenate([scale, sc])
                born = len(new)
        return Q, theta, kind, scale, born

    given = None
    if seeds is not None:
        lf = domain.index(seeds[0])
        ok = lf >= 0
        given = domain.to_2d(lf[ok], seeds[1][ok])
        given = given[poly_path.contains_points(given)]

    def attempt(rng, attempt_index):
        energy = 0
        # seeds: random by area on the patch, kept inside the polygon and away from its sides
        seeds = []
        tries = 0
        while SEEDING == "random" and len(seeds) < budget and tries < 20:
            tries += 1
            need = budget - len(seeds)
            f = rng.choice(len(domain.faces), size=4 * need + 8, p=surface.face_areas[domain.faces] / surface.face_areas[domain.faces].sum())
            uu, ww = rng.random(len(f)), rng.random(len(f))
            flip = uu + ww > 1
            uu[flip], ww[flip] = 1 - uu[flip], 1 - ww[flip]
            bary = np.stack([1 - uu - ww, uu, ww], 1)
            q = domain.to_2d(f, bary)
            ok = poly_path.contains_points(q) & (distance_to_polygon(q, P) * domain.scale[f] > 0.4 * spacing)
            seeds.extend(q[ok][:need].tolist())
        if given is not None:
            seeds = given.tolist()
        Q = np.vstack([P, np.array(seeds).reshape(-1, 2)])
        kind = np.concatenate([[2 if r[0] == "j" else 1 for r in refs], np.zeros(len(seeds), int)])
        chord = np.roll(P, -1, 0) - np.roll(P, 1, 0)
        theta = np.concatenate([np.arctan2(chord[:, 1], chord[:, 0]), rng.random(len(seeds)) * 2 * np.pi])
        if field is not None:
            theta = field_angle[domain.locate(Q)[0]]
        scale = np.concatenate([bscale, np.ones(len(seeds))])
        if len(seeds):
            scale[B:] = locate_atoms(Q[B:])[0]
        if SEEDING == "front":
            # rows grown from the boundary, one cell at a time along the arms, until the patch is full
            for _ in range(400):
                Q, theta, kind, scale, born = birth_death(Q, theta, kind, scale)
                if not born:
                    break
        fixed = kind > 0
        reach_factor = 1.6 * spacing
        pairs = np.zeros((0, 2), int)
        for it in range(iterations if len(Q) > B else 0):
            if BIRTH_DEATH and it % 40 == 39 and it < 0.7 * iterations:
                Q, theta, kind, scale, _ = birth_death(Q, theta, kind, scale)
                fixed = kind > 0
            if it % 8 == 0 or (BIRTH_DEATH and it % 40 == 39):
                lf, _ = domain.locate(Q[~fixed])
                scale[~fixed] = domain.scale[lf]
                if field is not None:
                    theta[~fixed] = field_angle[lf]
                pairs = cKDTree(Q).query_pairs(reach_factor / max(scale.min(), 1e-9), output_type="ndarray")
            if len(pairs) and field is None:
                z = np.exp(1j * arms * theta)
                total = z.copy()
                np.add.at(total, pairs[:, 0], 0.5 * z[pairs[:, 1]] * np.where(fixed[pairs[:, 1]], 2.0, 1.0))
                np.add.at(total, pairs[:, 1], 0.5 * z[pairs[:, 0]] * np.where(fixed[pairs[:, 0]], 2.0, 1.0))
                theta = np.where(fixed, theta, np.angle(total) / arms)
            force, torque = flat.flat_forces(Q, theta, scale, pairs, spacing, arms, kind)
            move = 0.2 * force * (spacing / scale)[:, None]
            size = np.linalg.norm(move, axis=1, keepdims=True)
            cap = 0.1 * spacing / scale[:, None]
            move *= np.minimum(1, cap / np.maximum(size, 1e-30))
            agitation = temperature * max(0.0, 1 - it / (0.6 * iterations))
            move += rng.normal(size=Q.shape) * agitation * (spacing / scale)[:, None]
            move[fixed] = 0
            trial = Q + move
            inside = poly_path.contains_points(trial[~fixed])
            moved = np.where(~fixed)[0]
            Q[moved[inside]] = trial[moved[inside]]
            if field is None:
                theta = np.where(fixed, theta, theta + np.clip(-0.05 * torque, -0.2, 0.2))
        # clean up: atoms too close to the sides or to each other go away
        free = np.where(~fixed)[0]
        if len(free):
            lf, _ = domain.locate(Q[free])
            s = domain.scale[lf]
            near_side = distance_to_polygon(Q[free], P) * s < 0.3 * spacing
            free = free[~near_side]
            keep_free = list(free)
            # pairs too close: drop one of the two
            if len(keep_free) > 1:
                tree = cKDTree(Q[keep_free])
                drop = set()
                for a, b in tree.query_pairs(0.35 * spacing / max(scale.min(), 1e-9)):
                    if a not in drop and b not in drop:
                        if np.linalg.norm(Q[keep_free[a]] - Q[keep_free[b]]) * scale[keep_free[a]] < 0.35 * spacing:
                            drop.add(b)
                keep_free = [x for k_, x in enumerate(keep_free) if k_ not in drop]
            free = np.array(keep_free, int)
        order = np.concatenate([np.arange(B), free]).astype(int)
        Q = Q[order]
        theta = theta[order]
        # triangulate
        T = Triangulation([q.copy() for q in Q])
        simple = polygon_is_simple(Q, list(range(B)))
        if not T.ear_clip(list(range(B))):
            raise RuntimeError(f"patch {p}: boundary polygon is not simple")
        failed_inserts = 0
        for i in range(B, len(Q)):
            if not T.insert(i):
                failed_inserts += 1
        T.lawson()
        tris = T.triangles()
        points2 = [np.array(x) for x in T.P]
        used = sorted({v for t in tris for v in t})
        quads, left = match_triangles(np.array(points2), tris, theta)
        faces = quads + left
        faces, added, centred = pair_leftovers(points2, faces)
        raw_points, raw_faces = np.array(points2), [list(f) for f in faces]
        operations = 0
        if CLEANUP:
            fixed_b = np.arange(len(points2)) < B
            ideal = np.full(len(points2), 4)
            ideal[:B] = boundary_ideal(np.array(points2[:B]))
            mesh = QuadCleanup(points2, faces, fixed_b, ideal)
            operations = mesh.run(glide_sweeps=GLIDE, seed=p * 101 + attempt_index)
            energy = mesh.energy()
            points2, faces, _, _ = mesh.result()
        fixed_mask = np.zeros(len(points2), bool)
        fixed_mask[:B] = True
        P2 = smooth(points2, faces, fixed_mask)
        # back onto the source
        inner = np.arange(B, len(P2))
        lf, bary = domain.locate(P2[inner]) if len(inner) else (np.zeros(0, int), np.zeros((0, 3)))
        return dict(patch=p, refs=refs, inner_faces=domain.faces[lf], inner_bary=bary, quads=faces,
                    boundary=B, budget=budget, interior=len(Q) - B, matched=len(quads), leftover=len(left),
                    midpoints=added, centred_hexagons=centred, simple=simple, failed_inserts=failed_inserts,
                    folded=domain.folded, unused=len(Q) - len(used), P2=P2, energy=energy, relaxed=Q.copy(), theta=theta.copy(), tris=[list(t) for t in tris], raw_points=raw_points, raw_faces=raw_faces, operations=operations, matched_quads=[list(q) for q in quads], left_tris=[list(t) for t in left])

    filled = grid_fill(P) if GRID_FILL else None
    if filled is not None:
        P2, faces = filled
        inner = np.arange(B, len(P2))
        lf, bary = domain.locate(P2[inner]) if len(inner) else (np.zeros(0, int), np.zeros((0, 3)))
        return dict(patch=p, refs=refs, inner_faces=domain.faces[lf], inner_bary=bary, quads=faces,
                    boundary=B, budget=budget, interior=len(P2) - B, matched=0, leftover=0, midpoints=0,
                    centred_hexagons=0, simple=True, failed_inserts=0, folded=domain.folded, unused=0, P2=P2,
                    energy=0, relaxed=P2.copy(), theta=np.zeros(len(P2)), tris=[], raw_points=P2, raw_faces=faces,
                    operations=0, matched_quads=faces, left_tris=[], attempts=0, grid=True)
    best = None
    for k in range(ATTEMPTS):
        result = attempt(np.random.default_rng(rng.integers(1 << 62)), k)
        if best is None or result['energy'] < best['energy']:
            best = result
    best['attempts'] = ATTEMPTS
    best['grid'] = False
    return best


def distance_to_polygon(q, P):
    a = P
    b = np.roll(P, -1, 0)
    ab = b - a
    t = np.clip(((q[:, None, :] - a[None]) * ab[None]).sum(-1) / np.maximum((ab * ab).sum(-1), 1e-30)[None], 0, 1)
    closest = a[None] + t[..., None] * ab[None]
    return np.sqrt(((closest - q[:, None, :]) ** 2).sum(-1)).min(1)


# ----------------------------------------------------------------------------------------------
# The whole run


def remesh(surface, count, rng, atoms_per_patch=60, features=None, log=print, iterations=1000, temperature=0.3):
    timings = {}
    t0 = time.time()
    spacing = math.sqrt(surface.area / count)
    half = HalfEdges(surface)
    walls = None
    corners = np.zeros(0, np.int64)
    if features:
        walls = np.sort(features.edges, axis=1)
        walls = walls[:, 0] * half.n + walls[:, 1]
        corners = features.corners
    field = None
    if FIELD:
        t_field = time.time()
        z, e1, e2, field_info = fields.cross_field(surface, half, 0.5 * spacing)
        field = fields.field_direction(z, e1, e2)
        field_index, _ = fields.singularities(surface, half, z, e1, e2)
        timings["field"] = time.time() - t_field
    extra = []
    for retry in range(12):
        if ADAPTIVE_LAYOUT:
            label, patch_count, layout_rounds = build_layout_adaptive(surface, half, spacing, atoms_per_patch, rng,
                                                                      walls, log, extra=extra,
                                                                      corners=corners if LOCK_FOUR_CORNERED else ())
        else:
            patch_count = max(1, int(round(count / atoms_per_patch)))
            label, patch_count, layout_rounds = build_layout(surface, half, patch_count, rng, walls, log,
                                                             extra=extra, corners=corners if LOCK_FOUR_CORNERED else ())
        chains, junction = build_chains(surface, half, label, corners)
        atom_of = vertex_pass(chains, junction, corners, spacing)
        chain_of_edge = {}
        for ci, c in enumerate(chains):
            for pos in range(len(c.verts) - 1):
                a, b = int(c.verts[pos]), int(c.verts[pos + 1])
                chain_of_edge[(min(a, b), max(a, b))] = (ci, pos)
        quad_sides = quad_patch_sides(surface, half, label, patch_count, chains, chain_of_edge, junction, corners,
                                      walls) if LOCK_FOUR_CORNERED else []
        toggles = edge_pass(chains, atom_of, patch_count, spacing, log, quad_sides)
        place_chain_atoms(chains)
        # a patch whose boundary polygon crosses itself once unfolded is cut in two
        bad = [p for p in range(patch_count)
               if not face_job(surface, half, label, p, junction, atom_of, chain_of_edge, chains, spacing, rng,
                               check_only=True)]
        if not bad:
            break
        centroid = surface.vertices[surface.faces].mean(1)
        for p in bad:
            fp = np.where(label == p)[0]
            c = centroid[fp].mean(0)
            extra.append(int(fp[np.argmax(np.linalg.norm(centroid[fp] - c, axis=1))]))
        log(f"  {len(bad)} patches with a crossing boundary: split")
    layout_retries = retry
    timings["layout_and_edges"] = time.time() - t0
    # global atoms: junction atoms, then chain atoms, then interiors
    positions, index = [], {}
    for v in sorted(set(atom_of.values())):
        index[("j", v)] = len(positions)
        positions.append(surface.vertices[v])
    for ci, c in enumerate(chains):
        for ai, (u, w, t) in enumerate(c.atoms):
            index[("e", ci, ai)] = len(positions)
            positions.append((1 - t) * surface.vertices[u] + t * surface.vertices[w])
    t1 = time.time()
    jobs = []
    job_times = []
    for p in range(patch_count):
        s = time.time()
        jobs.append(face_job(surface, half, label, p, junction, atom_of, chain_of_edge, chains, spacing,
                             rng, iterations=iterations, temperature=temperature, field=field))
        job_times.append(time.time() - s)
    timings["face_pass"] = time.time() - t1
    timings["face_job_max"] = max(job_times)
    # mobile borders: rounds where neighbouring groups of patches are relaxed again together
    t1 = time.time()
    group = np.arange(patch_count)
    jobs = dict(enumerate(jobs))
    wall_set0 = set(walls.tolist()) if walls is not None else set()
    def is_wall(c):
        a, b = int(c.verts[0]), int(c.verts[1])
        return (min(a, b) * half.n + max(a, b)) in wall_set0 or c.right < 0 or c.left < 0
    border_merges = []
    for rnd in range(BORDER_ROUNDS):
        free_chains = {}
        for ci, c in enumerate(chains):
            if is_wall(c):
                continue
            g, h = int(group[c.left]), int(group[c.right])
            if g != h:
                free_chains.setdefault((min(g, h), max(g, h)), []).append(ci)
        # longest shared borders first, each group in at most one pair per round
        order = sorted(free_chains, key=lambda k: -sum(chains[ci].length for ci in free_chains[k]))
        busy, merged_now = set(), 0
        for g, h in order:
            if g in busy or h in busy:
                continue
            label2 = np.where(group[label] == h, g, group[label])
            if not face_job(surface, half, label2, g, junction, atom_of, chain_of_edge, chains, spacing, rng,
                            check_only=True):
                continue
            # the atoms of both groups, and those of the borders that become inside
            faces_, barys = [jobs[g]["inner_faces"], jobs[h]["inner_faces"]], [jobs[g]["inner_bary"], jobs[h]["inner_bary"]]
            pts = []
            for ci in free_chains[(g, h)]:
                c = chains[ci]
                pts += [(1 - t) * surface.vertices[u] + t * surface.vertices[w] for u, w, t in c.atoms]
                pts += [surface.vertices[atom_of[int(c.verts[0])]], surface.vertices[atom_of[int(c.verts[-1])]]]
            if pts:
                f_, _, b_ = surface.locate(np.array(pts))
                faces_.append(f_)
                barys.append(b_)
            seeds = (np.concatenate(faces_), np.concatenate(barys))
            job = face_job(surface, half, label2, g, junction, atom_of, chain_of_edge, chains, spacing, rng,
                           iterations=iterations, temperature=temperature, field=field, seeds=seeds)
            jobs[g] = job
            del jobs[h]
            group[group == h] = g
            busy.update((g, h))
            merged_now += 1
        border_merges.append(merged_now)
        log(f"  border round {rnd + 1}: {merged_now} pairs of groups relaxed together")
        if not merged_now:
            break
    jobs = [jobs[g] for g in sorted(jobs)]
    timings["border_rounds"] = time.time() - t1
    quads, patch_of_face = [], []
    for job in jobs:
        local = [index[r if r[0] == "e" else ("j", r[1])] for r in job["refs"]]
        tri = surface.faces[job["inner_faces"]]
        inner = (surface.vertices[tri] * job["inner_bary"][..., None]).sum(1)
        base = len(positions)
        positions.extend(inner.tolist())
        B = job["boundary"]
        for f in job["quads"]:
            quads.append([local[v] if v < B else base + v - B for v in f])
            patch_of_face.append(job["patch"])
    positions = np.array(positions, float)
    # the atoms that must stay: sharp corners, atoms of sharp lines and of the source's own border
    fixed = np.zeros(len(positions), bool)
    ideal = np.full(len(positions), 4)
    wall_set = set(walls.tolist()) if walls is not None else set()
    corner_set = set(corners.tolist())
    sharp_at = {}
    kept_edges = []
    for ci, c in enumerate(chains):
        a, b = int(c.verts[0]), int(c.verts[1])
        sharp = (min(a, b) * half.n + max(a, b)) in wall_set or c.right < 0
        if sharp:
            line = [index[("j", atom_of[int(c.verts[0])])]] + [index[("e", ci, ai)] for ai in range(len(c.atoms))] \
                + [index[("j", atom_of[int(c.verts[-1])])]]
            kept_edges += [(x, y) for x, y in zip(line[:-1], line[1:]) if x != y]
            for ai in range(len(c.atoms)):
                fixed[index[("e", ci, ai)]] = True
            for end in (int(c.verts[0]), int(c.verts[-1])):
                sharp_at[atom_of[end]] = sharp_at.get(atom_of[end], 0) + 1
    for v in sharp_at:
        fixed[index[("j", v)]] = True  # a junction on a sharp line stays on it
    for v in set(atom_of.values()):
        if v in corner_set:
            fixed[index[("j", v)]] = True
            ideal[index[("j", v)]] = max(2, sharp_at.get(v, 4))
    stats_before = quad_measures(positions, quads, spacing)
    t1 = time.time()
    global_ops = {}
    if GLOBAL_CLEANUP:
        def project(points):
            f_, q_, b_ = surface.locate(points)
            return q_, surface.normal_at(f_, b_)
        mesh = QuadCleanup(positions, quads, fixed, ideal, project=project, tags=patch_of_face,
                           locked=[j["patch"] for j in jobs if j["grid"]], kept_edges=kept_edges)
        mesh.run(glide_sweeps=GLIDE)
        mesh.smooth_all()
        stats_smoothed = quad_measures(mesh.P, [f for f, a in zip(mesh.faces, mesh.alive) if a], spacing)
        if SQUARE_ITERATIONS:
            mesh.square_all(iterations=SQUARE_ITERATIONS)
        global_ops = dict(mesh.counts)
        positions, quads, kept, patch_of_face = mesh.result()
    else:
        stats_smoothed = stats_before
    timings["global_cleanup"] = time.time() - t1
    timings["total"] = time.time() - t0
    stats = dict(patches=patch_count, border_merges=border_merges, groups=len(jobs), layout_rounds=layout_rounds, layout_retries=layout_retries, chains=len(chains),
                 collapsed=sum(c.collapsed for c in chains), parity_toggles=toggles,
                 junction_atoms=len(set(atom_of.values())),
                 jobs=dict(vertices=int(junction.sum()), edges=len(chains), faces=patch_count),
                 leftover_triangles=sum(j["leftover"] for j in jobs),
                 midpoints=sum(j["midpoints"] for j in jobs),
                 centred_hexagons=sum(j["centred_hexagons"] for j in jobs),
                 cleanup_operations=sum(j["operations"] for j in jobs),
                 not_simple_polygons=sum(not j["simple"] for j in jobs),
                 failed_inserts=sum(j["failed_inserts"] for j in jobs),
                 folded_domain_triangles=sum(j["folded"] for j in jobs),
                 unused_atoms=sum(j["unused"] for j in jobs),
                 boundary_atoms=[j["boundary"] for j in jobs],
                 grid_patches=sum(j["grid"] for j in jobs), four_sided_patches=len(quad_sides),
                 field_singularities=(dict(zip(*[x.tolist() for x in np.unique(field_index[field_index != 0], return_counts=True)]))
                                      if FIELD else None),
                 timings=timings, spacing=spacing, global_operations=global_ops,
                 before_global_cleanup={k: stats_before[k] for k in ("irregular_vertices", "corner_angle_deviation_mean", "faces")},
                 before_squares={k: stats_smoothed[k] for k in ("corner_angle_deviation_mean", "edge_length_cv")})
    return positions, quads, np.array(patch_of_face), label, chains, stats


# ----------------------------------------------------------------------------------------------
# Checks and measures of the result


def check_mesh(surface, positions, quads):
    """Is it a valid 2-manifold of quads with the topology of the source, lying on the source?"""
    faces = [list(f) for f in quads]
    sides = np.array([len(f) for f in faces])
    half = {}
    duplicate = 0
    degenerate = sum(len(set(f)) != len(f) for f in faces)
    for i, f in enumerate(faces):
        for k in range(len(f)):
            key = (f[k], f[(k + 1) % len(f)])
            if key in half:
                duplicate += 1
            half[key] = i
    edges = {tuple(sorted(k)) for k in half}
    border = sum(1 for (a, b) in half if (b, a) not in half)
    open_next = {a: b for (a, b) in half if (b, a) not in half}
    loops = count_loops(open_next)
    # manifold vertices: the faces around each vertex form one fan
    around = {}
    for (a, b), f in half.items():
        around.setdefault(a, []).append((b, f))
    bad_vertices = 0
    for v, out in around.items():
        # from the face of half-edge v->b, the previous vertex p of v in that face; the face of v->p is next
        nxt = {}
        for b, f in out:
            fv = faces[f]
            k = fv.index(v)
            prev = fv[k - 1]
            nxt[b] = prev
        start = out[0][0]
        x, steps = start, 0
        while x in nxt and steps <= len(out):
            x = nxt[x]
            steps += 1
            if x == start:
                break
        if steps != len(out) and not (x not in nxt):
            bad_vertices += 1
    V, E, F = len(positions), len(edges), len(faces)
    he = HalfEdges(surface)
    source_border = int((he.twin < 0).sum())
    open_he = he.twin < 0
    source_loops = count_loops(dict(zip(he.u[open_he].tolist(), he.v[open_he].tolist())))
    source_chi = len(surface.vertices) - (3 * len(surface.faces) + source_border) // 2 + len(surface.faces)
    # distance of the vertices to the source
    _, projected, _ = surface.locate(positions)
    off = float(np.linalg.norm(projected - positions, axis=1).max())
    # faces turned over against the source
    normals = []
    for f in faces:
        p = positions[f]
        normals.append(np.cross(p[2] - p[0], p[3] - p[1]) if len(f) == 4 else np.cross(p[1] - p[0], p[2] - p[0]))
    normals = np.array(normals)
    centre_faces, _, centre_bary = surface.locate(np.array([positions[f].mean(0) for f in faces]))
    sn = surface.normal_at(centre_faces, centre_bary)
    flipped = int(((normals * sn).sum(1) <= 0).sum())
    return dict(all_quads=bool((sides == 4).all()), faces_by_sides={int(k): int(v) for k, v in zip(*np.unique(sides, return_counts=True))},
                duplicate_half_edges=duplicate, degenerate_faces=int(degenerate), open_edges=border,
                border_loops=loops, source_border_loops=source_loops, non_manifold_vertices=bad_vertices,
                euler=V - E + F, source_euler=int(source_chi), max_distance_to_source=off,
                faces_turned_over=flipped,
                valid=bool((sides == 4).all() and duplicate == 0 and degenerate == 0 and loops == source_loops
                           and bad_vertices == 0 and V - E + F == source_chi))


def count_loops(nxt):
    loops, seen = 0, set()
    for start in nxt:
        if start in seen:
            continue
        loops += 1
        x = start
        while x in nxt and x not in seen:
            seen.add(x)
            x = nxt[x]
    return loops


def quad_measures(positions, quads, spacing, boundary_vertices=None):
    faces = np.array(quads)
    edges = np.unique(np.sort(np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 3]], faces[:, [3, 0]]]), axis=1), axis=0)
    valence = np.bincount(edges.ravel(), minlength=len(positions))
    p = positions[faces]
    u = np.roll(p, 1, 1) - p
    w = np.roll(p, -1, 1) - p
    cosang = (u * w).sum(-1) / np.maximum(np.linalg.norm(u, axis=-1) * np.linalg.norm(w, axis=-1), 1e-30)
    angles = np.degrees(np.arccos(np.clip(cosang, -1, 1)))
    lengths = np.linalg.norm(positions[edges[:, 0]] - positions[edges[:, 1]], axis=1)
    return dict(points=len(positions), faces=len(faces),
                irregular_vertices=int((valence != 4).sum()),
                valence_histogram={int(k): int(v) for k, v in zip(*np.unique(valence, return_counts=True))},
                corner_angle_deviation_mean=float(np.abs(angles - 90).mean()),
                corner_angle_min=float(angles.min()), corner_angle_max=float(angles.max()),
                corners_beyond_45=int((np.abs(angles - 90) > 45).sum()),
                edge_length_cv=float(lengths.std() / lengths.mean()),
                edge_length_mean_over_spacing=float(lengths.mean() / spacing))
