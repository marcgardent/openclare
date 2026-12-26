"""Forms: the source with its details smaller than its Detail Size smoothed
out, a model of the object the Show menu offers between Source and Draft;
the hard edges sought on it when the Detail Size is set, and laid back on
the source.

Run with (no screen needed):
blender -b --factory-startup --python-exit-code 1 --python blender/test_forms.py"""

import math
import pathlib
import sys
import time
import types

import bpy
import numpy
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.base import engine, generations  # noqa: E402
from openclare.remesh import convert, forms, job, picker, preview, results, shown  # noqa: E402
from openclare.remesh.report import last_report  # noqa: E402
from openclare.remesh.operators import OPENCLARE_OT_remesh  # noqa: E402

import curves_of_edges  # noqa: E402
openclare.register()
context = bpy.context


class Clicked(job.Background, openclare.remesh.remeshing.Remeshing):
    """Remesh to Quads, clicked, without its window (`test_refined_keeps_draft.py`)."""

    drafts = clicked = True

    def __init__(self):
        self.draft, self.draft_object, self.curves = False, None, []

    def report(self, kind, message):
        pass


def click(owner):
    """What a click of Remesh to Quads does on `owner`, to the end."""
    operator = Clicked()
    operator.original = owner
    first = operator.draft_comes_first(owner)
    given, release = operator.begin(context, owner, copy=True)
    release()
    run = job.Run(given, draft=first)
    run.thread.start()
    run.thread.join()
    assert run.error is None, run.error
    if first:
        operator.show_draft(context, run)
    made = operator.finish(context, owner, run.made, run.given)
    assert OPENCLARE_OT_remesh.done(operator, context, made) == {"FINISHED"}

for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj)
# A ball made of blocks: steps of 4 cm all over a sphere of 1 m, as a
# voxel remesh leaves them, each an edge sharper than the angle.
bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, segments=64, ring_count=32)
ball = context.active_object
blocks = ball.modifiers.new("Blocks", "REMESH")
blocks.mode, blocks.octree_depth, blocks.use_remove_disconnected = "BLOCKS", 6, False
context.view_layer.update()
settings = ball.oc1_settings
settings.project_enabled = True
settings.density_type, settings.largest_quad = "QUAD_SIZE", 0.25
angle = math.radians(30.0)


steps = curves_of_edges.lines_of(ball, "HARD", angle)
assert len(steps) > 20, f"{len(steps)} curves along the steps"
assert shown.models_held(ball) == ("Source",)
source_faces = len(ball.evaluated_get(context.evaluated_depsgraph_get()).data.polygons)
print(f"WITHOUT FORMS: {len(steps)} curves along the steps")

# A Detail Size makes nothing by itself; the button Forms makes them (here, in
# the background, at once), held as a model the menu offers, and shown.
settings.detail_size = 0.2
assert not forms.making(ball) and shown.models_held(ball) == ("Source",)
assert forms.status_of(ball) == ("No Forms yet", "INFO", False)
bpy.ops.object.openclare_make_forms()
holder = forms.held(ball)
assert holder is not None and shown.holder(ball, "Forms") == holder
assert shown.models_held(ball) == ("Source", "Forms") and shown.choice(ball) == "Forms"
assert forms.ON_SOURCE in holder.data.attributes
assert 0 < len(holder.data.polygons) < source_faces
print(f"FORMS: {len(holder.data.vertices)} vertices, held and shown")

# The steps are gone from the forms: the hard edges sought there are few,
# and lie on the source.
smooth = curves_of_edges.lines_of(ball, "HARD", angle)
assert len(smooth) < len(steps) // 4, f"{len(smooth)} curves on the forms, {len(steps)} on the source"
# What is found on the forms is laid on the source: every vertex of the
# forms, at which the edges found there are given, is a point of it.
positions, kept, left_out = convert.hard_edges(ball, context.evaluated_depsgraph_get(), angle)
assert len(positions) == len(holder.data.vertices), (len(positions), len(holder.data.vertices), len(left_out))
shown.choose(ball, "Source")
context.view_layer.update()
tree = BVHTree.FromObject(ball, context.evaluated_depsgraph_get())
farthest = max(tree.find_nearest(point)[3] for point in positions)
assert farthest < 1e-4, f"a vertex of the forms lands {farthest} off the source"
print(f"ON THE FORMS: {len(smooth)} curves; {len(left_out) // 2} edges left out, laid on the source")

