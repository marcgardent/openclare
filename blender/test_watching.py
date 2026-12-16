"""What a run shows of its work while it goes, and a run hurried, in a
Blender without interface, on a mesh it makes.

    scripts/blender-hidden.sh -b --factory-startup --python-exit-code 1 --python blender/test_watching.py

Exits with an error if anything is not as it should be.
"""

import sys
import time
from pathlib import Path

import bpy
import gpu
import numpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.remesh import watching  # noqa: E402

openclare.register()

bpy.ops.mesh.primitive_monkey_add()
original = bpy.context.active_object
modifier = original.modifiers.new("subdivide", "SUBSURF")
modifier.levels = 2
evaluated = original.evaluated_get(bpy.context.evaluated_depsgraph_get())
source = evaluated.to_mesh()
given = openclare.remesh.request.engine_input(source, "organic", {"quads": 800}, copy=True)
evaluated.to_mesh_clear()

# The geometry of the batches, worked out without a GPU.
square = numpy.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]], numpy.float32)
pairs = watching.segments(square, numpy.array([2, 2], numpy.uint32))
assert pairs.tolist() == [[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]], pairs
edges = watching.polygon_edges(square, numpy.array([0, 1, 2, 3], numpy.uint32), numpy.array([4], numpy.uint32))
assert len(edges) == 8 and edges[-1].tolist() == [0, 0, 0], edges
assert watching.patch_colours(numpy.array([0, 7], numpy.float32), 2)[1, :3].tolist() == watching.PATCHES[1].tolist()

# A run in its thread, as when clicked, with a draft first and a view: the
# view is shown every stage, the draft's then those of the run that closes
# the loops, which makes the same mesh as a run shown nothing.
view = watching.View(original.name)
job = openclare.remesh.job.Run(given, draft=True, view=view)
job.thread.start()
job.thread.join()
assert job.error is None and job.made is not None, job.error
shapes = []
while not view.inbox.empty():
    shapes.append(view.inbox.get())
paths = [shape.path for shape in shapes]
# The draft's shapes, then those of the run that closes the loops, which
# begins again with the field.
restart = paths.index("cross-field/crosses/piece-000", paths.index("quantization/best-grid/piece-000"))
# The monkey is three pieces (its head and its eyes), each shown under its
# own name.
layers = [watching.split_path(path)[0] for path in paths]
assert {watching.split_path(path)[1] for path in paths} == {"piece-000", "piece-001", "piece-002"}
for run in (layers[:restart], layers[restart:]):
    for path in ("cross-field/crosses", "singularities/valence-3", "tracing/grown-01", "tracing/grown-12",
                 "layout/cuts", "layout/patches", "quantization/best-grid"):
        assert path in run, (path, sorted(set(run)))
    assert not any(path.endswith("/surface") for path in run), run
closing = layers[restart:]
# While the loops are being closed, the lengths the searches stand at are
# shown too, a few times a second; a draft searches none.
assert "quantization/trying" in closing and "quantization/trying" not in layers[:restart], sorted(set(closing))
print("BEST GRIDS", closing.count("quantization/best-grid"), "TRIED", closing.count("quantization/trying"),
      "SHAPES", len(paths))
quiet = openclare.remesh.job.Run(given)
quiet.thread.start()
quiet.thread.join()
shown, _ = openclare.remesh.result.mesh_of(job.made, given)
unshown, _ = openclare.remesh.result.mesh_of(quiet.made, given)
assert len(shown.polygons) == len(unshown.polygons)
assert all(a.co == b.co for a, b in zip(shown.vertices, unshown.vertices)), "a run shown differs"
print("SHOWN OK")

# What is drawn, stage after stage: the field, the traces played one
# instant after the other, which the rectangles wait for, then the grid.
for shape in shapes:
    view.receive(shape)
