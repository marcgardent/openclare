"""The figures of docs/LOST_ANCHORS.md and docs/LOST_ANCHORS.fr.md: a curve
drawn on a flat grid of faces, some faces removed, and the curve cut as
openclare cuts it (blender/openclare/mesh_overlay/anchor.py, reanchor()). Every number of
the figures and of their captions is computed here: run to print them, with
--write to put the figures in the two pages, between their
`<!-- figure:NAME -->` and `<!-- /figure:NAME -->` markers.

The surface is flat, so its nearest place is easy to find: a point is on
the surface if it lies in a face left, and its distance to the surface is
its distance to the nearest face left."""

import argparse
import math
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
PAGES = {"en": ROOT / "docs" / "LOST_ANCHORS.md", "fr": ROOT / "docs" / "LOST_ANCHORS.fr.md"}
LINE = 8  # points of the line per segment of the curve, the line laid on the surface
CLIP = 0.02  # closer than this to the surface is on it (a quarter of a step; a face is 1)
HALVINGS = 24  # halvings to find the rim on the chord (clipped_at)
SAMPLES, ROUNDS = 32, 24  # the search of the parameter of the rim on the curve (parameter_on)
END = 1e-3  # a cut nearer an end of its segment is ignored


def lerp(p, q, t):
    return tuple(a + t * (b - a) for a, b in zip(p, q))


def gap(p, q):
    return math.dist(p, q)


def bezier(segment, t):
    p0, p1, p2, p3 = segment
    s = 1.0 - t
    return tuple(s * s * s * a + 3 * s * s * t * b + 3 * s * t * t * c + t * t * t * d
                 for a, b, c, d in zip(p0, p1, p2, p3))


def segments(curve, closed):
    """The segments of `curve`, a list of (point, left handle, right handle):
    each the four points of a cubic."""
    count = len(curve)
    return [(curve[n][0], curve[n][2], curve[(n + 1) % count][1], curve[(n + 1) % count][0])
            for n in range(count if closed else count - 1)]


def casteljau(segment, t):
    """The points of de Casteljau's construction of `segment` at `t`."""
    p0, p1, p2, p3 = segment
    a, b, c = lerp(p0, p1, t), lerp(p1, p2, t), lerp(p2, p3, t)
    d, e = lerp(a, b, t), lerp(b, c, t)
    return a, b, c, d, e, lerp(d, e, t)


def split(curve, closed, index, t):
    """The curve with a control point put in segment `index` at `t`, the
    shape kept (de Casteljau, bezier.added())."""
    n = (index + 1) % len(curve)
    start, end = curve[index], curve[n]
    a, _, c, d, e, middle = casteljau(segments(curve, closed)[index], t)
    out = list(curve)
    out[index] = (start[0], start[1], a)
    out[n] = (end[0], c, end[2])
    out.insert(index + 1, (middle, d, e))
    return out


def smooth(points, closed):
    """A curve through `points`, its handles along the line from the point
    before to the point after (a sixth of it), as a hand draws."""
    count = len(points)
    curve = []
    for n, point in enumerate(points):
        before = points[(n - 1) % count] if closed or n > 0 else point
        after = points[(n + 1) % count] if closed or n < count - 1 else point
        way = tuple((b - a) / 6.0 for a, b in zip(before, after))
        curve.append((point, tuple(p - w for p, w in zip(point, way)), tuple(p + w for p, w in zip(point, way))))
    return curve


class Sheet:
    """A grid of `width` by `height` square faces, the faces `removed` gone."""

    def __init__(self, width, height, removed):
        self.width, self.height, self.removed = width, height, set(removed)

    def distance(self, point):
        """The distance from `point` to the nearest face left."""
        x, y = point
        best = math.inf
        for i in range(self.width):
            for j in range(self.height):
                if (i, j) in self.removed:
                    continue
                dx, dy = max(i - x, 0.0, x - i - 1), max(j - y, 0.0, y - j - 1)
                best = min(best, math.hypot(dx, dy))
        return best

    def loose(self, point):
        return self.distance(point) > CLIP

    def on_removed(self, point):
        """Whether `point` was drawn on a face removed: in one, not on a face left."""
        x, y = point
        cell = (min(int(x), self.width - 1), min(int(y), self.height - 1))
        return cell in self.removed and self.loose(point)


