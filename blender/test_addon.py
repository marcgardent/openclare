"""Runs the add-on in a Blender without interface, on a mesh it makes.

    blender -b --factory-startup --python blender/test_addon.py

Exits with an error if anything is not as it should be.
"""

import sys
import tempfile
import types
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import openclare  # noqa: E402

openclare.register()
print("ENGINE", openclare.base.engine.version())

# A second openclare (the PRO edition, or a second repository) is refused
# before anything is registered over the first.
try:
    openclare.register()
except RuntimeError as refused:
    assert "already enabled" in str(refused), refused
else:
    raise AssertionError("a second register() was not refused")
assert bpy.types.OPENCLARE_PT_panel.__module__ == openclare.remesh.panels.__name__

bpy.ops.mesh.primitive_monkey_add()
original = bpy.context.active_object
original.location = (1.0, 2.0, 3.0)
modifier = original.modifiers.new("subdivide", "SUBSURF")
modifier.levels = 2
triangles_before = len(original.data.polygons)

original.openclare.quads = 800


def shape(settings, name):
    """Gives `settings` the values of the shape `name` of the engine."""
    for key, value in openclare.remesh.settings.SHAPES[name].items():
        setattr(settings, key, value)


assert bpy.ops.object.openclare_remesh() == {"FINISHED"}

remeshed = bpy.context.active_object
mesh = remeshed.data
print("RESULT", remeshed.name, len(mesh.vertices), "vertices,", len(mesh.polygons), "faces")
assert remeshed is not original and remeshed.name == f"{original.name}.quads"
assert len(original.data.polygons) == triangles_before, "the original was touched"
assert tuple(remeshed.location) == (1.0, 2.0, 3.0), "the result is not where the original is"
assert all(len(polygon.vertices) == 4 for polygon in mesh.polygons), "not all quads"
assert abs(len(mesh.polygons) - 800) < 80, f"{len(mesh.polygons)} quads for 800 asked"
assert remeshed.select_get() and not original.select_get()
# A bare mesh: no UV layer, no seam; the only edges marked sharp are those
# of its shading, By Angle (checked on a cube below).
assert len(mesh.uv_layers) == 0 and not any(edge.use_seam for edge in mesh.edges)
# What the engine said of the run is kept, for a script to read.
said = openclare.remesh.report.last_report
assert int(said["quads"]) == len(mesh.polygons) and int(said["pieces"]) == 3, said
assert float(said["seconds"]) > 0.0, said

# Each stage is announced as it begins, and a host can stop the run.
evaluated = original.evaluated_get(bpy.context.evaluated_depsgraph_get())
source = evaluated.to_mesh()
stages = []
openclare.remesh.result.quads_of(source, "organic", {"quads": 800}, on_stage=lambda stage: stages.append(stage))
print("STAGES", ", ".join(stages))
# Suzanne is a head and two eyes: three pieces, each with its stages in
# their order, then "done", those of one piece among those of the others when
# the pieces are meshed at the same time.
for piece in ("piece 1 of 3", "piece 2 of 3", "piece 3 of 3"):
    own = [stage for stage in stages if stage.startswith(piece)]
    assert own[0] == f"{piece}: preprocessing" and len(own) >= 9, stages
    assert own[-2:] == [f"{piece}: fitting", f"{piece}: done"], stages
assert len(stages) == sum(stage.startswith("piece ") for stage in stages), stages
assert "piece 2 of 3: cross field" in stages
assert openclare.remesh.report.worth_a_line("cross field") and openclare.remesh.report.worth_a_line("piece 2 of 3: layout")
assert openclare.remesh.report.worth_a_line("piece 42 of 820: preprocessing") and not openclare.remesh.report.worth_a_line("piece 42 of 820: layout")
assert not openclare.remesh.report.worth_a_line("piece 43 of 820: preprocessing")
try:
    openclare.remesh.result.quads_of(source, "organic", {"quads": 800}, on_stage=lambda stage: stage.endswith("layout"))
    raise AssertionError("the run was not stopped")
except openclare.base.engine.EngineError as error:
    assert str(error) == "stopped on request", error
evaluated.to_mesh_clear()

# The same mesh comes out whether Blender's arrays are read in place or
# copied out first.
evaluated = original.evaluated_get(bpy.context.evaluated_depsgraph_get())
source = evaluated.to_mesh()
source.calc_loop_triangles()
assert openclare.remesh.request.in_place(source), "this Blender does not lay its meshes out as expected"
# No hard edge found by its angle, as the add-on asks.
direct, _ = openclare.remesh.result.quads_of(source, "organic", {"quads": 800, "edge_angle": "none"})
really_in_place = openclare.remesh.request.in_place
openclare.remesh.request.in_place = lambda mesh: False
copied, _ = openclare.remesh.result.quads_of(source, "organic", {"quads": 800, "edge_angle": "none"})
openclare.remesh.request.in_place = really_in_place
evaluated.to_mesh_clear()
assert len(direct.polygons) == len(copied.polygons) == len(mesh.polygons)
assert all(a.co == b.co for a, b in zip(direct.vertices, copied.vertices)), "in place and copied differ"
print("IN PLACE OK")

# Clicked in Blender, the engine runs in a thread of its own on arrays read
# beforehand (what the modal operators do; their events need a window, so
# the thread is driven here by hand). The mesh read is let go at once: the
# run no longer needs it. It makes the same mesh, tells its stages, and
# stops when asked.
evaluated = original.evaluated_get(bpy.context.evaluated_depsgraph_get())
source = evaluated.to_mesh()
given = openclare.remesh.request.engine_input(source, "organic", {"quads": 800, "edge_angle": "none"}, copy=True)
evaluated.to_mesh_clear()
job = openclare.remesh.job.Run(given)
job.thread.start()
job.thread.join()
assert job.error is None, job.error
apart, _ = openclare.remesh.result.mesh_of(job.made, given)
assert all(a.co == b.co for a, b in zip(direct.vertices, apart.vertices)), "the run in a thread differs"
new = job.news()
assert new and new == job.stages and job.stage == new[-1] and job.done == 1.0, (new, job.done)
assert job.news() == [], "stages told twice"
plain = new
job = openclare.remesh.job.Run(given)
job.stop.set()
job.thread.start()
job.thread.join()
assert job.made is None and str(job.error) == "stopped on request", job.error
# Draft First: a run whose loops are not closed comes first, then the run
# as asked, which makes the same mesh as without a draft; the bar starts
# again for it. The draft is shown as the result, which the final mesh
# then goes into, keeping its name; the panel says a draft for what it is.
assert openclare.remesh.request.drafted(given).settings["close_loops"] == "false" and "close_loops" not in given.settings
job = openclare.remesh.job.Run(given, draft=True)
job.thread.start()
job.thread.join()
assert job.error is None and job.drafted is not None and job.made is not None, job.error
final, _ = openclare.remesh.result.mesh_of(job.made, given)
assert all(a.co == b.co for a, b in zip(direct.vertices, final.vertices)), "the run after a draft differs"
new = job.news()
assert sorted(new) == sorted(plain) and job.stages == new and job.done == 1.0, (new, plain, job.done)


class Drafting(openclare.remesh.job.Background, openclare.remesh.remeshing.Remeshing):
    """The operator, clicked, without the window its events need."""

    drafts = clicked = True

    def __init__(self):
        self.said, self.curves, self.original, self.draft_object, self.draft = [], [], original, None, False

    def report(self, kind, message):
        self.said.append(message)


# Clicked, the models of the remesh go into the object remeshed: the draft
# first, then the refined mesh, each held by an object in no scene, and
# shown by a modifier of the object, pinned last, whose menu chooses the
# source, the draft or the refined mesh. The object stays the active one;
# its mesh is not touched; no object is added to the scene.
objects_before, faces_before = len(bpy.context.scene.objects), len(original.data.polygons)
seen_before = len(original.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.polygons)
drafting = Drafting()
assert drafting.in_place(original)
drafting.show_draft(bpy.context, job)
held = drafting.draft_object
models = openclare.remesh.shown
assert held is not None and original.openclare_draft is held
assert not held.users_scene and len(bpy.context.scene.objects) == objects_before
assert models.choice(original) == "Draft" and original[openclare.remesh.report.REPORT]["draft"] == "1"
assert ("Draft: its loops are not closed", "INFO") in openclare.remesh.report.report_lines(original[openclare.remesh.report.REPORT])
assert bpy.context.view_layer.objects.active is original and len(original.data.polygons) == faces_before
openclare.remesh.report.last_report.pop("draft", None)
made = drafting.finish(bpy.context, original, job.made, given)
made_name = made.name
assert openclare.remesh.operators.OPENCLARE_OT_remesh.done(drafting, bpy.context, made) == {"FINISHED"}
assert bpy.data.objects.get(made_name) is None and len(bpy.context.scene.objects) == objects_before
assert "draft" not in original[openclare.remesh.report.REPORT] and bpy.context.view_layer.objects.active is original
refined = original.openclare_refined
modifier = models.modifier_of(original)
assert refined is not None and original.openclare_draft is held and refined.data != held.data
assert modifier is not None and original.modifiers[-1] == modifier and modifier.use_pin_to_last
assert models.choice(original) == "Refined" and len(refined.data.polygons) == len(final.polygons)
assert models.shown_holder(original) is refined


def faces_shown():
    seen = original.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return len(seen.data.polygons)


assert faces_shown() == len(refined.data.polygons)
models.choose(original, "Draft")
assert faces_shown() == len(held.data.polygons)
# The tools that draw on the object read its own shape whatever is shown;
# the remesh shows the source first.
depsgraph = bpy.context.evaluated_depsgraph_get()
assert models.evaluated(original, depsgraph) is original
assert len(openclare.base.mesh_surface.surface_tree(bpy.context, original).find_nearest((0.0, 0.0, 0.0))) == 4
assert openclare.remesh.settings.source_faces(original.openclare) == faces_before
models.choose(original, "Source")
assert faces_shown() == seen_before
models.choose(original, "Refined")
assert models.ensure_source(original) and models.choice(original) == "Source" and faces_shown() == seen_before
# Saved and loaded again, the holders are kept, in no collection: the object
# uses them.
assert held.users and not held.users_collection
# Apply makes the model shown the mesh of the object.
models.choose(original, "Draft")
kept_mesh = original.data
original.data = kept_mesh.copy()
with bpy.context.temp_override(object=original, active_object=original):
    bpy.ops.object.modifier_apply(modifier=modifier.name)
assert len(original.data.polygons) == len(held.data.polygons) and models.modifier_of(original) is None
# A draft alone drops the refined mesh, made with other settings.
copy = original.copy()
copy.data = kept_mesh
copy.openclare_draft = copy.openclare_refined = None
bpy.context.scene.collection.objects.link(copy)
made = drafting.finish(bpy.context, copy, job.drafted, openclare.remesh.request.drafted(given))
models.adopt(copy, made, "Draft")
assert copy.openclare_refined is None and models.choice(copy) == "Draft"
made = drafting.finish(bpy.context, copy, job.made, given)
models.adopt(copy, made, "Refined", keep_draft=False)
assert copy.openclare_draft is None and models.choice(copy) == "Refined"
for model in (copy.openclare_refined, original.openclare_draft, original.openclare_refined):
    if model is not None:
        bpy.data.objects.remove(model)
bpy.data.objects.remove(copy)
applied = original.data
original.data = kept_mesh
bpy.data.meshes.remove(applied)
original.openclare_draft = original.openclare_refined = None
for other in bpy.context.selected_objects:
    other.select_set(False)
original.select_set(True)
bpy.context.view_layer.objects.active = original
assert openclare.remesh.settings.draft_first(original.openclare)
# Draft alone, as its button runs: the loops left as they come, said so.
drafting.draft = True
begun, release = drafting.begin(bpy.context, original, copy=True)
assert begun.settings["close_loops"] == "false"
assert openclare.remesh.job.progress_of([]) == 0.0 and openclare.remesh.job.progress_of(["cross field"]) == 1 / openclare.remesh.job.STAGES
assert openclare.remesh.job.progress_of(["piece 2 of 4: preprocessing", "piece 1 of 4: cross field"]) == 2 / (4 * 9)
# Run from a script, even as a click would, the operator waits for the
# engine: here, in the background, there is no window to come back to.
assert bpy.ops.object.openclare_remesh.poll() and openclare.remesh.job.RUNNING is None
print("IN A THREAD OK")

# A painted vertex group: with the top of the head at 1 and the rest at 0,
# and a factor of 9, the top gets most of the quads.
def share_on_top(remeshed):
    polygons = remeshed.data.polygons
    return sum(1 for polygon in polygons if polygon.center.z > 0.0) / len(polygons)

for other in bpy.context.selected_objects:
    other.select_set(False)
bpy.context.view_layer.objects.active = original
original.select_set(True)
group = original.vertex_groups.new(name="more here")
group.add([vertex.index for vertex in original.data.vertices if vertex.co.z > 0.0], 1.0, "REPLACE")
settings = original.openclare
settings.adaptive_size = 0.0
assert bpy.ops.object.openclare_remesh() == {"FINISHED"}
unpainted = share_on_top(bpy.context.active_object)

bpy.context.active_object.select_set(False)
bpy.context.view_layer.objects.active = original
original.select_set(True)
settings.density_group, settings.density_factor = "more here", 9.0
assert bpy.ops.object.openclare_remesh() == {"FINISHED"}
painted = bpy.context.active_object
print("DENSITY share of the quads on top: %.2f unpainted, %.2f painted" % (unpainted, share_on_top(painted)))
assert share_on_top(painted) > unpainted + 0.1, "the painted weights changed nothing"
assert abs(len(painted.data.polygons) - 800) < 80, "the paint changed the number of quads"
# The weights are read whole by geometry nodes (issue #452): those of the
# group, vertex by vertex, and nothing made to read them is left.
evaluated = original.evaluated_get(bpy.context.evaluated_depsgraph_get())
seen = evaluated.to_mesh()
counts = len(bpy.data.objects), len(bpy.data.meshes), len(bpy.data.scenes), len(bpy.data.node_groups)
weights = openclare.remesh.request.weights_of(evaluated, seen, "more here")
expected = [next((m.weight for m in vertex.groups if m.group == group.index), 0.0) for vertex in seen.vertices]
assert weights.tolist() == expected and 0.0 < weights.sum() < len(weights), "the weights read are not the group's"
assert counts == (len(bpy.data.objects), len(bpy.data.meshes), len(bpy.data.scenes), len(bpy.data.node_groups))
evaluated.to_mesh_clear()

# A group that is not there is said.
bpy.context.active_object.select_set(False)
bpy.context.view_layer.objects.active = original
original.select_set(True)
settings.density_group = "no such group"
try:
    bpy.ops.object.openclare_remesh()
    raise AssertionError("a vertex group that does not exist went unnoticed")
except RuntimeError as error:
    assert "no such group" in str(error)
assert not openclare.remesh.report.last_report, "a run that failed left a report"
settings.density_group = ""

# The presets of the shape: the add-on ships Default, which gives every
# setting of the shape its default value, and one for each kind of object;
# the others are those a user saved.
import os

