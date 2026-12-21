"""The icons of the Loops tool, drawn as triangles: those of its button in
the toolbar, written as Blender's icon files (`icons/*.dat`), and those of
the column of its modes, drawn on the GPU (`column.py`). Nothing here needs
Blender.

An icon is made of shapes on a square of 32 by 32, y down as in SVG: lines
of some width, polygons, dots and ellipses. White is the loop, orange what
the tool does to it, red what it takes away. The buttons of the toolbar are
drawn on the logo of openclare, a tilted ring cut into quads (`orbit`).
"""

import math
from pathlib import Path

WHITE = (0.90, 0.90, 0.90, 1.0)
BRIGHT = (1.0, 1.0, 1.0, 1.0)
ORANGE = (1.0, 0.60, 0.20, 1.0)
LIGHT_ORANGE = (1.0, 0.70, 0.28, 1.0)
RED = (1.0, 0.42, 0.30, 1.0)
GREY = (0.60, 0.60, 0.60, 1.0)

# The files of the icons of the toolbar, next to this module.
FOLDER = Path(__file__).resolve().parent.parent / "icons"


def bezier(a, b, c, d, steps=16):
    """The points of the cubic Bezier curve a, b, c, d."""
    points = []
    for step in range(steps + 1):
        t = step / steps
        s = 1.0 - t
        points.append(tuple(s * s * s * p + 3 * s * s * t * q + 3 * s * t * t * r + t * t * t * u
                            for p, q, r, u in zip(a, b, c, d)))
    return points


def ellipse(centre, rx, ry, steps=32):
    return [(centre[0] + rx * math.cos(2 * math.pi * k / steps), centre[1] + ry * math.sin(2 * math.pi * k / steps))
            for k in range(steps)]


def line(points, width, colour, closed=False):
    return ("line", list(points), width, colour, closed)


def dashed(a, b, width, colour, on, off):
    """A straight line from a to b, in dashes of `on` with gaps of `off`."""
    length = math.dist(a, b)
    shapes, along = [], 0.0
    while along < length:
        end = min(along + on, length)
        shapes.append(line([tuple(p + (q - p) * along / length for p, q in zip(a, b)),
                            tuple(p + (q - p) * end / length for p, q in zip(a, b))], width, colour))
        along = end + off
    return shapes


def polygon(points, colour):
    """A convex polygon, filled."""
    return ("polygon", list(points), colour)


def dot(centre, radius, colour):
    return polygon(ellipse(centre, radius, radius, 20), colour)


def square(centre, side, colour):
    x, y, h = centre[0], centre[1], side / 2
    return polygon([(x - h, y - h), (x + h, y - h), (x + h, y + h), (x - h, y + h)], colour)


def orbit(colour, quads=10, gap=0.16, steps=6):
    """The ring of the logo of openclare on the square of 32: two ellipses
    tilted the same, the inner one shifted so that the band swells on the
    left, cut into quads; each quad is drawn as convex pieces."""
    def at(cx, cy, rx, ry, t):
        c, s = math.cos(math.radians(-10)), math.sin(math.radians(-10))
        x, y = rx * math.cos(t), ry * math.sin(t)
        return cx + x * c - y * s, cy + x * s + y * c
    shapes = []
    for i in range(quads):
        a = 2 * math.pi * i / quads + gap / 2
        b = 2 * math.pi * (i + 1) / quads - gap / 2
        ts = [a + (b - a) * k / steps for k in range(steps + 1)]
        for t0, t1 in zip(ts, ts[1:]):
            shapes.append(polygon([at(16, 16, 15, 13.5, t0), at(16, 16, 15, 13.5, t1),
                                   at(17.6, 17, 11.4, 9.8, t1), at(17.6, 17, 11.4, 9.8, t0)], colour))
    return shapes


def loops_icon():
    """The button of the toolbar: the ring of quads of the logo round a loop
    drawn across it."""
    return orbit(BRIGHT) + [line(bezier((8, 20), (12, 9), (19, 24), (25, 13)), 2.4, LIGHT_ORANGE)]


def poles_icon():
    """The button of the Poles tool: the ring of the logo round a pole, five
    edges meeting at one vertex."""
    centre = (17.4, 17)
    spokes = [line([centre, (centre[0] + 6.5 * math.cos(math.radians(90 + 72 * k)),
                             centre[1] - 6.5 * math.sin(math.radians(90 + 72 * k)))], 1.8, WHITE) for k in range(5)]
    return orbit(BRIGHT) + spokes + [dot(centre, 2.6, ORANGE)]