now = 100.0
assert view.take_in(now)
assert sorted(view.pieces) == ["piece-000", "piece-001", "piece-002"]
piece = view.pieces["piece-000"]
# All came at once: each stage is drawn its while, in turn.
assert piece.shown_stage(now) == watching.STAGES.index("cross-field")
now += 2 * watching.STAGE_DWELL
assert piece.shown_stage(now) == watching.STAGES.index("tracing") and piece.frame(now) == 1
assert [how for how, _ in watching.plan(piece, now)][0] == "lines"
later = now + watching.TRACING_FRAME * watching.TRACING_STEPS + 0.01
assert piece.frame(later) == watching.TRACING_STEPS and piece.shown_stage(later) == watching.STAGES.index("layout")
assert [how for how, _ in watching.plan(piece, later)][:2] == ["fill", "lines"]
assert not piece.settled(later)
later += watching.STAGE_DWELL
assert piece.shown_stage(later) == watching.STAGES.index("quantization") and piece.settled(later)
drawn = watching.plan(piece, later)
assert drawn[0][0] == "grid" and drawn[0][1].path == "quantization/best-grid/piece-000"
# The grid searched over the best: the last shown.
trying = [shape for shape in shapes if shape.path == "quantization/trying/piece-000"]
if trying:
    assert drawn[1][0] == "trying" and drawn[1][1] is trying[-1], drawn[1]
    drawn = drawn[:1] + drawn[2:]
assert all(how == "points" for how, _ in drawn[1:]) and drawn[1:], drawn
grid = drawn[0][1]
assert grid.kind == openclare.base.engine.SHAPE_POLYGONS and len(grid.counts) > 100
assert grid is [shape for shape in shapes if shape.path == "quantization/best-grid/piece-000"][-1]
print("PLAN OK")

# In a corner of the viewport, the diagram of where the run is: what the run
# told, read on the main thread as the operator reads it, both passes, the
# counts of each stage, the searches of the quantization.
told = openclare.remesh.job.Run(given, draft=True, view=watching.View(original.name))
assert told.view.progress.passes == 2
told.thread.start()
told.thread.join()
assert told.error is None, told.error
diagram = told.view.progress
stages = told.news()
assert stages and not any(" = " in stage for stage in stages), stages
assert not diagram.drafting and diagram.piece_count == 3, (diagram.passing, diagram.piece_count)
diagram.finish(time.monotonic())
for name in ("tris", "poles", "rects", "lengths", "quads"):
    assert diagram.count(name), (name, {key: piece.counts for key, piece in diagram.pieces.items()})
assert diagram.count("quads") == len(openclare.remesh.result.mesh_of(told.made, given)[0].polygons)
cells, _, total = diagram.cells()
assert total > 1 and cells[0] == "done" and set(cells) <= {"done", "skip"}, cells
said = ["".join(text for text, _, _ in shape[3]) for shape in openclare.remesh.progress.diagram(diagram, time.monotonic())
        if shape[0] == "text"]
assert "Remesh to Quads · 3 pieces" in said and "✓ 2 / 2  passes" in said, said
print("DIAGRAM", said)
# Drawn by the GPU module, as in a viewport: offscreen, with no window.
try:
    offscreen = gpu.types.GPUOffScreen(700, 160)
except SystemError as error:
    print("NOT PAINTED, no GPU here:", error)
else:
    with offscreen.bind():
        watching.paint(openclare.remesh.progress.diagram(diagram, time.monotonic()), 14, 14, 1.0)
    offscreen.free()
    print("PAINTED")
print("DIAGRAM OK")

# Hurried as the loops are being closed: the run ends with a mesh, the loops
# it closed so far, and says so.
job = openclare.remesh.job.Run(given, draft=True, view=watching.View(original.name))
assert not job.hurry_up(), "a draft is not hurried, it is stopped"
job.thread.start()
while not job.closing and job.thread.is_alive():
    time.sleep(0.01)
assert job.hurry_up() and not job.hurry_up(), "hurried once"
started = time.monotonic()
job.thread.join()
assert job.error is None and job.made is not None, job.error
assert job.made.report["hurried"] == "1", job.made.report
made, report = openclare.remesh.result.mesh_of(job.made, given)
assert len(made.polygons) > 0
assert openclare.remesh.report.hurried(report) is not None
print("HURRIED OK, ended in", round(time.monotonic() - started, 2), "s after the hurry")
# A run not hurried says so too.
assert quiet.made.report["hurried"] == "0"

# Clicking Stop: the loops closed so far while they are being closed, then
# nothing.
openclare.remesh.job.RUNNING = job = openclare.remesh.job.Run(given)
job.closing = True
bpy.ops.object.openclare_stop()
assert job.hurry.is_set and not job.stop.is_set()
bpy.ops.object.openclare_stop()
assert job.stop.is_set()
job.hurry.free()
openclare.remesh.job.RUNNING = None
print("STOP OK")

openclare.unregister()
print("ALL OK")
