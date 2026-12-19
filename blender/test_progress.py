"""The diagram of a run of Remesh to Quads drawn over the viewport, without
Blender: what the engine tells taken in, where the run is said to be, and
what is laid out to be drawn, at the four moments of the mockup (the draft
under way, the searches going round, the draws skipped, the run done), at
a fifth where a piece is laid out again, on one piece and on three. Run with python3 blender/test_progress.py (make
test-trace); with an argument, a folder, each moment is written there as an
SVG to look at."""

import copy
import importlib
import pathlib
import sys
import types

package = types.ModuleType("openclare")
package.__path__ = [str(pathlib.Path(__file__).resolve().parent / "openclare")]
sys.modules["openclare"] = package
progress = importlib.import_module("openclare.remesh.progress")


def texts(shapes):
    return ["".join(text for text, _, _ in shape[3]) for shape in shapes if shape[0] == "text"]


def tell(run, lines, now):
    for line in lines:
        if isinstance(line, tuple):
            run.counted(*line)
        else:
            run.told(line, now)


# A pass told by the engine on one piece, as far as the searches.
PREPARE = ["preprocessing", ("tris", 30164), "sizing", "refinement", ("tris", 30212)]
FIELD = ["cross field", "singularities", ("poles", 148)]
LAYOUT = ["layout", ("rects", 1030)]

# Moment a: the draft, the field under way.
run = progress.Progress(0.0, passes=2)
tell(run, PREPARE + ["cross field"], 1.0)
assert run.drafting and [run.state(g) for g in range(5)] == ["done", "run", "wait", "wait", "wait"]
cells, first, total = run.cells()
assert (first, total) == (1, 1) and cells[0] == "wait" and cells[1:] == ["off"] * 20
shapes = progress.diagram(run, 3.0)
said = texts(shapes)
assert "Pass 1 / 2  draft" in said and "30,212tris" not in said, said
assert "30.2k" in said and "tris" in said and "poles" not in said, said
assert "1 search: loops left open" in said and "0:03" in said, said
moments = {"a": shapes}

# The draft ends: its quantization is one search, untold.
tell(run, FIELD + LAYOUT + ["quantization", "meshing", ("lengths", 2697), "relaxation", ("quads", 2980)], 20.0)
assert run.state(progress.QUANTIZE) == "done" and run.cells()[0][0] == "done"

# Moment b: the second pass closes the loops, 13 searches done, 4 at once.
run.next_pass(30.0)
assert not run.drafting and run.count("tris") is None and run.state(0) == "wait"
tell(run, PREPARE + FIELD + LAYOUT + ["quantization", "quantization 1/21", ("searches", 1),
                                      ("searches at once", 4), "quantization 6/21", ("searches", 5),
                                      "quantization 10/21", ("searches", 9)], 40.0)
# Where moment c goes from: the ways searched, no spiral left.
ways_searched = copy.deepcopy(run)
tell(run, ["quantization 10/21", ("searches", 13)], 41.0)
cells, first, total = run.cells()
assert (first, total) == (14, 21), (first, total)
assert cells == ["done"] * 13 + ["run"] * 4 + ["wait"] * 4, cells
shapes = progress.diagram(run, 58.0)
said = texts(shapes)
assert "14/21  searches" in said and "Pass 2 / 2  closing the loops" in said, said
assert "1,030" in said and "148" in said and "8 ways" in said and "12 draws" in said, said
assert "0:58" in said, said
moments["b"] = shapes

# Moment c: no spiral left after the ways, the draws skipped, meshing.
run = ways_searched
tell(run, ["meshing", ("lengths", 2697)], 63.0)
cells, _, _ = run.cells()
assert cells == ["done"] * 9 + ["skip"] * 12, cells
shapes = progress.diagram(run, 64.0)
said = texts(shapes)
assert "✓ 9/21  searches" in said and "skipped" in said and "12 draws" not in said, said
assert "2,697" in said and "lengths" in said, said
moments["c"] = shapes

# Moment d: done.
tell(run, ["relaxation", "fitting", ("quads", 3024)], 64.5)
run.finish(65.0)
assert [run.state(g) for g in range(5)] == ["done"] * 5
shapes = progress.diagram(run, 65.0)
said = texts(shapes)
assert "✓ 2 / 2  passes" in said and "3,024" in said and "quads" in said, said
moments["d"] = shapes
print("ONE PIECE OK")