shipped = os.path.join(openclare.ADDON_FOLDER, "presets", openclare.remesh.settings.SHAPE_PRESETS)
assert shipped in bpy.utils.preset_paths(openclare.remesh.settings.SHAPE_PRESETS), bpy.utils.preset_paths(openclare.remesh.settings.SHAPE_PRESETS)
assert sorted(f for f in os.listdir(shipped) if f.endswith(".py")) == [
    "Animation.py", "Default.py", "Hard_Surface.py", "Low_Poly.py", "Organic.py", "Scan.py",
], os.listdir(shipped)
properties = openclare.remesh.settings.OpenclareSettings.bl_rna.properties
# Each sets every setting of the shape, whatever was set before, and differs
# from Default in a setting that is not experimental: it does something with
# the experimental features hidden too.
stable = [n for n in openclare.remesh.settings.SHAPE_NAMES if n not in openclare.remesh.experimental.SETTINGS]
for preset in sorted(f for f in os.listdir(shipped) if f.endswith(".py")):
    applied = []
    for first in (False, True):
        for name in openclare.remesh.settings.SHAPE_NAMES:
            prop = properties[name]
            if prop.type == "ENUM":
                setattr(settings, name, prop.enum_items[-1 if first else 0].identifier)
            elif prop.type == "BOOLEAN":
                setattr(settings, name, first)
            else:
                setattr(settings, name, prop.soft_max if first else prop.hard_min)
        with bpy.context.temp_override(object=original):
            assert bpy.ops.script.execute_preset(
                filepath=os.path.join(shipped, preset), menu_idname="OPENCLARE_PT_shape_presets"
            ) == {"FINISHED"}, preset
        applied.append({name: getattr(settings, name) for name in openclare.remesh.settings.SHAPE_NAMES})
    assert applied[0] == applied[1], (preset, applied)
    differs = [n for n in stable if applied[0][n] != properties[n].default]
    assert (preset == "Default.py") == (not differs), (preset, differs)
settings.quads_around, settings.shading = 11, "FLAT"
with bpy.context.temp_override(object=original):
    assert bpy.ops.script.execute_preset(
        filepath=os.path.join(shipped, "Default.py"), menu_idname="OPENCLARE_PT_shape_presets"
    ) == {"FINISHED"}
for name in openclare.remesh.settings.SHAPE_NAMES:
    wanted = properties[name].default
    got = getattr(settings, name)
    assert got == wanted or abs(got - wanted) < 1e-6, (name, got, wanted)
# What the engine is given: no hard edge found by its angle, whatever the
# shape: they reach it as curves (Curves from Edges).
shape(settings, "organic")
assert openclare.remesh.settings.shape_of(settings)["edge_angle"] == "none" and openclare.remesh.settings.shape_of(settings)["alignment"] == 0.05
assert openclare.remesh.settings.shape_of(settings)["quads_a_turn"] == 12
shape(settings, "hard-surface")
assert openclare.remesh.settings.shape_of(settings)["edge_angle"] == "none" and openclare.remesh.settings.shape_of(settings)["quads_around"] == 0
assert openclare.remesh.settings.shape_of(settings)["quads_a_turn"] == 0
# Saved, removed; those of the add-on cannot be.
with tempfile.TemporaryDirectory() as folder:
    saved = os.path.join(folder, "presets", openclare.remesh.settings.SHAPE_PRESETS)
    real_resource = bpy.utils.user_resource
    bpy.utils.user_resource = lambda kind, path="", create=False: (
        os.makedirs(os.path.join(folder, path), exist_ok=True) or os.path.join(folder, path)
    )
    try:
        settings.quads_around = 11
        with bpy.context.temp_override(object=original):
            assert bpy.ops.object.openclare_shape_preset_add(name="Eleven Around") == {"FINISHED"}
        written = open(os.path.join(saved, "Eleven_Around.py")).read()
        assert "settings.quads_around = 11" in written and "settings = bpy.context.object.openclare" in written
        assert "settings.hard_edge_angle = " in written and "use_marked_sharp" not in written, written
        assert "use_hard_edges" not in written, written
        assert "settings.shading = 'BY_ANGLE'" in written, written
        assert "settings.quads " not in written and "settings.export" not in written, written
    finally:
        bpy.utils.user_resource = real_resource
# No setting takes keyframes.
assert not any(p.is_animatable for p in openclare.remesh.settings.OpenclareSettings.bl_rna.properties if p.identifier != "rna_type")
shape(settings, "organic")


def alone(target):
    """Makes `target` the one selected and active object. A mesh is given
    the settings of the last one: the sections below go on from what was
    set before, each object keeping its own being checked apart."""
    global settings
    for other in bpy.context.selected_objects:
        other.select_set(False)
    bpy.context.view_layer.objects.active = target
    target.select_set(True)
    if target.type == "MESH":
        if settings.id_data != target:
            openclare.remesh.legacy.copy_settings(settings, target.openclare)
        settings = target.openclare


import itertools  # noqa: E402
import math  # noqa: E402
import time  # noqa: E402

# Marks: on a shape whose hard edges are found by their angle, none marked,
# the result carries no mark: neither sharp nor crease (the marks the user
# made are carried, blender/test_sharp_marks.py).
bpy.ops.mesh.primitive_cube_add()
cube = bpy.context.active_object
cube.modifiers.new("subdivide", "SUBSURF").subdivision_type = "SIMPLE"
cube.modifiers["subdivide"].levels = 4
alone(cube)
shape(settings, "hard-surface")
settings.quads = 600
assert bpy.ops.object.openclare_remesh() == {"FINISHED"}
mesh = bpy.context.active_object.data
sharp = sum(edge.use_edge_sharp for edge in mesh.edges)
print("MARK cube:", len(mesh.polygons), "quads,", sharp, "sharp edges")
assert sharp == 0 and "crease_edge" not in mesh.attributes, sharp
shape(settings, "organic")
settings.quads = 800

# Loops: two circles of latitude round a ball, at heights 0.3 and -0.3. The
# first is a line of edges and nothing more; the second, the ridge, marks its
# edges sharp and as seams.
import mathutils  # noqa: E402
from openclare.mesh_overlay.loops import layer_to_write  # noqa: E402

bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5, radius=1.0, location=(4.0, 0.0, 0.0))
ball = bpy.context.active_object
project = layer_to_write(ball.data)


def circle_at(height, count=96):
    ring = (1.0 - height ** 2) ** 0.5
    return [(ring * math.cos(2 * math.pi * k / count), ring * math.sin(2 * math.pi * k / count), height)
            for k in range(count)]


height = 0.3
openclare.mesh_overlay.loops.add(ball.data, circle_at(height), True, (False, False), "Upper")
marked = openclare.mesh_overlay.loops.add(ball.data, circle_at(-height), True, (True, True), "Ridge")
alone(ball)
settings.quads, settings.adaptive_size = 600, 0.0
curves, marks = openclare.bridge.loops_of(ball.data)
assert len(curves) == 2 and all(closed for _, closed, _, _ in curves), "two closed loops expected"
assert sorted(marks) == [(False, False), (True, True)], marks
assert bpy.ops.object.openclare_remesh() == {"FINISHED"}
mesh = bpy.context.active_object.data
on_the_loop = {vertex.index for vertex in mesh.vertices if abs(vertex.co.z - height) < 0.01}
on_the_ridge = {vertex.index for vertex in mesh.vertices if abs(vertex.co.z + height) < 0.01}
print("LOOPS a loop of", len(on_the_loop), "vertices at height %.3f," % height, len(on_the_ridge), "on the ridge")
assert len(on_the_loop) >= 12 and len(on_the_ridge) >= 12, "the loops have no line of edges"
# Sharp and seams along the ridge, and nowhere else; no crease.
assert "crease_edge" not in mesh.attributes
along_ridge = [edge for edge in mesh.edges if set(edge.vertices) <= on_the_ridge]
for name, edges in (("sharp", [e for e in mesh.edges if e.use_edge_sharp]), ("seam", [e for e in mesh.edges if e.use_seam])):
    assert len(edges) >= 12 and all(set(edge.vertices) <= on_the_ridge for edge in edges), f"{len(edges)} {name} edges"
assert all(edge.use_edge_sharp and edge.use_seam for edge in along_ridge)

# No mark: the ridge is a line of edges and nothing more.
marked.sharp, marked.seam = False, False
alone(ball)
assert bpy.ops.object.openclare_remesh() == {"FINISHED"}
mesh = bpy.context.active_object.data
along_ridge = [edge for edge in mesh.edges if set(edge.vertices) <= {v.index for v in mesh.vertices if abs(v.co.z + height) < 0.01}]
assert len(along_ridge) >= 12
assert not any(edge.use_seam for edge in mesh.edges) and not any(edge.use_edge_sharp for edge in along_ridge)
print("MARKS sharp and seam along the ridge, then none:", len(along_ridge), "edges")

# Under a scale that is not the same on every axis the engine is given the
# ball stretched, and the loops stretched with it: the edges stay on them.
ball.scale = (1.0, 1.0, 2.0)
bpy.context.view_layer.update()
alone(ball)
assert bpy.ops.object.openclare_remesh() == {"FINISHED"}
mesh = bpy.context.active_object.data
stretched = [vertex.index for vertex in mesh.vertices if abs(vertex.co.z - height) < 0.01]
print("LOOPS STRETCHED a loop of", len(stretched), "vertices at height %.3f" % height)
assert len(stretched) >= 12, "the loop is lost under a scale of 1, 1, 2"
ball.scale = (1.0, 1.0, 1.0)
bpy.context.view_layer.update()
project.items.clear()

# A loop drawn on the ball with the drawing tool's logic: a stroke round it
# at a height of 0.5, closed on its start, made a loop of no mark. The
# result has a line of edges on it.
from openclare.base import trace  # noqa: E402
from openclare.mesh_overlay import tool_state  # noqa: E402

settings.quads, settings.adaptive_size = 600, 0.0
height = 0.5
ring = (1.0 - height ** 2) ** 0.5
stroke = trace.Trace((ring, 0.0, height), 0.02, 0.05)
for degrees in range(3, 360, 3):
    stroke.move((ring * math.cos(math.radians(degrees)), ring * math.sin(math.radians(degrees)), height))
points, closed = stroke.curve()
assert closed, "the stroke round the ball did not close"
openclare.mesh_overlay.draw.kept(bpy.context, ball, points, closed, (False, False), None, 0.02 * 2 * 3 ** 0.5)
drawn = project.items[0]
# Few control points: a ring of the stroke is a few Bezier segments, its
# line laid on the ball.
assert len(project.items) == 1 and drawn.closed and 2 <= len(drawn.controls) <= 4, len(drawn.controls)
off = max(abs(float(sum(x * x for x in point)) ** 0.5 - 1.0) for point in openclare.mesh_overlay.loops.points_of(drawn))
assert off < 0.01, f"the loop drawn is {off:.4f} off the ball"
alone(ball)
assert bpy.ops.object.openclare_remesh() == {"FINISHED"}
mesh = bpy.context.active_object.data
on_it = [vertex.index for vertex in mesh.vertices if abs(vertex.co.z - height) < 0.01]
print("DRAWN a stroke of", len(points), "points round the ball, a loop of", len(on_it), "vertices on it")
assert len(on_it) >= 12, "the loop drawn has no line of edges"

# The Loops tool, one button in the toolbar of the 3D viewport in Object
# Mode, and its modes in the column beside it, one for each action. The mouse
# cannot be driven here; what it relies on can.
from bl_ui.space_toolsystem_common import ToolSelectPanelHelper  # noqa: E402

toolbar = ToolSelectPanelHelper._tool_class_from_space_type("VIEW_3D")
tools = [item for item in ToolSelectPanelHelper._tools_flatten(toolbar.tools_from_context(bpy.context, mode="OBJECT"))
         if item is not None]
loop_tools = ["openclare.loop_draw", "openclare.loop_ring", "openclare.loop_delete", "openclare.loop_edit",
              "openclare.loop_slide", "openclare.loop_pull", "openclare.loop_add", "openclare.loop_remove", "openclare.loop_dissolve",
              "openclare.loop_simplify", "openclare.loop_extrude", "openclare.loop_pin", "openclare.loop_split"]
shown = [item.idname for item in tools if item.idname.startswith("openclare.loop")]
assert shown == ["openclare.loops"], shown
column = openclare.mesh_overlay.column
# The column by what each mode acts on: Select; the loops; the points; the pins.
assert list(column.MODE_CLASSES) == [
    "openclare.loops", "openclare.loop_draw", "openclare.loop_edit", "openclare.loop_ring", "openclare.loop_slide",
    "openclare.loop_pull", "openclare.loop_simplify", "openclare.loop_delete", "openclare.loop_add", "openclare.loop_extrude",
    "openclare.loop_remove", "openclare.loop_dissolve", "openclare.loop_pin", "openclare.loop_split"]
assert list(openclare.mesh_overlay.tool_state.MODES.values()) == ["openclare.loops"] + loop_tools
assert [len(block) for block in column.BLOCKS] == [1, 7, 4, 2]
assert column.BLOCKS[0][0].bl_label == "Select" and column.BLOCKS[0][0].bl_idname == openclare.mesh_overlay.tool_state.LOOPS
assert not any(item.idname in {"openclare.draw_curve", "openclare.cut_volume"} for item in tools), "Draw Curve still there"
# Its icon is a file of triangles as Blender's own, written from glyphs.py;
# each mode has its icon in the column.
loops_item = next(item for item in tools if item.idname == "openclare.loops")
assert Path(loops_item.icon + ".dat").read_bytes() == openclare.base.glyphs.dat("loops"), "python3 blender/openclare/base/glyphs.py"
assert ToolSelectPanelHelper._icon_value_from_icon_handle(loops_item.icon) != ToolSelectPanelHelper._icon_value_from_icon_handle("none")
assert all(openclare.base.glyphs.triangles(mode) for mode in loop_tools)
# The Poles tool has its button written the same way, and the panel shows the
# logo of openclare in its header, loaded from icons/openclare.png.
assert Path(openclare.base.glyphs.icon_path("poles") + ".dat").read_bytes() == openclare.base.glyphs.dat("poles"), "python3 blender/openclare/base/glyphs.py"
assert openclare.remesh.poles.OPENCLARE_TL_poles.bl_icon == openclare.base.glyphs.icon_path("poles")
assert "openclare" in openclare.base.icons.ICONS and (Path(openclare.__file__).parent / "icons/openclare.png").is_file()
# Its keymap: the press of the column first, which lets a press elsewhere
# pass, and the drag that does nothing in a mode acting on a click only
# (Split, Extrude, Delete: not Blender's drag of the object); then the plain press or click of each mode, each letting the others'
# pass; then the keys of the modes and the clicks with a modifier, handed to
# the one picked. No Alt with the mouse: Emulate 3 Button Mouse keeps Alt +
# drag to orbit the view.
entries = loops_item.keymap[0] if callable(loops_item.keymap[0]) else openclare.mesh_overlay.column.OPENCLARE_TL_loops.bl_keymap
assert entries[0][0] == "object.openclare_loops_pick"
assert openclare.mesh_overlay.column.CLICK_ONLY == {"openclare.loop_split", "openclare.loop_extrude", "openclare.loop_delete"}
assert [entry[0] for entry in entries if entry[0] != "object.openclare_loops_key"] == [
    "object.openclare_loops_pick", "object.openclare_loops_drag_nothing", "object.openclare_draw_loop", "object.openclare_ring_loop",
    "object.openclare_loop_delete", "object.openclare_loop_edit", "object.openclare_loop_pull", "object.openclare_loop_extrude_click",
    "object.openclare_loop_pin_drag", "object.openclare_loop_split_click", "object.openclare_loops_select", "object.openclare_loops_lasso"]
handed = sorted(dict(entry[2]["properties"])["key"] for entry in entries if entry[0] == "object.openclare_loops_key")
assert handed == ["A:PRESS", "A:PRESS:alt", "C:PRESS:alt", "DEL:PRESS", "E:PRESS", "E:PRESS:ctrl", "F:PRESS", "G:PRESS", "I:PRESS:ctrl", "L:PRESS",
                  "L:PRESS:ctrl", "L:PRESS:shift", "LEFTMOUSE:CLICK:alt", "LEFTMOUSE:CLICK:ctrl",
                  "LEFTMOUSE:CLICK:shift", "LEFTMOUSE:CLICK_DRAG:ctrl", "LEFTMOUSE:CLICK_DRAG:shift", "MIDDLEMOUSE:PRESS", "ONE:PRESS", "P:PRESS",
                  "P:PRESS:alt", "P:PRESS:ctrl", "R:PRESS", "S:PRESS", "SPACE:PRESS:shift", "THREE:PRESS", "TWO:PRESS", "V:PRESS", "X:PRESS",
                  "X:PRESS:ctrl", "Y:PRESS"], handed