def line_of(curve, closed):
    """The line of the curve: LINE points per segment, and the segment each is on."""
    points, owner = [], []
    for index, segment in enumerate(segments(curve, closed)):
        for k in range(LINE):
            points.append(bezier(segment, k / LINE))
            owner.append(index)
    if not closed:
        points.append(curve[-1][0])
        owner.append(len(curve) - 2)
    return points, owner


def clipped_at(kept, lost, sheet):
    """Where the chord from `kept` to `lost` leaves the surface: the last
    parameter on it found by halves, and each middle tried."""
    low, high, tried = 0.0, 1.0, []
    for _ in range(HALVINGS):
        middle = 0.5 * (low + high)
        point = lerp(kept, lost, middle)
        off = sheet.loose(point)
        tried.append((point, off))
        if off:
            high = middle
        else:
            low = middle
    return low, tried


def parameter_on(curve, closed, point, near):
    """The segment and parameter of the place of the curve nearest `point`,
    among the segments `near`: the best of SAMPLES samples, then ROUNDS
    reductions by thirds."""
    best = (0, 0.0, math.inf)
    for index, segment in enumerate(segments(curve, closed)):
        if index not in near:
            continue
        for k in range(SAMPLES + 1):
            g = gap(bezier(segment, k / SAMPLES), point)
            if g < best[2]:
                best = (index, k / SAMPLES, g)
    index, t, _ = best
    segment = segments(curve, closed)[index]
    low, high = max(t - 1.0 / SAMPLES, 0.0), min(t + 1.0 / SAMPLES, 1.0)
    for _ in range(ROUNDS):
        a, b = low + (high - low) / 3.0, high - (high - low) / 3.0
        if gap(bezier(segment, a), point) < gap(bezier(segment, b), point):
            high = b
        else:
            low = a
    return index, 0.5 * (low + high)


def cut(sheet, curve, closed):
    """openclare's steps on a flat sheet. Returns a dictionary of all the
    figures need."""
    count = len(curve)
    segs = len(segments(curve, closed))
    line, owner = line_of(curve, closed)
    dead = {n for n, point in enumerate(line) if sheet.on_removed(point)}
    dead_controls = {n for n, control in enumerate(curve) if sheet.on_removed(control[0])}
    crossings = []
    for n in range(len(line) if closed else len(line) - 1):
        m = (n + 1) % len(line)
        if (n in dead) == (m in dead):
            continue
        kept, lost = (line[m], line[n]) if n in dead else (line[n], line[m])
        s, tried = clipped_at(kept, lost, sheet)
        rim = lerp(kept, lost, s)
        near = {k % count for k in (owner[n] - 1, owner[n], owner[n] + 1) if closed or 0 <= k < segs}
        index, t = parameter_on(curve, closed, rim, near)
        crossings.append({"pair": (n, m), "kept": kept, "lost": lost, "rim": rim, "tried": tried,
                          "segment": index, "t": t, "on_curve": bezier(segments(curve, closed)[index], t),
                          "used": END < t < 1.0 - END})
    out, origin = list(curve), list(range(count))
    for index in sorted({c["segment"] for c in crossings if c["used"]}, reverse=True):
        upper = 1.0
        for t in sorted((c["t"] for c in crossings if c["used"] and c["segment"] == index), reverse=True):
            out = split(out, closed, index, t / upper)
            origin.insert(index + 1, None)
            upper = t
    gone = {n for n in range(len(out)) if origin[n] is not None and origin[n] in dead_controls}
    # A segment that ran over a hole: its quarter, half or three quarters
    # nearest a point of the line gone.
    cuts = set()
    for n, segment in enumerate(segments(out, closed)):
        for t in (0.25, 0.5, 0.75):
            point = bezier(segment, t)
            nearest = min(range(len(line)), key=lambda k: gap(line[k], point))
            if nearest in dead:
                cuts.add(n)
                break
    return {"curve": curve, "closed": closed, "line": line, "dead": dead, "crossings": crossings,
            "out": out, "origin": origin, "gone": gone, "cuts": cuts,
            "pieces": runs(len(out), closed, gone, cuts)}