# A layout made again (a retry): what came after it waits again, its counts
# kept until told again, its time added up; a quantization that starts
# again tells its searches from the first.
again = progress.Progress(0.0)
tell(again, PREPARE + FIELD + LAYOUT + ["quantization", "quantization 1/21", ("searches", 1)], 1.0)
tell(again, ["layout"], 3.0)
assert again.state(progress.QUANTIZE) == "wait" and again.count("searches") == 1
assert again.count("poles") == 148 and again.count("rects") == 1030 and again.state(2) == "run"
assert again.seconds(progress.QUANTIZE, 4.0) == 2.0 and again.seconds(2, 4.0) == 1.0
tell(again, ["quantization"], 5.0)
assert again.count("searches") is None and again.seconds(progress.QUANTIZE, 6.0) == 3.0
print("RETRY OK")

# A piece laid out again from its analysis, as monkey2.blend with Symmetry X
# was: a first try quantized, then tries whose map let go of a line, the
# work mesh changed every third. The row of the tries shows, the diagram
# grows by it, and the loop is live while a try is laid out.
tries = progress.Progress(0.0, passes=2)
tries.next_pass(0.5)
assert progress.height(tries) == progress.HEIGHT
FULL = PREPARE + FIELD + LAYOUT + ["quantization", "quantization 1/21", ("searches", 9), "meshing", "relaxation",
                                   "fitting", ("quads", 18022)]
tell(tries, FULL, 1.0)
assert tries.tried() is None and not tries.retrying()
again = ["analysis", "preprocessing", "sizing", "cross field", "singularities", "layout"]
WAYS = ["with no singularities cancelled across its lines", "with its curves let go round acute corners",
        "with its curves let go round acute corners and no singularities cancelled across its lines"]
OTHER = "on another work mesh, of 1.15 times the triangles: lines were let go, or quads turned over"
tell(tries, ["again: " + WAYS[0]] + again[:3], 2.0)
assert tries.retrying() and progress.height(tries) == progress.HEIGHT + progress.TRIES_H
assert tries.state(0) == "run" and tries.state(progress.QUANTIZE) == "wait"
tell(tries, again[3:] + ["again: " + WAYS[1]] + again + ["again: " + WAYS[2]] + again + ["again: " + OTHER] + again[:2],
     3.0)
piece = tries.tried()
assert [one.mesh for one in piece.tries] == ["×1"] * 4 + ["×1.15"], [one.mesh for one in piece.tries]
assert [one.quantized for one in piece.tries] == [True] + [False] * 4
shapes = progress.diagram(tries, 4.0)
said = texts(shapes)
assert "5  tries" in said and "×1" in said and "×1.15" in said, said
assert any(text.startswith("Try 5  on another work mesh") for text in said), said
assert shapes[0][4] == progress.HEIGHT + progress.TRIES_H
moments["e"] = shapes
# The tries that gave up before quantizing leave the counts of the first,
# the one a run like this keeps.
tell(tries, again[2:], 4.5)
tries.finish(5.0)
said = texts(progress.diagram(tries, 5.0))
assert "✓ 5  tries" in said and any(text.startswith("1 of 5 quantized") for text in said), said
assert "✓ 9/21  searches" in said and "18.0k" in said, said
# A pass starts with no try.
tries.next_pass(7.0)
assert tries.tried() is None and progress.height(tries) == progress.HEIGHT
print("TRIES OK")

# What the first of three pieces tells, laid out again, until it is done.
PIECE_ONE_AGAIN = [f"piece 1 of 3: {stage}" for stage in ("preprocessing", "sizing", "cross field", "singularities",
                                                          "layout", "quantization", "meshing", "relaxation",
                                                          "fitting", "done")]

# Three pieces: a gauge is done once every piece is past it, the counts
# are summed, the searches shown are those of a piece searching.
pieces = progress.Progress(0.0)
tell(pieces, ["piece 1 of 3: preprocessing", ("piece 1 of 3: tris", 1000), "piece 2 of 3: preprocessing",
              ("piece 2 of 3: tris", 200), "piece 1 of 3: cross field"], 1.0)
assert pieces.piece_count == 3 and pieces.count("tris") == 1200
assert pieces.state(0) == "run" and pieces.state(1) == "run"
tell(pieces, ["piece 3 of 3: preprocessing", "piece 2 of 3: cross field", "piece 3 of 3: cross field"], 2.0)
assert pieces.state(0) == "done" and pieces.state(1) == "run"
tell(pieces, ["piece 1 of 3: layout", "piece 1 of 3: quantization", "piece 1 of 3: quantization 1/21",
              ("piece 1 of 3: searches", 1), ("piece 1 of 3: searches at once", 8)], 3.0)
