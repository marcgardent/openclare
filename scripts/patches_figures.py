"""The figures of docs/PATCHES.md and docs/PATCHES.fr.md: curves drawn on a
flat sheet of triangles, cut into a graph, their borders walked, the
borders grouped into regions, and each region judged (patch, ring, red,
open or the rest of the model). Every number of the figures and of their
captions is computed here: run to print them, with --write to put the
figures in the two pages, between their `<!-- figure:NAME -->` and
`<!-- /figure:NAME -->` markers.

The method is the one of `crates/openclare/src/patches` (graph.rs,
faces.rs), written again in the plane: the normal is +z everywhere. The
grouping of borders into regions (section 3 of the page) is the rule the
page proposes; the curved cases (a sphere, a limb) are laid in 3D and only
their turning is measured, their regions given by construction."""

import argparse
import math
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
PAGES = {"en": ROOT / "docs" / "PATCHES.md", "fr": ROOT / "docs" / "PATCHES.fr.md"}
TAU = 2 * math.pi
SIZE = 0.1  # the size of a quad asked for, h
CORNER = math.radians(40)  # a border turning more than this at a node has a corner there (CORNER)
MERGE, STOP = 0.1, 0.15  # nodes nearer than MERGE h are one; an end within STOP h of a curve stops on it
STEP = 0.25  # the edges of the sheet of triangles the curves lie on


# ---------------------------------------------------------------- geometry

def sub(p, q):
    return (p[0] - q[0], p[1] - q[1])


def cross(u, v):
    return u[0] * v[1] - u[1] * v[0]


def dot(u, v):
    return u[0] * v[0] + u[1] * v[1]


def turn(before, after):
    """The signed turn from `before` to `after`, to the left positive (graph.rs, turn())."""
    return math.atan2(cross(before, after), dot(before, after))


def circle(center, radius, count, start=0.0):
    return [(center[0] + radius * math.cos(start + TAU * k / count), center[1] + radius * math.sin(start + TAU * k / count))
            for k in range(count)]


def line(a, b, step=0.05):
    count = max(1, round(math.dist(a, b) / step))
    return [(a[0] + (b[0] - a[0]) * k / count, a[1] + (b[1] - a[1]) * k / count) for k in range(count + 1)]


def polygon(corners, step=0.05):
    out = []
    for k, a in enumerate(corners):
        out += line(a, corners[(k + 1) % len(corners)], step)[:-1]
    return out


def length(points, closed):
    pairs = zip(points, points[1:] + (points[:1] if closed else []))
    return sum(math.dist(p, q) for p, q in pairs)


def segment_crossing(p0, p1, q0, q1):
    """The shares along p0 p1 and q0 q1 where they cross, or None."""
    d1, d2, w = sub(p1, p0), sub(q1, q0), sub(q0, p0)
    across = cross(d1, d2)
    if abs(across) < 1e-12:
        return None
    t, s = cross(w, d2) / across, cross(w, d1) / across
    return (t, s) if 0.0 <= t <= 1.0 and 0.0 <= s <= 1.0 else None


def ring_turning(ring):
    """How much a closed polyline turns the way it goes, to the left positive (faces.rs, turning())."""
    count = len(ring)
    return sum(turn(sub(ring[i], ring[i - 1]), sub(ring[(i + 1) % count], ring[i])) for i in range(count))


# ---------------------------------------------------------------- the graph