# Alt+click puts a point on a loop (Marc, 5 December 2026): the one Alt with
# the mouse, a click and not a drag, so Alt + drag still orbits the view.
assert [dict(entry[2]["properties"])["key"] for entry in entries
        if entry[1]["type"].endswith("MOUSE") and entry[1].get("alt")] == ["LEFTMOUSE:CLICK:alt"], "Alt with the mouse"
# The keys of Blender's curves in the keyboard mode, the mode of the button:
# G, R, S on the surface, X and Delete, Ctrl+click and E, A and Alt+A.
keys_of = {tool_state.signature(entry[1]): entry for entry in openclare.mesh_overlay.keyboard.OPENCLARE_TL_loops_keyboard.bl_keymap}
assert {name: dict(keys_of[name + ":PRESS"][2]["properties"])["kind"] for name in "GRS"} == {
    "G": "MOVE", "R": "ROTATE", "S": "SCALE"}
assert keys_of["X:PRESS"][0] == keys_of["DEL:PRESS"][0] == "object.openclare_loops_delete"
# Ctrl+X dissolves, as Blender's Dissolve Vertices on curves.
assert keys_of["X:PRESS:ctrl"][0] == "object.openclare_loops_dissolve"
assert keys_of["LEFTMOUSE:CLICK:ctrl"][0] == keys_of["E:PRESS"][0] == "object.openclare_loops_add"
# P pins what is chosen, Alt+P unpins; a drag from nothing draws a lasso.
assert keys_of["P:PRESS"][0] == "object.openclare_loops_lasso" and dict(keys_of["P:PRESS"][2]["properties"])["mode"] == "PIN"
assert keys_of["P:PRESS:alt"][0] == "object.openclare_loops_unpin"
# Y unpins or splits, as Blender's Split (docs/MESH_OVERLAY.md SUP-08).
assert keys_of["Y:PRESS"][0] == "object.openclare_loops_split"
# Emulate 3 Button Mouse on Alt makes Alt+click a middle click before the
# tool sees it: the middle press goes to the keys, which take it as Alt+click
# on a loop (blender/test_alt_click_x11.py clicks it for real).
assert keys_of["MIDDLEMOUSE:PRESS"][0] == "object.openclare_loops_middle_click"
# The keys proposed in docs/MESH_OVERLAY.md, as Blender's: Ctrl I inverts, L and
# Shift L take the loop under the mouse, Ctrl L the linked; Alt C toggles
# cyclic; Shift Space lists the modes.
assert dict(keys_of["I:PRESS:ctrl"][2]["properties"])["action"] == "INVERT"
assert {key: keys_of[key][0] for key in ("L:PRESS", "L:PRESS:shift", "L:PRESS:ctrl")} == dict.fromkeys(
    ("L:PRESS", "L:PRESS:shift", "L:PRESS:ctrl"), "object.openclare_loops_select_linked")
assert keys_of["C:PRESS:alt"][0] == "object.openclare_loops_cyclic"
assert dict(keys_of["SPACE:PRESS:shift"][2]["properties"])["name"] == "OPENCLARE_MT_loops_modes"
assert keys_of["LEFTMOUSE:CLICK_DRAG"][0] == "object.openclare_loops_lasso"
assert keys_of["F:PRESS"][0] == "object.openclare_loops_join"
# The tool set, by its button or a key, is in its keyboard mode: Blender's
# function for it is wrapped, and given back when the add-on goes.
bpy.ops.wm.tool_set_by_id(name="openclare.loops", space_type="VIEW_3D")
assert openclare.mesh_overlay.tool_state.loop_tool(bpy.context) == "openclare.loops"
bpy.ops.object.openclare_loops_mode(mode="SLIDE")
bpy.ops.wm.tool_set_by_id(name="openclare.loops", space_type="VIEW_3D")
assert openclare.mesh_overlay.tool_state.loop_tool(bpy.context) == "openclare.loops"
bpy.ops.object.openclare_loops_mode(mode="DRAW")
assert openclare.mesh_overlay.tool_state.loop_tool(bpy.context) == "openclare.loop_draw"
assert bpy.ops.object.openclare_loops_mode(mode="EDIT") == {"FINISHED"}
assert openclare.mesh_overlay.tool_state.loop_tool(bpy.context) == "openclare.loop_edit"
assert openclare.mesh_overlay.edit.edit_tool_properties(bpy.context) is not None and openclare.mesh_overlay.draw.draw_tool_properties(bpy.context) is None
bpy.ops.object.openclare_loops_mode(mode="DRAW")
assert openclare.mesh_overlay.draw.draw_tool_properties(bpy.context) is not None and openclare.mesh_overlay.edit.edit_tool_properties(bpy.context) is None
# One left press each mode, and no Alt nor Ctrl: Emulate 3 Button Mouse keeps
# Alt + drag to orbit the view.
presses = {}
for tool in openclare.mesh_overlay.draw.LOOP_TOOLS + openclare.mesh_overlay.edit.TOOLS + openclare.mesh_overlay.keyboard.TOOLS + openclare.mesh_overlay.keyboard.POINT_TOOLS:
    assert not any(entry[1].get("alt") or entry[1].get("ctrl") or entry[1].get("shift") for entry in tool.bl_keymap)
    left = [entry for entry in tool.bl_keymap if entry[1]["type"] == "LEFTMOUSE"]
    assert len(left) == 1, tool.bl_idname
    presses[tool.bl_idname] = (left[0][0], dict(left[0][2]["properties"]) if left[0][2] else {})
assert presses["openclare.loop_draw"] == ("object.openclare_draw_loop", {})
assert presses["openclare.loop_ring"] == ("object.openclare_ring_loop", {})
assert {tool: press[1]["action"] for tool, press in presses.items() if press[0] == "object.openclare_loop_edit"} == {
    "openclare.loop_edit": "EDIT", "openclare.loop_slide": "SLIDE", "openclare.loop_add": "ADD",
    "openclare.loop_remove": "REMOVE", "openclare.loop_dissolve": "DISSOLVE", "openclare.loop_simplify": "SIMPLIFY"}
assert presses["openclare.loop_delete"] == ("object.openclare_loop_delete", {})
assert presses["openclare.loop_pin"] == ("object.openclare_loop_pin_drag", {})
assert presses["openclare.loop_split"] == ("object.openclare_loop_split_click", {})
assert presses["openclare.loop_extrude"] == ("object.openclare_loop_extrude_click", {})
assert not hasattr(bpy.types, "OBJECT_OT_openclare_draw_curve") and not hasattr(bpy.types, "OBJECT_OT_openclare_cut_volume")
# The tools draw on the active object if it is a selected mesh; otherwise
# they cannot, and show it by their cursor, which the timer sets through the
# tool system of Blender: what it relies on is there.
bpy.ops.object.select_all(action="DESELECT")
ball.select_set(True)
bpy.context.view_layer.objects.active = ball
assert openclare.mesh_overlay.tool_state.target(bpy.context) == ball and not openclare.mesh_overlay.column.disabled_in(bpy.context.view_layer)
ball.select_set(False)
assert openclare.mesh_overlay.tool_state.target(bpy.context) is None and openclare.mesh_overlay.column.disabled_in(bpy.context.view_layer)
# Nor on an object that is not a mesh.
empty = bpy.data.objects.new("not a mesh", None)
bpy.context.scene.collection.objects.link(empty)
bpy.context.view_layer.objects.active = empty
empty.select_set(True)
assert openclare.mesh_overlay.tool_state.target(bpy.context) is None and openclare.mesh_overlay.column.disabled_in(bpy.context.view_layer)
bpy.data.objects.remove(empty)
ball.select_set(True)
bpy.context.view_layer.objects.active = ball
from bl_ui.space_toolsystem_common import _activate_by_item  # noqa: E402,F401

item = next(item for item in tools if item.idname == "openclare.loops")
assert item._replace(cursor=openclare.mesh_overlay.column.DISABLED).cursor == "STOP"
assert "STOP" in {e.identifier for e in bpy.types.Window.bl_rna.functions["cursor_set"].parameters["cursor"].enum_items}
assert openclare.mesh_overlay.column.follow_cursor() == openclare.mesh_overlay.column.LOOK_FOR_CURSOR

# Quad Picker: a square on the face a ray meets, in the units of the scene,
# and Enter makes its side the Largest of Ask For Sizes. The mouse is not
# driven here; the ray of it is given.
picker = openclare.remesh.picker
from mathutils import Vector  # noqa: E402

bpy.ops.mesh.primitive_cube_add(size=2.0, location=(10.0, 0.0, 0.0))
block = bpy.context.active_object
block.scale = (2.0, 1.0, 0.5)
bpy.context.view_layer.update()
above, down = Vector((10.5, 0.25, 5.0)), Vector((0.0, 0.0, -1.0))
square = picker.square_at(bpy.context, block, above, down, 0.4)
assert (square.centre - Vector((10.5, 0.25, 0.5))).length < 1e-5 and square.normal.z > 0.999
# Along the edges of the face, of that side in the scene whatever the scale.
assert max(abs(square.u.x), abs(square.u.y)) > 0.999
corners = square.corners()
assert all(abs((a - b).length - 0.4) < 1e-5 for a, b in zip(corners, corners[1:] + corners[:1]))
assert all(abs(point.z - 0.5) < 1e-5 for point in corners)
# The edge is brought under the mouse; a plane seen edge on gives no size.
point = picker.on_plane(square, Vector((11.1, 0.25, 5.0)), down)
assert abs(square.reached(point) - 1.2) < 1e-5
assert picker.on_plane(square, above, Vector((1.0, 0.0, 0.0))) is None
assert picker.square_at(bpy.context, block, Vector((0.0, 50.0, 5.0)), down, 0.4) is None
# Before it is sized: the Largest with Sizes, else the edge of Quads squares.
block.openclare.quads = 100
block.scale = (2.0, 2.0, 2.0)
bpy.context.view_layer.update()
assert not square.held(block), "the square stayed on an object that changed"
assert abs(picker.size_in_force(bpy.context, block) - (6.0 * 16.0 / 100.0) ** 0.5) < 1e-5
picker.apply(block.openclare, 0.3)
assert block.openclare.target == "SIZE" and abs(block.openclare.largest_quad - 0.3) < 1e-6
assert abs(picker.size_in_force(bpy.context, block) - 0.3) < 1e-6
# The Smallest is a share of the Largest, an eighth at first.
assert abs(block.openclare.smallest_share - 100.0 / openclare.remesh.settings.SIZE_RANGE) < 1e-6
assert abs(openclare.remesh.settings.smallest_of(block.openclare) - 0.3 / openclare.remesh.settings.SIZE_RANGE) < 1e-6
# Quads shown twice too, as a number and as a share of the faces.
faces = len(block.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.polygons)
block.openclare.quads = 3 * faces
assert abs(block.openclare.quads_ratio - 300.0) < 1e-4, (block.openclare.quads_ratio, faces)
block.openclare.quads_ratio = 50.0
assert block.openclare.quads == max(1, round(faces / 2)), block.openclare.quads
block.openclare.quads = 100
# Shown twice, as a length and as a share, the two tied.
block.openclare.smallest_quad = 0.06
assert abs(block.openclare.smallest_share - 20.0) < 1e-4
block.openclare.smallest_share = 50.0
assert abs(block.openclare.smallest_quad - 0.15) < 1e-6
block.openclare.smallest_share = 100.0 / openclare.remesh.settings.SIZE_RANGE
# Released after a drag, the square is kept as the Largest: no Enter.
from types import SimpleNamespace
picker.STATE.update(owner=block.name, on=True, square=picker.Square(block, Vector((10.5, 0.25, 0.5)),
                                                                   Vector((0.0, 0.0, 1.0)), Vector((1.0, 0.0, 0.0)), 0.7))
reported = []
fake = SimpleNamespace(region=object(), moved=True, report=lambda kind, text: reported.append(text),
                       stop=lambda context: picker.STATE.update(owner="", on=False, square=None))
fake.finish = lambda context, owner, square: picker.OPENCLARE_OT_quad_size.finish(fake, context, owner, square)
release = SimpleNamespace(type="LEFTMOUSE", value="RELEASE")
assert picker.OPENCLARE_OT_quad_size.drag(fake, bpy.context, release) == {"FINISHED"}
assert abs(block.openclare.largest_quad - 0.7) < 1e-6 and not picker.STATE["on"], reported
# A click that did not drag leaves the square drawn, the size as it was.
picker.STATE.update(owner=block.name, on=True, square=picker.Square(block, Vector((10.5, 0.25, 0.5)),
                                                                   Vector((0.0, 0.0, 1.0)), Vector((1.0, 0.0, 0.0)), 0.2))
fake.region, fake.moved = object(), False
assert picker.OPENCLARE_OT_quad_size.drag(fake, bpy.context, release) == {"RUNNING_MODAL"}
assert abs(block.openclare.largest_quad - 0.7) < 1e-6 and picker.STATE["on"] and fake.region is None
picker.STATE.update(owner="", on=False, square=None)
picker.apply(block.openclare, 0.3)
# Files of 0.40 kept the Smallest as a length: it becomes its share.
block.openclare["smallest_quad"] = 0.06
openclare.remesh.legacy.adopt_smallest(block.openclare)
assert abs(block.openclare.smallest_share - 20.0) < 1e-4 and block.openclare.get("smallest_quad") is None
block.openclare.smallest_share = 100.0 / openclare.remesh.settings.SIZE_RANGE
assert bpy.types.OBJECT_OT_openclare_quad_size.poll(bpy.context)
given = openclare.remesh.request.engine_settings_of(block, block.evaluated_get(bpy.context.evaluated_depsgraph_get()), block.data)
given = given[0] if isinstance(given, tuple) else given
assert abs(given["largest_quad"] - 0.15) < 1e-6 and "quads" not in given
print("PICKED a quad of", round(block.openclare.largest_quad, 4))
bpy.data.objects.remove(block, do_unlink=True)
bpy.ops.object.select_all(action="DESELECT")
ball.select_set(True)
bpy.context.view_layer.objects.active = ball
draw_properties = bpy.ops.object.openclare_draw_loop.get_rna_type().properties
assert draw_properties["rope"].default == 30.0 and draw_properties["edge_snap"].default is False
assert draw_properties["snap_radius"].default == 15.0
assert [draw_properties[name].default for name in ("width", "spacing", "back_band", "close", "fit")] == [8.0, 5.0, 30.0, 12.0, 5.0]
# The settings of the stroke are in the popover of the header, as those of
# Blender's own tools: drawn without fault in a layout of a panel.
draw_tool = next(item for item in tools if item.idname == "openclare.loops")
assert "extra" in __import__("inspect").signature(draw_tool.draw_settings).parameters
assert "extra" in __import__("inspect").signature(openclare.mesh_overlay.draw.OPENCLARE_TL_loop_draw.draw_settings).parameters
# One snap, to the hard edges, a checkbox: Ridge and Valley are no more.
assert draw_properties["edge_snap"].type == "BOOLEAN" and "snap" not in draw_properties.keys()
# Snap to Hard Edges is stable: checked, it is on at every level.
class Checked:
    edge_snap = True
hooks = openclare.mesh_overlay.hooks
for level in ("STABLE", "BETA", "ALPHA"):
    openclare.remesh.experimental.assumed = level
    assert hooks.edge_snap(Checked), level
openclare.remesh.experimental.assumed = "ALPHA"
print("EDGE SNAP: stable, on when checked at every level")
# Pull to Hard Edges is Alpha: in the column of the curves, and in its
# menu, only while those are shown.
tool_state = openclare.mesh_overlay.tool_state
pull_mode, filter_of = tool_state.MODES["PULL"], tool_state.select_filter
tool_state.select_filter = lambda _context: "CURVES"
for level, shown in (("STABLE", False), ("BETA", False), ("ALPHA", True)):
    openclare.remesh.experimental.assumed = level
    column = [mode for block in tool_state.blocks(bpy.context) for mode in block]
    assert tool_state.mode_shown(pull_mode) == shown and (pull_mode in column) == shown, level
    assert tool_state.MODES["SLIDE"] in column, level