def runs(count, closed, gone, cuts):
    """The pieces left (bezier.cut_runs()): a removed point ends a piece
    without itself, a point before a cut segment ends it with itself; a
    piece under two points goes. A closed curve opens at its first point
    gone, or after its first segment cut."""
    if not gone and not cuts:
        return [list(range(count))]
    if closed:
        start = min(gone) if gone else min(cuts)
        order = [(start + 1 + step) % count for step in range(count)]
    else:
        order = range(count)
    pieces, piece = [], []
    for index in order:
        if index in gone:
            pieces.append(piece)
            piece = []
            continue
        piece.append(index)
        if index in cuts:
            pieces.append(piece)
            piece = []
    pieces.append(piece)
    return [piece for piece in pieces if len(piece) >= 2]


class View:
    """A window (x0, y0)–(x1, y1) of the sheet drawn `scale` pixels a face,
    under a title line."""

    def __init__(self, x0, y0, x1, y1, scale, top=30, left=20):
        self.x0, self.y0, self.x1, self.y1, self.scale, self.top, self.left = x0, y0, x1, y1, scale, top, left
        self.width = 2 * left + scale * (x1 - x0)
        self.height = top + scale * (y1 - y0) + 10

    def xy(self, point):
        return self.left + self.scale * (point[0] - self.x0), self.top + self.scale * (point[1] - self.y0)

    def p(self, point):
        x, y = self.xy(point)
        return f"{x:.1f},{y:.1f}"

    def path(self, curve, closed, indices=None):
        indices = list(range(len(curve))) if indices is None else indices
        d = f"M{self.p(curve[indices[0]][0])}"
        pairs = list(zip(indices, indices[1:])) + ([(indices[-1], indices[0])] if closed else [])
        for a, b in pairs:
            d += f"C{self.p(curve[a][2])} {self.p(curve[b][1])} {self.p(curve[b][0])}"
        return d

    def grid(self, sheet, removed="shaded"):
        out = [f'<clipPath id="clip{id(self)}"><rect x="{self.left}" y="{self.top}" '
               f'width="{self.scale * (self.x1 - self.x0):.1f}" height="{self.scale * (self.y1 - self.y0):.1f}"/></clipPath>',
               f'<g clip-path="url(#clip{id(self)})">']
        for i in range(sheet.width):
            for j in range(sheet.height):
                if i + 1 <= self.x0 or i >= self.x1 or j + 1 <= self.y0 or j >= self.y1:
                    continue
                x, y = self.xy((i, j))
                if (i, j) not in sheet.removed:
                    style = 'style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"'
                elif removed == "shaded":
                    style = 'style="fill:var(--a)" fill-opacity=".22" stroke="currentColor" stroke-opacity=".35"'
                else:
                    style = 'fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"'
                out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{self.scale}" height="{self.scale}" {style}/>')
        out.append("</g>")
        return out

    def mark(self, point, kind, size=5):
        x, y = self.xy(point)
        if kind == "kept":
            return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{size}" fill="currentColor"/>'
        if kind == "new":
            s = size + 0.5
            return (f'<rect x="{x - s:.1f}" y="{y - s:.1f}" width="{2 * s}" height="{2 * s}" style="fill:var(--c)" '
                    f'transform="rotate(45 {x:.1f} {y:.1f})"/>')
        if kind == "dot-kept":
            return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{size}" style="fill:var(--b)"/>'
        if kind == "dot-gone":
            return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{size}" style="fill:var(--a)"/>'
        if kind == "ring":
            return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{size}" fill="none" stroke="currentColor" stroke-width="1.5"/>'
        return (f'<path d="M{x - size:.1f},{y - size:.1f}L{x + size:.1f},{y + size:.1f}M{x - size:.1f},{y + size:.1f}'
                f'L{x + size:.1f},{y - size:.1f}" style="stroke:var(--a)" stroke-width="2.5"/>')

    def label(self, point, text, dx=-8, dy=-12, anchor="end", size=13):
        x, y = self.xy(point)
        return f'<text x="{x + dx:.1f}" y="{y + dy:.1f}" font-size="{size}" text-anchor="{anchor}">{text}</text>'

    def title(self, text, y=0):
        return f'<text x="{self.left}" y="{y + 18}" style="font-weight:700">{text}</text>'


