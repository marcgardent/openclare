"""The figures of docs/CURVES_CUT.md and docs/CURVES_CUT.fr.md: a curve
drawn on a flat grid of faces, some faces removed, and the curve cut as the
page says. Every number of the figures and of their captions is computed
here: run with --write to put the figures in the two pages, between their
`<!-- figure:NAME -->` and `<!-- /figure:NAME -->` markers.

The surface is flat, so the curve is its own line on it: a point is on the
surface if it lies in a face left."""

import argparse
import math
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
PAGES = {"en": ROOT / "docs" / "CURVES_CUT.md", "fr": ROOT / "docs" / "CURVES_CUT.fr.md"}
UNIT = 40  # pixels per face
MARGIN = 20
SAMPLES = 64  # samples per segment, to find where the line changes side
HALVINGS = 24  # halvings to find the rim between two samples


def bezier(segment, t):
    p0, p1, p2, p3 = segment
    s = 1.0 - t
    return tuple(s * s * s * a + 3 * s * s * t * b + 3 * s * t * t * c + t * t * t * d
                 for a, b, c, d in zip(p0, p1, p2, p3))


def lerp(p, q, t):
    return tuple(a + t * (b - a) for a, b in zip(p, q))


def segments(curve, closed):
    """The segments of `curve`, a list of (point, left handle, right handle):
    each the four points of a cubic."""
    count = len(curve)
    return [(curve[n][0], curve[n][2], curve[(n + 1) % count][1], curve[(n + 1) % count][0])
            for n in range(count if closed else count - 1)]


def split(curve, closed, index, t):
    """The curve with a control point put in segment `index` at `t`, the
    shape kept (de Casteljau)."""
    n = (index + 1) % len(curve)
    start, end = curve[index], curve[n]
    a, b, c = lerp(start[0], start[2], t), lerp(start[2], end[1], t), lerp(end[1], end[0], t)
    d, e = lerp(a, b, t), lerp(b, c, t)
    middle = lerp(d, e, t)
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

    def on(self, point):
        x, y = point
        if not (0 <= x <= self.width and 0 <= y <= self.height):
            return False
        cells = {(min(int(math.floor(x + dx)), self.width - 1), min(int(math.floor(y + dy)), self.height - 1))
                 for dx in (-1e-9, 1e-9) for dy in (-1e-9, 1e-9)}
        return any(cell not in self.removed for cell in cells)


def cut(sheet, curve, closed):
    """The page's four steps. Returns the curve with its new points, which
    points went, which segments went, the pieces (lists of indices), and the
    parameters of the cuts (segment of the original curve, t)."""
    gone_before = {n for n, control in enumerate(curve) if not sheet.on(control[0])}
    # Step 2: where the line leaves the surface, or comes back to it.
    crossings = []
    for index, segment in enumerate(segments(curve, closed)):
        for k in range(SAMPLES):
            low, high = k / SAMPLES, (k + 1) / SAMPLES
            inside = sheet.on(bezier(segment, low))
            if inside == sheet.on(bezier(segment, high)):
                continue
            for _ in range(HALVINGS):
                middle = 0.5 * (low + high)
                if sheet.on(bezier(segment, middle)) == inside:
                    low = middle
                else:
                    high = middle
            crossings.append((index, low if inside else high))
    out, origin = list(curve), list(range(len(curve)))
    for index in sorted({index for index, _ in crossings}, reverse=True):
        upper = 1.0
        for t in sorted((t for i, t in crossings if i == index), reverse=True):
            out = split(out, closed, index, t / upper)
            origin.insert(index + 1, None)
            upper = t
    gone = {n for n in range(len(out)) if origin[n] is not None and origin[n] in gone_before}
    # Step 3: a segment between two points left that runs over the hole.
    cuts = {n for n, segment in enumerate(segments(out, closed))
            if n not in gone and (n + 1) % len(out) not in gone
            and any(not sheet.on(bezier(segment, t)) for t in (0.25, 0.5, 0.75))}
    return out, origin, gone, cuts, runs(len(out), closed, gone, cuts), sorted(crossings)


def runs(count, closed, gone, cuts):
    """Step 4: the pieces left, each an open curve; a piece under two
    points goes. A closed curve opens at its first point gone, or after its
    first segment cut."""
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


def px(point, dx=0.0):
    return f"{MARGIN + dx + UNIT * point[0]:.1f},{MARGIN + 24 + UNIT * point[1]:.1f}"


def path(curve, closed, indices=None):
    indices = list(range(len(curve))) if indices is None else indices
    d = f"M{px(curve[indices[0]][0], 0)}"
    pairs = list(zip(indices, indices[1:])) + ([(indices[-1], indices[0])] if closed else [])
    for a, b in pairs:
        d += f"C{px(curve[a][2])} {px(curve[b][1])} {px(curve[b][0])}"
    return d


def grid(sheet, removed_style):
    out = []
    for x in range(sheet.width):
        for y in range(sheet.height):
            corner = px((x, y))
            if (x, y) in sheet.removed:
                out.append(f'<rect x="{corner.split(",")[0]}" y="{corner.split(",")[1]}" width="{UNIT}" height="{UNIT}" {removed_style}/>')
            else:
                out.append(f'<rect x="{corner.split(",")[0]}" y="{corner.split(",")[1]}" width="{UNIT}" height="{UNIT}" '
                           f'style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>')
    return out


