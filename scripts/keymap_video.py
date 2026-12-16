#!/usr/bin/env python3
"""The keys of the Loops tool on one vertical card, for a 9:16 video, and
the title insert: the logo and its tagline.

    python3 scripts/keymap_video.py

Writes too assets/insert-logo-vertical.svg: 1080x1920, transparent, the logo
in mint across the frame and "to clare: rebuild your topology" under it.

Writes assets/keymap-loops-vertical.svg: 1080x1920, transparent outside its
panels, which are dark and opaque enough to read over any footage. The groups
follow the column of the tool: Select, the loops, the points, the pins. Every
text is turned into paths by fontTools (Archivo for the titles, IBM Plex Sans
and Plex Mono for the rows, all under the SIL Open Font License), so the file
needs no font; rerunning needs them installed. Keep KEYS in step with the
keymap of the Select mode (blender/openclare/mesh_overlay/keyboard.py) and docs/MESH_OVERLAY.md.
"""

import subprocess
from pathlib import Path

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

from logo_orbit import ring, name_path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets/keymap-loops-vertical.svg"
INSERT = ROOT / "assets/insert-logo-vertical.svg"
W, H, MARGIN = 1080, 1920, 48

# The dark colours of the site's style guide.
NIGHT, SURFACE, INK, FOG, RULE, MINT, ORANGE = "#0B1220", "#121B2D", "#EAF2F5", "#9AA8B8", "#22304A", "#2DD4C4", "#FF7A45"

# A row: the gesture, then what it does. In the gesture, "+" joins keys held
# together, "/" separates two gestures, and a word in lower case is a mouse
# gesture (click, drag), drawn without a key cap.
KEYS = (
    ("Select", (
        ("click", "a point; on its line, the loop"),
        ("Shift + click", "add to the selection"),
        ("drag", "lasso, from nothing"),
        ("A / Alt + A", "all / none"),
        ("L / Ctrl + L", "linked"),
    )),
    ("Loops", (
        ("G / R / S", "move, turn, scale on the mesh"),
        ("V", "handle type"),
        ("F", "join two ends, close"),
        ("Alt + C", "open, close"),
        ("Ctrl + E", "mark Sharp, Seam"),
    )),
    ("Points", (
        ("Ctrl + click", "new point, or extrude"),
        ("E", "extrude"),
        ("Alt + click", "on a loop: a new point"),
        ("X", "delete: cut the loop"),
        ("Ctrl + X", "dissolve: keep the line"),
    )),
    ("Pins", (
        ("P", "pin, by a lasso"),
        ("Alt + click", "on a crossing: pin it"),
        ("Alt + P", "unpin"),
        ("Y", "split at a point"),
    )),
)
FOOTER = (("Shift + Space", "modes"), ("Esc", "cancel"))


class Font:
    def __init__(self, pattern):
        file = subprocess.run(["fc-match", "-f", "%{file}", pattern], check=True, capture_output=True, text=True).stdout
        self.font = TTFont(file)
        self.glyphs, self.cmap = self.font.getGlyphSet(), self.font.getBestCmap()
        self.em = self.font["head"].unitsPerEm

    def width(self, text, size):
        return sum(self.glyphs[self.cmap[ord(c)]].width for c in text) * size / self.em

    def cap(self, size):
        """The height of a capital, to centre a line in a box."""
        pen = BoundsPen(self.glyphs)
        self.glyphs[self.cmap[ord("H")]].draw(pen)
        return pen.bounds[3] * size / self.em

    def path(self, text, x, y, size, fill):
        """The text as one path, starting at x, its baseline at y."""
        pen = SVGPathPen(self.glyphs, ntos=lambda v: f"{v:.1f}")
        scale = size / self.em
        for c in text:
            glyph = self.glyphs[self.cmap[ord(c)]]
            glyph.draw(TransformPen(pen, (scale, 0, 0, -scale, x, y)))
            x += glyph.width * scale
        return f'<path fill="{fill}" d="{pen.getCommands()}"/>'


TITLE, SANS, MONO = Font("Archivo:bold"), Font("IBM Plex Sans:medium"), Font("IBM Plex Mono:semibold")
KEY_SIZE, TEXT_SIZE, GROUP_SIZE = 31, 36, 40
CAP_H, CAP_PAD, CAP_GAP = 50, 14, 9
ROW, GROUP_HEAD, GROUP_GAP, PAD = 62, 64, 16, 14
KEY_COL = 380