def svg(width, height, body, alt):
    return (f'<svg viewBox="0 0 {width:.0f} {height:.0f}" font-size="13" role="img" aria-label="{alt}">\n'
            + "\n".join(body) + "\n</svg>")


def legend(items, x, y, width):
    """Rows of marks and words from (x, y), wrapped within `width`: (kind,
    text) pairs; kind "piece" draws a stroke, "pair" a broad band. Returns
    the drawing and the y of the row after."""
    out, start = [], x
    for kind, text in items:
        size = 20 + 6 + 8.2 * len(text)
        if x > start and x + size > width - 10:
            x, y = start, y + 24
        if kind == "piece":
            out.append(f'<path d="M{x - 6:.1f},{y}h20" style="stroke:var(--b)" stroke-width="3.5"/>')
            x += 20
        elif kind == "pair":
            out.append(f'<path d="M{x - 6:.1f},{y}h20" style="stroke:var(--c)" stroke-width="9" stroke-linecap="round" opacity=".35"/>')
            x += 20
        else:
            view = View(0, 0, 1, 1, 1, top=0, left=0)
            out.append(view.mark((x, y), kind))
            x += 6
        out.append(f'<text x="{x + 6:.1f}" y="{y + 4.5:.1f}" font-size="13">{text}</text>')
        x += 30 + 8.2 * len(text)
    return out, y + 24


def figure_overview(case, words):
    """Before and after, one above the other."""
    sheet, curve, closed = case()
    result = cut(sheet, curve, closed)
    out, origin, gone = result["out"], result["origin"], result["gone"]
    top = View(0, 0, sheet.width, sheet.height, 40)
    body = [top.title(words["before"])] + top.grid(sheet, "shaded")
    body.append(f'<path d="{top.path(curve, closed)}" fill="none" stroke="currentColor" stroke-width="2.5"/>')
    for n, control in enumerate(curve):
        body += [top.mark(control[0], "kept"), top.label(control[0], f"P{n}")]
    shift = top.height + 6
    body.append(f'<g transform="translate(0 {shift:.0f})">')
    body.append(top.title(words["after"]))
    body += top.grid(sheet, "dashed")
    body.append(f'<path d="{top.path(out, closed)}" fill="none" style="stroke:var(--a)" stroke-width="2" '
                f'stroke-dasharray="5 4" opacity=".7"/>')
    for piece in result["pieces"]:
        body.append(f'<path d="{top.path(out, False, piece)}" fill="none" style="stroke:var(--b)" stroke-width="3.5"/>')
    for n, control in enumerate(out):
        kind = "gone" if n in gone else ("new" if origin[n] is None else "kept")
        body.append(top.mark(control[0], kind))
        if origin[n] is not None:
            body.append(top.label(control[0], f"P{origin[n]}"))
    body.append("</g>")
    y = shift + top.height + 8
    rows, y = legend([("kept", words["kept"]), ("new", words["new"]), ("gone", words["gone"]),
                      ("piece", words["piece"])], 26, y, top.width)
    return svg(top.width, y, body + rows, words["alt_overview"]), result


def figure_detect(case, words):
    """The line of the curve, each point kept or gone, and the pairs where
    the status changes."""
    sheet, curve, closed = case()
    result = cut(sheet, curve, closed)
    view = View(0, 0.5, sheet.width, sheet.height - 0.5, 40)
    body = [view.title(words["detect"])] + view.grid(sheet, "dashed")
    body.append(f'<path d="{view.path(curve, closed)}" fill="none" stroke="currentColor" stroke-width="1.2" opacity=".6"/>')
    for crossing in result["crossings"]:
        a, b = view.xy(crossing["kept"]), view.xy(crossing["lost"])
        body.append(f'<path d="M{a[0]:.1f},{a[1]:.1f}L{b[0]:.1f},{b[1]:.1f}" style="stroke:var(--c)" stroke-width="9" '
                    f'stroke-linecap="round" opacity=".35"/>')
    for n, point in enumerate(result["line"]):
        body.append(view.mark(point, "dot-gone" if n in result["dead"] else "dot-kept", 3.5))
    y = view.height + 6
    rows, y = legend([("dot-kept", words["dot_kept"]), ("dot-gone", words["dot_gone"]), ("pair", words["pair"])],
                     26, y, view.width)
    return svg(view.width, y, body + rows, words["alt_detect"]), result