def point_mark(point, kind):
    x, y = (float(v) for v in px(point).split(","))
    if kind == "kept":
        return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="currentColor"/>'
    if kind == "new":
        return f'<rect x="{x - 5.5:.1f}" y="{y - 5.5:.1f}" width="11" height="11" style="fill:var(--c)" transform="rotate(45 {x:.1f} {y:.1f})"/>'
    return (f'<path d="M{x - 5:.1f},{y - 5:.1f}L{x + 5:.1f},{y + 5:.1f}M{x - 5:.1f},{y + 5:.1f}L{x + 5:.1f},{y - 5:.1f}" '
            f'style="stroke:var(--a)" stroke-width="2.5"/>')


def label(point, text, dx=-8, dy=-12):
    x, y = (float(v) for v in px(point).split(","))
    return f'<text x="{x + dx:.1f}" y="{y + dy:.1f}" font-size="13" text-anchor="end">{text}</text>'


def panel(sheet, curve, closed, words, result):
    """Two drawings of one sheet, one above the other: before, and after."""
    out, origin, gone, cuts, pieces, _ = result
    height = UNIT * sheet.height + 24
    before, after = [], []
    before.append(f'<text x="{MARGIN}" y="{MARGIN + 14}" style="font-weight:700">{words["before"]}</text>')
    before += grid(sheet, 'style="fill:var(--a)" fill-opacity=".22" stroke="currentColor" stroke-opacity=".35"')
    before.append(f'<path d="{path(curve, closed)}" fill="none" stroke="currentColor" stroke-width="2.5"/>')
    for n, control in enumerate(curve):
        before.append(point_mark(control[0], "kept"))
        before.append(label(control[0], f"P{n}"))
    after.append(f'<text x="{MARGIN}" y="{MARGIN + 14}" style="font-weight:700">{words["after"]}</text>')
    after += grid(sheet, 'fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"')
    after.append(f'<path d="{path(out, closed)}" fill="none" style="stroke:var(--a)" stroke-width="2" stroke-dasharray="5 4" opacity=".7"/>')
    for piece in pieces:
        after.append(f'<path d="{path(out, False, piece)}" fill="none" style="stroke:var(--b)" stroke-width="3.5"/>')
    for n, control in enumerate(out):
        kind = "gone" if n in gone else ("new" if origin[n] is None else "kept")
        after.append(point_mark(control[0], kind))
        if origin[n] is not None:
            after.append(label(control[0], f"P{origin[n]}"))
    shift = height + 16
    body = before + [f'<g transform="translate(0 {shift})">'] + after + ["</g>"]
    width = 2 * MARGIN + UNIT * sheet.width
    return width, 2 * height + 16 + MARGIN, body


def legend(words, y):
    items = [("kept", words["kept"]), ("new", words["new"]), ("gone", words["gone"])]
    out, x = [], MARGIN
    for kind, text in items:
        mark = point_mark(((x - MARGIN) / UNIT, (y - MARGIN - 24) / UNIT), kind)
        out.append(mark)
        out.append(f'<text x="{x + 12}" y="{y + 4.5}" font-size="13">{text}</text>')
        x += 30 + 8 * len(text)
    x, y = MARGIN - 6, y + 22
    out.append(f'<path d="M{x},{y}h20" style="stroke:var(--b)" stroke-width="3.5"/>')
    out.append(f'<text x="{x + 26}" y="{y + 4.5}" font-size="13">{words["piece"]}</text>')
    return out


WORDS = {
    "en": {"before": "before: the faces to remove, shaded", "after": "after: the faces removed, dashed",
           "kept": "point kept", "new": "point put on the rim", "gone": "point gone", "piece": "a piece, a curve of its own",
           "open": "An open curve over two holes", "closed": "A closed curve over one hole"},
    "fr": {"before": "avant : les faces à retirer, en grisé", "after": "après : les faces retirées, en pointillé",
           "kept": "point gardé", "new": "point posé sur le bord", "gone": "point parti", "piece": "un morceau, une courbe à part",
           "open": "Une courbe ouverte au-dessus de deux trous", "closed": "Une courbe fermée au-dessus d'un trou"},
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


def figure(name, case, lang):
    sheet, curve, closed = case()
    words = WORDS[lang]
    result = cut(sheet, curve, closed)
    width, height, body = panel(sheet, curve, closed, words, result)
    body += legend(words, height + 4)
    out, origin, gone, cuts, pieces, crossings = result
    alt = f'{words[name]}: {len(gone)} / {len(pieces)}'
    svg = (f'<svg viewBox="0 0 {width} {height + 42}" font-size="13" role="img" aria-label="{alt}">\n'
           + "\n".join(body) + "\n</svg>")
    return svg, result


def facts(result):
    """The numbers the captions give."""
    out, origin, gone, cuts, pieces, crossings = result
    return {
        "crossings": [(index, round(t, 3)) for index, t in crossings],
        "gone": sorted(origin[n] for n in gone),
        "segments_cut": len(cuts),
        "pieces": [[f"P{origin[n]}" if origin[n] is not None else "new" for n in piece] for piece in pieces],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="put the figures in the two pages")
    args = parser.parse_args()
    print("facing threshold: a dot of -0.2 is an angle of", round(math.degrees(math.acos(-0.2)), 1), "degrees")
    for name, case in (("open", open_case), ("closed", closed_case)):
        svg, result = figure(name, case, "en")
        print(name, facts(result))
    if not args.write:
        return
    for lang, page in PAGES.items():
        text = page.read_text()
        for name, case in (("open", open_case), ("closed", closed_case)):
            svg, _ = figure(name, case, lang)
            text, count = re.subn(rf"(<!-- figure:{name} -->\n)(?:.*?\n)?(<!-- /figure:{name} -->)",
                                  lambda m: m.group(1) + svg + "\n" + m.group(2), text, flags=re.S)
            if count != 1:
                raise SystemExit(f"{page}: no marker for figure {name}")
        page.write_text(text)


if __name__ == "__main__":
    main()
