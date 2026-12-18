#!/usr/bin/env python3
"""The banners of the website's articles, as SVG drawn from code.

    python3 scripts/article_banners.py

Writes site/assets/articles/<article>.svg, 1200 x 360. The pictures are drawn
in the site's colours through its CSS variables (--ink, --teal, --hot, ...),
so site/build.py puts them inline in the pages: they follow the light and
the dark theme. They are decorative, hidden from screen readers.
"""

import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "site/assets/articles"
W, H = 1200, 360


def svg(body):
    grid = "".join(f'<path d="M{x} 0V{H}"/>' for x in range(0, W + 1, 40))
    grid += "".join(f'<path d="M0 {y}H{W}"/>' for y in range(0, H + 1, 40))
    return (
        f'<svg class="banner" viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" aria-hidden="true" focusable="false" '
        f'preserveAspectRatio="xMidYMid slice">'
        f'<g style="stroke: var(--grid); stroke-width: 1">{grid}</g>{body}</svg>\n'
    )


def style(stroke="--ink", width=2.5, fill="none", opacity=None):
    parts = [f"stroke: var({stroke})" if stroke else "stroke: none", f"stroke-width: {width}",
             f"fill: var({fill})" if fill != "none" else "fill: none", "stroke-linecap: round", "stroke-linejoin: round"]
    if opacity is not None:
        parts.append(f"fill-opacity: {opacity}")
    return "; ".join(parts)