class Graph:
    """The curves cut into nodes and edges (graph.rs, Graph::build)."""

    def __init__(self, curves):
        self.curves = curves  # (points, closed)
        cuts = [[] for _ in curves]
        places, kinds = [], []

        def add(place, kind, on):
            places.append(place)
            kinds.append(kind)
            for k, at in on:
                cuts[k].append((at, len(places) - 1))

        segs = [(k, i) for k, (pts, closed) in enumerate(curves) for i in range(len(pts) if closed else len(pts) - 1)]

        def seg(k, i):
            pts, _ = curves[k]
            return pts[i], pts[(i + 1) % len(pts)]

        # Crossings, not of two segments that follow each other.
        for n, (k, i) in enumerate(segs):
            for (l, j) in segs[n + 1:]:
                if k == l:
                    count = len(curves[k][0]) if curves[k][1] else len(curves[k][0]) - 1
                    if abs(i - j) <= 1 or (curves[k][1] and abs(i - j) == count - 1):
                        continue
                (p0, p1), (q0, q1) = seg(k, i), seg(l, j)
                hit = segment_crossing(p0, p1, q0, q1)
                if hit:
                    t, s = hit
                    add((p0[0] + t * (p1[0] - p0[0]), p0[1] + t * (p1[1] - p0[1])), "cross", [(k, i + t), (l, j + s)])
        # Ends that stop on a curve.
        for k, (pts, closed) in enumerate(curves):
            if closed:
                continue
            for end, at in ((pts[0], 0.0), (pts[-1], float(len(pts) - 1))):
                best = None
                for (l, j) in segs:
                    if l == k:
                        continue
                    a, b = seg(l, j)
                    ab = sub(b, a)
                    share = max(0.0, min(1.0, dot(sub(end, a), ab) / dot(ab, ab)))
                    place = (a[0] + share * ab[0], a[1] + share * ab[1])
                    distance = math.dist(place, end)
                    if distance <= STOP * SIZE and (best is None or distance < best[0]):
                        best = (distance, l, j + share, place)
                if best:
                    add(best[3], "stop", [(k, at), (best[1], best[2])])
        # Corners: a curve turning by more than CORNER.
        for k, (pts, closed) in enumerate(curves):
            count = len(pts)
            for v in (range(count) if closed else range(1, count - 1)):
                if abs(turn(sub(pts[v], pts[v - 1]), sub(pts[(v + 1) % count], pts[v]))) > CORNER:
                    add(pts[v], "corner", [(k, float(v))])
        # Places within MERGE h are one node.
        parent = list(range(len(places)))

        def root(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i

        for i in range(len(places)):
            for j in range(i):
                if math.dist(places[i], places[j]) <= MERGE * SIZE:
                    parent[root(i)] = root(j)
        index = {}
        self.nodes, self.kinds = [], []
        node_of = []
        for i in range(len(places)):
            r = root(i)
            if r not in index:
                index[r] = len(self.nodes)
                self.nodes.append(places[r])
                self.kinds.append(set())
            node_of.append(index[r])
            self.kinds[index[r]].add(kinds[i])
        self.edges = []  # (a, b, points)
        self.pruned = []
        for k, (pts, closed) in enumerate(curves):
            on = sorted({(round(at, 9), node_of[p]) for at, p in cuts[k]})
            if not on and closed:
                self.nodes.append(pts[0])
                self.kinds.append({"closed"})
                on = [(0.0, len(self.nodes) - 1)]
            runs = list(zip(on, on[1:]))
            if closed:
                runs.append((on[-1], (on[0][0] + len(pts), on[0][1])))
            elif pts:
                # The runs before the first cut and after the last lead nowhere: pruned.
                first, last = (on[0][0], on[-1][0]) if on else (None, None)
                if first is None:
                    self.pruned.append(pts)
                else:
                    self.pruned.append(pts[:math.floor(first) + 1] + [self.nodes[on[0][1]]])
                    self.pruned.append([self.nodes[on[-1][1]]] + pts[math.ceil(last):])
            for (frm, a), (to, b) in runs:
                points = [self.nodes[a]]
                points += [pts[i % len(pts)] for i in range(math.floor(frm) + 1, math.ceil(to)) if frm < i < to]
                points.append(self.nodes[b])
                self.edges.append((a, b, points))
        self.prune()

    def prune(self):
        while True:
            degree = [0] * len(self.nodes)
            for a, b, _ in self.edges:
                degree[a] += 1
                degree[b] += 1
            kept = [e for e in self.edges if degree[e[0]] > 1 and degree[e[1]] > 1]
            self.pruned += [e[2] for e in self.edges if e not in kept]
            if len(kept) == len(self.edges):
                return
            self.edges = kept

    def half(self, h):
        a, b, points = self.edges[h // 2]
        return (a, b, points) if h % 2 == 0 else (b, a, points[::-1])

    def walks(self):
        """The borders: from an edge arriving at a node, on along the next
        edge clockwise, the region on the left (faces.rs, Faces::find)."""
        halves = 2 * len(self.edges)

        def departure(h):
            _, _, points = self.half(h)
            reach, walked = min(0.3 * SIZE, 0.5 * length(points, False)), 0.0
            for p, q in zip(points, points[1:]):
                walked += math.dist(p, q)
                if walked >= reach:
                    return sub(q, points[0])
            return sub(points[-1], points[0])

        around = {}
        for h in range(halves):
            around.setdefault(self.half(h)[0], []).append(h)
        for node, hs in around.items():
            hs.sort(key=lambda h: math.atan2(departure(h)[1], departure(h)[0]))
        seen, walks = set(), []
        for start in range(halves):
            if start in seen:
                continue
            hs, h = [], start
            while h not in seen:
                seen.add(h)
                hs.append(h)
                node = self.half(h)[1]
                twin = h ^ 1
                ring = around[node]
                h = ring[(ring.index(twin) - 1) % len(ring)]
            ring = []
            for x in hs:
                ring += self.half(x)[2][:-1]
            corners = 0
            for n, x in enumerate(hs):
                before = hs[n - 1]
                into = sub(self.half(before)[2][-1], self.half(before)[2][-2])
                if turn(into, departure(x)) > CORNER:
                    corners += 1
            tails = [self.half(x)[0] for x in hs]
            walks.append({"halves": hs, "ring": ring, "turning": ring_turning(ring), "corners": corners,
                          "simple": len(set(tails)) == len(tails)})
        return walks


# ---------------------------------------------------------------- the regions

class Sheet:
    """A flat sheet of triangles, squares of STEP cut along a diagonal, its
    vertices joined by the edges no curve crosses."""

    def __init__(self, x0, y0, x1, y1):
        self.nx, self.ny = round((x1 - x0) / STEP), round((y1 - y0) / STEP)
        self.x0, self.y0 = x0, y0
        self.vertices = [(x0 + i * STEP, y0 + j * STEP) for j in range(self.ny + 1) for i in range(self.nx + 1)]
        self.edges = []
        for j in range(self.ny + 1):
            for i in range(self.nx + 1):
                v = j * (self.nx + 1) + i
                if i < self.nx:
                    self.edges.append((v, v + 1))
                if j < self.ny:
                    self.edges.append((v, v + self.nx + 1))
                if i < self.nx and j < self.ny:
                    self.edges.append((v, v + self.nx + 2))

    def border(self, v):
        i, j = v % (self.nx + 1), v // (self.nx + 1)
        return i in (0, self.nx) or j in (0, self.ny)

    def regions(self, graph):
        """The region of each vertex, by edges no curve crosses; the walks
        grouped by the region on their left."""
        segments = [(p, q) for _, _, pts in graph.edges for p, q in zip(pts, pts[1:])]
        crossings = {}
        for e, (a, b) in enumerate(self.edges):
            for p, q in segments:
                if segment_crossing(self.vertices[a], self.vertices[b], p, q):
                    crossings[e] = crossings.get(e, 0) + 1
        parent = list(range(len(self.vertices)))

        def root(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i

        for e, (a, b) in enumerate(self.edges):
            if e not in crossings:
                parent[root(a)] = root(b)
        names = {}
        region = [names.setdefault(root(v), len(names)) for v in range(len(self.vertices))]
        self.cut = sorted(crossings)
        return region, crossings

    def left_region(self, walk, region, crossings, graph):
        """The region on the left of a walk: where it crosses an edge of the
        sheet crossed once, the end of that edge on its left."""
        ring = walk["ring"]
        for i in range(len(ring)):
            p, q = ring[i], ring[(i + 1) % len(ring)]
            for e, (a, b) in enumerate(self.edges):
                if crossings.get(e) != 1 or not segment_crossing(p, q, self.vertices[a], self.vertices[b]):
                    continue
                left = a if cross(sub(q, p), sub(self.vertices[a], p)) > 0 else b
                return region[left]
        return None


def judge(walks, sheet, graph):
    """The regions: their walks, turning, curvature, and verdict."""
    region, crossings = sheet.regions(graph)
    groups = {}
    for n, walk in enumerate(walks):
        walk["region"] = sheet.left_region(walk, region, crossings, graph)
        groups.setdefault(walk["region"], []).append(n)
    found = []
    for r, members in groups.items():
        k = len(members)
        total = sum(walks[n]["turning"] for n in members)
        curvature = TAU * (2 - k) - total
        touches = any(sheet.border(v) for v in range(len(sheet.vertices)) if region[v] == r)
        if touches:
            verdict = "open"
        elif curvature >= math.pi:
            verdict = "rest"
        elif not all(walks[n]["simple"] for n in members):
            verdict = "red"
        elif k == 1:
            verdict = "disk" if walks[members[0]]["corners"] <= 6 else "red"
        elif k == 2:
            verdict = "ring"
        else:
            verdict = "red"
        found.append({"region": r, "walks": members, "k": k, "turning": total, "curvature": curvature,
                      "verdict": verdict, "vertices": [v for v in range(len(sheet.vertices)) if region[v] == r]})
    found.sort(key=lambda f: -len(f["vertices"]) if f["verdict"] in ("open", "rest") else min(f["walks"]))
    return found, region


def old_patches(walks):
    """Today: each walk a region of its own, a patch if it turns more than half a turn and is simple."""
    return [n for n, w in enumerate(walks) if w["simple"] and w["turning"] > math.pi]


def ring_counts(inner, outer):
    """A ring: one number round both loops, the nearest to both lengths over
    h (least squares: their mean), even so that the disk inside can be
    filled; rows across, the mean gap over h."""
    a, b = length(inner, True) / SIZE, length(outer, True) / SIZE
    mean = 0.5 * (a + b)
    around = max(4, 2 * round(mean / 2))
    gap = sum(min(math.dist(p, q) for q in inner) for p in outer) / len(outer)
    rows = max(1, round(gap / SIZE))
    return {"inner": a, "outer": b, "around": around, "rows": rows, "gap": gap,
            "inner_step": length(inner, True) / around, "outer_step": length(outer, True) / around}


# ---------------------------------------------------------------- the cases

def concentric():
    return [(circle((0, 0), 0.3, 48), True), (circle((0, 0), 0.8, 96), True)], Sheet(-1, -1, 1, 1)


def eyes():
    return [(circle((0, 0), 0.8, 96), True), (circle((-0.38, 0), 0.22, 36), True),
            (circle((0.38, 0), 0.22, 36), True)], Sheet(-1, -1, 1, 1)


def square():
    return [(polygon([(-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)]), True)], Sheet(-1, -1, 1, 1)


def network():
    """A frame crossed by a stroke, a T on it, and a free end."""
    frame = polygon([(-0.9, -0.55), (0.9, -0.55), (0.9, 0.55), (-0.9, 0.55)])
    stroke = line((-0.2, -0.85), (-0.2, 0.85))
    stem = line((-0.2, 0.0), (0.9, 0.0))
    loose = line((0.35, -0.55), (0.35, -0.85))
    return [(frame, True), (stroke, False), (stem, False), (loose, False)], Sheet(-1.25, -1, 1.25, 1)


def solve(case):
    curves, sheet = case()
    graph = Graph(curves)
    walks = graph.walks()
    regions, vertex_region = judge(walks, sheet, graph)
    return {"curves": curves, "sheet": sheet, "graph": graph, "walks": walks, "regions": regions,
            "vertex_region": vertex_region, "old": old_patches(walks)}


def turn3(before, after, normal):
    def flat(v):
        d = sum(a * b for a, b in zip(v, normal))
        return tuple(a - d * n for a, n in zip(v, normal))
    a, b = flat(before), flat(after)
    c = (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
    return math.atan2(sum(x * n for x, n in zip(c, normal)), sum(x * y for x, y in zip(a, b)))


def turning3(points, normal_at):
    count = len(points)
    total = 0.0
    for i in range(count):
        p, q, r = points[i - 1], points[i], points[(i + 1) % count]
        before, after = tuple(b - a for a, b in zip(p, q)), tuple(b - a for a, b in zip(q, r))
        total += turn3(before, after, normal_at(q))
    return total


def curved():
    """Two latitudes on a sphere (30 and 60 degrees from the pole), two rings
    round a limb (a cylinder): each walk's turning measured on the surface,
    the regions given by construction."""
    n = 360
    sphere = lambda p: p  # the unit sphere: its normal is the point
    def latitude(polar, ccw):
        pts = [(math.sin(polar) * math.cos(TAU * k / n), math.sin(polar) * math.sin(TAU * k / n), math.cos(polar))
               for k in range(n)]
        return pts if ccw else pts[::-1]
    cap30 = turning3(latitude(math.radians(30), True), sphere)
    out30 = turning3(latitude(math.radians(30), False), sphere)
    cap60 = turning3(latitude(math.radians(60), True), sphere)
    out60 = turning3(latitude(math.radians(60), False), sphere)
    limb = lambda p: (p[0] / math.hypot(p[0], p[1]), p[1] / math.hypot(p[0], p[1]), 0.0)
    def ring(z, ccw):
        pts = [(0.3 * math.cos(TAU * k / n), 0.3 * math.sin(TAU * k / n), z) for k in range(n)]
        return pts if ccw else pts[::-1]
    up, down = turning3(ring(0.5, True), limb), turning3(ring(0.0, False), limb)
    rows = [
        ("sphere_cap", [cap30], 1),
        ("sphere_band", [out30, cap60], 2),
        ("sphere_rest", [out60], 1),
        ("limb_band", [up, down], 2),
    ]
    out = []
    for name, turns, k in rows:
        total = sum(turns)
        curvature = TAU * (2 - k) - total
        verdict = "rest" if curvature >= math.pi else ("disk" if k == 1 else "ring")
        out.append({"name": name, "turns": turns, "k": k, "turning": total, "curvature": curvature, "verdict": verdict})
    truth = {"sphere_cap": TAU * (1 - math.cos(math.radians(30))),
             "sphere_band": TAU * (math.cos(math.radians(30)) - math.cos(math.radians(60))),
             "sphere_rest": TAU * (1 + math.cos(math.radians(60))), "limb_band": 0.0}
    for row in out:
        row["truth"] = truth[row["name"]]
    return out


# ---------------------------------------------------------------- drawing

class View:
    """A window of the sheet drawn at `scale` pixels a unit, y up, under a title line."""

    def __init__(self, x0, y0, x1, y1, scale, top=30, left=20):
        self.x0, self.y0, self.x1, self.y1, self.scale, self.top, self.left = x0, y0, x1, y1, scale, top, left
        self.width = 2 * left + scale * (x1 - x0)
        self.height = top + scale * (y1 - y0) + 10

    def xy(self, point):
        return self.left + self.scale * (point[0] - self.x0), self.top + self.scale * (self.y1 - point[1])

    def p(self, point):
        x, y = self.xy(point)
        return f"{x:.1f},{y:.1f}"

    def poly(self, points, closed, style):
        d = "M" + "L".join(self.p(q) for q in points) + ("Z" if closed else "")
        return f'<path d="{d}" {style}/>'

    def title(self, text):
        return f'<text x="{self.left}" y="18" style="font-weight:700">{text}</text>'

    def label(self, point, text, dx=0, dy=0, anchor="middle"):
        x, y = self.xy(point)
        return f'<text x="{x + dx:.1f}" y="{y + dy:.1f}" text-anchor="{anchor}">{text}</text>'

    def sheet(self, sheet, opacity=".18"):
        out = []
        for a, b in sheet.edges:
            out.append(self.poly([sheet.vertices[a], sheet.vertices[b]], False,
                                 f'stroke="currentColor" stroke-opacity="{opacity}" stroke-width="1"'))
        return out


CURVE = 'fill="none" stroke="currentColor" stroke-width="2.5"'
FILLS = {"disk": "var(--b)", "ring": "var(--c)", "red": "var(--a)", "old": "var(--a)"}


def fill_region(view, rings, colour, opacity=".28"):
    """A region filled: its outer ring and its holes, by the even-odd rule."""
    d = "".join("M" + "L".join(view.p(q) for q in ring) + "Z" for ring in rings)
    return f'<path d="{d}" fill-rule="evenodd" style="fill:{colour}" fill-opacity="{opacity}"/>'


def svg(width, height, body, alt):
    return (f'<svg viewBox="0 0 {width:.0f} {height:.0f}" font-size="13" role="img" aria-label="{alt}">\n'
            + "\n".join(body) + "\n</svg>")


def legend(items, x, y, width):
    """Swatches and words from (x, y), wrapped within `width`."""
    out, start = [], x
    for colour, text in items:
        size = 30 + 7.8 * len(text)
        if x > start and x + size > width - 10:
            x, y = start, y + 24
        if colour.startswith("line:"):
            out.append(f'<path d="M{x:.1f},{y - 4:.1f}h18" {colour[5:]} fill="none"/>')
        elif colour.startswith("dot:"):
            out.append(f'<circle cx="{x + 7:.1f}" cy="{y - 4:.1f}" r="5" style="fill:{colour[4:]}"/>')
        else:
            out.append(f'<rect x="{x:.1f}" y="{y - 12:.1f}" width="16" height="14" style="fill:{colour}" fill-opacity=".45"/>')
        out.append(f'<text x="{x + 24:.1f}" y="{y:.1f}">{text}</text>')
        x += size + 14
    return out, y + 24


def arrow(view, ring, at, colour, offset):
    """An arrowhead along `ring` at index `at`, pushed `offset` to its left."""
    p, q = ring[at], ring[(at + 1) % len(ring)]
    d = sub(q, p)
    norm = math.hypot(*d)
    u = (d[0] / norm, d[1] / norm)
    left = (-u[1], u[0])
    c = (p[0] + left[0] * offset, p[1] + left[1] * offset)
    tip = (c[0] + u[0] * 0.07, c[1] + u[1] * 0.07)
    b1 = (c[0] - u[0] * 0.03 + left[0] * 0.04, c[1] - u[1] * 0.03 + left[1] * 0.04)
    b2 = (c[0] - u[0] * 0.03 - left[0] * 0.04, c[1] - u[1] * 0.03 - left[1] * 0.04)
    return f'<path d="M{view.p(tip)}L{view.p(b1)}L{view.p(b2)}Z" style="fill:{colour}"/>'


def shifted(ring, offset):
    """A closed ring pushed `offset` to its left."""
    out = []
    count = len(ring)
    for i in range(count):
        d = sub(ring[(i + 1) % count], ring[i - 1])
        norm = math.hypot(*d)
        out.append((ring[i][0] - d[1] / norm * offset, ring[i][1] + d[0] / norm * offset))
    return out


def tours(value, words, digits=2):
    text = f"{value / TAU:+.{digits}f}"
    return text.replace(".", ",") if words["comma"] else text


def num(value, words, digits=2):
    text = f"{value:.{digits}f}"
    return text.replace(".", ",") if words["comma"] else text


def figure_concentric(words):
    """Today and with the rule, side by side."""
    case = solve(concentric)
    inner, outer = case["curves"][0][0], case["curves"][1][0]
    left = View(-1, -1, 1, 1, 140)
    body = [left.title(words["today"])]
    body.append(fill_region(left, [outer], FILLS["old"], ".2"))
    body.append(fill_region(left, [inner], "var(--b)", ".35"))
    body.append(f'<path d="{"M" + "L".join(left.p(q) for q in inner) + "Z"}" fill="none" style="stroke:var(--a)" '
                f'stroke-width="7" stroke-opacity=".35"/>')
    body += [left.poly(inner, True, CURVE), left.poly(outer, True, CURVE)]
    body.append(left.label((0, -0.48), words["twice"], 0, 5))
    right = View(-1, -1, 1, 1, 140, left=left.width - 10)
    body.append(f'<text x="{right.left}" y="18" style="font-weight:700">{words["rule"]}</text>')
    body.append(fill_region(right, [outer, inner], FILLS["ring"], ".3"))
    body.append(fill_region(right, [inner], FILLS["disk"], ".35"))
    body += [right.poly(inner, True, CURVE), right.poly(outer, True, CURVE)]
    body.append(right.label((0, 0), words["disk"], 0, 5))
    body.append(right.label((0, -0.56), words["ring"], 0, 5))
    width = right.left + right.scale * 2 + 20
    rows, y = legend([("var(--a)", words["outer_disk"]), ("var(--b)", words["inner_disk"]), ("var(--c)", words["ring_name"])],
                     26, left.height + 10, width)
    return svg(width, y, body + rows, words["alt_concentric"])


def figure_graph(words):
    case = solve(network)
    graph = case["graph"]
    view = View(-1.25, -1, 1.25, 1, 150)
    body = [view.title(words["graph"])]
    for pts in graph.pruned:
        if len(pts) >= 2:
            body.append(view.poly(pts, False, 'fill="none" stroke="currentColor" stroke-width="2" stroke-dasharray="4 4" opacity=".5"'))
    for n, (a, b, pts) in enumerate(graph.edges):
        body.append(view.poly(pts, False, CURVE))
    marks = {"cross": "var(--c)", "stop": "var(--b)", "corner": "var(--a)"}
    for node, kinds in zip(graph.nodes, graph.kinds):
        kind = "stop" if "stop" in kinds else ("cross" if "cross" in kinds else "corner")
        x, y = view.xy(node)
        body.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="6" style="fill:{marks[kind]}"/>')
    rows, y = legend([("dot:var(--c)", words["cross"]), ("dot:var(--b)", words["stop"]), ("dot:var(--a)", words["corner"]),
                      ('line:stroke="currentColor" stroke-width="2" stroke-dasharray="4 4" opacity=".5"', words["pruned"])],
                     26, view.height + 10, view.width)
    return svg(view.width, y, body + rows, words["alt_graph"])


def figure_walks(words):
    case = solve(concentric)
    walks = case["walks"]
    view = View(-1, -1, 1, 1, 200)
    body = [view.title(words["walks"])]
    body += [view.poly(c[0], True, CURVE) for c in case["curves"]]
    colours = ["var(--b)", "var(--c)", "var(--c)", "var(--a)"]
    order = sorted(range(len(walks)), key=lambda n: (length(walks[n]["ring"], True), -walks[n]["turning"]))
    for name, n in zip("abcd", order):
        walk = walks[n]
        ring = shifted(walk["ring"], 0.05)
        colour = colours["abcd".index(name)]
        body.append(view.poly(ring, True, f'fill="none" style="stroke:{colour}" stroke-width="1.6" stroke-dasharray="5 4"'))
        for at in range(0, len(ring), len(ring) // 4):
            body.append(arrow(view, ring, at, colour, 0.0))
        spot = {"a": (0, 0), "b": (0, -0.47), "c": (0, 0.6), "d": (0.62, -0.9)}[name]
        body.append(view.label(spot, f'{name} : {tours(walk["turning"], words, 0)} {words["turn"]}', 0, 5, "middle")
                    .replace("<text ", f'<text style="fill:{colour};font-weight:700" '))
    return svg(view.width, view.height + 6, body, words["alt_walks"])


def figure_regions(words):
    case = solve(concentric)
    sheet, region = case["sheet"], case["vertex_region"]
    view = View(-1, -1, 1, 1, 200, top=40)
    body = [view.title(words["regions"])]
    body += view.sheet(sheet)
    for e in sheet.cut:
        a, b = sheet.edges[e]
        body.append(view.poly([sheet.vertices[a], sheet.vertices[b]], False,
                              'style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"'))
    body += [view.poly(c[0], True, CURVE) for c in case["curves"]]
    colour_of = {}
    for found in case["regions"]:
        colour_of[found["region"]] = {"disk": "var(--b)", "ring": "var(--c)"}.get(found["verdict"], "currentColor")
    for v, point in enumerate(sheet.vertices):
        x, y = view.xy(point)
        body.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.5" style="fill:{colour_of[region[v]]}"/>')
    rows, y = legend([("dot:var(--b)", words["r_disk"]), ("dot:var(--c)", words["r_ring"]),
                      ("dot:currentColor", words["r_open"]), ('line:style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55"', words["r_cut"])],
                     26, view.height + 10, view.width)
    return svg(view.width, y, body + rows, words["alt_regions"])


def figure_ring(words):
    case = solve(concentric)
    inner, outer = case["curves"][0][0], case["curves"][1][0]
    counts = ring_counts(inner, outer)
    n, rows = counts["around"], counts["rows"]
    view = View(-0.85, -0.85, 0.85, 0.85, 240)
    body = [view.title(words["ring_fill"].format(around=n, rows=rows))]
    body.append(fill_region(view, [inner], FILLS["disk"], ".3"))
    radii = [0.3 + (0.8 - 0.3) * r / rows for r in range(rows + 1)]
    for r in radii:
        body.append(view.poly(circle((0, 0), r, n), True, 'fill="none" style="stroke:var(--c)" stroke-width="1.3"'))
    for k in range(n):
        a = TAU * k / n
        body.append(view.poly([(0.3 * math.cos(a), 0.3 * math.sin(a)), (0.8 * math.cos(a), 0.8 * math.sin(a))], False,
                              'fill="none" style="stroke:var(--c)" stroke-width="1.3"'))
    body += [view.poly(inner, True, CURVE), view.poly(outer, True, CURVE)]
    body.append(view.label((0, 0), words["disk_inside"], 0, 5))
    return svg(view.width, view.height + 6, body, words["alt_ring"])


def figure_cases(words):
    """Four drawings, each region filled by its verdict."""
    panels = [("case_disk", square), ("case_ring", concentric), ("case_eyes", eyes), ("case_net", network)]
    body, x, widths = [], 20, []
    views = []
    for k, (title, make) in enumerate(panels):
        case = solve(make)
        sheet = case["sheet"]
        span_x = sheet.nx * STEP
        view = View(sheet.x0, sheet.y0, sheet.x0 + span_x, sheet.y0 + sheet.ny * STEP, 70,
                    left=20 + (k % 2) * 210, top=30 + (k // 2) * 190)
        views.append(view)
        body.append(f'<text x="{view.left}" y="{view.top - 12}" style="font-weight:700">{words[title]}</text>')
        body.append(f'<rect x="{view.left}" y="{view.top}" width="{view.scale * span_x:.0f}" '
                    f'height="{view.scale * sheet.ny * STEP:.0f}" fill="none" stroke="currentColor" stroke-opacity=".3"/>')
        for found in case["regions"]:
            colour = {"disk": "var(--b)", "ring": "var(--c)", "red": "var(--a)"}.get(found["verdict"])
            if colour:
                body.append(fill_region(view, [case["walks"][n]["ring"] for n in found["walks"]], colour, ".35"))
        for a, b, pts in case["graph"].edges:
            body.append(view.poly(pts, False, 'fill="none" stroke="currentColor" stroke-width="2"'))
    rows, y = legend([("var(--b)", words["v_disk"]), ("var(--c)", words["v_ring"]), ("var(--a)", words["v_red"])],
                     26, 30 + 2 * 190 - 18, 440)
    return svg(440, y, body + rows, words["alt_cases"])


WORDS = {
    "en": {"comma": False, "today": "today", "rule": "with the rule", "twice": "covered twice", "disk": "disk",
           "ring": "ring", "outer_disk": "the big disk, taken whole", "inner_disk": "the small disk",
           "ring_name": "the ring between the loops",
           "alt_concentric": "Two concentric loops: today the big loop is read as a full disk over the small one; with the rule, a disk and a ring",
           "graph": "the graph of a drawing", "cross": "crossing", "stop": "T: an end stops on a curve",
           "corner": "corner", "pruned": "leads nowhere: taken away",
           "alt_graph": "A frame crossed by a stroke, a stem stopping on it and a free end: the nodes and the edges",
           "walks": "the four border walks of two loops", "turn": "turn",
           "alt_walks": "Each loop has two sides; four walks, each with its region on its left, and how much each turns",
           "regions": "the regions, vertex by vertex", "r_disk": "inside the small loop", "r_ring": "between the loops",
           "r_open": "outside: reaches the border of the mesh", "r_cut": "edge crossed by a curve",
           "alt_regions": "The vertices of the mesh coloured by the region they reach without crossing a curve",
           "ring_fill": "the ring: {around} quads round, {rows} rows", "disk_inside": "disk",
           "alt_ring": "The ring filled by rows of quads, as many on the small loop as on the big one",
           "case_disk": "one border: a disk", "case_ring": "two borders: a ring", "case_eyes": "three borders: red",
           "case_net": "a network", "v_disk": "disk patch", "v_ring": "ring", "v_red": "red: cannot be filled",
           "alt_cases": "Four drawings and the verdict of each region"},
    "fr": {"comma": True, "today": "aujourd'hui", "rule": "avec la règle", "twice": "couvert deux fois", "disk": "disque",
           "ring": "anneau", "outer_disk": "le grand disque, pris en entier", "inner_disk": "le petit disque",
           "ring_name": "l'anneau entre les boucles",
           "alt_concentric": "Deux boucles concentriques : aujourd'hui la grande boucle est lue comme un disque plein par-dessus la petite ; avec la règle, un disque et un anneau",
           "graph": "le graphe d'un dessin", "cross": "croisement", "stop": "T : un bout s'arrête sur une courbe",
           "corner": "coin", "pruned": "ne mène nulle part : retiré",
           "alt_graph": "Un cadre traversé par un trait, une tige qui s'arrête dessus et un bout libre : les nœuds et les arêtes",
           "walks": "les quatre tours de bord de deux boucles", "turn": "tour",
           "alt_walks": "Chaque boucle a deux côtés ; quatre tours, chacun avec sa région à gauche, et de combien chacun tourne",
           "regions": "les régions, sommet par sommet", "r_disk": "dans la petite boucle", "r_ring": "entre les boucles",
           "r_open": "dehors : atteint le bord du maillage", "r_cut": "arête coupée par une courbe",
           "alt_regions": "Les sommets du maillage colorés selon la région qu'ils atteignent sans traverser de courbe",
           "ring_fill": "l'anneau : {around} quads autour, {rows} rangées", "disk_inside": "disque",
           "alt_ring": "L'anneau rempli de rangées de quads, autant sur la petite boucle que sur la grande",
           "case_disk": "un bord : un disque", "case_ring": "deux bords : un anneau", "case_eyes": "trois bords : rouge",
           "case_net": "un réseau", "v_disk": "patch disque", "v_ring": "anneau", "v_red": "rouge : impossible à remplir",
           "alt_cases": "Quatre dessins et le verdict de chaque région"},
}

FIGURES = {
    "concentric": figure_concentric,
    "graph": figure_graph,
    "walks": figure_walks,
    "regions": figure_regions,
    "ring": figure_ring,
    "cases": figure_cases,
}


def facts():
    """The numbers the captions and the tables give."""
    for name, make in (("concentric", concentric), ("eyes", eyes), ("square", square), ("network", network)):
        case = solve(make)
        graph = case["graph"]
        kinds = {}
        for k in graph.kinds:
            for one in k:
                kinds[one] = kinds.get(one, 0) + 1
        print(f"{name}: {len(graph.nodes)} nodes {kinds}, {len(graph.edges)} edges, {len(case['walks'])} walks, "
              f"cut edges of the sheet {len(case['sheet'].cut)} of {len(case['sheet'].edges)}")
        for n, w in enumerate(case["walks"]):
            print(f"  walk {n}: turning {w['turning'] / TAU:+.3f} turns, corners {w['corners']}, simple {w['simple']}, "
                  f"region {w['region']}, length {length(w['ring'], True):.3f}")
        print("  today, patches:", case["old"])
        for f in case["regions"]:
            print(f"  region {f['region']}: walks {f['walks']}, k={f['k']}, turning {f['turning'] / TAU:+.3f} turns, "
                  f"curvature {f['curvature'] / TAU:+.3f} turns, {len(f['vertices'])} vertices -> {f['verdict']}")
    case = solve(concentric)
    counts = ring_counts(case["curves"][0][0], case["curves"][1][0])
    print("ring:", {k: round(v, 3) for k, v in counts.items()})
    for row in curved():
        print(f"{row['name']}: walks {[round(t / TAU, 3) for t in row['turns']]} turns, k={row['k']}, "
              f"sum {row['turning'] / TAU:+.3f}, curvature {row['curvature'] / TAU:+.3f} turns "
              f"(true {row['truth'] / TAU:+.3f}) -> {row['verdict']}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="put the figures in the two pages")
    args = parser.parse_args()
    facts()
    if not args.write:
        return
    for lang, page in PAGES.items():
        if not page.exists():
            print(f"{page.name}: missing, skipped")
            continue
        text = page.read_text()
        for name, make in FIGURES.items():
            figure = make(WORDS[lang])
            text, count = re.subn(rf"(<!-- figure:{name} -->\n)(?:.*?\n)?(<!-- /figure:{name} -->)",
                                  lambda m: m.group(1) + figure + "\n" + m.group(2), text, flags=re.S)
            if count != 1:
                raise SystemExit(f"{page}: no marker for figure {name}")
        page.write_text(text)


if __name__ == "__main__":
    main()