def draw_icon():
    return [line(bezier((3, 26), (9, 14), (14, 28), (21, 17)), 2.2, WHITE),
            polygon([(21, 17), (27, 6), (30, 8), (24, 19)], ORANGE),
            polygon([(21, 17), (24, 19), (20, 21)], WHITE)]


def ring_icon():
    return ([line([(9, 3), (9, 29)], 2.0, GREY), line([(23, 3), (23, 29)], 2.0, GREY),
             line(ellipse((16, 16), 7, 3), 2.6, ORANGE, closed=True)]
            + dashed((3, 22), (29, 10), 2.0, WHITE, 3.0, 2.5))


def delete_icon():
    return [line(ellipse((14, 13), 11, 6), 2.2, WHITE, closed=True),
            line([(20, 20), (28, 28)], 2.6, RED), line([(28, 20), (20, 28)], 2.6, RED)]


def edit_icon():
    return [line(bezier((3, 26), (9, 10), (23, 10), (29, 26)), 2.2, BRIGHT),
            line([(6, 13), (26, 13)], 1.6, ORANGE),
            dot((6, 13), 2.5, ORANGE), dot((26, 13), 2.5, ORANGE),
            square((16, 13), 6, BRIGHT)]


def slide_icon():
    return [line(bezier((3, 16), (10, 10), (22, 22), (29, 16)), 2.2, WHITE),
            line([(16, 3), (16, 10)], 2.0, ORANGE), line([(13, 6), (16, 3), (19, 6)], 2.0, ORANGE),
            line([(16, 22), (16, 29)], 2.0, ORANGE), line([(13, 26), (16, 29), (19, 26)], 2.0, ORANGE)]


def pull_icon():
    """A curve pulled up onto a hard edge, in grey, by the brush, in orange."""
    return [line([(2, 8), (30, 8)], 2.6, GREY),
            line(bezier((3, 27), (9, 27), (11, 9.5), (16, 9.5)) + bezier((16, 9.5), (21, 9.5), (23, 27), (29, 27))[1:],
                 2.2, WHITE),
            line(ellipse((16, 15), 8.0, 8.0, 28), 1.6, ORANGE, closed=True),
            line([(16, 24), (16, 17)], 2.0, ORANGE), line([(13, 20), (16, 17), (19, 20)], 2.0, ORANGE)]


def add_icon():
    return [line(bezier((3, 26), (9, 12), (19, 12), (25, 26)), 2.2, WHITE),
            dot((14, 15.5), 3.5, BRIGHT),
            line([(25, 3), (25, 11)], 2.6, ORANGE), line([(21, 7), (29, 7)], 2.6, ORANGE)]


def remove_icon():
    return [line(bezier((3, 26), (9, 12), (19, 12), (25, 26)), 2.2, WHITE),
            line(ellipse((14, 15.5), 3.2, 3.2, 20), 1.6, BRIGHT, closed=True),
            line([(21, 7), (29, 7)], 2.6, RED)]


def dissolve_icon():
    """The line goes on through a point that is no more: a hollow ring."""
    return [line(bezier((3, 26), (9, 12), (19, 12), (25, 26)), 2.2, WHITE),
            line(ellipse((14, 15.5), 3.2, 3.2, 20), 1.6, GREY, closed=True),
            line([(21, 7), (29, 7)], 2.6, ORANGE)]


def simplify_icon():
    zigzag = [(3, 9), (7, 5), (11, 10), (15, 5), (19, 10), (23, 5), (27, 9)]
    return [line(zigzag, 1.6, GREY), dot((7, 5), 1.5, GREY), dot((15, 5), 1.5, GREY), dot((23, 5), 1.5, GREY),
            line([(16, 13), (16, 18)], 2.0, ORANGE), line([(13, 16), (16, 19), (19, 16)], 2.0, ORANGE),
            line(bezier((3, 27), (10, 20), (22, 20), (29, 27)), 2.2, WHITE),
            dot((3.5, 26.5), 2.0, ORANGE), dot((28.5, 26.5), 2.0, ORANGE)]


def pin_icon():
    """Two loops held where they meet: an X and a T, the pins in orange."""
    return [line(bezier((3, 10), (12, 6), (20, 14), (29, 10)), 2.2, WHITE),
            line(bezier((9, 3), (13, 12), (5, 20), (10, 29)), 2.2, WHITE),
            line([(24, 12), (24, 27)], 2.2, WHITE),
            dot((9.5, 8.5), 3.6, ORANGE), dot((24, 12), 3.6, ORANGE),
            dot((9.5, 8.5), 1.4, BRIGHT), dot((24, 12), 1.4, BRIGHT)]