def figure_rim(case, words, which=0):
    """A close view of one crossing: the chord between the point kept and
    the point gone, the first halvings, the rim and its place on the curve."""
    sheet, curve, closed = case()
    result = cut(sheet, curve, closed)
    crossing = result["crossings"][which]
    k, g = crossing["kept"], crossing["lost"]
    cx, cy = 0.5 * (k[0] + g[0]), 0.5 * (k[1] + g[1])
    view = View(cx - 0.36, cy - 0.2, cx + 0.36, cy + 0.2, 560)
    body = [view.title(words["rim"])] + view.grid(sheet, "dashed")
    body.append(f'<g clip-path="url(#clip{id(view)})"><path d="{view.path(curve, closed)}" fill="none" '
                f'stroke="currentColor" stroke-width="7" opacity=".18"/></g>')
    a, b = view.xy(k), view.xy(g)
    body.append(f'<path d="M{a[0]:.1f},{a[1]:.1f}L{b[0]:.1f},{b[1]:.1f}" style="stroke:var(--c)" stroke-width="2"/>')
    body += [view.mark(k, "dot-kept", 6), view.label(k, "k", 0, 24, "middle"),
             view.mark(g, "dot-gone", 6), view.label(g, "g", 0, 24, "middle")]
    for n, (point, off) in enumerate(crossing["tried"][:3], start=1):
        body.append(view.mark(point, "ring", 4))
        body.append(view.label(point, str(n), 0, 22, "middle", 12))
    body.append(view.mark(crossing["rim"], "new", 6))
    body.append(view.label(crossing["rim"], "R", -4, -14, "end"))
    rows, y = legend([("pair", words["chord"]), ("piece", words["curve_band"])], 26, view.height + 6, view.width)
    rows[2] = rows[2].replace("stroke:var(--b)", "stroke:currentColor").replace('stroke-width="3.5"', 'stroke-width="7" opacity=".18"')
    return svg(view.width, y, body + rows, words["alt_rim"]), crossing


def figure_casteljau(case, words, which=0):
    """De Casteljau's construction on the segment of one crossing."""
    sheet, curve, closed = case()
    result = cut(sheet, curve, closed)
    crossing = result["crossings"][which]
    segment = segments(curve, closed)[crossing["segment"]]
    t = crossing["t"]
    a, b, c, d, e, m = casteljau(segment, t)
    xs = [p[0] for p in segment]
    ys = [p[1] for p in segment]
    view = View(min(xs) - 0.35, min(ys) - 0.45, max(xs) + 0.6, max(ys) + 0.35, 120)
    body = [view.title(words["casteljau"].format(t=fmt(t, words)))] + view.grid(sheet, "dashed")
    poly = " ".join(view.p(p) for p in segment)
    body.append(f'<polyline points="{poly}" fill="none" stroke="currentColor" stroke-opacity=".45" stroke-dasharray="4 3"/>')
    body.append(f'<polyline points="{view.p(a)} {view.p(b)} {view.p(c)}" fill="none" stroke="currentColor" stroke-opacity=".6"/>')
    body.append(f'<polyline points="{view.p(d)} {view.p(e)}" fill="none" style="stroke:var(--c)" stroke-width="1.5"/>')
    left = [(segment[0], segment[0], segment[0]), (m, d, e)]
    right = [(m, d, e), (segment[3], segment[3], segment[3])]
    body.append(f'<path d="M{view.p(segment[0])}C{view.p(a)} {view.p(d)} {view.p(m)}" fill="none" '
                f'style="stroke:var(--b)" stroke-width="3.5"/>')
    body.append(f'<path d="M{view.p(m)}C{view.p(e)} {view.p(c)} {view.p(segment[3])}" fill="none" '
                f'style="stroke:var(--a)" stroke-width="3.5" stroke-dasharray="6 4"/>')
    del left, right
    names = [(segment[0], "P0", "kept"), (segment[1], "", "ring"), (segment[2], "", "ring"), (segment[3], "P1", "kept"),
             (a, "a", "ring"), (b, "b", "ring"), (c, "c", "ring"), (d, "d", "ring"), (e, "e", "ring")]
    for point, name, kind in names:
        body.append(view.mark(point, kind, 4 if kind == "ring" else 5))
        if name:
            body.append(view.label(point, name, -8, -8))
    body.append(view.mark(m, "new", 6))
    body.append(view.label(m, "M", 12, 18, "start"))
    return svg(view.width, view.height + 8, body, words["alt_casteljau"]), (t, segment, (a, b, c, d, e, m))