tool_state.select_filter = filter_of
openclare.remesh.experimental.assumed = "ALPHA"
print("PULL TO HARD EDGES: Alpha, out of the column while the Alpha features are hidden")
# Draw Loop and Edit Loop have no key of their own (docs/MESH_OVERLAY.md GES-04): the
# snaps and their radius are set in the header; the keys are
# those of the curves, V the types of the handles among them.
for mode in (openclare.mesh_overlay.draw.OPENCLARE_TL_loop_draw, openclare.mesh_overlay.edit.OPENCLARE_TL_loop_edit):
    assert [entry[1]["type"] for entry in mode.bl_keymap] == ["LEFTMOUSE"], mode
curve_keys = {entry[1]["type"]: entry for entry in openclare.mesh_overlay.keyboard.OPENCLARE_TL_loops_keyboard.bl_keymap
              if not any(entry[1].get(key) for key in ("shift", "ctrl", "alt"))}
assert dict(curve_keys["V"][2]["properties"])["name"] == "OPENCLARE_MT_handle_type"
assert hasattr(bpy.ops.object, "openclare_handle_type") and hasattr(bpy.types, "OPENCLARE_MT_handle_type")
# The hard edges the snap keeps to: the twelve of a cube, and those of
# the box only once its faces are cut in four (a sharp mark or a border
# counts too: test_edge_snap.py).
import bmesh  # noqa: E402

box = bpy.data.objects.new("Edges of a box", bpy.data.meshes.new("Edges of a box"))
bpy.context.collection.objects.link(box)
made = bmesh.new()
bmesh.ops.create_cube(made, size=2.0)
made.to_mesh(box.data)
openclare.base.mesh_surface.SURFACE["key"] = None
assert len(openclare.base.mesh_surface.HardEdges(bpy.context, box).edges) == 12
bmesh.ops.subdivide_edges(made, edges=made.edges[:], cuts=1, use_grid_fill=True)
made.to_mesh(box.data)
made.free()
box.data.update()
hard = openclare.base.mesh_surface.HardEdges(bpy.context, box)
assert len(box.data.edges) > 24 and len(hard.edges) == 24, (len(box.data.edges), len(hard.edges))
for a, b in hard.edges:
    for vertex in (hard.positions[a], hard.positions[b]):
        assert sum(abs(abs(c) - 1.0) < 1e-6 for c in vertex) >= 2, vertex
print("EDGE SNAP the", len(hard.edges), "edges of a box cut in four, none inside its faces")
# Hard edges given (as those found on the forms) take the place of the folds:
# the box has neither a sharp mark nor a border, so only the edge given is
# left; given by a hook, they are read again when its key changes.
import numpy  # noqa: E402

given = (numpy.array([(0.0, 0.0, 1.0), (0.5, 0.0, 1.0)]), numpy.array([(0, 1)]))
hard = openclare.base.mesh_surface.HardEdges(bpy.context, box, given)
assert len(hard.edges) == 1 and tuple(hard.positions[hard.edges[0][1]]) == (0.5, 0.0, 1.0), hard.edges
openclare.base.mesh_surface.SURFACE["key"] = None
assert len(openclare.base.mesh_surface.hard_edges(bpy.context, box, lambda owner: ("forms", lambda: given)).edges) == 1
assert len(openclare.base.mesh_surface.hard_edges(bpy.context, box, lambda owner: None).edges) == 24
assert len(openclare.base.mesh_surface.hard_edges(bpy.context, box).edges) == 24
print("EDGE SNAP edges given take the place of the folds; read again when what gives them changes")
bpy.data.objects.remove(box)


def snap_pixels(snap):
    """How many pixels the circle of the snap `snap` (and its name) takes,
    drawn round the middle of an image of 120 by 80."""
    import gpu as gpu_module
    import numpy

    offscreen = gpu_module.types.GPUOffScreen(120, 80)
    with offscreen.bind():
        framebuffer = gpu_module.state.active_framebuffer_get()
        framebuffer.clear(color=(0.0, 0.0, 0.0, 1.0))
        with gpu_module.matrix.push_pop(), gpu_module.matrix.push_pop_projection():
            gpu_module.matrix.load_identity()
            gpu_module.matrix.load_projection_matrix(mathutils.Matrix((
                (2.0 / 120, 0.0, 0.0, -1.0), (0.0, 2.0 / 80, 0.0, -1.0), (0.0, 0.0, -1.0, 0.0), (0.0, 0.0, 0.0, 1.0))))
            openclare.mesh_overlay.draw.draw_snap(None, (40.0, 40.0), 15.0, snap, (0.0, 0.85, 1.0, 1.0), size=(120, 80))
        pixels = numpy.array(framebuffer.read_color(0, 0, 120, 80, 4, 0, "FLOAT").to_list()).reshape(80, 120, 4)
    offscreen.free()
    lit = pixels[:, :, 2] > 0.2
    return int(lit[:, :58].sum()), int(lit[:, 58:].sum())


try:
    import gpu as gpu_started  # noqa: E402

    # Blender 4.5 has no gpu.init(): without a window it draws nothing, and says so below.
    if hasattr(gpu_started, "init"):
        gpu_started.init()
    ring_none, word_none = snap_pixels(False)
    ring_ridge, word_ridge = snap_pixels(True)
    print("SNAP CURSOR circle of", ring_none, "pixels dashed,", ring_ridge, "whole; its name", word_none, "and",
          word_ridge, "pixels")
    assert 0 < ring_none < ring_ridge, (ring_none, ring_ridge)
    assert word_none == 0 and word_ridge > 20, (word_none, word_ridge)
except SystemError as error:
    print("SNAP CURSOR not drawn off screen:", error)
print("TARGET the selected active mesh; a curve active, or nothing selected: the cursor says no")
# The surface the strokes are laid on: a ray from outside the ball reaches it
# at its radius; the tree is kept while the shape stays as it is.
tree = openclare.base.mesh_surface.surface_tree(bpy.context, ball)
location, _, _, _ = tree.ray_cast((0.0, 0.0, 5.0), (0.0, 0.0, -1.0))
assert location is not None and abs(location.z - 1.0) < 0.02, location
assert openclare.base.mesh_surface.surface_tree(bpy.context, ball) is tree
# The tree is built again when the shape changes, and only then.
ball.data.vertices[0].co.z += 0.01
ball.data.update()
assert openclare.base.mesh_surface.surface_tree(bpy.context, ball) is not tree, "the tree outlived a change of the shape"
ball.data.vertices[0].co.z -= 0.01
ball.data.update()
tree = openclare.base.mesh_surface.surface_tree(bpy.context, ball)
assert openclare.base.mesh_surface.surface_tree(bpy.context, ball) is tree
assert abs(openclare.base.mesh_surface.step_of(ball) - 0.01 * 2 * 3 ** 0.5) < 1e-3, openclare.base.mesh_surface.step_of(ball)
# The loop drawn above is one that can be taken up again.
found = openclare.mesh_overlay.draw.drawn_loops(ball)
assert len(found) == 1 and found[0][0] == 0 and found[0][2], found
project.items.clear()

# What Ring Loop makes of a cut: the plane of a line across the ball at a
# height of -0.4 cuts it in one closed loop, made a closed loop of few
# control points on it.
surface = openclare.base.mesh_surface.cut_surface(bpy.context, ball)
assert openclare.base.mesh_surface.cut_surface(bpy.context, ball) is surface, "the triangles were read again"
loops = openclare.base.mesh_surface.cut_loops(surface, (0.0, 0.0, -0.4), (0.0, 0.0, 1.0))
loop, gap = openclare.base.cut.nearest_loop(loops, (0.0, -0.9, -0.4))
assert len(loops) == 1 and loop[1] and gap < 0.05, [(len(p), c) for p, c in loops]
# The same cut made by the thread of Ring Loop, away from Blender.
cutter = openclare.mesh_overlay.draw.Cutter(surface, 0.05)
cutter.ask(1, ((0.0, 0.0, -0.4), (0.0, 0.0, 1.0)), (0.0, -0.9, -0.4))
for _ in range(500):
    done = cutter.take()
    if done is not None:
        break
    time.sleep(0.01)
cutter.close()
assert done is not None and done[0] == 1 and done[1][1] is None and len(done[1][0]) == len(loop[0]), done
step = openclare.base.mesh_surface.step_of(ball)
ring = openclare.base.trace.resampled([tuple(point) for point in loop[0]], step, closed=True)
belt = openclare.mesh_overlay.loops.add(ball.data, ring, True, (True, False))
openclare.mesh_overlay.loops.made_curve(bpy.context, ball, belt, ring, True, step)
# Fitted in space but laid rolled on the surface, a ring takes a few more
# control points than a fit made on the surface would (SUR-20 of SURFACE_BEZIER).
assert belt.closed and belt.sharp and 2 <= len(belt.controls) <= 6, len(belt.controls)
print("CUT a loop of", len(loop[0]), "points round the ball, made", len(belt.controls), "control points")
project.items.clear()


# Curve objects of an openclare of before the loops (docs/CURVE_EDITING.md,
# CUR-23): two circles held on the ball by a Shrinkwrap, children of it,
# their marks kept as the file kept them. A remesh no longer reads them;
# Convert Curves to Loops makes them loops of its mesh, their points and marks
# kept, and takes the curve objects away. A curve child of the ball that
# openclare did not make is left alone.
def remeshed_ball():
    alone(ball)
    assert bpy.ops.object.openclare_remesh() == {"FINISHED"}
    result = bpy.context.active_object
    made = sorted(tuple(round(c, 5) for c in vertex.co) for vertex in result.data.vertices)
    sharp = sorted(sorted(tuple(round(c, 5) for c in result.data.vertices[v].co) for v in edge.vertices)
                   for edge in result.data.edges if edge.use_edge_sharp)
    bpy.data.objects.remove(result)
    return made, sharp


def old_circle(height, marks):
    bpy.ops.curve.primitive_bezier_circle_add(radius=1.1, location=(4.0, 0.0, height))
    circle = bpy.context.active_object
    circle.data.resolution_u = 16
    circle.modifiers.new("on the ball", "SHRINKWRAP").target = ball
    circle.parent = ball
    circle.matrix_parent_inverse = ball.matrix_world.inverted()
    if marks is not None:
        circle["openclare_curve"] = {"sharp": marks[0], "seam": marks[1]}
    return circle


settings.quads, settings.adaptive_size = 600, 0.0
without, _ = remeshed_ball()
old = [old_circle(0.3, (False, False)), old_circle(-0.3, (True, True))]
other = old_circle(0.6, None)
assert openclare.mesh_overlay.loops.old_curves(ball) == old
assert remeshed_ball()[0] == without, "a remesh still reads the curve objects"
curves, marks = openclare.mesh_overlay.loops.old_curves_of(ball)
alone(ball)
assert bpy.ops.object.openclare_curves_to_loops() == {"FINISHED"}
assert openclare.mesh_overlay.loops.old_curves(ball) == [] and other.parent == ball, "the curves are still there, or another went"
bpy.data.objects.remove(other)
assert len(project.items) == len(curves) == 2
for loop, (points, closed), marked in zip(project.items, curves, marks):
    assert loop.closed == closed and openclare.mesh_overlay.loops.marks_of(loop) == marked
    assert (openclare.mesh_overlay.loops.points_of(loop) == points).all(), "the points of the loop are not those of the curve"
assert all(abs(float((point ** 2).sum()) ** 0.5 - 1.0) < 0.02 for point in curves[0][0]), "the circle is not on the ball"
assert openclare.mesh_overlay.loops.summary(project) == "2 curves: 2 closed, 0 open", openclare.mesh_overlay.loops.summary(project)
assert openclare.mesh_overlay.panels.OPENCLARE_PT_loops.bl_parent_id == "OPENCLARE_PT_mesh_overlays"
with_loops, sharp_with_loops = remeshed_ball()
print("LOOPS 2 curves made loops:", len(with_loops), "vertices,", len(sharp_with_loops), "sharp edges along the belt")
assert len(sharp_with_loops) >= 12, "the sharp loop has no sharp edges"
# As in the outliner: a loop hidden is still remeshed, but no tool takes it;
# one taken out of the remesh is not sent, and its quads are not laid.
belt = next(index for index, loop in enumerate(project.items) if loop.sharp)
project.items[belt].hide = True
assert len(openclare.bridge.loops_of(ball.data)[0]) == 2
assert belt not in [index for index, _, _ in openclare.mesh_overlay.draw.drawn_loops(ball)], "a hidden loop is taken up"
assert openclare.mesh_overlay.loops.summary(project) == "2 curves: 2 closed, 0 open, 1 hidden", openclare.mesh_overlay.loops.summary(project)
project.items[belt].hide = False
project.items[belt].use = False
curves_left, marks_left = openclare.bridge.loops_of(ball.data)
assert len(curves_left) == 1 and not marks_left[0][0], "the loop taken out is still sent"
assert openclare.bridge.names_of(ball.data) == [loop.name for loop in project.items if loop.use]
assert openclare.remesh.loop_rows.quads_along(bpy.context, ball)[belt] is None, "quads are laid along a loop taken out"
_, sharp_without = remeshed_ball()
assert not sharp_without, "the loop taken out still marks edges sharp"
project.items[belt].use = True
import numpy  # noqa: E402

# Mirrored as the Mirror modifier does, across the planes of the object it
# does not cross: an arc on the side x > 0, mirrored on X and Y, makes three
# more lines, each with the marks of the loop; the belt crosses both planes
# and is its own mirror.
arc = openclare.mesh_overlay.loops.add(ball.data, [(math.cos(t), 0.2 + 0.5 * math.sin(t), 0.0) for t in (0.3, 0.5, 0.7, 0.9)],
                          False, (False, True), "Arc")
arc.mirror = (True, True, False)
project.items[belt].mirror = (True, True, True)
assert openclare.mesh_overlay.loops.crossed(openclare.mesh_overlay.loops.points_of(arc)) == (False, False, False)
# The belt, at z = -0.3, crosses x = 0 and y = 0: mirrored on Z only.
assert openclare.mesh_overlay.loops.mirrors(project.items[belt]) == [(2,)], openclare.mesh_overlay.loops.mirrors(project.items[belt])
project.items[belt].mirror = (True, True, False)
assert openclare.mesh_overlay.loops.mirrors(project.items[belt]) == [], "the belt is mirrored onto itself"
lines, marked = openclare.bridge.loops_of(ball.data)
assert len(lines) == 2 + 4 and marked[-1] == (False, True), (len(lines), marked)
assert (lines[-1][0] == openclare.mesh_overlay.loops.points_of(arc) * numpy.array([-1.0, -1.0, 1.0], numpy.float32)).all()
names = openclare.bridge.names_of(ball.data)
assert names[-3:] == ["Arc (mirror X)", "Arc (mirror Y)", "Arc (mirror XY)"], names
row = openclare.remesh.loop_rows.quads_along(bpy.context, ball)[len(project.items) - 1]
assert len(row["mirrors"]) == 3 and row["mirrors"][0]["edges"] == row["edges"], "the mirrors have not their quads"
project.items[belt].mirror = (False, False, False)
project.items.remove(len(project.items) - 1)
# A loop sculpted off the surface is laid on it again by the engine.
belt_loop = next(loop for loop in project.items if loop.sharp)
belt_loop.points.foreach_set("co", (openclare.mesh_overlay.loops.points_of(belt_loop) * 1.02).reshape(-1))
_, sharp_off = remeshed_ball()
assert len(sharp_off) >= 12, "a loop a little off the surface is lost"
# Seen on the ball, and on a result of it.
alone(ball)
assert openclare.mesh_overlay.loops.owner_shown(bpy.context) == ball
assert bpy.ops.object.openclare_loops_clear() == {"FINISHED"} and not project.items