# The snap of the curves and Pull to Hard Edges keep to those same edges,
# kept and left out alike, in place of the steps of the source.
from openclare import bridge  # noqa: E402
from openclare.base import mesh_surface  # noqa: E402
from openclare.mesh_overlay import hooks  # noqa: E402

key, find = bridge.hard_edges_of(ball)
given_positions, pairs = find()
assert len(pairs) == (numpy.asarray(kept).size + numpy.asarray(left_out).size) // 2, len(pairs)
mesh_surface.SURFACE["key"] = None
snapped = mesh_surface.hard_edges(context, ball, hooks.hard_edges_of)
folds = mesh_surface.HardEdges(context, ball)
assert len(snapped.edges) < len(folds.edges) // 4, (len(snapped.edges), len(folds.edges))
assert bridge.hard_edges_of(ball)[0] == key, "the key changed with nothing changed"
print(f"SNAP ON THE FORMS: {len(snapped.edges)} hard edges to keep to, {len(folds.edges)} folds of the source")

# The preview of Openclare Inspect seeks them on the forms too, and draws
# them where the forms land on the source; without forms held, it
# makes none, says to press Forms, and seeks the edges once they are made.
NOW = [0.0]


def preview_steps(seconds):
    end = NOW[0] + seconds
    while NOW[0] < end:
        NOW[0] += preview.TICK
        preview.step(NOW[0])
        if preview.state.job is not None:
            preview.state.job.thread.join()


context.window_manager.openclare_show_hard_edges = True
preview_steps(2.0)
assert preview.state.status == preview.CURRENT, (preview.state.status, preview.state.error)
assert len(preview.state.shape.positions) == len(holder.data.vertices)
# As after an edit of the shape: the forms of before are no more.
forms.drop(ball)
generations.state.generations[ball.session_uid] = generations.generation_of(ball.name) + 1
preview_steps(2.0)
assert preview.state.status == preview.UNMADE and preview.state.shown is None, preview.state.status
assert forms.held(ball) is None and preview.status_text() == "Make the Forms to see them"
bpy.ops.object.openclare_make_forms()
preview_steps(2.0)
assert preview.state.status == preview.CURRENT, (preview.state.status, preview.state.error)
holder = forms.held(ball)
assert holder is not None and len(preview.state.shape.positions) == len(holder.data.vertices)
context.window_manager.openclare_show_hard_edges = False
preview_steps(0.5)
print("PREVIEW: sought on the forms, once they are made")

# The edges of a cube are forms, not grain: kept sharp on its forms, found
# there and laid on it.
bpy.ops.mesh.primitive_cube_add(location=(5.0, 0.0, 0.0))
cube = context.active_object
fine = cube.modifiers.new("Fine", "SUBSURF")
fine.subdivision_type, fine.levels = "SIMPLE", 4
cube.oc1_settings.project_enabled = True
cube.oc1_settings.density_type, cube.oc1_settings.largest_quad = "QUAD_SIZE", 0.25
cube.oc1_settings.detail_size = 0.2
edges = curves_of_edges.lines_of(cube, "HARD", angle)
shown.choose(cube, "Source")
context.view_layer.update()
tree = BVHTree.FromObject(cube, context.evaluated_depsgraph_get())
length = 0.0
for points, closed in edges:
    for point in points:
        assert tree.find_nearest(point)[3] < 1e-4, f"{point} is off the cube"
    length += float(numpy.linalg.norm(numpy.diff(points, axis=0), axis=1).sum())
assert length > 0.9 * 24.0, f"{length} of the 24 of the edges of the cube found on its forms"
print(f"CUBE: {len(edges)} curves along {length:.1f} of its 24 of edges, laid on it")