def fmt(value, words, digits=3):
    text = f"{value:.{digits}f}"
    return text.replace(".", ",") if words["comma"] else text


WORDS = {
    "en": {"before": "case 1, surface deleted: the faces to delete, shaded", "after": "after: the faces deleted, dashed",
           "kept": "point kept", "new": "point put on the rim", "gone": "point gone", "piece": "a piece, a curve of its own",
           "detect": "the line of the curve, point by point", "dot_kept": "on a face left", "dot_gone": "on a face removed",
           "pair": "a rim between these two points",
           "rim": "between the two points: the chord, halved", "chord": "the chord k→g", "curve_band": "the curve",
           "casteljau": "segment P0–P1 split at t = {t}",
           "alt_overview": "An open curve over two holes, before and after: three pieces are left",
           "alt_detect": "The points of the line of the curve, kept or gone, and the four pairs where the status changes",
           "alt_rim": "A close view of one crossing: the chord from the point kept to the point gone, five halvings, the rim R and the nearest place of the curve",
           "alt_casteljau": "De Casteljau's construction: a, b, c on the control polygon, d, e between them, M on the curve",
           "dissolve": "case 2, surface remade (here a Dissolve), in section", "merged_face": "one face, number 4",
           "number_kept": "its face number left", "number_lost": "its face number gone", "projected": "projected again",
           "alt_dissolve": "A strip of faces in section: faces 4 to 7 dissolved into one flat face; the points that were on them are projected onto it",
           "comma": False},
    "fr": {"before": "cas 1, surface supprimée : les faces à supprimer", "after": "après : les faces supprimées, en pointillé",
           "kept": "point gardé", "new": "point posé sur le bord", "gone": "point parti", "piece": "un morceau, une courbe à part",
           "detect": "la ligne de la courbe, point par point", "dot_kept": "sur une face restante", "dot_gone": "sur une face retirée",
           "pair": "un bord entre ces deux points",
           "rim": "entre les deux points : la corde, coupée en deux", "chord": "la corde k→g", "curve_band": "la courbe",
           "casteljau": "segment P0–P1 coupé en t = {t}",
           "alt_overview": "Une courbe ouverte au-dessus de deux trous, avant et après : il reste trois morceaux",
           "alt_detect": "Les points de la ligne de la courbe, gardés ou partis, et les quatre paires où le statut change",
           "alt_rim": "Vue rapprochée d'un passage : la corde du point gardé au point parti, cinq dichotomies, le bord R et la place la plus proche sur la courbe",
           "alt_casteljau": "Construction de de Casteljau : a, b, c sur le polygone de contrôle, d, e entre eux, M sur la courbe",
           "dissolve": "cas 2, surface refaite (ici un Dissolve), en coupe", "merged_face": "une face, numéro 4",
           "number_kept": "numéro de face présent", "number_lost": "numéro de face disparu", "projected": "reprojeté",
           "alt_dissolve": "Une bande de faces en coupe : les faces 4 à 7 fondues en une face plate ; les points qui étaient dessus sont reprojetés sur elle",
           "comma": True},
}


def open_case():
    sheet = Sheet(10, 5, {(3, 1), (4, 1), (3, 2), (4, 2), (7, 2), (7, 3)})
    curve = smooth([(0.6, 3.8), (4.0, 2.0), (6.0, 3.6), (9.4, 2.6)], False)
    return sheet, curve, False


def closed_case():
    sheet = Sheet(10, 5, {(6, 2), (7, 2)})
    k, r, cx, cy = 0.5523, 2.0, 5.0, 2.5
    curve = []
    for angle in (0, 90, 180, 270):
        a = math.radians(angle)
        point = (cx + r * math.cos(a), cy - r * math.sin(a))
        tangent = (-math.sin(a), -math.cos(a))
        curve.append((point, tuple(p - k * r * t for p, t in zip(point, tangent)),
                      tuple(p + k * r * t for p, t in zip(point, tangent))))
    return sheet, curve, True