# The quads along the loops: a loop round the equator of the
# ball, of radius r = 1, has 2πr / h edges round it, h the quad size of the
# project, the size the shape calls for once the engine has read it; a
# second loop closer than h is red on the side facing the other, one further
# away is not.
def latitude(height, count=360):
    ring = (1.0 - height ** 2) ** 0.5
    return [(ring * math.cos(2 * math.pi * k / count), ring * math.sin(2 * math.pi * k / count), height)
            for k in range(count)]


def quads_now():
    """The rows and the size field once the sizes of the shape are read: the
    first rows, laid with one size, ask for them, in a thread. The updates
    of Blender come first: a loop added here is a change of the mesh it
    counts, as one drawn by a tool is not."""
    bpy.context.view_layer.update()
    rows = openclare.remesh.loop_rows.quads_along(bpy.context, ball)
    # A measure at work for an earlier shape is taken in, and asks again.
    while openclare.remesh.shape_sizes.STATE["thread"] is not None:
        openclare.remesh.shape_sizes.wait()
        rows = openclare.remesh.loop_rows.quads_along(bpy.context, ball)
    return rows, openclare.remesh.loop_rows.size_field(bpy.context, ball)


equator = openclare.mesh_overlay.loops.add(ball.data, latitude(0.0), True, (False, False))
settings.target, settings.quads = "COUNT", 600
# Before the shape is read: one size, the edge of as many equal squares.
openclare.remesh.shape_sizes.forget()
before = openclare.remesh.loop_rows.size_field(bpy.context, ball)
assert before.sizes is None and "everywhere, until the shape is read" in before.said(), before.said()
rows, field = quads_now()
assert field.sizes is not None and "as the shape calls for" in field.said(), field.said()
round_it = 2 * math.pi / field.uniform
print("LOOP QUADS", field.said(), ", one size %.4f:" % field.uniform, rows[0]["edges"], "edges round, 2πr/h = %.1f" % round_it)
# A ball bends the same everywhere: the sizes of its shape are about the one size.
assert abs(rows[0]["edges"] - round_it) <= 0.1 * round_it and not rows[0]["red_left"].any() and not rows[0]["red_right"].any()
assert openclare.remesh.loop_rows.row_text(rows[0]) == f"{rows[0]['edges']} round"
# With Sizes: the Largest, 0.1, everywhere, the ball bending less than 12
# quads round, Quads per Turn, ask for.
shape(settings, "organic")
settings.target, settings.largest_quad, settings.smallest_share, settings.adaptive_size = "SIZE", 0.1, 50.0, 0.0
rows, field = quads_now()
assert abs(field.uniform - 0.1) < 1e-6 and "0.1 to 0.1, as the shape calls for" in field.said(), field.said()
print("LOOP QUADS sized:", field.said(), ";", rows[0]["edges"], "edges round, 2πr/h = %.1f" % (2 * math.pi / 0.1))
assert abs(rows[0]["edges"] - 2 * math.pi / 0.1) <= 3, rows[0]["edges"]
# The sizes are the engine's, not one size: with a number asked for and a
# density painted, 1 on the top half of the ball and 0 below, a Factor of 4
# makes the quads of the top half about half as large, and a loop round it
# has about twice the edges of the same loop below.
settings.target = "COUNT"
top = ball.vertex_groups.new(name="top")
top.add([vertex.index for vertex in ball.data.vertices if vertex.co.z > 0.0], 1.0, "REPLACE")
settings.density_group, settings.density_factor = "top", 4.0
project.items.remove(0)
for height in (0.5, -0.5):
    openclare.mesh_overlay.loops.add(ball.data, latitude(height), True, (False, False))
rows, field = quads_now()
print("LOOP QUADS painted:", field.said(), ";", rows[0]["edges"], "edges round above,", rows[1]["edges"], "below")
assert 1.6 <= rows[0]["edges"] / rows[1]["edges"] <= 2.4, (rows[0]["edges"], rows[1]["edges"], field.said())
settings.density_group = ""
ball.vertex_groups.remove(top)
project.items.clear()
equator = openclare.mesh_overlay.loops.add(ball.data, latitude(0.0), True, (False, False))
settings.target = "SIZE"
# A second loop 0.05 above: red between the two; 0.4 above, not.
for height, red in ((0.05, True), (0.4, False)):
    beside = openclare.mesh_overlay.loops.add(ball.data, latitude(height), True, (False, False))
    rows, _ = quads_now()
    reds = [bool(row["red_left"].any() or row["red_right"].any()) for row in rows]
    print("LOOP QUADS a second loop at height", height, "red:", reds)
    assert reds == [red, red], reds
    project.items.remove(len(project.items) - 1)
# An open loop: two ends, each needing a pole.
project.items.remove(0)
openclare.mesh_overlay.loops.add(ball.data, latitude(0.0)[:90], False, (False, False))
rows, _ = quads_now()
assert len(rows[0]["ends"]) == 2 and openclare.remesh.loop_rows.row_text(rows[0]).endswith("2 ends")
project.items.clear()
settings.target, settings.largest_quad, settings.smallest_share = "COUNT", 0.0, 100.0 / openclare.remesh.settings.SIZE_RANGE

# A stroke of Draw Loop let go: a loop of the mesh
# with the marks of the header, no curve object; a stroke from its end takes
# it up again, and closing it closes the loop.
stroke_points = latitude(0.2)[:120]
openclare.mesh_overlay.draw.kept(bpy.context, ball, stroke_points, False, (True, False), None, 0.01)
assert len(project.items) == 1
assert openclare.mesh_overlay.loops.marks_of(project.items[0]) == (True, False) and not project.items[0].closed
found = openclare.mesh_overlay.draw.drawn_loops(ball)
assert len(found) == 1 and found[0][0] == 0 and len(found[0][1]) >= 12
openclare.mesh_overlay.draw.kept(bpy.context, ball, latitude(0.2), True, (False, False), 0, 0.01)
assert len(project.items) == 1 and project.items[0].closed and len(project.items[0].points) >= 12
# The stroke is a Bezier curve of few control points, its points the line of it.
assert 2 <= len(project.items[0].controls) <= 8, len(project.items[0].controls)
assert openclare.mesh_overlay.loops.marks_of(project.items[0]) == (True, False), "taken up, the loop lost its marks"
# Ring: a cut across the ball made a closed loop.
openclare.mesh_overlay.draw.kept(bpy.context, ball, latitude(-0.3), True, (False, True), None, 0.01)
assert len(project.items) == 2 and project.items[1].closed and project.items[1].seam
# Delete Loop, or the cross of its row in the panel: that loop goes, the
# other stays.
bpy.context.view_layer.objects.active = ball
assert bpy.ops.object.openclare_loop_delete(index=0) == {"FINISHED"}
assert len(project.items) == 1 and project.items[0].seam
print("DRAW LOOPS a stroke made a loop, taken up and closed; a ring made a loop; the first deleted")
project.items.clear()
settings.quads, settings.adaptive_size = 800, 50.0

# Materials: a flat grid whose left third is of another material. The result
# has both, each quad that of the surface under it, and no quad across the
# border between the two.
bpy.ops.mesh.primitive_grid_add(x_subdivisions=24, y_subdivisions=24, size=2.0, location=(8.0, 0.0, 0.0))
sheet = bpy.context.active_object
for name in ("body", "trim"):
    sheet.data.materials.append(bpy.data.materials.new(name))
border = -1.0 + 2.0 * 8 / 24
for polygon in sheet.data.polygons:
    polygon.material_index = int(polygon.center.x < border)
alone(sheet)
settings.quads, settings.adaptive_size = 400, 0.0
assert bpy.ops.object.openclare_remesh() == {"FINISHED"}
mesh = bpy.context.active_object.data
# Those of the file, not the copies Blender evaluates (blender/test_result_materials.py).
assert list(mesh.materials) == [bpy.data.materials["body"], bpy.data.materials["trim"]], list(mesh.materials)
used = {polygon.material_index for polygon in mesh.polygons}
assert used == {0, 1}, f"materials used: {used}"
for polygon in mesh.polygons:
    xs = [mesh.vertices[v].co.x for v in polygon.vertices]
    left, right = all(x <= border + 1e-5 for x in xs), all(x >= border - 1e-5 for x in xs)
    assert left or right, f"a quad from {min(xs):.3f} to {max(xs):.3f} is across the border at {border:.3f}"
    assert polygon.material_index == int(left), "a quad has the material of the other side"
print("MATERIALS", len(mesh.polygons), "quads,", sum(p.material_index for p in mesh.polygons), "of the second material")
# Not asked for: the result has no material.
settings.export_materials = False
alone(sheet)
assert bpy.ops.object.openclare_remesh() == {"FINISHED"}
assert len(bpy.context.active_object.data.materials) == 0
settings.export_materials = True
settings.quads, settings.adaptive_size = 800, 50.0

# A ring of wire beside a ball, in one object. The ring is thin all along:
# asked for a number of quads, the engine gives it those its thickness
# calls for out of that number.
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=1.0, location=(12.0, 0.0, 0.0))
body = bpy.context.active_object
bpy.ops.mesh.primitive_torus_add(
    major_radius=0.5, minor_radius=0.01, major_segments=96, minor_segments=12, location=(15.0, 0.0, 0.0)
)
wire = bpy.context.active_object
alone(body)
wire.select_set(True)
bpy.ops.object.join()
body = bpy.context.active_object
settings.quads, settings.adaptive_size = 600, 0.0
alone(body)
assert bpy.ops.object.openclare_remesh() == {"FINISHED"}
kept = len(bpy.context.active_object.data.polygons)
# The number asked for is kept; the wire has the quads its thickness calls
# for, taken from the ball, which keeps half of the number.
assert openclare.remesh.report.last_report["thin_pieces"] == "1", openclare.remesh.report.last_report
assert 540 <= kept <= 660, kept
assert 250 <= int(openclare.remesh.report.last_report["quads_for_thin_pieces"]) <= 330, openclare.remesh.report.last_report
on_the_wire = sum(1 for polygon in bpy.context.active_object.data.polygons if polygon.center.x > 2.0)
assert on_the_wire > 250, on_the_wire

# Sizes asked for instead of a number. None set: the Largest is given the
# edge of as many squares as Quads, and shown; a 0 typed is too. The
# Smallest is an eighth of it.
alone(body)
assert settings.target == "COUNT" and settings.largest_quad == 0.0
settings.target = "SIZE"
filled = openclare.remesh.settings.size_of_quads(body, bpy.context.evaluated_depsgraph_get())
assert filled > 0.0 and abs(settings.largest_quad - filled) < 1e-6, (settings.largest_quad, filled)
assert abs(settings.smallest_share - 100.0 / openclare.remesh.settings.SIZE_RANGE) < 1e-6
settings.largest_quad = 0.0
assert abs(settings.largest_quad - filled) < 1e-6, settings.largest_quad
# Sizes set: given to the engine as lengths of the mesh, and the number of
# quads is what the shape calls for.
alone(body)
largest, smallest = 0.13, 0.13 / 8.0
settings.largest_quad, settings.smallest_share = largest, 100.0 * smallest / largest
assert bpy.ops.object.openclare_remesh() == {"FINISHED"}
sized = bpy.context.active_object
report = dict(openclare.remesh.report.last_report)
assert "quads_asked" not in report, report
assert abs(float(report["largest_asked"]) - largest) < 1e-6, report
made, wanted = len(sized.data.polygons), float(report["quads_wanted"])
assert wanted > 1000 and abs(made / wanted - 1.0) < 0.15, (made, wanted)
# Twice the size, the object scaled by two: the same mesh is asked for.
body.scale = (2.0, 2.0, 2.0)
bpy.context.view_layer.update()
settings.largest_quad = 2.0 * largest
alone(body)
assert bpy.ops.object.openclare_remesh() == {"FINISHED"}
assert abs(float(openclare.remesh.report.last_report["largest_asked"]) - largest) < 1e-6, openclare.remesh.report.last_report
assert len(bpy.context.active_object.data.polygons) == made
body.scale = (1.0, 1.0, 1.0)
bpy.context.view_layer.update()
# Larger quads make fewer of them.
settings.largest_quad = 2.0 * largest
alone(body)
assert bpy.ops.object.openclare_remesh() == {"FINISHED"}
assert len(bpy.context.active_object.data.polygons) < 0.5 * made
settings.target, settings.largest_quad, settings.smallest_share = "COUNT", 0.0, 100.0 / openclare.remesh.settings.SIZE_RANGE
settings.quads, settings.adaptive_size = 800, 50.0

# Density from Shape: the density the shape calls for, written as a vertex
# group and made the Density, Adaptive Size switched off. Remeshed with it,
# the quads are where Adaptive Size put them. An ellipsoid, flat round its
# middle and bent tightly at its tips, with Adaptive Size at 100 %.
import numpy  # noqa: E402
from mathutils.kdtree import KDTree

bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=48, location=(0.0, 30.0, 0.0))
ellipsoid = bpy.context.active_object
ellipsoid.scale = (4.0, 1.0, 0.6)
bpy.ops.object.transform_apply(scale=True)
alone(ellipsoid)
shape(settings, "organic")
settings.target, settings.quads, settings.adaptive_size = "COUNT", 1500, 100.0
settings.density_group, settings.density_factor = "", 16.0
evaluated = ellipsoid.evaluated_get(bpy.context.evaluated_depsgraph_get())
seen = [vertex.co.copy() for vertex in evaluated.to_mesh().vertices]
evaluated.to_mesh_clear()


def sizes_round(result):
    """The edge of the quads round each vertex of the ellipsoid: the square
    root of the mean area of the nine quads nearest to it."""
    polygons = result.data.polygons
    tree = KDTree(len(polygons))
    for polygon in polygons:
        tree.insert(polygon.center, polygon.index)
    tree.balance()
    areas = numpy.array([polygon.area for polygon in polygons])
    return numpy.sqrt([areas[[index for _, index, _ in tree.find_n(point, 9)]].mean() for point in seen])


def remeshed_sizes():
    alone(ellipsoid)
    assert bpy.ops.object.openclare_remesh() == {"FINISHED"}
    return len(bpy.context.active_object.data.polygons), sizes_round(bpy.context.active_object)


adaptive_count, adaptive = remeshed_sizes()
settings.adaptive_size = 0.0
uniform_count, uniform = remeshed_sizes()
settings.adaptive_size = 100.0
alone(ellipsoid)
assert "UNDO" in openclare.remesh.density.OPENCLARE_OT_density_from_shape.bl_options
assert bpy.ops.object.openclare_density_from_shape() == {"FINISHED"}
assert "openclare density" in ellipsoid.vertex_groups
assert settings.density_group == "openclare density" and settings.adaptive_size == 0.0
assert settings.shape_adaptive_size == 100.0 and settings.quads_around == 6
assert settings.quads_per_turn == 0 and settings.shape_quads_per_turn == 12
weights = numpy.zeros(len(ellipsoid.data.vertices))
for vertex in ellipsoid.data.vertices:
    assert len(vertex.groups) == 1, "a vertex left out of the group"
    weights[vertex.index] = vertex.groups[0].weight
xs = numpy.array([vertex.co.x for vertex in ellipsoid.data.vertices])
# Weight 1 for the smallest quads, as painted: the tips, not the middle.
assert weights.min() < 0.01 and weights[abs(xs) > 3.5].mean() > weights[abs(xs) < 1.0].mean() + 0.2, weights
grouped_count, grouped = remeshed_sizes()
logs = numpy.log(adaptive)


def tips_over_middle(sizes):
    """The edge of the quads at the tips over that round the middle."""
    return sizes[abs(xs) > 3.5].mean() / sizes[abs(xs) < 1.0].mean()