def extrude_icon():
    """A loop going on from its end to a new point, dashed."""
    return [line(bezier((3, 26), (6, 16), (12, 14), (16, 16)), 2.2, WHITE),
            dot((16, 16), 3.0, BRIGHT)] + dashed((16, 16), (27, 7), 2.0, ORANGE, 3.0, 2.0) + [
            dot((27, 7), 3.0, ORANGE)]


def split_icon():
    """A loop cut in two where a point was, the two ends drawn apart."""
    return [line(bezier((3, 22), (7, 12), (12, 11), (14, 14)), 2.2, WHITE),
            line(bezier((18, 18), (20, 21), (25, 20), (29, 10)), 2.2, WHITE),
            dot((14, 14), 3.0, ORANGE), dot((18, 18), 3.0, ORANGE),
            line([(10, 27), (22, 5)], 1.6, RED)]


def select_icon():
    """Select: the arrow of the mouse on a loop, the point it chose lit."""
    return [line(bezier((3, 24), (8, 14), (16, 14), (21, 22)), 2.2, WHITE),
            dot((11, 17.5), 3.4, ORANGE), dot((11, 17.5), 1.4, BRIGHT),
            polygon([(17, 4), (17, 22), (21, 18)], BRIGHT), polygon([(17, 4), (21, 18), (28, 17)], BRIGHT)]


ICONS = {
    "openclare.loops": select_icon,
    "loops": loops_icon,
    "poles": poles_icon,
    "openclare.loop_draw": draw_icon,
    "openclare.loop_ring": ring_icon,
    "openclare.loop_delete": delete_icon,
    "openclare.loop_edit": edit_icon,
    "openclare.loop_slide": slide_icon,
    "openclare.loop_pull": pull_icon,
    "openclare.loop_add": add_icon,
    "openclare.loop_remove": remove_icon,
    "openclare.loop_dissolve": dissolve_icon,
    "openclare.loop_simplify": simplify_icon,
    "openclare.loop_pin": pin_icon,
    "openclare.loop_split": split_icon,
    "openclare.loop_extrude": extrude_icon,
}


def line_triangles(points, width, closed):
    """A line of `width` as triangles: a quad along each segment, a fan at
    each joint so that the bends have no gap."""
    if closed:
        points = points + points[:1]
    half = width / 2
    triangles = []
    for a, b in zip(points, points[1:]):
        length = math.dist(a, b)
        if length == 0.0:
            continue
        nx, ny = -(b[1] - a[1]) / length * half, (b[0] - a[0]) / length * half
        corners = [(a[0] + nx, a[1] + ny), (b[0] + nx, b[1] + ny), (b[0] - nx, b[1] - ny), (a[0] - nx, a[1] - ny)]
        triangles += [(corners[0], corners[1], corners[2]), (corners[0], corners[2], corners[3])]
    joints = points if not closed else points[:-1]
    for joint in joints:
        triangles += fan(ellipse(joint, half, half, 8))
    return triangles


def fan(points):
    return [(points[0], b, c) for b, c in zip(points[1:], points[2:])]


def triangles(name):
    """The icon `name` as triangles: (corners, colour) with the corners on
    the square of 1 by 1, y up."""
    found = []
    for shape in ICONS[name]():
        if shape[0] == "line":
            _, points, width, colour, closed = shape
            made = line_triangles(points, width, closed)
        else:
            _, points, colour = shape
            made = fan(points)
        found += [(tuple((x / 32.0, 1.0 - y / 32.0) for x, y in triangle), colour) for triangle in made]
    return found


def dat(name):
    """The icon `name` as Blender reads the icons of its tools: "VCO", a
    version, the size and the offset, then a byte for each coordinate of the
    corners, then four for the colour of each corner."""
    found = triangles(name)
    coordinates = bytearray()
    colours = bytearray()
    for corners, colour in found:
        for x, y in corners:
            coordinates += bytes((round(min(max(x, 0.0), 1.0) * 255), round(min(max(y, 0.0), 1.0) * 255)))
            colours += bytes(round(channel * 255) for channel in colour)
    return b"VCO\x00\xff\xff\x00\x00" + bytes(coordinates) + bytes(colours)


def icon_path(name):
    """The path Blender is given for the icon `name` of the toolbar: that of
    its file, without the extension .dat."""
    return str(FOLDER / name)


def write():
    """The files of the icons of the toolbar written again, from the shapes
    above: python3 blender/openclare/glyphs.py."""
    FOLDER.mkdir(exist_ok=True)
    for name in ("loops", "poles"):
        (FOLDER / f"{name}.dat").write_bytes(dat(name))


if __name__ == "__main__":
    write()