STEP = 4 * CLIP  # a hundredth of the object, in faces
REACH = 10 * STEP  # how far a face merged in its place is looked for
FACING = -0.2  # least dot product of the normals


class Profile:
    """A strip of faces seen in section: vertex n at (n, height(n)); face n
    runs from vertex n - 1 to vertex n, numbered n. `merged` = (first, last)
    faces dissolved into one, which keeps the number `first`."""

    def __init__(self, count, merged=None):
        self.count, self.merged = count, merged
        self.vertices = [(float(n), 3.0 - 3.0 * math.sin(math.pi * n / count)) for n in range(count + 1)]

    def faces(self):
        """(number, a, b) of each face, a and b its two ends."""
        out, n = [], 1
        while n <= self.count:
            if self.merged and n == self.merged[0]:
                out.append((n, self.vertices[n - 1], self.vertices[self.merged[1]]))
                n = self.merged[1] + 1
                continue
            out.append((n, self.vertices[n - 1], self.vertices[n]))
            n += 1
        return out

    @staticmethod
    def normal(a, b):
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dy)
        return (dy / length, -dx / length)

    def nearest(self, point):
        """(place, number, distance, normal) of the nearest place of the strip."""
        best = None
        for number, a, b in self.faces():
            dx, dy = b[0] - a[0], b[1] - a[1]
            t = max(0.0, min(1.0, ((point[0] - a[0]) * dx + (point[1] - a[1]) * dy) / (dx * dx + dy * dy)))
            place = (a[0] + t * dx, a[1] + t * dy)
            d = gap(place, point)
            if best is None or d < best[2]:
                best = (place, number, d, self.normal(a, b))
        return best

    def face_of(self, point):
        return self.nearest(point)[1]


def dissolve_case():
    """Points of a curve on a strip of 10 faces, faces 4 to 7 dissolved."""
    before, after = Profile(10), Profile(10, (4, 7))
    points = []
    for k in range(20):
        x = 0.25 + 0.5 * k
        n = min(int(x), 9)
        a, b = before.vertices[n], before.vertices[n + 1]
        points.append(lerp(a, b, x - n))
    result = []
    numbers = {number for number, _, _ in after.faces()}
    normals = {number: before.normal(a, b) for number, a, b in before.faces()}
    for point in points:
        f = before.face_of(point)
        place, number, d, normal = after.nearest(point)
        if f in numbers:
            verdict = "kept"
        elif d <= CLIP:
            verdict = "near"
        else:
            facing = normal[0] * normals[f][0] + normal[1] * normals[f][1]
            verdict = "merged" if d <= REACH and facing >= FACING else "deleted"
        result.append({"point": point, "face": f, "place": place, "distance": d, "verdict": verdict,
                       "dot": normal[0] * normals[f][0] + normal[1] * normals[f][1]})
    return before, after, result