follows = numpy.corrcoef(logs, numpy.log(grouped))[0, 1]
print(
    "DENSITY FROM SHAPE quads %d adaptive, %d from the group, %d uniform; correlation of the log of the local "
    "size with Adaptive Size: %.3f from the group, %.3f uniform; tips over middle: %.3f adaptive, %.3f from the "
    "group, %.3f uniform"
    % (adaptive_count, grouped_count, uniform_count, follows, numpy.corrcoef(logs, numpy.log(uniform))[0, 1],
       tips_over_middle(adaptive), tips_over_middle(grouped), tips_over_middle(uniform))
)
# The engine does not lay out the same quads at every run (some 4 % more or
# fewer, run to run, for the same settings): the bounds leave room for that.
# Measured over ten runs: within 3.5 % of the number, a correlation of 0.984
# or more, tips over middle within 3 % of that of Adaptive Size, uniform 22 %
# or more above it.
assert abs(grouped_count / adaptive_count - 1.0) < 0.08, (grouped_count, adaptive_count)
assert follows > 0.97, follows
assert abs(tips_over_middle(grouped) / tips_over_middle(adaptive) - 1.0) < 0.06
assert tips_over_middle(uniform) > 1.15 * tips_over_middle(adaptive), "the ellipsoid does not tell them apart"
# Pressed again, Adaptive Size now off: the shape is read as it was, with the
# Adaptive Size it had; the group is replaced, not added to.
alone(ellipsoid)
assert bpy.ops.object.openclare_density_from_shape() == {"FINISHED"}
again = numpy.array([ellipsoid.vertex_groups["openclare density"].weight(v) for v in range(len(weights))])
assert numpy.abs(again - weights).max() < 0.01 and len(ellipsoid.vertex_groups) == 1
# With Sizes, the largest asked for is the weight 0. With a Factor of 2, the
# tips ask for smaller quads than it gives: their weight stays at 1.
settings.target, settings.density_factor = "SIZE", 2.0
corners = [ellipsoid.matrix_world @ mathutils.Vector(corner) for corner in ellipsoid.bound_box]
diagonal = max((a - b).length for a in corners for b in corners)
settings.largest_quad, settings.smallest_share = diagonal / 40.0, 100.0 / 8.0
alone(ellipsoid)
assert bpy.ops.object.openclare_density_from_shape() == {"FINISHED"}
sized = numpy.array([ellipsoid.vertex_groups["openclare density"].weight(v) for v in range(len(weights))])
assert sized.max() == 1.0 and sized.min() < 0.01, (sized.min(), sized.max())
# A factor of 1 has the paint do nothing: refused.
settings.density_factor = 1.0
try:
    bpy.ops.object.openclare_density_from_shape()
    raise AssertionError("a factor of 1 went unnoticed")
except RuntimeError as error:
    assert "Factor" in str(error), error
# Under modifiers that make other vertices, each vertex of the object takes
# the weight of the nearest one seen.
settings.target, settings.density_factor = "COUNT", 16.0
subdivided = ellipsoid.modifiers.new("subdivided", "SUBSURF")
subdivided.levels = 1
bpy.context.view_layer.update()
alone(ellipsoid)
assert bpy.ops.object.openclare_density_from_shape() == {"FINISHED"}
under = numpy.array([ellipsoid.vertex_groups["openclare density"].weight(v) for v in range(len(weights))])
assert numpy.abs(under - weights).mean() < 0.05, numpy.abs(under - weights).mean()
ellipsoid.modifiers.remove(subdivided)
settings.density_group, settings.adaptive_size = "", 50.0
settings.target, settings.largest_quad, settings.smallest_share = "COUNT", 0.0, 100.0 / openclare.remesh.settings.SIZE_RANGE
settings.quads, settings.density_factor = 800, 4.0

# Nothing to remesh: said, not crashed.
bpy.ops.object.empty_add()
assert not bpy.ops.object.openclare_remesh.poll()

# Each object keeps its own settings.
bpy.ops.mesh.primitive_cube_add(location=(30.0, 0.0, 0.0))
first = bpy.context.active_object
bpy.ops.mesh.primitive_cube_add(location=(33.0, 0.0, 0.0))
second = bpy.context.active_object
first.openclare.quads, second.openclare.quads = 200, 500
shape(first.openclare, "hard-surface")
assert second.openclare.quads_around == 6 and first.openclare.quads == 200

# The panel is in the Properties editor, on the tab of the modifiers, with
# the stack: for an object to remesh, its settings; for a result, what it
# comes from. The Mesh Overlays stay on the tab of the mesh.
blocks = (openclare.remesh.panels.OPENCLARE_PT_input, openclare.remesh.panels.OPENCLARE_PT_engine, openclare.remesh.panels.OPENCLARE_PT_output, openclare.remesh.panels.OPENCLARE_PT_go)
panels = (openclare.remesh.panels.OPENCLARE_PT_panel, *blocks)
assert all((p.bl_space_type, p.bl_context) == ("PROPERTIES", "modifier") for p in panels)
assert openclare.mesh_overlay.panels.OPENCLARE_PT_mesh_overlays.bl_context == "data"
assert not hasattr(bpy.types, "VIEW3D_PT_openclare") and all(p.bl_region_type == "WINDOW" for p in panels)
alone(second)
second.openclare.quads = 500
# Not set up yet (Enable Remesh Project): the panel has its button, not its blocks.
assert openclare.remesh.results.is_source(bpy.context) and not any(block.poll(bpy.context) for block in blocks)
openclare.remesh.setup.enable(second, openclare.remesh.setup.default_answers())
# Start Default seeks no hard edge: the cube has no curve.
assert not len(second.data.mesh_overlays.items)
# The tests ask for numbers of quads.
second.openclare.target = "COUNT"
second.openclare.quads = 500
assert all(block.poll(bpy.context) for block in blocks)
# Read on the object, done by the engine, what comes out, then the button.
assert [block.bl_order for block in blocks] == [0, 1, 2, 3]
assert openclare.mesh_overlay.panels.OPENCLARE_PT_loops.bl_parent_id == "OPENCLARE_PT_mesh_overlays"
# The poles are on the result: their panel is under the result's.
assert openclare.remesh.panels.OPENCLARE_PT_poles.bl_parent_id == "OPENCLARE_PT_panel"
assert not bpy.ops.object.openclare_remesh_again.poll()
assert bpy.ops.object.openclare_remesh() == {"FINISHED"}
result = bpy.context.active_object
assert openclare.remesh.results.source_of(result) == second and not openclare.remesh.results.is_source(bpy.context)
# Shaded By Angle by default: smooth, but sharp across the edges of the cube,
# and only there, by a Smooth by Angle modifier: no edge of the mesh is
# marked for it. Flat and Smooth as they say.
assert not any(edge.use_edge_sharp for edge in result.data.edges)
assert [modifier.name for modifier in result.modifiers] == [openclare.remesh.result.SMOOTH_BY_ANGLE], list(result.modifiers)
mesh = result.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
sharp = [edge for edge in mesh.edges if edge.use_edge_sharp]
assert all(face.use_smooth for face in mesh.polygons) and len(sharp) >= 12, len(sharp)
faces_of = {}
for face in mesh.polygons:
    for key in face.edge_keys:
        faces_of.setdefault(key, []).append(face.normal)
angle = second.openclare.hard_edge_angle
for edge in mesh.edges:
    normals = faces_of[edge.key]
    bent = len(normals) == 2 and normals[0].angle(normals[1]) > angle + 1e-3
    straight = len(normals) == 2 and normals[0].angle(normals[1]) < angle - 1e-3
    assert not (bent and not edge.use_edge_sharp) and not (straight and edge.use_edge_sharp), edge.key
print("SHADING By Angle: %d sharp edges on the cube of %d quads" % (len(sharp), len(mesh.polygons)))
result.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh_clear()
mesh = result.data
openclare.remesh.result.shade(mesh, "FLAT")
assert not any(face.use_smooth for face in mesh.polygons)
openclare.remesh.result.shade(mesh, "SMOOTH")
assert all(face.use_smooth for face in mesh.polygons)
assert not any(block.poll(bpy.context) for block in blocks)
# How it went is kept on the result, and said by its panel.
told = result[openclare.remesh.report.REPORT]
assert int(told["quads"]) == len(result.data.polygons), dict(told)
lines = openclare.remesh.report.report_lines(told)
assert lines[0][0].startswith(f"{len(result.data.polygons)} quads in "), lines

# Remeshed again, with the settings the original has now, in place: the
# same object, name and place, a new mesh.
made_before = len(result.data.polygons)
result.location.x += 1.0
second.openclare.quads = 1500
objects_before = len(bpy.data.objects)
assert bpy.ops.object.openclare_remesh_again() == {"FINISHED"}
assert bpy.context.active_object == result and len(bpy.data.objects) == objects_before
assert len(result.data.polygons) > 2 * made_before and int(result[openclare.remesh.report.REPORT]["quads"]) == len(result.data.polygons)
assert result.location.x == 34.0
assert result.data.name == f"{second.data.name}.quads", result.data.name
# And its original selected from it.
assert bpy.ops.object.openclare_select_original() == {"FINISHED"}
assert bpy.context.active_object == second and not result.select_get()

# A scene of openclare 0.1 kept the settings in the scene, naming the
# object: on opening, that object takes them, and the scene keeps nothing.
legacy = bpy.context.scene.openclare
legacy.source, legacy.quads, legacy.preset, legacy.adaptive_size = first, 1234, "animation", 20.0
openclare.remesh.legacy.adopt_scene_settings(bpy.context.scene)
# The preset it named is turned into its values; its adaptive size is its own.
assert (first.openclare.quads, first.openclare.fewer_irregular, first.openclare.adaptive_size) == (1234, 3.0, 20.0)
assert not first.openclare.is_property_set("preset")
assert second.openclare.quads == 1500, "an object not named took the settings"
assert not legacy.is_property_set("quads") and legacy.source is None
assert bpy.context.view_layer.objects.active == first
# Naming none: each mesh that has no settings of its own takes them.
bpy.ops.mesh.primitive_cube_add(location=(36.0, 0.0, 0.0))
plain = bpy.context.active_object
legacy.quads = 4321
openclare.remesh.legacy.adopt_scene_settings(bpy.context.scene)
assert plain.openclare.quads == 4321 and first.openclare.quads == 1234 and second.openclare.quads == 1500
assert result.openclare.quads != 4321, "a result took settings to remesh"
print("PANEL OK")

# The hard edges shown in the viewport. Drawing needs a window, which there
# is not here: what is drawn is checked, and the steps the timer takes are
# taken by hand, the background thread waited for.
preview = openclare.remesh.preview
wm = bpy.context.window_manager
assert not wm.openclare_show_hard_edges and preview.state.handle is None
bpy.ops.mesh.primitive_cube_add(location=(40.0, 0.0, 0.0))
box = bpy.context.active_object
alone(box)
settings.target, settings.quads = "COUNT", 3000
wm.openclare_show_hard_edges = True


def preview_settles(start=0.0):
    """Takes the steps of the timer until the edges of the object shown are
    found and drawn, or nothing is to be: what a change waits out, the run
    in the background, the drawing. Checks the status on the way: waiting,
    computing, up to date; the lines drawn before dimmed until then."""
    now = start
    preview.step(now)
    assert preview.state.job is None, "the edges were looked for without waiting"
    assert preview.state.status == preview.WAITING, preview.state.status
    assert preview.state.shown is None or preview.state.stale, "lines out of date drawn in full"
    for _ in range(20):
        now += preview.TICK
        preview.step(now)
        if preview.state.job is None and preview.state.status == preview.FAILED:
            # Refused before the engine was called.
            return
        if preview.state.job is not None:
            assert now - start >= preview.QUIET_SETTINGS
            assert preview.state.status == preview.COMPUTING, preview.state.status
            assert preview.status_text() == "Computing\u2026"
            preview.state.job.thread.join()
            assert preview.step(now + 0.01) == preview.TICK, "still busy once the edges are in"
            assert preview.state.job is None and not preview.state.pending
            assert preview.state.status in (preview.CURRENT, preview.FAILED), preview.state.status
            assert not preview.state.stale
            return
    raise AssertionError("the edges were never looked for")


def edges_of(pairs):
    return {tuple(sorted(pair)) for pair in pairs.reshape(-1, 2).tolist()}


preview_settles()
shown = preview.state.shown
assert shown is not None and shown.name == box.name and preview.state.handle is not None, preview.state.error
# The twelve edges of the cube, in the vertices of the object.
cube_edges = {tuple(sorted(edge.vertices)) for edge in box.data.edges}
assert edges_of(shown.kept) == cube_edges and len(shown.left_out) == 0, (edges_of(shown.kept), cube_edges)
assert len(shown.kept_points) == 24 and all(
    abs(abs(c) - 1.0) < 1e-6 for point in shown.kept_points for c in point
), "the lines are not on the edges of the cube"
# Drawn off screen, where this Blender can draw without a window: over a
# grey cube seen from above a corner, the edges kept come out cyan, the
# three at the back hidden behind the faces, those in front not sunk into
# them.
import math

import gpu
import mathutils


def cyan_pixels(with_faces, stale=False):
    import math

    import numpy
    from gpu_extras.batch import batch_for_shader

    size, eye = 200, 6.0
    offscreen = gpu.types.GPUOffScreen(size, size)
    view = mathutils.Matrix.Translation((0.0, 0.0, -eye)) @ (
        mathutils.Matrix.Rotation(math.radians(-55.0), 4, "X") @ mathutils.Matrix.Rotation(math.radians(-45.0), 4, "Z")
    )
    near, far, focal = 0.1, 100.0, 1.0 / math.tan(math.radians(25.0))
    projection = mathutils.Matrix(
        (
            (focal, 0.0, 0.0, 0.0),
            (0.0, focal, 0.0, 0.0),
            (0.0, 0.0, (far + near) / (near - far), 2.0 * far * near / (near - far)),
            (0.0, 0.0, -1.0, 0.0),
        )
    )
    with offscreen.bind():
        framebuffer = gpu.state.active_framebuffer_get()
        framebuffer.clear(color=(0.2, 0.2, 0.2, 1.0), depth=1.0)
        with gpu.matrix.push_pop(), gpu.matrix.push_pop_projection():
            gpu.matrix.load_matrix(view)
            gpu.matrix.load_projection_matrix(projection)
            if with_faces:
                mesh = box.data
                mesh.calc_loop_triangles()
                corners = [mesh.vertices[v].co[:] for triangle in mesh.loop_triangles for v in triangle.vertices]
                faces = gpu.shader.from_builtin("UNIFORM_COLOR")
                batch = batch_for_shader(faces, "TRIS", {"pos": corners})
                gpu.state.depth_test_set("LESS_EQUAL")
                gpu.state.depth_mask_set(True)
                faces.bind()
                faces.uniform_float("color", (0.6, 0.6, 0.6, 1.0))
                batch.draw(faces)
            preview.draw_lines(preview.state.shown, mathutils.Matrix.Identity(4), (size, size), eye, stale)
        pixels = numpy.array(framebuffer.read_color(0, 0, size, size, 4, 0, "FLOAT").to_list()).reshape(-1, 4)
    offscreen.free()
    gpu.state.depth_test_set("NONE")
    return int(((pixels[:, 0] < 0.3) & (pixels[:, 1] > 0.6) & (pixels[:, 2] > 0.8)).sum())


try:
    gpu.init()
    drawable = True
except Exception as error:  # noqa: BLE001
    print("PREVIEW not drawn off screen:", error)
    drawable = False
if drawable:
    alone_lines, over_faces = cyan_pixels(False), cyan_pixels(True)
    print("PREVIEW drawn: cyan pixels", alone_lines, "alone,", over_faces, "over the faces")
    assert over_faces > 300, over_faces
    assert over_faces < 0.85 * alone_lines, (over_faces, alone_lines)
    # Out of date, the lines are dimmed: hardly any pixel comes out as cyan
    # as they are in full.
    dimmed = cyan_pixels(False, stale=True)
    print("PREVIEW drawn dimmed: cyan pixels", dimmed)
    assert dimmed < 0.2 * alone_lines, (dimmed, alone_lines)