def gesture(text, x, y):
    """Key caps and mouse words from x, centred on y; returns the SVG."""
    out = []
    for i, part in enumerate(text.split(" / ")):
        if i:
            out.append(SANS.path("/", x, y + SANS.cap(TEXT_SIZE) / 2, TEXT_SIZE, FOG))
            x += SANS.width("/", TEXT_SIZE) + CAP_GAP
        for j, key in enumerate(part.split(" + ")):
            if j:
                out.append(SANS.path("+", x, y + SANS.cap(TEXT_SIZE) / 2, TEXT_SIZE, FOG))
                x += SANS.width("+", TEXT_SIZE) + CAP_GAP
            if key.islower():
                out.append(SANS.path(key, x, y + SANS.cap(TEXT_SIZE) / 2, TEXT_SIZE, MINT))
                x += SANS.width(key, TEXT_SIZE) + CAP_GAP
            else:
                w = max(MONO.width(key, KEY_SIZE) + 2 * CAP_PAD, CAP_H)
                out.append(f'<rect x="{x:.1f}" y="{y - CAP_H / 2:.1f}" width="{w:.1f}" height="{CAP_H}" '
                           f'fill="{NIGHT}" stroke="{MINT}" stroke-width="3"/>')
                out.append(MONO.path(key, x + (w - MONO.width(key, KEY_SIZE)) / 2, y + MONO.cap(KEY_SIZE) / 2,
                                     KEY_SIZE, INK))
                x += w + CAP_GAP
    return "".join(out), x


def main():
    body = []
    # The logo, in mint, at the top.
    scale = 0.7
    logo = ring((300, 118, 288, 108, -6), (318, 126, 262, 86, -6), 22, 0.05) + name_path(322, 150, 90, "openclare")
    body.append(f'<g transform="translate({W / 2 - 300 * scale:.1f} 14) scale({scale})"><path fill="{MINT}" d="{logo}"/></g>')
    y = 14 + 236 * scale
    title = "Loops · keys"
    body.append(TITLE.path(title, (W - TITLE.width(title, 46)) / 2, y + 34, 46, INK))
    y += 64

    for name, rows in KEYS:
        height = GROUP_HEAD + ROW * len(rows) + PAD
        body.append(f'<rect x="{MARGIN}" y="{y}" width="{W - 2 * MARGIN}" height="{height}" fill="{SURFACE}" '
                    f'fill-opacity="0.94" stroke="{RULE}" stroke-width="2"/>')
        body.append(f'<rect x="{MARGIN}" y="{y}" width="10" height="{height}" fill="{MINT}"/>')
        body.append(TITLE.path(name.upper(), MARGIN + 36, y + 48, GROUP_SIZE, MINT))
        row_y = y + GROUP_HEAD + ROW / 2
        for keys, words in rows:
            caps, end = gesture(keys, MARGIN + 36, row_y)
            assert end <= MARGIN + 36 + KEY_COL, f"{keys!r} is wider than the column of the keys"
            body.append(caps)
            text_x = MARGIN + 36 + KEY_COL + 12
            assert text_x + SANS.width(words, TEXT_SIZE) <= W - MARGIN - 20, f"{words!r} is too long"
            body.append(SANS.path(words, text_x, row_y + SANS.cap(TEXT_SIZE) / 2, TEXT_SIZE, INK))
            row_y += ROW
        y += height + GROUP_GAP

    # The footer, one line, centred.
    parts, x = [], 0
    for keys, words in FOOTER:
        caps, x = gesture(keys, x, 0)
        parts.append(caps)
        parts.append(SANS.path(words, x + 4, SANS.cap(TEXT_SIZE) / 2, TEXT_SIZE, FOG))
        x += 4 + SANS.width(words, TEXT_SIZE) + 48
    width = x - 48
    body.append(f'<g transform="translate({(W - width) / 2:.1f} {y + 36:.1f})">{"".join(parts)}</g>')
    assert y + 36 + CAP_H / 2 <= H - 10, f"the card is {y + 36 + CAP_H / 2:.0f} pixels high"

    OUT.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
                   + "".join(body) + "</svg>\n", encoding="utf-8")
    print(f"{OUT.relative_to(ROOT)}: content down to y = {y + 36 + CAP_H / 2:.0f} of {H}")



def insert():
    """The logo across the frame, centred, its tagline under it."""
    scale = (W - 2 * 90) / 588
    logo = ring((300, 118, 288, 108, -6), (318, 126, 262, 86, -6), 22, 0.05) + name_path(322, 150, 90, "openclare")
    top = H / 2 - 236 * scale / 2 - 60
    body = [f'<g transform="translate({W / 2 - 300 * scale:.1f} {top - 6 * scale:.1f}) scale({scale:.4f})">'
            f'<path fill="{MINT}" d="{logo}"/></g>']
    size, y = 58, top + 236 * scale + 70
    lead, rest = "to clare: ", "rebuild your topology"
    x = (W - TITLE.width(lead + rest, size)) / 2
    body.append(TITLE.path(lead, x, y, size, MINT))
    body.append(TITLE.path(rest, x + TITLE.width(lead, size), y, size, INK))
    assert TITLE.width(lead + rest, size) <= W - 2 * MARGIN
    INSERT.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
                      + "".join(body) + "</svg>\n", encoding="utf-8")
    print(f"{INSERT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
    insert()
