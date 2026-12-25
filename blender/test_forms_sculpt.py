"""Sculpting the Forms: Edit Forms copies them into an object of their own,
the source hidden and never touched; Done stores the sculpt as the forms,
kept whatever the source and the Detail Size become, until Make Forms
Again; Cancel, or the copy deleted, stores nothing.

Run with (no screen needed):
blender -b --factory-startup --python-exit-code 1 --python blender/test_forms_sculpt.py"""

import pathlib
import sys
import tempfile

import bmesh
import bpy
import numpy
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.base import generations  # noqa: E402
from openclare.remesh import forms, forms_sculpt, job, shown  # noqa: E402
from openclare.remesh.operators import OPENCLARE_OT_remesh  # noqa: E402

openclare.register()
context = bpy.context


class Clicked(job.Background, openclare.remesh.remeshing.Remeshing):
    """Remesh to Quads, clicked, without its window (`test_forms.py`)."""

    drafts = clicked = True

    def __init__(self):
        self.draft, self.draft_object, self.curves = False, None, []

    def report(self, kind, message):
        pass


def click(owner):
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


def positions_of(mesh):
    found = numpy.empty((len(mesh.vertices), 3))
    mesh.vertices.foreach_get("co", found.ravel())
    return found


for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj)
# A cube of small faces: forms made of them, which a brush could move.
bpy.ops.mesh.primitive_cube_add()
cube = context.active_object
fine = bpy.data.meshes.new("fine")
made = bmesh.new()
made.from_mesh(cube.data)
bmesh.ops.subdivide_edges(made, edges=made.edges[:], cuts=7, use_grid_fill=True)
made.to_mesh(fine)
made.free()
cube.data = fine
cube.oc1_settings.project_enabled = True
cube.oc1_settings.density_type, cube.oc1_settings.largest_quad = "QUAD_SIZE", 0.5
cube.oc1_settings.detail_size = 0.2
bpy.ops.object.openclare_make_forms()
source = positions_of(cube.data)
holder = forms.held(cube)
assert holder is not None and not forms.sculpted(cube)
made_forms = positions_of(holder.data)
print(f"FORMS: {len(made_forms)} vertices")

# Edit Forms: a copy where the cube is, the cube hidden, the copy active.
bpy.ops.object.openclare_edit_forms()
copy = forms_sculpt.copy_of(cube)
assert copy is not None and copy.name == "Forms of Cube", copy
assert context.view_layer.objects.active == copy and cube.hide_get()
assert forms_sculpt.source_of(copy) == cube
assert forms.ON_SOURCE not in copy.data.attributes
assert len(copy.data.vertices) == len(made_forms)
assert copy.matrix_world == cube.matrix_world
assert not bpy.ops.object.openclare_edit_forms.poll()
print(f"EDIT: '{copy.name}' in mode {copy.mode}, the cube hidden")

# The sculpt: the top pushed down by 0.1, its triangles joined into quads
# as Voxel Remesh or Edit Mode would leave them.
bpy.ops.object.mode_set(mode="OBJECT")
edited = bmesh.new()
edited.from_mesh(copy.data)
for vertex in edited.verts:
    if vertex.co.z > 0.99:
        vertex.co.z -= 0.1
bmesh.ops.join_triangles(edited, faces=edited.faces[:], angle_face_threshold=0.1, angle_shape_threshold=3.2)
edited.to_mesh(copy.data)
edited.free()
assert any(face.loop_total == 4 for face in copy.data.polygons)
sculpt = positions_of(copy.data)
bpy.ops.object.openclare_forms_done()
assert forms_sculpt.copy_of(cube) is None and "Forms of Cube" not in bpy.data.objects
assert not cube.hide_get() and context.view_layer.objects.active == cube
holder = forms.held(cube)
assert holder is not None and forms.sculpted(cube)
assert numpy.allclose(positions_of(holder.data), sculpt, atol=1e-6)
assert all(face.loop_total == 3 for face in holder.data.polygons)
assert numpy.array_equal(positions_of(cube.data), source), "the source was touched"
assert shown.choice(cube) == "Forms"
# Each vertex of the sculpt lands on the source again.
tree = BVHTree.FromPolygons([tuple(p) for p in source], [tuple(f.vertices) for f in cube.data.polygons])
on_source = numpy.empty((len(holder.data.vertices), 3), numpy.float32)
holder.data.attributes[forms.ON_SOURCE].data.foreach_get("vector", on_source.ravel())
farthest = max(tree.find_nearest(point)[3] for point in on_source)
assert farthest < 1e-4, f"a vertex of the sculpt lands {farthest} off the source"
assert forms.status_of(cube) == ("Forms sculpted", "SCULPTMODE_HLT", True)
print("DONE: the sculpt stored as the Forms, triangulated, laid on the source; the source untouched")

