"""Clean-up of the valences of a mesh of quads by local operations (Bunin's set: edge rotation,
diagonal collapse, doublet removal). An operation is kept when it brings the valences closer to
their ideal (sum of squared differences) and every face around it stays convex, without slivers,
after a local smoothing. The mesh stays made of quads only.

It works in the plane (a patch unfolded, its boundary fixed) or on the surface (positions in space,
smoothed then projected back onto the source, faces judged against the source normal).
"""

import math

import numpy as np

SLIVER = math.sin(math.radians(8))  # smallest corner angle allowed after an operation


class QuadCleanup:
    def __init__(self, P, faces, fixed, ideal, project=None, tags=None):
        """P: (n, 2) or (n, 3). fixed: vertices never moved nor removed. ideal: valence wanted per
        vertex. project(points) -> (points on the source, normals), for positions in space."""
        self.P = np.array(P, float)
        self.dim = self.P.shape[1]
        self.project = project
        n = len(self.P)
        self.N = np.zeros((n, 3))
        if self.dim == 3:
            self.P, self.N = project(self.P)
        self.fixed = np.array(fixed, bool)
        self.ideal = np.array(ideal, int)
        self.faces, self.alive, self.tags = [], [], []
        self.half, self.ecount = {}, {}
        self.vf = [set() for _ in range(n)]
        self.nb = [set() for _ in range(n)]
        for k, f in enumerate(faces):
            self.new_face(list(f), None if tags is None else tags[k])
        self.counts = dict(rotations=0, collapses=0, doublets=0)

    # adjacency, kept up to date face by face

    def _link(self, i):
        f = self.faces[i]
        for k in range(len(f)):
            a, b = f[k], f[(k + 1) % len(f)]
            self.half[(a, b)] = i
            self.vf[a].add(i)
            e = (a, b) if a < b else (b, a)
            self.ecount[e] = self.ecount.get(e, 0) + 1
            if self.ecount[e] == 1:
                self.nb[a].add(b)
                self.nb[b].add(a)

    def _unlink(self, i):
        f = self.faces[i]
        for k in range(len(f)):
            a, b = f[k], f[(k + 1) % len(f)]
            if self.half.get((a, b)) == i:
                del self.half[(a, b)]
            self.vf[a].discard(i)
            e = (a, b) if a < b else (b, a)
            self.ecount[e] -= 1
            if self.ecount[e] == 0:
                del self.ecount[e]
                self.nb[a].discard(b)
                self.nb[b].discard(a)

    def new_face(self, f, tag=None):
        self.faces.append(f)
        self.alive.append(True)
        self.tags.append(tag)
        self._link(len(self.faces) - 1)
        return len(self.faces) - 1

    def kill(self, i):
        self._unlink(i)
        self.alive[i] = False

    def revive(self, i):
        self.alive[i] = True
        self._link(i)

    def valence(self, v):
        return len(self.nb[v])

    def cost(self, v, delta):
        i = self.ideal[v]
        return (self.valence(v) + delta - i) ** 2 - (self.valence(v) - i) ** 2

    def energy(self):
        used = [v for v in range(len(self.P)) if self.vf[v]]
        return int(sum((self.valence(v) - self.ideal[v]) ** 2 for v in used))

    # geometry

    def faces_ok(self, face_ids):
        for i in face_ids:
            if not self.alive[i]:
                continue
            f = self.faces[i]
            p = self.P[f]
            c = np.roll(p, -1, 0) - p
            d = np.roll(p, 1, 0) - p
            size = np.linalg.norm(c, axis=1) * np.linalg.norm(d, axis=1)
            if self.dim == 2:
                cross = c[:, 0] * d[:, 1] - c[:, 1] * d[:, 0]
            else:
                ref = self.N[f].sum(0)
                ref /= max(np.linalg.norm(ref), 1e-30)
                cross = np.cross(c, d) @ ref
            if (cross <= SLIVER * size).any():
                return False
        return True

    def smooth_region(self, verts, iterations=6):
        region = set(verts)
        for v in list(verts):
            region |= self.nb[v]
        free = [v for v in region if not self.fixed[v] and self.nb[v]]
        saved = {v: (self.P[v].copy(), self.N[v].copy()) for v in region}
        for _ in range(iterations):
            for v in free:
                self.P[v] = 0.5 * self.P[v] + 0.5 * self.P[list(self.nb[v])].mean(0)
        if self.dim == 3 and free:
            self.P[free], self.N[free] = self.project(self.P[free])
        faces = set()
        for v in region:
            faces |= self.vf[v]
        return saved, faces

    def try_apply(self, new_faces, removed, touched, moves=None):
        if any(len(set(f)) != len(f) for f in new_faces):
            return False
        for i in removed:
            self.kill(i)
        tag = self.tags[removed[0]] if removed else None
        added = [self.new_face(f, tag) for f in new_faces]
        moved = {}
        for v, p in (moves or {}).items():
            moved[v] = (self.P[v].copy(), self.N[v].copy())
            self.P[v] = p
        saved, around = self.smooth_region(touched)
        if self.faces_ok(around):
            return True
        for v, (p, n) in saved.items():
            self.P[v], self.N[v] = p, n
        for v, (p, n) in moved.items():
            self.P[v], self.N[v] = p, n
        for i in added:
            self.kill(i)
        for i in removed:
            self.revive(i)
        return False

    # the operations

    def rotations(self, glide=False, rng=None):
        """glide: also take rotations that leave the energy unchanged but move a defect, at random,
        so that defects wander until they meet one they cancel with."""
        done = 0
        for (a, b) in [e for e in self.ecount]:
            f1, f2 = self.half.get((a, b)), self.half.get((b, a))
            if f1 is None or f2 is None or f1 == f2:
                continue
            if self.valence(a) <= 2 or self.valence(b) <= 2:
                continue
            q1, q2 = self.faces[f1], self.faces[f2]
            k = q1.index(a)
            q1 = q1[k:] + q1[:k]  # a, b, c, d
            k = q2.index(b)
            q2 = q2[k:] + q2[:k]  # b, a, e, g
            hexagon = [b, q1[2], q1[3], a, q2[2], q2[3]]
            if len(set(hexagon)) < 6:
                continue
            base = self.cost(a, -1) + self.cost(b, -1)
            options = []
            for i in (1, 2):
                x, y = hexagon[i], hexagon[i + 3]
                if y in self.nb[x]:
                    continue
                gain = base + self.cost(x, +1) + self.cost(y, +1)
                moves_defect = any(self.valence(z) != self.ideal[z] for z in (a, b, x, y))
                if gain < 0 or (glide and gain == 0 and moves_defect and rng.random() < 0.5):
                    h = hexagon[i:] + hexagon[:i]
                    options.append((gain, [h[0], h[1], h[2], h[3]], [h[3], h[4], h[5], h[0]]))
            for gain, n1, n2 in sorted(options, key=lambda o: o[0]):
                if self.try_apply([n1, n2], [f1, f2], hexagon):
                    done += 1
                    break
        self.counts["rotations"] += done
        return done

    def collapses(self):
        done = 0
        for i in range(len(self.faces)):
            if not self.alive[i]:
                continue
            f = self.faces[i]
            for k in (0, 1):
                if not self.alive[i]:
                    break
                a, b, c, d = f[k], f[k + 1], f[(k + 2) % 4], f[(k + 3) % 4]
                if self.fixed[a] and self.fixed[c]:
                    continue
                if self.nb[a] & self.nb[c] != {b, d}:
                    continue
                if self.valence(b) <= 2 or self.valence(d) <= 2:
                    continue
                keep, gone = (a, c) if self.fixed[a] or (not self.fixed[c] and a < c) else (c, a)
                merged = self.valence(a) + self.valence(c) - 2
                gain = ((merged - self.ideal[keep]) ** 2 - (self.valence(a) - self.ideal[a]) ** 2
                        - (self.valence(c) - self.ideal[c]) ** 2 + self.cost(b, -1) + self.cost(d, -1))
                if gain >= 0:
                    continue
                new_faces, removed = [], [i]
                for j in list(self.vf[gone]):
                    if j != i:
                        removed.append(j)
                        new_faces.append([keep if v == gone else v for v in self.faces[j]])
                moves = None if self.fixed[keep] else {keep: 0.5 * (self.P[a] + self.P[c])}
                if self.try_apply(new_faces, removed, [keep, b, d], moves):
                    done += 1
        self.counts["collapses"] += done
        return done

    def doublets(self):
        done = 0
        for v in range(len(self.P)):
            if self.fixed[v] or self.valence(v) != 2 or len(self.vf[v]) != 2:
                continue
            f1, f2 = list(self.vf[v])
            q1 = self.faces[f1]
            k = q1.index(v)
            q1 = q1[k:] + q1[:k]  # v, a, x, b
            q2 = self.faces[f2]
            k = q2.index(v)
            q2 = q2[k:] + q2[:k]  # v, b, y, a
            if q1[3] != q2[1] or q1[1] != q2[3]:
                continue
            merged = [q1[1], q1[2], q1[3], q2[2]]
            if self.try_apply([merged], [f1, f2], [q1[1], q1[3]]):
                done += 1
        self.counts["doublets"] += done
        return done

    def run(self, rounds=12, glide_sweeps=0, seed=0):
        def greedy():
            for _ in range(rounds):
                if self.doublets() + self.collapses() + self.rotations() == 0:
                    break

        greedy()
        rng = np.random.default_rng(seed)
        best, stale = self.energy(), 0
        for _ in range(glide_sweeps):
            self.rotations(glide=True, rng=rng)
            greedy()
            e = self.energy()
            if e < best:
                best, stale = e, 0
            else:
                stale += 1
                if stale >= 6:
                    break
        return sum(self.counts.values())

    def smooth_all(self, iterations=40, step=0.5):
        """Laplacian smoothing of every free vertex, projected. A vertex whose move would fold or
        sliver a face that was fine keeps its former place."""
        free = np.array([v for v in range(len(self.P)) if not self.fixed[v] and self.nb[v]], int)
        alive = [i for i, a in enumerate(self.alive) if a]
        good = {i for i in alive if self.faces_ok([i])}
        for _ in range(iterations):
            P0, N0 = self.P.copy(), self.N.copy()
            mean = np.array([self.P[list(self.nb[v])].mean(0) for v in free]).reshape(-1, self.dim)
            self.P[free] = (1 - step) * self.P[free] + step * mean
            if self.dim == 3 and len(free):
                self.P[free], self.N[free] = self.project(self.P[free])
            for _ in range(4):
                bad = [i for i in good if not self.faces_ok([i])]
                if not bad:
                    break
                back = sorted({v for i in bad for v in self.faces[i]})
                self.P[back], self.N[back] = P0[back], N0[back]
            good |= {i for i in alive if i not in good and self.faces_ok([i])}

    def result(self):
        """Faces renumbered without the vertices that went away; returns (points, faces, kept, tags),
        kept the old number of each point."""
        faces = [f for f, a in zip(self.faces, self.alive) if a]
        tags = [t for t, a in zip(self.tags, self.alive) if a]
        used = sorted({v for f in faces for v in f} | set(np.where(self.fixed)[0].tolist()))
        number = {v: k for k, v in enumerate(used)}
        return self.P[used], [[number[v] for v in f] for f in faces], np.array(used, int), tags