# Up to date: said with the counts, nothing redrawn while nothing happens,
# nothing said in the viewport.
assert preview.state.status == preview.CURRENT and preview.state.text_handle is None
assert preview.status_text() == "12 followed, 0 left out", preview.status_text()
redrawn = []
real_redraw, preview.redraw = preview.redraw, redrawn.append
for moment in range(5):
    assert preview.step(5.0 + 0.1 * moment) == preview.TICK
preview.redraw = real_redraw
assert redrawn == [], redrawn
# The shape read once: a change of the settings is found on the shape the
# engine was given, after a shorter pause.
shape_given = preview.state.shape
assert shape_given is not None and shape_given.key == preview.shape_key_of(box)

# A change while the edges of the one before are being computed: those are
# dropped when they come, never drawn as up to date, and the latest change
# is computed after them.
settings.hard_edge_angle = math.radians(60.0)
preview.step(6.0)
preview.step(6.2)
assert preview.state.status == preview.COMPUTING and preview.state.job is not None
assert preview.state.stale, "the lines of the angle before are not dimmed"
older = preview.state.job
settings.hard_edge_angle = math.radians(80.0)
older.thread.join()
preview.step(6.25)
assert older.found is not None and preview.state.job is None
assert preview.state.status == preview.WAITING and preview.state.stale, "edges of an older change shown"
assert preview.state.shape is shape_given
preview.step(6.3)
assert preview.state.job is None, "the latest change not waited out"
preview.step(6.4)
assert preview.state.status == preview.COMPUTING and preview.state.job is not older
assert preview.state.job.shape is shape_given, "the mesh read again for a change of the settings"
preview.state.job.thread.join()
preview.step(6.45)
assert preview.state.status == preview.CURRENT and not preview.state.stale
settings.hard_edge_angle, settings.quads = math.radians(30.0), 3000

# A computation that lasts is said in the viewport too, and no longer once
# done.
settings.hard_edge_angle = math.radians(45.0)
preview.step(8.0)
preview.step(8.0 + preview.SAID_IN_VIEWPORT_AFTER)
assert preview.state.status == preview.COMPUTING and preview.state.text_handle is not None
preview.state.job.thread.join()
preview.step(8.6)
assert preview.state.status == preview.CURRENT and preview.state.text_handle is None
settings.hard_edge_angle = math.radians(30.0)
preview_settles(9.5)



class Drawn:
    """A layout that keeps what is drawn on it: what the panel says of the
    preview is read off it, there being no window here."""

    def __init__(self, log):
        self.log = log

    def row(self, **_):
        return Drawn(self.log)

    column = box = row

    def separator(self, **_):
        pass

    def prop(self, owner, name, **options):
        self.log.append(("prop", name, options.get("icon")))

    def prop_enum(self, owner, name, value, **options):
        self.log.append(("prop_enum", f"{name}:{value}", options.get("icon")))

    def prop_search(self, owner, name, *_, **options):
        self.log.append(("prop_search", name, options.get("icon")))

    def operator(self, name, **options):
        self.log.append(("operator", name, options.get("icon")))
        # Its settings, as Blender gives them to be set.
        return types.SimpleNamespace()

    def label(self, text="", icon="NONE"):
        self.log.append(("label", text, icon))

    def progress(self, **options):
        parameters = {p.identifier for p in bpy.types.UILayout.bl_rna.functions["progress"].parameters}
        assert set(options) <= parameters, options
        self.log.append(("progress", options.get("type"), options.get("text")))


def panel_says():
    """What Openclare Inspect says of the hard edges: its checkbox, the
    angle, and the status of the preview."""
    log = []
    openclare.bridge.inspect.OPENCLARE_PT_inspect.draw(types.SimpleNamespace(layout=Drawn(log)), bpy.context)
    start = next(k for k, entry in enumerate(log) if entry[1] == "openclare_show_hard_edges")
    return log[start:start + 3]


assert panel_says() == [("prop", "openclare_show_hard_edges", None), ("prop", "hard_edge_angle", None),
                        ("label", "12 followed, 0 left out", "INFO")], panel_says()
settings.hard_edge_angle = math.radians(50.0)
preview.step(9.6)
assert panel_says()[2] == ("label", "Computing\u2026", "INFO"), panel_says()
settings.hard_edge_angle = math.radians(30.0)

# Every block draws, whatever the output, the number or the sizes, and the
# level of experimental features shown: none of them under Stable, the SubD
# Cage, Alpha, only under Alpha.
owner = openclare.base.objects.object_to_remesh(bpy.context)
kept = settings.output, settings.target
levels = openclare.remesh.experimental.LEVELS
for output, target, level in itertools.product(("QUADS", "TRIANGLES", "NGONS", "CAGE"), ("COUNT", "SIZE"), levels):
    settings.output, settings.target = output, target
    openclare.remesh.experimental.assumed = level
    drawn = []
    for block in blocks[:3]:
        log = []
        block.draw_settings(None, bpy.context, Drawn(log), owner, settings)
        assert log, block
        assert level != "STABLE" or all(entry[2] != openclare.remesh.experimental.ICON for entry in log), (block, log)
        drawn += log
    assert any(entry[1] == "output:NGONS" for entry in drawn) == (level != "STABLE"), (level, drawn)
    assert any(entry[1] == "output:CAGE" for entry in drawn) == (level == "ALPHA"), (level, drawn)
openclare.remesh.experimental.assumed = "ALPHA"
settings.output, settings.target = kept

# What goes wrong is said, and nothing drawn; set right, all is drawn again.
settings.density_group = "no such group"
preview_settles(9.7)
assert preview.state.status == preview.FAILED and preview.state.shown is None and preview.state.handle is None
assert "no such group" in preview.status_text(), preview.status_text()
assert "no such group" in panel_says()[2][1], panel_says()
settings.density_group = ""
preview_settles(9.9)
assert preview.state.status == preview.CURRENT and edges_of(preview.state.shown.kept) == cube_edges

# The edges shown are those of the angle, whatever the remesh reads: a
# setting of before is not watched.
settings.use_hard_edges = True
preview.step(10.0)
assert preview.state.status == preview.CURRENT and preview.state.job is None
settings.use_hard_edges = False
# An object with modifiers: the mesh they make is the one read, as for the
# remesh, and the edges are of its vertices.
alone(original)
preview_settles(30.0)
shown = preview.state.shown
assert shown is not None and shown.name == original.name, preview.state.error
evaluated = original.evaluated_get(bpy.context.evaluated_depsgraph_get())
vertices = len(evaluated.to_mesh().vertices)
evaluated.to_mesh_clear()
assert all(int(v) < vertices for v in list(shown.kept) + list(shown.left_out)), vertices
print("PREVIEW of the head:", len(shown.kept) // 2, "edges kept,", len(shown.left_out) // 2, "left out")
# Another object made the active one: what was drawn goes at once.
alone(box)
preview.step(40.0)
assert preview.state.shown is None and preview.state.handle is None
# The object deleted while shown: nothing drawn, nothing left behind.
preview_settles(40.0)
assert preview.state.handle is not None
bpy.data.objects.remove(box)
preview.step(60.0)
assert preview.state.shown is None and preview.state.handle is None
# Turned off: nothing drawn; on again for what follows.
settings = original.openclare
alone(original)
preview_settles(70.0)
wm.openclare_show_hard_edges = False
assert preview.state.shown is None and preview.state.handle is None
assert not bpy.app.timers.is_registered(preview.tick)
wm.openclare_show_hard_edges = True
assert bpy.app.timers.is_registered(preview.tick)
preview_settles(80.0)
assert preview.state.handle is not None
print("PREVIEW OK")

# The engine is loaded from a copy named after what it holds: an add-on
# updated in a Blender that has already used it does not get the engine it
# had in memory back, by its path, in place of the new one.
import tempfile
from pathlib import Path

with tempfile.TemporaryDirectory() as folder:
    installed = Path(folder) / "libopenclare_test.so"
    installed.write_bytes(b"the engine as it was")
    before = openclare.base.engine._own_copy(installed)
    assert before.read_bytes() == b"the engine as it was" and openclare.base.engine._own_copy(installed) == before
    installed.write_bytes(b"the engine after an update")
    after = openclare.base.engine._own_copy(installed)
    assert after != before and after.read_bytes() == b"the engine after an update"
    assert not before.exists(), "the copy of the version before is left behind"
    after.unlink()

# Edges marked sharp: a smooth sphere whose equator is marked. Not read as
# they are; made curves (Curves from Edges), the quads follow them
# whatever their angle.
bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, location=(60.0, 0.0, 0.0))
ball = bpy.context.active_object
equator = [edge.index for edge in ball.data.edges
           if all(abs(ball.data.vertices[v].co.z) < 1e-5 for v in edge.vertices)]
assert len(equator) == 48, len(equator)
for index in equator:
    ball.data.edges[index].use_edge_sharp = True
alone(ball)
settings.target, settings.quads = "COUNT", 800


def on_equator(result):
    return sum(1 for vertex in result.data.vertices if abs(vertex.co.z) < 1e-4)


settings.use_marked_sharp = True
assert bpy.ops.object.openclare_remesh() == {"FINISHED"}
plain = on_equator(bpy.context.active_object)
settings.use_marked_sharp = False
alone(ball)
assert openclare.remesh.curves.convert(ball, "SHARP") == 1
assert bpy.ops.object.openclare_remesh() == {"FINISHED"}
followed = on_equator(bpy.context.active_object)
assert plain < 10 <= 30 <= followed, (plain, followed)
evaluated = ball.evaluated_get(bpy.context.evaluated_depsgraph_get())
marked = openclare.remesh.edges.marked_sharp(evaluated.to_mesh())
evaluated.to_mesh_clear()
assert marked is not None and len(marked) == 2 * 48
print("MARKED SHARP: the equator held by", followed, "vertices, against", plain, "without")

# A scale that differs along the axes: the quads come out square in the
# scene, not stretched along the axis scaled most.
bpy.ops.mesh.primitive_cube_add(location=(66.0, 0.0, 0.0))
tall = bpy.context.active_object
tall.modifiers.new("subdivide", "SUBSURF").subdivision_type = "SIMPLE"
tall.modifiers["subdivide"].levels = 4
tall.scale = (1.0, 1.0, 3.0)
alone(tall)
settings.quads = 700
assert bpy.ops.object.openclare_remesh() == {"FINISHED"}
result = bpy.context.active_object
world = [result.matrix_world @ vertex.co for vertex in result.data.vertices]
ratios = []
for polygon in result.data.polygons:
    sides = [(world[polygon.vertices[k]] - world[polygon.vertices[(k + 1) % 4]]).length for k in range(4)]
    ratios.append(max(sides) / min(sides))