# The source changes: the sculpt stays, said so, and is laid on it anew
# when read.
generations.state.generations[cube.session_uid] = generations.generation_of(cube.name) + 1
assert forms.held(cube) == holder
assert forms.status_of(cube)[0] == "Forms sculpted; the source changed since"
given = forms.given_of(cube, context.evaluated_depsgraph_get())
assert numpy.allclose(given.forms[0], sculpt, atol=1e-5)
assert forms.status_of(cube)[0] == "Forms sculpted"
# A new Detail Size, or none, leaves it as it is.
cube.oc1_settings.detail_size = 0.3
assert forms.held(cube) == holder and not forms.making(cube)
cube.oc1_settings.detail_size = 0.0
assert shown.holder(cube, "Forms") == holder
cube.oc1_settings.detail_size = 0.2
assert forms.held(cube) == holder
print("KEPT: the source changed, other Detail Sizes, none: the sculpt stays")

# The remesh reads the sculpt: its quads under the top pushed down, laid
# on the source.
click(cube)
assert forms.held(cube) == holder and forms.sculpted(cube)
remeshed = shown.holder(cube, shown.choice(cube)).data
assert len(remeshed.polygons) > 0
print(f"REMESH: {len(remeshed.polygons)} quads decided on the sculpted Forms")

# Cancel: nothing stored.
bpy.ops.object.openclare_edit_forms()
copy = forms_sculpt.copy_of(cube)
bpy.ops.object.mode_set(mode="OBJECT")
copy.data.vertices[0].co.x += 1.0
bpy.ops.object.openclare_forms_cancel()
assert forms_sculpt.copy_of(cube) is None and not cube.hide_get()
assert numpy.allclose(positions_of(forms.held(cube).data), sculpt, atol=1e-6)
print("CANCEL: nothing stored")

# The copy deleted by hand: a Cancel, the cube shown again.
bpy.ops.object.openclare_edit_forms()
bpy.data.objects.remove(forms_sculpt.copy_of(cube))
forms_sculpt.left()
assert not cube.hide_get() and numpy.allclose(positions_of(forms.held(cube).data), sculpt, atol=1e-6)
print("DELETED: the cube shown again, nothing stored")

# Another object made active, the cube here: the sculpt stored.
bpy.ops.object.openclare_edit_forms()
copy = forms_sculpt.copy_of(cube)
bpy.ops.object.mode_set(mode="OBJECT")
copy.data.vertices[0].co.x += 0.05
moved = positions_of(copy.data)
context.view_layer.objects.active = cube
forms_sculpt.left()
assert forms_sculpt.copy_of(cube) is None and not cube.hide_get()
assert numpy.allclose(positions_of(forms.held(cube).data), moved, atol=1e-6)
print("LEFT: going back to the cube stores the sculpt")

# A file saved while sculpting: the copy is known again once opened.
bpy.ops.object.openclare_edit_forms()
path = str(pathlib.Path(tempfile.mkdtemp()) / "sculpting.blend")
bpy.ops.object.mode_set(mode="OBJECT")
bpy.ops.wm.save_as_mainfile(filepath=path)
bpy.ops.wm.open_mainfile(filepath=path)
cube = bpy.data.objects["Cube"]
copy = forms_sculpt.copy_of(cube)
assert copy is not None and cube.session_uid in forms_sculpt.HIDDEN
context.view_layer.objects.active = copy
bpy.ops.object.openclare_forms_done()
assert forms_sculpt.copy_of(cube) is None and not cube.hide_get() and forms.sculpted(cube)
print("SAVED: opened again, Done offered and stored")

# Make Forms Again: the source smoothed anew, the sculpt gone.
context.view_layer.objects.active = cube
bpy.ops.object.openclare_make_forms_again()
holder = forms.held(cube)
assert holder is not None and not forms.sculpted(cube)
assert len(holder.data.vertices) == len(made_forms)
print("AGAIN: the Forms made again from the source")

print("FORMS SCULPT OK")