# A cube of six faces larger than the Detail Size: none can carry a smaller
# detail, and its forms are the cube as it is.
bpy.ops.mesh.primitive_cube_add(location=(10.0, 0.0, 0.0))
plain = context.active_object
plain.oc1_settings.project_enabled = True
plain.oc1_settings.detail_size = 0.2
bpy.ops.object.openclare_make_forms()
made = shown.holder(plain, "Forms").data
assert len(made.vertices) == 8 and len(made.polygons) == 12, (len(made.vertices), len(made.polygons))
# A face of its made small, subdivided: only that one is remeshed.
print("PLAIN CUBE: its forms are the cube, its faces larger than the Detail Size")
for obj in (ball, cube):
    obj.select_set(obj == ball)
context.view_layer.objects.active = ball

# Held while the shape and the size are those they were made for; a change
# of either asks for new ones.
assert not forms.stale(ball)
# Blender tells the change of a setting as one of the shape: it is none.
generation = generations.generation_of(ball.name)
for largest, detail in ((0.3, 0.1), (0.25, 0.2)):
    settings.largest_quad = largest
    context.view_layer.update()
    settings.detail_size = detail
    context.view_layer.update()
    assert generations.generation_of(ball.name) == generation, "a setting taken for a change of the shape"
assert forms.held(ball) is not None, "the forms lost by a size set and set back"
forms.MADE_AT[forms.forms_name(ball)] = generations.generation_of(ball.name) - 1
assert forms.held(ball) is None and forms.stale(ball)
forms.MADE_AT[forms.forms_name(ball)] = generations.generation_of(ball.name)
assert forms.held(ball) is not None
ball.scale = (2.0, 2.0, 2.0)
context.view_layer.update()
assert forms.stale(ball), "forms made at another scale are held"
ball.scale = (1.0, 1.0, 1.0)
context.view_layer.update()
# Made again, as the panel's button does.
bpy.ops.object.openclare_make_forms()
assert forms.held(ball) is not None
text, icon, ready = forms.status_of(ball)
assert text.startswith("Forms made in") and ready, text
forms.MADE_AT[forms.forms_name(ball)] = generations.generation_of(ball.name) - 1
assert forms.status_of(ball) == ("Forms out of date", "INFO", False)
bpy.ops.object.openclare_make_forms()
print(f"HELD: while the shape, the scale and the size stay; the panel says '{text}'")

# The eyedropper beside the Detail Size: a disc, its width the Detail Size,
# the Largest left as it was.
largest = settings.largest_quad
disc = picker.Square(ball, ball.location, ball.matrix_world.col[2].xyz.normalized(),
                     ball.matrix_world.col[0].xyz, 0.1, disc=True)
assert len(disc.corners()) == picker.DISC_SIDES
point = disc.centre + 0.15 * disc.u + 0.15 * disc.v + 0.3 * disc.normal
assert abs(disc.reached(point) - 2.0 * math.hypot(0.15, 0.15)) < 1e-6
picker.apply(settings, 0.15, "DETAIL")
assert abs(settings.detail_size - 0.15) < 1e-6 and settings.largest_quad == largest
assert forms.held(ball) is None and shown.holder(ball, "Forms") is not None, "picking a size made the forms, or lost them"
picker.apply(settings, 0.2, "DETAIL")
assert forms.held(ball) is not None
print("PICKED: the disc of the eyedropper sets the Detail Size, and makes nothing")


# Made on a thread, as from the panel, and stopped: the engine ends soon, and
# the forms of before stay. Blender's timers do not run here: `poll` is called
# as they would.
def begun(detail):
    settings.detail_size = detail
    making = forms.Job(ball)
    time.sleep(0.3)
    assert making.thread.is_alive() and forms.making(ball) and not forms.stopping(ball)
    return making


def ended(making):
    began = time.monotonic()
    making.thread.join(30.0)
    assert not making.thread.is_alive(), "the engine goes on once stopped"
    waited = time.monotonic() - began
    assert making.poll() is None and not forms.making(ball)
    assert ball.session_uid not in forms.FAILED, forms.FAILED
    return waited