ratios.sort()
assert ratios[len(ratios) // 2] < 1.5, f"quads stretched {ratios[len(ratios) // 2]:.2f} times in the scene"
assert abs(max(v.z for v in world) - (0.0 + 3.0)) < 0.05, "the result is not where the scaled cube is"
print(f"STRETCH: median quad {ratios[len(ratios) // 2]:.2f} long for wide under a scale of 1, 1, 3")

# A result far short of the number asked for is said, as a warning and in
# the panel of the result.
told = {"quads_asked": "3000", "quads": "164", "pieces": "3", "pieces_failed": "0", "seconds": "1.0"}
assert "only 164 quads of the 3000" in openclare.remesh.report.falls_short(told)
assert any("Only 164" in line for line, _ in openclare.remesh.report.report_lines(told))
assert not openclare.remesh.report.falls_short({"quads_asked": "3000", "quads": "2900"})
assert not openclare.remesh.report.falls_short({"largest_asked": "0.1", "quads": "164"})
print("FALLS SHORT OK")

# Symmetry: Suzanne is the same on both sides of the plane across her own X
# axis. Asked to, the quads come out the same on both sides, wherever the
# object is and however it is turned; with the marked equator of the ball
# above, and its materials, the same.
import mathutils


def mirror_image_missing(result, axis):
    """How many vertices of `result` have no vertex at their mirror image
    across the plane through its origin across `axis`, in its own axes."""
    tree = mathutils.kdtree.KDTree(len(result.data.vertices))
    for vertex in result.data.vertices:
        tree.insert(vertex.co, vertex.index)
    tree.balance()
    missing = 0
    for vertex in result.data.vertices:
        image = vertex.co.copy()
        image[axis] = -image[axis]
        if tree.find(image)[2] > 1e-5:
            missing += 1
    return missing


bpy.ops.mesh.primitive_monkey_add(location=(72.0, 3.0, -1.0), rotation=(0.3, 0.0, 1.1))
monkey = bpy.context.active_object
monkey.modifiers.new("subdivide", "SUBSURF").levels = 1
alone(monkey)
settings.quads, settings.symmetry = 1500, "X"
assert bpy.ops.object.openclare_remesh() == {"FINISHED"}
result = bpy.context.active_object
assert mirror_image_missing(result, 0) == 0
assert int(result[openclare.remesh.report.REPORT].get("off_the_plane", "0")) == 0
plain_faces = len(result.data.polygons)
# Across Y Suzanne is not the same on both sides: refused, and said why.
alone(monkey)
settings.symmetry = "Y"
try:
    bpy.ops.object.openclare_remesh()
    raise AssertionError("a model not the same on both sides was taken as symmetric")
except RuntimeError as error:
    assert "not the same on both sides" in str(error), error

alone(ball)
settings.symmetry, settings.quads = "X", 800
assert bpy.ops.object.openclare_remesh() == {"FINISHED"}
result = bpy.context.active_object
assert mirror_image_missing(result, 0) == 0
assert on_equator(result) >= 30, on_equator(result)
settings.symmetry = "NONE"
print("SYMMETRY:", plain_faces, "quads on Suzanne, each vertex with its image; the marked equator kept across X")

# Extensions (see extend): what an add-on that includes this one adds to a
# run. One asks the engine for the grid UV and lays it on the result; one
# fails, and the result stays; Remesh Again hands them the result in place.
class GridUV(openclare.remesh.extend.Extension):
    def asks(self, original):
        return {"uv_layers": ("grid",)}

    def made(self, context, original, result, made, report):
        layer = result.data.uv_layers.new(name="grid", do_init=False)
        layer.data.foreach_set("uv", made.uv["grid"])
        result["extended"] = result.get("extended", 0) + 1
        report["grid"] = len(made.uv["grid"]) // 2


class Failing(openclare.remesh.extend.Extension):
    def made(self, context, original, result, made, report):
        raise RuntimeError("on purpose")


grid_uv, failing = GridUV(), Failing()
openclare.remesh.extend.add(grid_uv)
openclare.remesh.extend.add(failing)
alone(ball)
settings.quads = 400
assert bpy.ops.object.openclare_remesh() == {"FINISHED"}
result = bpy.context.active_object
assert "grid" in result.data.uv_layers and result["extended"] == 1
assert int(result[openclare.remesh.report.REPORT]["grid"]) == len(result.data.loops)
assert bpy.ops.object.openclare_remesh_again() == {"FINISHED"}
assert bpy.context.active_object == result and result["extended"] == 2 and "grid" in result.data.uv_layers
openclare.remesh.extend.remove(failing)


class Greedy(openclare.remesh.extend.Extension):
    def asks(self, original):
        return {"curves": ()}


openclare.remesh.extend.add(Greedy())
alone(ball)
try:
    bpy.ops.object.openclare_remesh()
    raise AssertionError("an extension took an argument openclare gives")
except RuntimeError as error:
    assert "curves" in str(error), error
openclare.remesh.extend.EXTENSIONS.clear()


# One needs the crease weights, which a run does not give otherwise, and warns of
# what Remesh Again would lose.
class Levels(openclare.remesh.extend.Extension):
    warned = []

    def needs(self, original):
        return {"creases"}

    def replacing(self, result):
        self.warned.append(result.name)
        return f"The levels of {result.name} will be lost."


openclare.remesh.extend.add(Levels())
bpy.ops.mesh.primitive_cube_add(location=(72.0, 0.0, 0.0))
cube = bpy.context.active_object
cube.modifiers.new("subdivide", "SUBSURF").subdivision_type = "SIMPLE"
cube.modifiers["subdivide"].levels = 4
alone(cube)
settings.quads = 300
assert bpy.ops.object.openclare_remesh() == {"FINISHED"}
result = bpy.context.active_object
assert "crease_edge" in result.data.attributes, list(result.data.attributes.keys())
assert bpy.ops.object.openclare_remesh_again() == {"FINISHED"}
assert Levels.warned == [result.name], Levels.warned
openclare.remesh.extend.EXTENSIONS.clear()


class Needy(openclare.remesh.extend.Extension):
    def needs(self, original):
        return {"density"}


openclare.remesh.extend.add(Needy())
alone(ball)
try:
    bpy.ops.object.openclare_remesh()
    raise AssertionError("an extension needed what cannot be needed")
except RuntimeError as error:
    assert "density" in str(error), error
openclare.remesh.extend.EXTENSIONS.clear()
alone(ball)
assert bpy.ops.object.openclare_remesh() == {"FINISHED"}
assert len(bpy.context.active_object.data.uv_layers) == 0
print("EXTENSIONS the grid UV asked and laid, kept on Remesh Again; a failing one passed by; creases needed, a warning before Remesh Again; none, no UV")

# Triangles (DT-179): the same object remeshed into triangles close to
# equilateral, about as many as asked, none through another, said as such;
# Remesh Again keeps them triangles.
alone(ball)
settings.output, settings.quads = "TRIANGLES", 2000
assert bpy.ops.object.openclare_remesh() == {"FINISHED"}
result = bpy.context.active_object
assert result.name.endswith(".tris") and all(len(polygon.vertices) == 3 for polygon in result.data.polygons)
made = len(result.data.polygons)
assert abs(made / 2000 - 1.0) < 0.1, made
told = result[openclare.remesh.report.REPORT]
assert int(told["crossing_faces"]) == 0 and openclare.remesh.report.report_lines(told)[0][0].startswith(f"{made} triangles in ")
assert bpy.ops.object.openclare_remesh_again() == {"FINISHED"}
assert all(len(polygon.vertices) == 3 for polygon in result.data.polygons)
print("TRIANGLES", made, "triangles for 2000, none crossing; again in place")

# N-gons: a cube comes out as its six faces on its eight corners, cut along
# the edges sharper than the angle without a curve, every edge creased, and
# said as such; hidden with the experimental features, the same settings
# give quads, and the angle is no longer read.
before = settings.output, settings.quads
bpy.ops.mesh.primitive_cube_add()
box = bpy.context.active_object
alone(box)
settings.output, settings.quads = "NGONS", 300
assert openclare.remesh.settings.shape_of(settings)["edge_angle"] == 30.0
assert bpy.ops.object.openclare_remesh() == {"FINISHED"}
result = bpy.context.active_object
assert result.name.endswith(".ngons"), result.name
assert (len(result.data.vertices), len(result.data.edges), len(result.data.polygons)) == (8, 12, 6)
creases = result.data.attributes["crease_edge"]
assert all(value.value == 1.0 for value in creases.data)
told = result[openclare.remesh.report.REPORT]
assert openclare.remesh.report.report_lines(told)[0][0].startswith("6 faces, 6 on flat parts in "), openclare.remesh.report.report_lines(told)
assert not openclare.remesh.report.falls_short({key: told[key] for key in told.keys()})
# Beta: shown under Beta, hidden under Stable.
openclare.remesh.experimental.assumed = "BETA"
assert openclare.remesh.settings.of_ngons(settings)
openclare.remesh.experimental.assumed = "STABLE"
alone(box)
assert bpy.ops.object.openclare_remesh() == {"FINISHED"}
result = bpy.context.active_object
assert result.name.endswith(".quads") and all(len(polygon.vertices) == 4 for polygon in result.data.polygons)
assert len(result.data.polygons) > 100
openclare.remesh.experimental.assumed = "ALPHA"
alone(ball)
settings.output, settings.quads = before
bpy.data.objects.remove(box)
print("NGONS a cube as its six faces, creased; quads while hidden")

# SubD Cage: a box four times as long as it is wide comes out as a closed
# cage of quads, its Subdivision Surface modifier on it and its long edges
# creased, where the rings turn their corners; no draft first. Hidden with
# the Alpha features, the same settings give quads.
before = settings.output, settings.quads
bpy.ops.mesh.primitive_cube_add()
bar = bpy.context.active_object
for vertex in bar.data.vertices:
    vertex.co.z *= 4.0
fine = bar.modifiers.new("fine", "SUBSURF")
fine.subdivision_type, fine.levels = "SIMPLE", 4
alone(bar)
settings.output, settings.quads = "CAGE", 200
assert not openclare.remesh.settings.draft_first(settings)
assert bpy.ops.object.openclare_remesh() == {"FINISHED"}
result = bpy.context.active_object
assert result.name.endswith(".cage"), result.name
assert all(len(polygon.vertices) == 4 for polygon in result.data.polygons)
assert 100 < len(result.data.polygons) < 300, len(result.data.polygons)
subdivision = [modifier for modifier in result.modifiers if modifier.type == "SUBSURF"]
assert len(subdivision) == 1 and subdivision[0].levels == 2 and subdivision[0].use_creases, list(result.modifiers)
creases = result.data.attributes["crease_edge"]
creased = sum(1 for value in creases.data if value.value > 0.0)
assert creased >= 8, creased
# Alpha: hidden under Beta already.
openclare.remesh.experimental.assumed = "BETA"
alone(bar)
assert bpy.ops.object.openclare_remesh() == {"FINISHED"}
result = bpy.context.active_object
# The box of the N-gons, removed, left its results: the bar may have its
# name, and its quads a suffix.
assert ".quads" in result.name and not any(modifier.type == "SUBSURF" for modifier in result.modifiers), result.name
openclare.remesh.experimental.assumed = "ALPHA"
alone(ball)
settings.output, settings.quads = before
bpy.data.objects.remove(bar)
print("CAGE a long box as a creased cage with its Subdivision Surface; quads while hidden")
# For the shape: Blender's Decimate (Collapse) makes them, as many as asked,
# its painted density kept denser, said as such; Remesh Again does it again.
group = ball.vertex_groups.new(name="top")
group.add([vertex.index for vertex in ball.data.vertices if vertex.co.z > 0.0], 1.0, "REPLACE")
alone(ball)
settings.triangles_for, settings.quads = "SHAPE", 1000
assert bpy.ops.object.openclare_remesh() == {"FINISHED"}
shaped = bpy.context.active_object
faces = len(shaped.data.polygons)
assert ".tris" in shaped.name and all(len(polygon.vertices) == 3 for polygon in shaped.data.polygons)
assert abs(faces / 1000 - 1.0) < 0.05, faces
told = shaped[openclare.remesh.report.REPORT]
assert told["method"] == "decimate" and openclare.remesh.report.report_lines(told)[1][0] == "By Blender's Decimate (Collapse)"
settings.density_group = "top"
alone(ball)
assert bpy.ops.object.openclare_remesh() == {"FINISHED"}
dense = bpy.context.active_object.data
on_top = sum(1 for polygon in dense.polygons if polygon.center.z > 0.0) / len(dense.polygons)
assert on_top > 0.75, on_top
assert bpy.ops.object.openclare_remesh_again() == {"FINISHED"}
print("DECIMATE", faces, "triangles for 1000; painted on top, %.0f %% of them there" % (100 * on_top))
settings.density_group, settings.triangles_for = "", "SIMULATION"
settings.output = "QUADS"

# The poles of the project (DT-181): the first remesh keeps those of its
# result on the mesh; one touched is given to the next remesh, which has a
# pole of its valence there, and the free ones are those of the new result.
bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32)
ball = bpy.context.active_object
ball.openclare.quads = 1500
assert bpy.ops.object.openclare_remesh() == {"FINISHED"}
project = ball.data.openclare_poles
first = len(project.items)
assert first >= 8 and not any(pole.touched for pole in project.items), first
assert openclare.remesh.poles.summary(project).startswith(f"{first} poles")
pole = project.items[0]
x, y, z = pole.position
# A quarter turn round the ball: where no pole was.
pole.position, pole.touched = (-y, x, z), True
for other in bpy.context.selected_objects:
    other.select_set(False)
ball.select_set(True)
bpy.context.view_layer.objects.active = ball
assert bpy.ops.object.openclare_remesh() == {"FINISHED"}
said = bpy.context.active_object[openclare.remesh.report.REPORT]
assert said["poles_placed"] == "1" and said["poles_answered"] == "1", dict(said)
touched = [pole for pole in project.items if pole.touched]
assert len(touched) == 1 and tuple(touched[0].position) == (-y, x, z)
assert sum(not pole.touched for pole in project.items) >= 7
# Drawn and edited on the result, not on the ball: each free pole is a
# vertex of the result of its valence, drawn as its own edges; the touched
# one, where the result has no vertex of its own exactly, as a star.
result = bpy.context.active_object
assert openclare.remesh.poles.result_shown(bpy.context) == result and openclare.remesh.panels.OPENCLARE_PT_poles.poll(bpy.context)
ends = openclare.remesh.poles.spokes(result, project)
free = [(pole, end) for pole, end in zip(project.items, ends) if not pole.touched]
assert all(end is not None and len(end[1]) == pole.valence for pole, end in free), [
    (pole.valence, end) for pole, end in free if end is None or len(end[1]) != pole.valence
]
assert len(openclare.remesh.poles.star(5, 7.0)) == 2 * (openclare.remesh.poles.CIRCLE_SIDES + 5)
bpy.context.view_layer.objects.active = ball
assert openclare.remesh.poles.result_shown(bpy.context) is None and not openclare.remesh.panels.OPENCLARE_PT_poles.poll(bpy.context)
# Shown when the ball or its result is active; freed and cleared.
assert openclare.remesh.poles.owner_shown(bpy.context) == ball
bpy.context.view_layer.objects.active = ball
assert bpy.ops.object.openclare_poles_free() == {"FINISHED"}
assert not any(pole.touched for pole in project.items)
# The tool to edit them is in the toolbar.
from bl_ui.space_toolsystem_common import ToolSelectPanelHelper  # noqa: E402

tools = ToolSelectPanelHelper._tool_class_from_space_type("VIEW_3D")
assert any(
    getattr(item, "idname", None) == "openclare.poles"
    for item in ToolSelectPanelHelper._tools_flatten(tools.tools_from_context(bpy.context, mode="OBJECT"))
)
assert bpy.ops.object.openclare_poles_clear() == {"FINISHED"}
assert len(project.items) == 0
print("POLES", first, "kept; one touched and answered")

# Experimental features, hidden by the toggle of the preferences (the
# add-on is registered by this script: its preferences cannot be read, and
# what they would say is set by hand).
experimental = openclare.remesh.experimental


def our_tools():
    found = ToolSelectPanelHelper._tools_flatten(tools.tools_from_context(bpy.context, mode="OBJECT"))
    return {item.idname for item in found if getattr(item, "idname", "").startswith("openclare.")}


LOOP_TOOLS = {"openclare.loops"}
assert our_tools() == LOOP_TOOLS | {"openclare.poles"}, our_tools()
settings = ball.openclare
settings.target, settings.quads_around, settings.follow_curvature = "SIZE", 3, 0.2
settings.largest_quad = 0.2
settings.fewer_irregular, settings.volume_fit = 4.0, 0.3
settings.output, settings.triangles_for = "TRIANGLES", "SIMULATION"
evaluated = ball.evaluated_get(bpy.context.evaluated_depsgraph_get())
source = evaluated.to_mesh()
given, _ = openclare.remesh.request.engine_settings_of(ball, evaluated, source)
assert "largest_quad" in given and given["alignment"] == 0.2 and not openclare.remesh.settings.decimating(settings), given
experimental.assumed = "STABLE"
experimental.apply()
# The loops are not experimental: their tools and their panel stay.
assert our_tools() == LOOP_TOOLS, our_tools()
assert openclare.mesh_overlay.panels.OPENCLARE_PT_loops.poll(bpy.context)
assert not openclare.remesh.panels.OPENCLARE_PT_poles.poll(bpy.context)
# Hidden: the engine is given their defaults, triangles are Blender's, and
# what the object keeps is left as it is. The sizes are not experimental:
# the Largest is still given.
given, _ = openclare.remesh.request.engine_settings_of(ball, evaluated, source)
assert "largest_quad" in given, given
assert (given["quads_around"], given["alignment"], given["singularity_reach"], given["volume_fit"]) == (6, 0.05, 2.0, 1.0)
assert openclare.remesh.settings.decimating(settings)
assert (settings.target, settings.quads_around, round(settings.follow_curvature, 6)) == ("SIZE", 3, 0.2)
# Materials are Beta: hidden, none are carried, whatever the object keeps.
assert settings.export_materials and not experimental.value(settings, "export_materials")
experimental.assumed = "ALPHA"
experimental.apply()
assert our_tools() == LOOP_TOOLS | {"openclare.poles"}, our_tools()
given, _ = openclare.remesh.request.engine_settings_of(ball, evaluated, source)
assert given["alignment"] == 0.2 and not openclare.remesh.settings.decimating(settings)
evaluated.to_mesh_clear()
for name in ("target", "largest_quad", "quads_around", "follow_curvature", "fewer_irregular", "volume_fit", "output", "triangles_for"):
    settings.property_unset(name)
print("EXPERIMENTAL hidden and shown again")

# Shortcuts, in the header of the Loops tool's keyboard mode: every key of the
# mode, read from the tool's keymap as the user has it, in its group; keys
# with the same words share a row; a key changed there shows as it is.
shortcuts = openclare.mesh_overlay.shortcuts
keymap = shortcuts.tool_keymap(bpy.context)
assert keymap is not None and keymap.name.endswith(openclare.mesh_overlay.column.OPENCLARE_TL_loops.bl_label), keymap
rows = shortcuts.rows(keymap)
shown = [key for _, _, _, keys in rows for key in keys]
assert sorted(shown) == sorted(openclare.mesh_overlay.tool_state.signature(entry[1])
                               for entry in openclare.mesh_overlay.keyboard.OPENCLARE_TL_loops_keyboard.bl_keymap)
# A key with no words of its own goes to its operator's group, or "Other".
assert all(group in shortcuts.GROUPS + ("Other",) for group, _, _, _ in rows), [row[:2] for row in rows]
assert all(kmis for _, _, kmis, _ in rows), [row[:2] for row in rows if not row[2]]
deleting = next(row for row in rows if "X:PRESS" in row[3])
assert deleting[3] == ["X:PRESS", "DEL:PRESS"] and [item.type for item in deleting[2]] == ["X", "DEL"]
dissolving = next(row for row in rows if row[3] == ["X:PRESS:ctrl"])
assert dissolving[0] == "Edit" and shortcuts.icons(dissolving[2][0]) == [("EVENT_CTRL", ""), ("EVENT_X", "")]
adding = next(row for row in rows if row[3] == ["LEFTMOUSE:CLICK:shift"])
assert shortcuts.icons(adding[2][0]) == [("EVENT_SHIFT", ""), ("MOUSE_LMB", "")]
grab = next(item for item in keymap.keymap_items if item.idname == "object.openclare_loops_key"
            and item.properties.key == "G:PRESS")
grab.type = "J"
assert [item.type for item in shortcuts.items_by_signature(keymap)["G:PRESS"]] == ["J"]
grab.type = "G"
assert "OPENCLARE_PT_loops_shortcuts" in dir(bpy.types)
print("SHORTCUTS listed:", len(rows), "rows")

openclare.unregister()
assert not hasattr(bpy.types.Mesh, "openclare_poles")
from bl_ui import space_toolsystem_common  # noqa: E402

assert not hasattr(space_toolsystem_common.activate_by_id, "openclare_wrapped"), "Blender's function not given back"
# The drawing goes with the add-on.
assert preview.state.handle is None and preview.state.shown is None
assert not bpy.app.timers.is_registered(preview.tick)
assert not hasattr(bpy.types.WindowManager, "openclare_show_hard_edges")
print("ADD-ON OK")
