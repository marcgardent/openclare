#!/usr/bin/env python3
"""The openclare logo, "quad orbit": a tilted ring cut into quads around the name.

    python3 scripts/logo_orbit.py

Writes site/assets/logo.svg (ring and name) and site/assets/icon.svg (ring and
"oc", the compressed mark), and puts the logo in site/template.html as the
symbol #logo, drawn in currentColor. Writes too the icon of the add-on's panel,
blender/openclare/icons/openclare.png, in mint for Blender's dark theme. Both are one flat colour, teal on light, mint on dark.
The name is set in Archivo ExtraBold (SIL Open Font License) and turned into paths
by fontTools, so neither file needs the font; rerunning needs it installed.
"""

import math
import re
import subprocess
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "site/assets"
TEAL, MINT = "#0A8F8A", "#2DD4C4"


def ellipse(cx, cy, rx, ry, rot, t):
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    x, y = rx * math.cos(t), ry * math.sin(t)
    return cx + x * c - y * s, cy + x * s + y * c


def ring(outer, inner, quads, gap, steps=12):
    """The band between two ellipses, cut into quads; the inner one is shifted, so the band swells on one side."""
    path = []
    for i in range(quads):
        a = 2 * math.pi * i / quads + gap / 2
        b = 2 * math.pi * (i + 1) / quads - gap / 2
        ts = [a + (b - a) * k / steps for k in range(steps + 1)]
        points = [ellipse(*outer, t) for t in ts] + [ellipse(*inner, t) for t in reversed(ts)]
        path.append("M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in points) + "Z")
    return "".join(path)


def name_path(x, y, size, word):
    """The word as one path, centred on x, its baseline at y; Archivo ExtraBold, tracking -2 %."""
    file = subprocess.run(["fc-match", "-f", "%{file}", "Archivo:extrabold"],
                          check=True, capture_output=True, text=True).stdout
    font = TTFont(file)
    glyphs, cmap = font.getGlyphSet(), font.getBestCmap()
    scale = size / font["head"].unitsPerEm
    names = [cmap[ord(ch)] for ch in word]
    track = -0.02 * size
    width = sum(glyphs[n].width * scale for n in names) + track * (len(names) - 1)
    pen = SVGPathPen(glyphs, ntos=lambda v: f"{v:.1f}")
    pos = x - width / 2
    for n in names:
        glyphs[n].draw(TransformPen(pen, (scale, 0, 0, -scale, pos, y)))
        pos += glyphs[n].width * scale + track
    return pen.getCommands()


def standalone(viewbox, path):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{viewbox}"><style>path{{fill:{TEAL}}}'
            f'@media (prefers-color-scheme:dark){{path{{fill:{MINT}}}}}</style><path d="{path}"/></svg>\n')


LOGO_BOX = "6 6 588 230"
ICON_BOX = "0 0 240 240"


def logo_path():
    band = ring((300, 118, 288, 108, -6), (318, 126, 262, 86, -6), 22, 0.05)
    return band + name_path(322, 150, 90, "openclare")


def icon_path():
    band = ring((120, 120, 112, 104, -10), (132, 128, 90, 78, -10), 12, 0.09)
    return band + name_path(130, 162, 124, "oc")


def icon_png(path, size=64, supersample=8):
    """The compressed mark as a PNG, drawn large then shrunk for smooth edges."""
    from PIL import Image, ImageDraw, ImageFont
    big = size * supersample
    k = big / 240
    image = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    pen = ImageDraw.Draw(image)
    colour = tuple(int(MINT[i:i + 2], 16) for i in (1, 3, 5)) + (255,)
    outer, inner = (120, 120, 112, 104, -10), (132, 128, 90, 78, -10)
    quads, gap, steps = 12, 0.09, 12
    for i in range(quads):
        a = 2 * math.pi * i / quads + gap / 2
        b = 2 * math.pi * (i + 1) / quads - gap / 2
        ts = [a + (b - a) * j / steps for j in range(steps + 1)]
        for t0, t1 in zip(ts, ts[1:]):
            corners = [ellipse(*outer, t0), ellipse(*outer, t1), ellipse(*inner, t1), ellipse(*inner, t0)]
            pen.polygon([(x * k, y * k) for x, y in corners], fill=colour)
    file = subprocess.run(["fc-match", "-f", "%{file}", "Archivo:extrabold"],
                          check=True, capture_output=True, text=True).stdout
    pen.text((130 * k, 162 * k), "oc", font=ImageFont.truetype(file, round(124 * k)), fill=colour, anchor="ms")
    image.resize((size, size), Image.LANCZOS).save(path, optimize=True)


def main():
    logo = logo_path()
    (ASSETS / "logo.svg").write_text(standalone(LOGO_BOX, logo), encoding="utf-8")
    (ASSETS / "icon.svg").write_text(standalone(ICON_BOX, icon_path()), encoding="utf-8")
    icon_png(ROOT / "blender/openclare/icons/openclare.png")
    template = ROOT / "site/template.html"
    symbol = f'<symbol id="logo" viewBox="{LOGO_BOX}"><path fill="currentColor" d="{logo}"/></symbol>'
    page, count = re.subn(r'<symbol id="logo"[ >].*?</symbol>', lambda _: symbol, template.read_text(encoding="utf-8"))
    if count != 1:
        raise SystemExit("site/template.html: no single <symbol id=\"logo\"> to replace")
    template.write_text(page, encoding="utf-8")


if __name__ == "__main__":
    main()