def figure_dissolve(words):
    """Case 2: a Dissolve seen in section, the points projected again."""
    before, after, result = dissolve_case()
    view = View(1.2, -0.75, 8.8, 1.7, 72)
    body = [view.title(words["dissolve"]),
            f'<clipPath id="dissolve"><rect x="{view.left}" y="{view.top}" width="{view.scale * (view.x1 - view.x0):.1f}" '
            f'height="{view.scale * (view.y1 - view.y0):.1f}"/></clipPath>', '<g clip-path="url(#dissolve)">']

    def strip(profile, style):
        return f'<polyline points="{" ".join(view.p(v) for v in profile.vertices)}" fill="none" {style}/>'

    body.append(strip(before, 'stroke="currentColor" stroke-opacity=".4" stroke-dasharray="4 3"'))
    pts = [after.faces()[0][1]] + [b for _, _, b in after.faces()]
    body.append(f'<polyline points="{" ".join(view.p(v) for v in pts)}" fill="none" style="stroke:var(--b)" stroke-width="3"/>')
    for v in before.vertices:
        body.append(view.mark(v, "ring", 2.5))
    for number, a, b in before.faces():
        if number in range(4, 8):
            middle = lerp(a, b, 0.5)
            body.append(view.label(middle, str(number), 0, -10, "middle", 11))
    a, b = after.vertices[3], after.vertices[7]
    body.append(view.label(lerp(a, b, 0.5), words["merged_face"], 0, 22, "middle", 12))
    for r in result:
        if r["distance"] > 1e-3:
            p0, p1 = view.xy(r["point"]), view.xy(r["place"])
            body.append(f'<path d="M{p0[0]:.1f},{p0[1]:.1f}L{p1[0]:.1f},{p1[1]:.1f}" style="stroke:var(--c)" stroke-width="1.5"/>')
            body.append(view.mark(r["place"], "new", 3.5))
        body.append(view.mark(r["point"], "dot-gone" if r["verdict"] == "merged" else "dot-kept", 3.5))
    body.append("</g>")
    rows, y = legend([("dot-kept", words["number_kept"]), ("dot-gone", words["number_lost"]), ("new", words["projected"])],
                     26, view.height + 4, view.width)
    return svg(view.width, y, body + rows, words["alt_dissolve"]), result


FIGURES = {
    "open": lambda words: figure_overview(open_case, words)[0],
    "dissolve": lambda words: figure_dissolve(words)[0],
    "detect": lambda words: figure_detect(open_case, words)[0],
    "rim": lambda words: figure_rim(open_case, words)[0],
    "casteljau": lambda words: figure_casteljau(open_case, words)[0],
    "closed": lambda words: figure_overview(closed_case, words)[0],
}


def facts():
    """The numbers the captions give."""
    words = WORDS["en"]
    for name, case in (("open", open_case), ("closed", closed_case)):
        result = cut(*case())
        print(name, "line points:", len(result["line"]), "gone:", len(result["dead"]))
        for c in result["crossings"]:
            print("  crossing segment", c["segment"], "t =", round(c["t"], 3), "pair", c["pair"],
                  "rim to curve:", f'{gap(c["rim"], c["on_curve"]):.2e}', "used" if c["used"] else "ignored")
        origin = result["origin"]
        print("  controls gone:", sorted(origin[n] for n in result["gone"]), "segments cut:", sorted(result["cuts"]),
              "pieces:", [[f"P{origin[n]}" if origin[n] is not None else "new" for n in p] for p in result["pieces"]])
    crossing = figure_rim(open_case, words)[1]
    print("rim figure: chord", f'{gap(crossing["kept"], crossing["lost"]):.3f}', "faces long; after", HALVINGS,
          "halvings the gap is", f'{gap(crossing["kept"], crossing["lost"]) / 2 ** HALVINGS:.1e}', "; 2^24 =", 2 ** HALVINGS)
    t, segment, _ = figure_casteljau(open_case, words)[1]
    left = (segment[0], *casteljau(segment, t)[0:1], casteljau(segment, t)[3], casteljau(segment, t)[5])
    worst = max(gap(bezier(segment, t * u), bezier(left, u)) for u in (k / 50 for k in range(51)))
    print("casteljau: t =", round(t, 3), "left half off the old segment by at most", f"{worst:.1e}")
    _, _, result = dissolve_case()
    moved = [r for r in result if r["verdict"] == "merged"]
    print("dissolve: points moved", sum(r["distance"] > 1e-3 for r in result), "of which number kept",
          sum(r["distance"] > 1e-3 and r["verdict"] == "kept" for r in result))
    print("dissolve: points", len(result), "verdicts", {v: sum(r["verdict"] == v for r in result) for v in ("kept", "near", "merged", "deleted")},
          "largest move", f'{max(r["distance"] for r in moved):.3f}', "faces; reach", REACH,
          "; least dot", f'{min(r["dot"] for r in moved):.3f}',
          f'({math.degrees(math.acos(min(r["dot"] for r in moved))):.0f} degrees)', "; faces lost", sorted({r["face"] for r in moved}))
    print("facing threshold: a dot of -0.2 is", round(math.degrees(math.acos(-0.2)), 1), "degrees")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="put the figures in the two pages")
    args = parser.parse_args()
    facts()
    if not args.write:
        return
    for lang, page in PAGES.items():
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