cells, first, total = pieces.cells()
assert (first, total) == (2, 21) and cells[:10] == ["done"] + ["run"] * 8 + ["wait"], cells
assert "Remesh to Quads · 3 pieces" in texts(progress.diagram(pieces, 4.0))
# The two small pieces meshed and done while the first is still searching:
# Mesh is no longer under way, and says how many pieces are done.
for piece in ("piece 2 of 3", "piece 3 of 3"):
    tell(pieces, [f"{piece}: layout", f"{piece}: quantization", f"{piece}: meshing", f"{piece}: relaxation",
                  f"{piece}: fitting"], 4.0)
assert pieces.state(4) == "run"
tell(pieces, ["piece 2 of 3: done", "piece 3 of 3: done"], 5.0)
assert pieces.state(4) == "wait" and pieces.state(3) == "run" and pieces.pieces_done() == 2, {k: p.at for k, p in pieces.pieces.items()}
assert any(text.startswith("Mesh  2 / 3") for text in texts(progress.diagram(pieces, 5.0))), texts(progress.diagram(pieces, 5.0))
# Laid out again from its analysis, the first piece is back at Prepare, the
# others still done.
tell(pieces, ["piece 1 of 3: again: on another work mesh", "piece 1 of 3: analysis"], 6.0)
assert pieces.state(0) == "run" and pieces.state(4) == "wait"
tell(pieces, PIECE_ONE_AGAIN, 7.0)
assert pieces.state(4) == "done" and pieces.pieces_done() == 3 and pieces.ended[4] == 7.0, pieces.state(4)
print("PIECES OK")

# A layout too small to close loops on: a single search told, no ways.
small = progress.Progress(0.0)
tell(small, PREPARE + FIELD + LAYOUT + ["quantization", "quantization 1/13"], 1.0)
assert small.groups(13) == [1, 0, 12] and small.cells()[2] == 13
print("SMALL OK")


def svg(shapes):
    """The shapes as an SVG, as `watching.paint` draws them."""
    out = []
    for shape in shapes:
        kind = shape[0]

        def colour(c):
            return f"rgba({int(c[0] * 255)},{int(c[1] * 255)},{int(c[2] * 255)},{c[3]:.2f})"
        if kind == "rect":
            _, x, y, w, h, c = shape
            out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{colour(c)}"/>')
        elif kind == "frame":
            _, x, y, w, h, c = shape
            out.append(f'<rect x="{x + .5}" y="{y + .5}" width="{w - 1}" height="{h - 1}" fill="none" '
                       f'stroke="{colour(c)}"/>')
        elif kind == "lines":
            points = " ".join(f"{x},{y}" for x, y in shape[1])
            out.append(f'<polyline points="{points}" fill="none" stroke="{colour(shape[2])}" stroke-width="1.2"/>')
        elif kind == "curve":
            _, p0, p1, p2, p3, c, dashed = shape
            dash = ' stroke-dasharray="3 3"' if dashed else ""
            out.append(f'<path d="M{p0[0]},{p0[1]} C{p1[0]},{p1[1]} {p2[0]},{p2[1]} {p3[0]},{p3[1]}" fill="none" '
                       f'stroke="{colour(c)}" stroke-width="1.2"{dash}/>')
        elif kind == "head":
            import math
            _, x, y, angle, c = shape
            dx, dy = math.cos(angle), math.sin(angle)
            bx, by = x - 6.5 * dx, y - 6.5 * dy
            out.append(f'<polygon points="{x},{y} {bx - 3 * dy},{by + 3 * dx} {bx + 3 * dy},{by - 3 * dx}" '
                       f'fill="{colour(c)}"/>')
        elif kind == "text":
            _, x, y, runs, anchor = shape
            spans = "".join(f'<tspan font-size="{size}" fill="{colour(c)}">{text.replace("&", "&amp;")}</tspan>'
                            for text, size, c in runs)
            out.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" xml:space="preserve" '
                       f'font-family="DejaVu Sans, sans-serif">{spans}</text>')
    height = shapes[0][4]
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{progress.WIDTH * 2}" height="{height * 2}" '
            f'viewBox="0 0 {progress.WIDTH} {height}" style="background:#3d3d3d">{"".join(out)}</svg>')


if len(sys.argv) > 1:
    folder = pathlib.Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    for name, shapes in moments.items():
        (folder / f"progress-{name}.svg").write_text(svg(shapes))
    print("WRITTEN", folder)