before = shown.holder(ball, "Forms")
vertices = len(before.data.vertices)
making = begun(0.01)
bpy.ops.object.openclare_stop_forms()
assert forms.stopping(ball) and forms.status_of(ball)[0] == "Stopping…"
assert not bpy.ops.object.openclare_stop_forms.poll() and not bpy.ops.object.openclare_make_forms.poll()
waited = ended(making)
assert isinstance(making.error, engine.Stopped), making.error
assert shown.holder(ball, "Forms") == before and len(before.data.vertices) == vertices
assert forms.status_of(ball)[0] == "Forms out of date"
# Another size set meanwhile gives them up, and starts none.
making = begun(0.01)
settings.detail_size = 0.2
assert forms.stopping(ball)
ended(making)
assert forms.held(ball) == before and not forms.making(ball)
# So does another file, whose objects may have the same names.
making = begun(0.01)
forms.stop_all()
making.thread.join(30.0)
assert not making.thread.is_alive() and making.poll() is None and shown.holder(ball, "Forms") == before
# A remesh that makes them first is stopped as soon.
settings.detail_size = 0.01
run = job.Run(types.SimpleNamespace(counts=(0, 0, 0), forms=forms.given_of(ball, context.evaluated_depsgraph_get())))
assert run.stage == "making the Forms"
run.thread.start()
time.sleep(0.3)
assert run.thread.is_alive() and not run.hurry_up(), "forms being made are not to be hurried"
run.stop.set()
run.thread.join(30.0)
assert not run.thread.is_alive() and isinstance(run.error, engine.Stopped), run.error
settings.detail_size = 0.2
assert forms.held(ball) == before
print(f"STOPPED: the engine over {waited:.2f} s after Stop, the forms of before still there")

# A remesh takes its own models beside them: the forms stay, offered first.
# It is decided on the forms, and its quads laid on the source.
faces = len(ball.data.polygons)
shown.choose(ball, "Source")
context.view_layer.update()
tree = BVHTree.FromObject(ball, context.evaluated_depsgraph_get())
click(ball)
on_forms_poles = int(last_report["irregular_vertices"])
farthest = max(tree.find_nearest(vertex.co)[3] for vertex in shown.holder(ball, shown.choice(ball)).data.vertices)
assert farthest < 1e-4, f"a vertex of the remesh lies {farthest} off the source"
models = shown.models_held(ball)
assert models[:2] == ("Source", "Forms") and len(models) > 2, models
assert forms.held(ball) is not None and shown.choice(ball) in models[2:]
# It read the source, not the forms shown before it ran.
assert len(ball.data.polygons) == faces
print(f"REMESH: decided on the forms, {on_forms_poles} poles, laid on the source; the menu offers {models}")

# The modifier removed, not applied: the project goes on, its models held;
# Show brings the modifier back.
remesh_faces = len(ball.data.polygons)
ball.modifiers.remove(shown.modifier_of(ball))
assert len(ball.data.polygons) == remesh_faces and not shown.applied(ball)
assert results.is_enabled(ball) and forms.held(ball) is not None
bpy.ops.object.openclare_show_model(model="Forms")
assert shown.modifier_of(ball) is not None and shown.choice(ball) == "Forms"
print("REMOVED: the modifier removed, the project goes on; Show brings it back")

# No Detail Size: the forms go, the menu no longer offers them.
shown.choose(ball, "Forms")
settings.detail_size = 0.0
assert shown.holder(ball, "Forms") is None and "Forms" not in shown.models_held(ball)
assert shown.choice(ball) != "Forms"
assert len(curves_of_edges.lines_of(ball, "HARD", angle)) == len(steps)
# A remesh of the source itself, its steps read: the forms gave fewer
# poles.
click(ball)
source_poles = int(last_report["irregular_vertices"])
assert on_forms_poles < source_poles, f"{on_forms_poles} poles on the forms, {source_poles} on the source"
print(f"DROPPED: no Detail Size, no forms; the hard edges are those of the source; {source_poles} poles")

print("FORMS OK")