def warped_grid(x0, y0, cols, rows, size, warp, stroke="--ink", width=2, accent=None):
    """A patch of quads, gently bent: the motif of the site's logo."""
    def point(i, j):
        x = x0 + i * size + warp * math.sin(j * 0.7 + i * 0.3)
        y = y0 + j * size + warp * math.sin(i * 0.6 - j * 0.2)
        return x, y

    paths = []
    for j in range(rows + 1):
        paths.append("M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in (point(i, j) for i in range(cols + 1))))
    for i in range(cols + 1):
        paths.append("M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in (point(i, j) for j in range(rows + 1))))
    out = ""
    if accent:
        i, j = accent
        corners = [point(i, j), point(i + 1, j), point(i + 1, j + 1), point(i, j + 1)]
        out += f'<path style="{style(None, 0, "--hot")}" d="M' + "L".join(f"{x:.1f} {y:.1f}" for x, y in corners) + 'Z"/>'
    out += f'<path style="{style(stroke, width)}" d="{" ".join(paths)}"/>'
    return out


def theory():
    """Loops that close: along one tube, a spiral (left) becomes closed rings (right)."""
    cx0, cx1, cy, ry, rx = 150, 1050, 180, 105, 24
    split = 610
    body = f'<path style="{style("--ink", 3)}" d="M{cx0} {cy - ry}H{cx1}M{cx0} {cy + ry}H{cx1}"/>'
    # The spiral, three turns on the left half: the front solid, the back faint.
    turns, x0, x1 = 3, cx0 + 20, split - 40
    front, back = [], []
    for k in range(361):
        t = k / 360 * turns * 2 * math.pi
        x = x0 + (x1 - x0) * k / 360 + rx * math.sin(t)
        y = cy - ry * math.cos(t)
        (front if math.cos(t) * 0 + math.sin(t) >= 0 else back).append((k, x, y))

    def runs(points):
        segments, last = [], None
        for k, x, y in points:
            if last is None or k != last + 1:
                segments.append([])
            segments[-1].append((x, y))
            last = k
        return " ".join("M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in s) for s in segments if len(s) > 1)

    body += f'<path style="{style("--hot", 3)}; stroke-dasharray: 2 10; opacity: 0.85" d="{runs(back)}"/>'
    body += f'<path style="{style("--hot", 6)}" d="{runs(front)}"/>'
    # Closed rings on the right half.
    for x in range(split + 50, cx1 - 30, 85):
        body += f'<ellipse cx="{x}" cy="{cy}" rx="{rx}" ry="{ry}" style="{style("--teal", 5)}"/>'
    body += f'<path style="{style("--ink", 3)}" d="M{split - 22} {cy}H{split + 8}M{split - 4} {cy - 12}L{split + 8} {cy}L{split - 4} {cy + 12}"/>'
    body += f'<ellipse cx="{cx0}" cy="{cy}" rx="{rx}" ry="{ry}" style="{style("--ink", 3)}"/>'
    body += f'<ellipse cx="{cx1}" cy="{cy}" rx="{rx}" ry="{ry}" style="{style("--ink", 3, "--surface")}"/>'
    return svg(body)


def results():
    """The bench: bars of marks beside a patch of quads."""
    body = ""
    base, x = 300, 120
    groups = [(82, 41, 33), (86, 45, 52), (90, 44, 60)]
    for group in groups:
        for value, colour in zip(group, ("--teal", "--other", "--rule")):
            h = value * 2.3
            body += f'<rect x="{x}" y="{base - h:.0f}" width="38" height="{h:.0f}" style="{style("--ink", 2, colour)}"/>'
            x += 46
        x += 46
    body += f'<path style="{style("--ink", 3)}" d="M100 {base}H{x - 30}"/>'
    body += f'<path style="{style("--hot", 3)}; stroke-dasharray: 8 8" d="M100 {base - 200}H{x - 30}"/>'
    body += warped_grid(720, 70, 9, 5, 44, 7, accent=(5, 2))
    return svg(body)


def research():
    """The papers and their proofs: a page of text beside a tree of steps that ends in a check."""
    body = f'<rect x="150" y="40" width="260" height="290" style="{style("--ink", 3, "--surface")}"/>'
    body += f'<path style="{style("--ink", 3)}" d="M180 80H360"/>'
    lines = " ".join(f"M180 {y}H{380 if (y // 22) % 4 else 320}" for y in range(120, 300, 22))
    body += f'<path style="{style("--slate", 3)}" d="{lines}"/>'
    body += f'<rect x="180" y="210" width="90" height="56" style="{style("--teal", 2.5)}"/>'
    nodes = [(560, 90), (560, 270), (720, 60), (720, 180), (720, 300), (880, 120), (880, 240), (1040, 180)]
    edges = [(0, 2), (0, 3), (1, 3), (1, 4), (2, 5), (3, 5), (3, 6), (4, 6), (5, 7), (6, 7)]
    body += f'<path style="{style("--ink", 3)}" d="' + " ".join(f"M{nodes[a][0]} {nodes[a][1]}L{nodes[b][0]} {nodes[b][1]}" for a, b in edges) + '"/>'
    for k, (x, y) in enumerate(nodes[:-1]):
        body += f'<circle cx="{x}" cy="{y}" r="14" style="{style("--ink", 3, "--surface")}"/>'
    x, y = nodes[-1]
    body += f'<circle cx="{x}" cy="{y}" r="34" style="{style("--teal", 4, "--surface")}"/>'
    body += f'<path style="{style("--teal", 7)}" d="M{x - 15} {y}L{x - 4} {y + 12}L{x + 17} {y - 13}"/>'
    return svg(body)


def retopology():
    """The tools: a shelf of tiles, one of them the quad patch."""
    body = ""
    for row in range(2):
        for col in range(6):
            x, y = 130 + col * 160, 50 + row * 150
            ours = (row, col) == (0, 2)
            body += f'<rect x="{x}" y="{y}" width="120" height="120" rx="10" style="{style("--teal" if ours else "--ink", 4 if ours else 2.5, "--surface")}"/>'
            kind = (row * 6 + col) % 4
            if ours:
                body += warped_grid(x + 20, y + 20, 4, 4, 20, 2.5, accent=(2, 1))
            elif kind == 0:
                body += f'<path style="{style("--slate", 3)}" d="M{x+20} {y+100}L{x+60} {y+20}L{x+100} {y+100}ZM{x+40} {y+60}H{x+80}"/>'
            elif kind == 1:
                body += f'<path style="{style("--slate", 3)}" d="M{x+20} {y+90}C{x+40} {y+20} {x+80} {y+20} {x+100} {y+60}"/>'
                body += f'<circle cx="{x+100}" cy="{y+60}" r="6" style="{style("--hot", 2, "--hot")}"/>'
            elif kind == 2:
                body += f'<circle cx="{x+60}" cy="{y+60}" r="36" style="{style("--slate", 3)}"/><path style="{style("--slate", 3)}" d="M{x+24} {y+60}H{x+96}M{x+60} {y+24}V{y+96}"/>'
            else:
                body += f'<path style="{style("--slate", 3)}" d="M{x+25} {y+30}H{x+95}M{x+25} {y+60}H{x+95}M{x+25} {y+90}H{x+70}"/>'
    return svg(body)


def gear(cx, cy, r, teeth, colour):
    points = []
    for k in range(teeth * 4):
        a = 2 * math.pi * k / (teeth * 4)
        radius = r + (12 if k % 4 in (1, 2) else 0)
        points.append((cx + radius * math.cos(a), cy + radius * math.sin(a)))
    d = "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in points) + "Z"
    return f'<path style="{style(colour, 3.5, "--surface")}" d="{d}"/><circle cx="{cx}" cy="{cy}" r="{r * 0.35:.0f}" style="{style(colour, 3.5)}"/>'


def engines():
    """The engines: triangles in, a solver turning, quads out."""
    body = ""
    tris = []
    for j in range(4):
        for i in range(5):
            x, y = 110 + i * 46 + (j % 2) * 23, 90 + j * 46
            tris.append(f"M{x} {y}L{x + 46} {y}L{x + 23} {y + 46}Z")
    body += f'<path style="{style("--slate", 2.5)}" d="{" ".join(tris)}"/>'
    body += f'<path style="{style("--ink", 3)}" d="M400 180H470M452 166L470 180L452 194"/>'
    body += gear(590, 160, 70, 10, "--teal") + gear(705, 245, 46, 8, "--ink")
    body += f'<path style="{style("--ink", 3)}" d="M790 180H860M842 166L860 180L842 194"/>'
    body += warped_grid(890, 90, 5, 4, 46, 3)
    return svg(body)


def platforms():
    """Where the tools are sold: one package sent to several stores."""
    body = ""
    cx, cy = 600, 180
    stores = [(220, 80), (220, 280), (390, 40), (810, 40), (980, 80), (980, 280), (810, 320), (390, 320)]
    body += f'<path style="{style("--rule", 3)}; stroke-dasharray: 10 8" d="' + " ".join(f"M{cx} {cy}L{x} {y}" for x, y in stores) + '"/>'
    for k, (x, y) in enumerate(stores):
        colour = "--teal" if k in (0, 4) else "--ink"
        body += f'<rect x="{x - 34}" y="{y - 26}" width="68" height="52" rx="6" style="{style(colour, 3, "--surface")}"/>'
        body += f'<path style="{style(colour, 3)}" d="M{x - 34} {y - 8}H{x + 34}M{x - 14} {y + 26}V{y + 6}H{x + 14}V{y + 26}"/>'
    # The package: an isometric box with the quad motif on its face.
    s = 70
    top = f"M{cx} {cy - s}L{cx + s} {cy - s / 2}L{cx} {cy}L{cx - s} {cy - s / 2}Z"
    left = f"M{cx - s} {cy - s / 2}L{cx} {cy}L{cx} {cy + s}L{cx - s} {cy + s / 2}Z"
    right = f"M{cx + s} {cy - s / 2}L{cx} {cy}L{cx} {cy + s}L{cx + s} {cy + s / 2}Z"
    body += f'<path style="{style("--ink", 3.5, "--surface")}" d="{left}"/><path style="{style("--ink", 3.5, "--tint")}" d="{right}"/>'
    body += f'<path style="{style("--ink", 3.5, "--hot", 0.85)}" d="{top}"/>'
    body += f'<path style="{style("--ink", 2.5)}" d="M{cx + s / 2} {cy - s / 4}V{cy + s * 0.75}M{cx} {cy + s / 2}L{cx + s} {cy}"/>'
    return svg(body)


def glossary():
    """The words: a patch of quads with a pole, a loop and a quad pointed at, each with its entry."""
    x0, y0, size = 100, 30, 60
    body = warped_grid(x0, y0, 10, 5, size, 6, accent=(7, 3))
    # An edge loop along a row, and a pole where five edges meet.
    loop = " ".join(f"{'M' if i == 0 else 'L'}{x0 + i * size + 6 * math.sin(2 * 0.7 + i * 0.3):.1f} "
                    f"{y0 + 2 * size + 6 * math.sin(i * 0.6 - 0.4):.1f}" for i in range(11))
    body += f'<path style="{style("--teal", 6)}" d="{loop}"/>'
    pole = (x0 + 3 * size + 6 * math.sin(4 * 0.7 + 3 * 0.3), y0 + 4 * size + 6 * math.sin(3 * 0.6 - 4 * 0.2))
    body += f'<circle cx="{pole[0]:.1f}" cy="{pole[1]:.1f}" r="11" style="{style("--ink", 3, "--hot")}"/>'
    # The entries, each a card with a word and a line of text, tied to what it names.
    quad = (x0 + 7.5 * size, y0 + 3.5 * size)
    cards = [(80, "--teal", (x0 + 10 * size + 6 * math.sin(2 * 0.7 + 10 * 0.3), y0 + 2 * size + 6 * math.sin(10 * 0.6 - 0.4))),
             (170, "--hot", quad), (260, "--ink", pole)]
    for y, colour, (tx, ty) in cards:
        body += f'<path style="{style("--rule", 2.5)}; stroke-dasharray: 6 6" d="M{tx:.1f} {ty:.1f}L850 {y + 28}"/>'
        body += f'<rect x="850" y="{y}" width="240" height="56" style="{style(colour, 3, "--surface")}"/>'
        body += f'<path style="{style(colour, 5)}" d="M870 {y + 20}H950"/>'
        body += f'<path style="{style("--slate", 3)}" d="M870 {y + 38}H1060"/>'
    return svg(body)


def blender_mesh(x, y, height):
    """The Blender logo remeshed in quads (site/assets/brand/blender_mesh.svg,
    from scripts/blender_mesh_logo.py), in its own colours."""
    source = (ROOT / "site/assets/brand/blender_mesh.svg").read_text(encoding="utf-8")
    box = re.search(r'viewBox="([^"]*)"', source).group(1)
    inner = source[source.index(">") + 1:source.rindex("</svg>")]
    _, _, w, h = map(float, box.split())
    return f'<svg x="{x}" y="{y}" width="{height * w / h:.1f}" height="{height}" viewBox="{box}">{inner}</svg>'


def blender():
    """Built into Blender: the logo in quads, then one shape remeshed by a voxel grid and by a field."""
    body = blender_mesh(50, 30, 300)
    body += f'<path style="{style("--ink", 3)}" d="M452 180H512M494 166L512 180L494 194"/>'
    # The blob on a grid along the axes, its cells kept as stair steps.
    cx, cy, r = 680, 180, 110
    inside = lambda x, y: ((x - cx) / r) ** 2 + ((y - cy) / (r * 0.8)) ** 2 < 1
    cells = [f"M{x} {y}h40v40h-40Z" for x in range(560, 800, 40) for y in range(60, 300, 40) if inside(x + 20, y + 20)]
    body += f'<path style="{style("--slate", 2.5, "--surface")}" d="{" ".join(cells)}"/>'
    body += f'<ellipse cx="{cx}" cy="{cy}" rx="{r}" ry="{r * 0.8:.0f}" style="{style("--hot", 3)}; stroke-dasharray: 8 7"/>'
    # The same outline, quads aligned with it: rings and spokes.
    cx = 1000
    rings = " ".join(f'M{cx + r * k:.1f} {cy}' + "".join(f'L{cx + r * k * math.cos(a):.1f} {cy + r * 0.8 * k * math.sin(a):.1f}'
                     for a in (2 * math.pi * t / 48 for t in range(1, 49))) for k in (0.35, 0.6, 0.82, 1.0))
    spokes = " ".join(f'M{cx + r * 0.35 * math.cos(a):.1f} {cy + r * 0.28 * math.sin(a):.1f}L{cx + r * math.cos(a):.1f} {cy + r * 0.8 * math.sin(a):.1f}'
                      for a in (2 * math.pi * t / 16 for t in range(16)))
    body += f'<path style="{style("--teal", 3)}" d="{rings} {spokes}"/>'
    body += f'<ellipse cx="{cx}" cy="{cy}" rx="{r * 0.35:.0f}" ry="{r * 0.28:.0f}" style="{style("--ink", 3, "--hot", 0.85)}"/>'
    return svg(body)


def pipeline():
    """The pipeline in Blender: the logo, then dense triangles, quads, and the quads with a seam and the detail baked on them."""
    body = blender_mesh(24, 74, 212)
    tris = []
    for j in range(7):
        for i in range(8):
            x, y = 330 + i * 24 + (j % 2) * 12, 96 + j * 24
            tris.append(f"M{x} {y}L{x + 24} {y}L{x + 12} {y + 24}Z")
    body += f'<path style="{style("--slate", 1.5)}" d="{" ".join(tris)}"/>'
    for x in (552, 842):
        body += f'<path style="{style("--ink", 3)}" d="M{x} 180H{x + 40}M{x + 22} 166L{x + 40} 180L{x + 22} 194"/>'
    body += warped_grid(616, 100, 5, 4, 40, 3, stroke="--teal")
    body += f'<path style="{style(None, 0, "--hot", 0.35)}" d="M910 116Q960 150 1010 122T1106 128V256Q1060 276 1010 254T910 256Z"/>'
    body += warped_grid(906, 100, 5, 4, 40, 3, stroke="--teal")
    body += f'<path style="{style("--hot", 5)}" d="M1026 100V260"/>'
    return svg(body)


# ---- Mesh Overlay: curves drawn on a mesh, pinned on each other.

def bezier(p0, p1, p2, p3, n=48):
    """The points of a cubic Bezier, for a curve of the drawings."""
    out = []
    for k in range(n + 1):
        t = k / n
        a, b, c, d = (1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3
        out.append((a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0], a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1]))
    return out


def polyline(points):
    return "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in points)


def crossings(a, b):
    """Where two polylines cross."""
    found = []
    for (p, q) in zip(a, a[1:]):
        for (r, t) in zip(b, b[1:]):
            d = (q[0] - p[0]) * (t[1] - r[1]) - (q[1] - p[1]) * (t[0] - r[0])
            if abs(d) < 1e-9:
                continue
            u = ((r[0] - p[0]) * (t[1] - r[1]) - (r[1] - p[1]) * (t[0] - r[0])) / d
            v = ((r[0] - p[0]) * (q[1] - p[1]) - (r[1] - p[1]) * (q[0] - p[0])) / d
            if 0 <= u <= 1 and 0 <= v <= 1:
                found.append((p[0] + u * (q[0] - p[0]), p[1] + u * (q[1] - p[1])))
    return found


def pin(x, y, r=10):
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" style="{style("--ink", 3, "--hot")}"/>'


def control(x, y, r=7):
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" style="{style("--teal", 3, "--surface")}"/>'


def faint_mesh(x0, y0, cols, rows, size, warp):
    """The model under the drawing: a bent patch of quads in the colour of the rules."""
    return warped_grid(x0, y0, cols, rows, size, warp, stroke="--rule", width=2)


def mesh_overlay():
    """The proposal: curves drawn on a mesh, pinned where they cross."""
    body = faint_mesh(60, 20, 18, 5, 62, 8)
    curves = [bezier((80, 250), (330, 40), (620, 360), (1120, 120)),
              bezier((140, 60), (420, 260), (700, 0), (1100, 300)),
              bezier((520, 340), (560, 200), (700, 140), (760, 30))]
    for k, points in enumerate(curves):
        body += f'<path style="{style("--teal" if k < 2 else "--ink", 5)}" d="{polyline(points)}"/>'
    for i in range(len(curves)):
        for j in range(i + 1, len(curves)):
            for x, y in crossings(curves[i], curves[j]):
                body += pin(x, y)
    return svg(body)


def draw_on_mesh():
    """The study: curves that cross close a region, and the region is filled with quads."""
    body = faint_mesh(60, 20, 18, 5, 62, 8)
    body += warped_grid(640, 100, 6, 4, 40, 3, stroke="--teal", width=2, accent=(3, 1))
    edges = [bezier((560, 100), (700, 80), (820, 120), (960, 100)), bezier((560, 260), (700, 280), (820, 240), (960, 260)),
             bezier((640, 30), (630, 140), (650, 220), (640, 330)), bezier((880, 30), (890, 140), (870, 220), (880, 330)),
             bezier((90, 280), (200, 80), (360, 300), (500, 60))]
    for points in edges:
        body += f'<path style="{style("--ink", 5)}" d="{polyline(points)}"/>'
    for x, y in ((640, 100), (880, 100), (640, 260), (880, 260)):
        body += pin(x, y)
    return svg(body)


def surface_bezier():
    """A Bezier on a folded sheet: the curve rolled over the edge, its handles on the surface."""
    top = "M180 70L600 70L760 170L340 170Z"
    side = "M340 170L760 170L760 330L340 330Z"
    body = f'<path style="{style("--ink", 3, "--surface")}" d="{top}"/><path style="{style("--ink", 3, "--tint")}" d="{side}"/>'
    body += f'<path style="{style("--rule", 2)}" d="M285 103.3H705M235 136.7H655M445 70L550 170M330 70L480 170M445 170V330M550 170V330M655 170V330M340 250H760"/>'
    body += f'<path style="{style("--hot", 4)}; stroke-dasharray: 2 10" d="M340 170H760"/>'
    curve = bezier((260, 100), (420, 90), (500, 150), (560, 170), 24) + bezier((560, 170), (590, 200), (620, 260), (700, 300), 24)[1:]
    body += f'<path style="{style("--teal", 6)}" d="{polyline(curve)}"/>'
    for (px, py), (hx, hy) in (((260, 100), (420, 90)), ((700, 300), (620, 260))):
        body += f'<path style="{style("--ink", 2.5)}" d="M{px} {py}L{hx} {hy}"/>'
        body += f'<rect x="{hx - 6}" y="{hy - 6}" width="12" height="12" style="{style("--ink", 2.5, "--surface")}"/>'
        body += control(px, py, 9)
    # The same curve on the sheet unfolded flat, on the right.
    body += f'<path style="{style("--ink", 3)}" d="M800 180H860M842 166L860 180L842 194"/>'
    body += f'<path style="{style("--ink", 3, "--surface")}" d="M900 40H1140V180H900Z"/><path style="{style("--ink", 3, "--tint")}" d="M900 180H1140V320H900Z"/>'
    flat = bezier((930, 80), (1010, 70), (1060, 170), (1110, 290))
    body += f'<path style="{style("--teal", 6)}" d="{polyline(flat)}"/>' + control(930, 80, 9) + control(1110, 290, 9)
    return svg(body)


def pins():
    """Pins: an end held on a curve (T) and a crossing held (X), both kept when a curve is dragged."""
    body = faint_mesh(60, 20, 18, 5, 62, 8)
    ring = bezier((120, 120), (420, 20), (760, 300), (1100, 160))
    body += f'<path style="{style("--teal", 6)}" d="{polyline(ring)}"/>'
    cross = bezier((360, 330), (360, 200), (520, 80), (640, 30))
    body += f'<path style="{style("--ink", 5)}" d="{polyline(cross)}"/>'
    for x, y in crossings(ring, cross):
        body += pin(x, y, 12)
    end = ring[34]
    stem = bezier((860, 340), (850, 290), (end[0] + 20, end[1] + 70), end)
    body += f'<path style="{style("--ink", 5)}" d="{polyline(stem)}"/>' + pin(end[0], end[1], 12)
    body += f'<path style="{style("--hot", 3)}; stroke-dasharray: 8 8" d="M1010 300L1100 230"/>'
    body += f'<path style="{style("--hot", 3)}" d="M1082 228L1100 230L1094 248"/>'
    return svg(body)


def curve_editing():
    """Editing a curve: its control points and handles, one dragged, the quads seen along it."""
    body = faint_mesh(60, 20, 18, 5, 62, 8)
    keys = [(120, 260), (420, 120), (760, 220), (1080, 90)]
    handles = [((60, 300), (200, 210)), ((320, 160), (520, 80)), ((660, 180), (860, 260)), ((1000, 110), (1140, 70))]
    curve = []
    for (a, (_, ha)), (b, (hb, _)) in zip(zip(keys, handles), zip(keys[1:], handles[1:])):
        curve += bezier(a, ha, hb, b, 32)[(1 if curve else 0):]
    # The quads along the curve: a strip of rungs on either side.
    rungs = []
    for k in range(0, len(curve) - 1, 4):
        (x0, y0), (x1, y1) = curve[k], curve[k + 1]
        nx, ny = y0 - y1, x1 - x0
        n = math.hypot(nx, ny) or 1
        nx, ny = 26 * nx / n, 26 * ny / n
        rungs.append(f"M{x0 - nx:.1f} {y0 - ny:.1f}L{x0 + nx:.1f} {y0 + ny:.1f}")
    body += f'<path style="{style("--slate", 2)}" d="{" ".join(rungs)}"/>'
    body += f'<path style="{style("--teal", 6)}" d="{polyline(curve)}"/>'
    for (px, py), ((ax, ay), (bx, by)) in zip(keys, handles):
        body += f'<path style="{style("--ink", 2.5)}" d="M{ax} {ay}L{bx} {by}"/>'
        for hx, hy in ((ax, ay), (bx, by)):
            body += f'<rect x="{hx - 6}" y="{hy - 6}" width="12" height="12" style="{style("--ink", 2.5, "--surface")}"/>'
        body += control(px, py, 10)
    x, y = 772, 232
    body += f'<circle cx="760" cy="220" r="10" style="{style("--ink", 3, "--hot")}"/>'
    body += f'<path style="{style("--ink", 2.5, "--surface")}" d="M{x} {y}L{x} {y + 44}L{x + 11} {y + 33}L{x + 20} {y + 52}L{x + 28} {y + 48}L{x + 19} {y + 30}L{x + 34} {y + 30}Z"/>'
    return svg(body)


def blade():
    """openclare and Blade: the same curves drawn the same way in two programs."""
    body = ""
    for x0, colour in ((90, "--teal"), (690, "--ink")):
        body += f'<rect x="{x0}" y="40" width="420" height="280" rx="12" style="{style(colour, 3.5, "--surface")}"/>'
        body += f'<path style="{style(colour, 3)}" d="M{x0} 76H{x0 + 420}"/>'
        body += "".join(f'<circle cx="{x0 + 22 + 18 * k}" cy="58" r="5" style="{style(colour, 2)}"/>' for k in range(3))
        body += warped_grid(x0 + 30, 96, 9, 5, 40, 4, stroke="--rule", width=1.5)
        curves = [bezier((x0 + 40, 280), (x0 + 140, 100), (x0 + 260, 300), (x0 + 390, 120)),
                  bezier((x0 + 60, 120), (x0 + 180, 200), (x0 + 280, 90), (x0 + 380, 290))]
        for points in curves:
            body += f'<path style="{style("--teal", 4.5)}" d="{polyline(points)}"/>'
        for x, y in crossings(*curves):
            body += pin(x, y, 9)
    body += f'<path style="{style("--hot", 4)}" d="M530 180H670M548 164L530 180L548 196M652 164L670 180L652 196"/>'
    return svg(body)


def overlay_code():
    """Mesh Overlay in the code: a pinned drawing beside the program that keeps it."""
    body = faint_mesh(60, 40, 8, 4, 64, 6)
    curves = [bezier((80, 260), (200, 60), (360, 300), (560, 90)), bezier((100, 100), (260, 220), (400, 40), (580, 250))]
    for points in curves:
        body += f'<path style="{style("--teal", 5)}" d="{polyline(points)}"/>'
    for x, y in crossings(*curves):
        body += pin(x, y)
    body += f'<path style="{style("--ink", 3)}" d="M640 180H700M682 166L700 180L682 194"/>'
    body += f'<rect x="740" y="40" width="380" height="280" rx="10" style="{style("--ink", 3, "--surface")}"/>'
    widths = [220, 300, 160, 260, 120, 280, 200, 240]
    indents = [0, 30, 30, 60, 60, 30, 0, 30]
    lines = " ".join(f"M{770 + i} {80 + 28 * k}H{770 + i + w}" for k, (w, i) in enumerate(zip(widths, indents)))
    body += f'<path style="{style("--slate", 4)}" d="{lines}"/>'
    body += f'<path style="{style("--teal", 4)}" d="M800 136H930M830 220H990"/>'
    body += f'<path style="{style("--hot", 4)}" d="M830 248H900"/>'
    return svg(body)


def sphere_point(lat, lon, cx, cy, r, tilt=0.45):
    """A point of a sphere seen from the front, tilted towards the viewer: (x, y, depth)."""
    x, y, z = math.cos(lat) * math.sin(lon), math.sin(lat), math.cos(lat) * math.cos(lon)
    y, z = y * math.cos(tilt) - z * math.sin(tilt), y * math.sin(tilt) + z * math.cos(tilt)
    return cx + r * x, cy - r * y, z


def visible_path(points, colour, width):
    """The parts of a line on the sphere that face the viewer."""
    out, run = "", []
    for x, y, z in points + [(0, 0, -1)]:
        if z > 0:
            run.append((x, y))
        elif len(run) > 1:
            out += f'<path style="{style(colour, width)}" d="{polyline(run)}"/>'
            run = []
        else:
            run = []
    return out


def mesh_on_sphere():
    """Draw on Mesh: curves drawn on a mesh of quads, held on its faces, pinned where they cross."""
    cx, cy, r = 760, 180, 150
    body = ""
    steps = [i / 64 for i in range(65)]
    for k in range(1, 12):  # the quads of the mesh: parallels and meridians
        lat = -math.pi / 2 + k * math.pi / 12
        body += visible_path([sphere_point(lat, 2 * math.pi * t, cx, cy, r) for t in steps], "--rule", 2)
    for k in range(24):
        lon = k * 2 * math.pi / 24
        body += visible_path([sphere_point(-math.pi / 2 + math.pi * t, lon, cx, cy, r) for t in steps], "--rule", 2)
    # Two curves drawn on the surface, wavy, and the crossing pinned.
    a = [sphere_point(0.35 + 0.18 * math.sin(6 * t), -1.3 + 2.6 * t, cx, cy, r) for t in steps]
    b = [sphere_point(-0.4 + 1.4 * t, 0.15 + 0.25 * math.sin(5 * t), cx, cy, r) for t in steps]
    body += visible_path(a, "--teal", 5) + visible_path(b, "--teal", 5)
    for x, y in crossings([(x, y) for x, y, _ in a], [(x, y) for x, y, _ in b]):
        body += pin(x, y)
    for t in (0.1, 0.9):
        x, y, _ = a[int(t * 64)]
        body += control(x, y)
    x, y, _ = b[4]
    body += control(x, y)
    return svg(body)


def tri(points, colour="--ink", width=3, fill="none"):
    d = "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in points) + "Z"
    return f'<path style="{style(colour, width, fill)}" d="{d}"/>'


def anchor_point():
    """Anchoring a point: a triangle of the mesh, the point inside, joined to the three corners, its weights on them."""
    body = faint_mesh(60, 20, 18, 5, 62, 8)
    a, b, c = (360, 320), (860, 320), (560, 50)
    p = (600, 230)
    body += tri((a, b, c), "--ink", 4, "--surface")
    for v in (a, b, c):
        body += f'<path style="{style("--teal", 2.5)}; stroke-dasharray: 8 8" d="M{p[0]} {p[1]}L{v[0]} {v[1]}"/>'
    for (x, y) in (a, b, c):
        body += control(x, y, 10)
    body += pin(*p, 12)
    return svg(body)


def geodesic():
    """The geodesic: a strip of triangles folded in space (left), unfolded flat (right), where the path is a straight line."""
    body = faint_mesh(60, 20, 18, 5, 62, 8)
    folded = [((120, 280), (300, 80), (330, 300)), ((300, 80), (330, 300), (470, 120)), ((330, 300), (470, 120), (560, 320))]
    for t in folded:
        body += tri(t, "--ink", 3, "--surface")
    body += f'<path style="{style("--teal", 6)}" d="M160 250L315 190L415 215L520 270"/>'
    body += f'<path style="{style("--ink", 3)}" d="M610 190H680M662 176L680 190L662 204"/>'
    flat = [((720, 300), (840, 60), (900, 300)), ((840, 60), (900, 300), (1020, 60)), ((900, 300), (1020, 60), (1100, 300))]
    for t in flat:
        body += tri(t, "--ink", 3, "--surface")
    body += f'<path style="{style("--teal", 6)}" d="M760 250L1070 130"/>'
    return svg(body)


def grease_compare():
    """Grease Pencil and Mesh Overlay: the same two points; a stroke through space (dashed) and a curve on the surface (teal)."""
    top = "M180 90L620 90L760 190L320 190Z"
    side = "M320 190L760 190L760 330L320 330Z"
    body = f'<path style="{style("--ink", 3, "--surface")}" d="{top}"/><path style="{style("--ink", 3, "--tint")}" d="{side}"/>'
    on = bezier((280, 120), (430, 110), (520, 170), (560, 190), 24) + bezier((560, 190), (600, 220), (640, 270), (700, 300), 24)[1:]
    body += f'<path style="{style("--teal", 6)}" d="{polyline(on)}"/>'
    body += f'<path style="{style("--ink", 4)}; stroke-dasharray: 14 10" d="{polyline(bezier((280, 120), (500, 60), (760, 120), (700, 300)))}"/>'
    body += control(280, 120, 10) + control(700, 300, 10)
    body += f'<path style="{style("--ink", 4)}; stroke-dasharray: 14 10" d="M860 150H960"/><path style="{style("--teal", 6)}" d="M860 230H960"/>'
    return svg(body)


def lost_anchors():
    """Lost anchors: faces deleted from a mesh (a hole), the curve drawn across it cut in two."""
    body = faint_mesh(60, 20, 18, 5, 62, 8)
    body += f'<path style="{style("--hot", 4, "--bg")}; stroke-dasharray: 10 8" d="M500 90L760 80L780 280L520 290Z"/>'
    left = bezier((120, 260), (260, 120), (400, 220), (500, 180))
    right = bezier((780, 170), (880, 140), (1000, 260), (1110, 120))
    body += f'<path style="{style("--teal", 6)}" d="{polyline(left)}"/><path style="{style("--teal", 6)}" d="{polyline(right)}"/>'
    body += control(120, 260, 9) + control(1110, 120, 9) + pin(500, 180, 10) + pin(780, 170, 10)
    return svg(body)



def deformed():
    """The mesh deforms: a flat grid with a curve on it, then the same grid pushed up by a sculpt bump; the curve follows."""
    import math
    def flat(u, v, ox):
        return (ox + 400 * u, 300 - 200 * v + 60 * u)
    def bumped(u, v, ox):
        x, y = flat(u, v, ox)
        h = 150 * math.exp(-((u - .5) ** 2 + (v - .5) ** 2) / .06)
        return (x + 40 * (u - .5) * h / 150, y - h)
    body = ""
    for f, ox in ((flat, 80), (bumped, 700)):
        lines = []
        for k in range(7):
            t = k / 6
            lines.append("M" + "L".join("%.1f %.1f" % f(t, i / 24, ox) for i in range(25)))
            lines.append("M" + "L".join("%.1f %.1f" % f(i / 24, t, ox) for i in range(25)))
        body += f'<path style="{style("--slate", 2.5)}" d="{"".join(lines)}"/>'
        curve = [f(.1 + .8 * i / 40, .3 + .4 * (i / 40) ** 1.5, ox) for i in range(41)]
        body += f'<path style="{style("--teal", 6)}" d="{polyline(curve)}"/>'
        body += pin(*f(.5, .3 + .4 * .5 ** 1.5, ox), 11)
    body += f'<path style="{style("--ink", 3)}" d="M545 200H615M597 186L615 200L597 214"/>'
    return svg(body)


def subdivided():
    """The topology changes: a triangle, then the same triangle subdivided in four; the curve and its point stay where they were."""
    body = faint_mesh(60, 20, 18, 5, 62, 8)
    def side(a, b, c, dx):
        a, b, c = [(x + dx, y) for x, y in (a, b, c)]
        return a, b, c
    def mid(p, q):
        return ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
    base = ((40, 320), (500, 320), (270, 40))
    for k, dx in ((0, 60), (1, 620)):
        a, b, c = side(*base, dx)
        body += tri((a, b, c), "--ink", 4, "--surface")
        if k:
            ab, bc, ca = mid(a, b), mid(b, c), mid(c, a)
            body += tri((ab, bc, ca), "--ink", 3)
            for x, y in (ab, bc, ca):
                body += control(x, y, 8)
        curve = bezier((a[0] + 60, 290), (a[0] + 170, 150), (a[0] + 280, 280), (a[0] + 360, 230))
        body += f'<path style="{style("--teal", 6)}" d="{polyline(curve)}"/>'
        body += pin(a[0] + 230, 222, 11)
    body += f'<path style="{style("--ink", 3)}" d="M575 190H645M627 176L645 190L627 204"/>'
    return svg(body)


BANNERS = {"theory": theory, "results": results, "research": research,
           "retopology": retopology, "engines": engines, "platforms": platforms,
           "glossary": glossary, "blender": blender, "pipeline": pipeline,
           # The Mesh Overlay articles: Marc Gardent's reviewed pages on curves.
           "draw-on-mesh": mesh_on_sphere, "anchor": anchor_point, "deform": deformed, "topology": subdivided, "rolled": surface_bezier,
           "geodesics": geodesic, "grease": grease_compare, "lost": lost_anchors, "patches": draw_on_mesh}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, draw in BANNERS.items():
        (OUT / f"{name}.svg").write_text(draw(), encoding="utf-8")
        print(f"site/assets/articles/{name}.svg")


if __name__ == "__main__":
    main()
