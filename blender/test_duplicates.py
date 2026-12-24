"""An object duplicated in Blender keeps the models of its remesh, the forms,
the draft and the refined mesh, shown where it is; nothing done to it or to
the object it is a copy of changes those of the other. Shift+D, Alt+D,
several at once, append, copy and paste, undo and redo, forms sculpted, the
poles, what is deleted, and the files of 1.0.0-beta and before, whose
copies shared the models.

Run with (no screen needed):
blender -b --factory-startup --python-exit-code 1 --python blender/test_duplicates.py"""

import pathlib
import sys
import tempfile

import bpy
import numpy
from mathutils import Vector

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.base import engine  # noqa: E402
from openclare.remesh import forms, forms_sculpt, job, poles, setup, shown, tmesh  # noqa: E402
from openclare.remesh.operators import OPENCLARE_OT_remesh  # noqa: E402
from openclare.remesh.report import REPORT  # noqa: E402

openclare.register()
context = bpy.context
FOLDER = tempfile.TemporaryDirectory()


class Clicked(job.Background, openclare.remesh.remeshing.Remeshing):
    """The operator, clicked, without its window (`test_refined_keeps_draft.py`)."""

    drafts = clicked = True

    def __init__(self, draft):
        self.draft, self.draft_object, self.curves = draft, None, []

    def report(self, kind, message):
        pass


def click(owner, draft):
    """What a click of Draft (`draft`) or of Remesh to Quads does on `owner`."""
    operator = Clicked(draft)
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


def points(count):
    """A mesh told apart from the others by its number of vertices, its
    centre at (0, 0, 1)."""
    mesh = bpy.data.meshes.new("points")
    mesh.from_pydata([(0, 0, 2.0 * row / (count - 1)) for row in range(count)], [], [])
    return mesh


def select(*owners):
    for each in context.selected_objects:
        each.select_set(False)
    for each in owners:
        each.select_set(True)
    context.view_layer.objects.active = owners[0]


def duplicate(*owners, linked=False):
    """What Shift+D does, Alt+D with `linked`: the copies, in the order of
    their names."""
    select(*owners)
    assert bpy.ops.object.duplicate(linked=linked) == {"FINISHED"}
    return sorted(context.selected_objects, key=lambda each: each.name)


def seen(owner):
    """The model `owner` shows, its vertices, and the middle of what is seen,
    in the scene."""
    context.view_layer.update()
    evaluated = owner.evaluated_get(context.evaluated_depsgraph_get())
    at = numpy.empty(3 * len(evaluated.data.vertices), numpy.float32)
    evaluated.data.vertices.foreach_get("co", at)
    middle = evaluated.matrix_world @ Vector(at.reshape(-1, 3).mean(axis=0))
    return shown.choice(owner), len(evaluated.data.vertices), middle


def expect(owner, model, count, middle=None):
    """`owner` shows its `model`, of `count` vertices, where it is."""
    found = seen(owner)
    middle = owner.matrix_world @ Vector((0, 0, 1)) if middle is None else middle
    assert found[:2] == (model, count), (owner.name, found, model, count)
    assert (found[2] - middle).length < 1e-4, (owner.name, found[2], middle)


def fresh(name="ball"):
    """An object that holds a draft of 20 vertices and a refined mesh of 40,
    the refined shown."""
    bpy.ops.mesh.primitive_cube_add()
    owner = context.active_object
    owner.name = name
    shown.hold_model(owner, points(20), "Draft", True)
    shown.hold_model(owner, points(40), "Refined", True)
    owner[REPORT] = {"quads": "40"}
    return owner


def clean():
    for each in list(bpy.data.objects):
        bpy.data.objects.remove(each)
    bpy.data.orphans_purge(do_recursive=True)


def view():
    """The 3D view of the window, as the operators that need one take it."""
    window = context.window_manager.windows[0]
    area = next(area for area in window.screen.areas if area.type == "VIEW_3D")
    region = next(region for region in area.regions if region.type == "WINDOW")
    return {"window": window, "area": area, "region": region}


# A remesh made for good, then its copy, moved away: it shows the same model,
# where it is; remeshed itself, the original keeps its own.
clean()
bpy.ops.mesh.primitive_monkey_add()
original = context.active_object
setup.enable(original, setup.default_answers())
original.openclare.largest_quad = 0.4
click(original, draft=False)
_, vertices, middle = seen(original)
draft, refined = shown.holder(original, "Draft"), shown.holder(original, "Refined")
drafted = len(draft.data.vertices)
report = original[REPORT].to_dict()
copy, = duplicate(original)
copy.location = (5, 0, 0)
expect(copy, "Refined", vertices, middle + Vector((5, 0, 0)))
expect(original, "Refined", vertices, middle)
copy.openclare.largest_quad = 0.8
click(copy, draft=True)
coarse = seen(copy)
assert coarse[:2] != ("Refined", vertices) and coarse[1] < drafted and (coarse[2] - middle).x > 4, coarse
assert shown.models_held(copy) == ("Source", "Draft") and shown.models_held(original) == ("Source", "Draft", "Refined")
expect(original, "Refined", vertices, middle)
assert (shown.holder(original, "Draft"), shown.holder(original, "Refined")) == (draft, refined)
assert len(draft.data.vertices) == drafted and original[REPORT].to_dict() == report != copy[REPORT].to_dict()
# The original remeshed: the copy keeps its own.
click(original, draft=True)
expect(copy, "Draft", coarse[1], coarse[2])
print("REMESHED: the copy, then the original, each keeps its own models")

# Turned, scaled and mirrored, a copy shows the models as its own shape.
clean()
first = fresh()
first.location, first.rotation_euler, first.scale = (1, 2, 3), (0.3, 0.2, 0.1), (1, 2, 0.5)
copy, = duplicate(first)
copy.location, copy.rotation_euler, copy.scale = (-4, 0, 1), (1.0, 0.0, 2.0), (-2, 1, 1)
expect(first, "Refined", 40)
expect(copy, "Refined", 40)

# Alt+D, several at once: each is on its own, the mesh shared as Blender has it.
second = fresh("other")
shown.hold_model(second, points(60), "Refined", True)
one, two = duplicate(first, second)
linked, = duplicate(first, linked=True)
assert linked.data == first.data and one.data != first.data
for each, count in ((one, 40), (two, 60), (linked, 40)):
    each.location.x += 7
    expect(each, "Refined", count)
# Each model written, dropped and shown on its own.
shown.hold_model(first, points(41), "Refined", True)
shown.drop_model(one, "Refined")
shown.choose(linked, "Draft")
made = bpy.data.objects.new("made", points(22))
shown.adopt(copy, made, "Draft")
expect(first, "Refined", 41)
expect(one, "Source", 8, one.matrix_world.translation)
expect(linked, "Draft", 20)
expect(copy, "Draft", 22)
assert shown.models_held(copy) == ("Source", "Draft") and len(shown.holder(linked, "Refined").data.vertices) == 40
assert shown.models_held(first) == ("Source", "Draft", "Refined") and shown.models_held(one) == ("Source", "Draft")
# A model held alone is written in place: no holder more for each run.
held = shown.holder(first, "Refined")
shown.hold_model(first, points(43), "Refined", True)
assert shown.holder(first, "Refined") == held
# Applied, a copy ends its project: the others keep theirs.
shown.choose(one, "Draft")
select(one)
bpy.ops.object.modifier_apply(modifier=shown.MODIFIER)
assert shown.applied(one)
shown.forget(one)
assert shown.models_held(one) == ("Source",) and len(one.data.vertices) == 20
expect(linked, "Draft", 20)
print("SEVERAL COPIES: made with Shift+D and Alt+D, written, dropped, applied, each on its own")

# The poles are those of the object that shows them.
clean()
first = fresh()
for count in range(2):
    first.data.openclare_poles.items.add().valence = 5
copy, = duplicate(first)
select(copy)
assert poles.result_shown(context) == shown.holder(copy, "Refined")
poles.project_shown(context).items.remove(0)
assert (len(first.data.openclare_poles.items), len(copy.data.openclare_poles.items)) == (2, 1)
# The T-mesh and the report are kept on each.
assert copy[REPORT].to_dict() == first[REPORT].to_dict()
copy[REPORT]["quads"] = "1"
assert first[REPORT]["quads"] == "40"


def laid(count):
    line = numpy.array([(k, k % 2, 0) for k in range(count)], numpy.float32)
    return [("lines", engine.Shape("layout", 0, line, None, numpy.array([count], numpy.uint32), None, (1.0, 1.0, 1.0)))]


tmesh.keep(first, laid(8))
other, = duplicate(first)
tmesh.keep(other, laid(5))
assert [len(tmesh.shapes_of(each)[0][1].positions) for each in (first, other)] == [8, 5]
bpy.data.objects.remove(other)
print("POLES, REPORT AND T-MESH: those of each object")

# Undone and done again, at each step the models are those of then.
names = [first.name, copy.name]


def models_seen():
    return [seen(bpy.data.objects[name])[1] for name in names if name in bpy.data.objects]


bpy.ops.ed.undo_push(message="Two objects")
shown.hold_model(copy, points(33), "Refined", True)
bpy.ops.ed.undo_push(message="The copy remeshed")
shown.hold_model(first, points(34), "Refined", True)
bpy.ops.ed.undo_push(message="The original remeshed")
steps = [[34, 33], [40, 33], [40, 40]]
assert models_seen() == steps[0]
for step in steps[1:]:
    bpy.ops.ed.undo()
    assert models_seen() == step, (models_seen(), step)
for step in steps[1::-1]:
    bpy.ops.ed.redo()
    assert models_seen() == step, (models_seen(), step)
first, copy = (bpy.data.objects[name] for name in names)
shown.hold_model(first, points(40), "Refined", True)
shown.hold_model(copy, points(40), "Refined", True)
print("UNDO AND REDO: the models of each object at each step")

# Deleted, an object leaves nothing in the file, and its copies keep theirs.
select(first)
bpy.ops.object.delete()
assert "ball" not in bpy.data.objects, "the object deleted stays in the file"
expect(copy, "Refined", 40)
select(copy)
bpy.ops.object.delete()
path = str(pathlib.Path(FOLDER.name) / "deleted.blend")
bpy.ops.wm.save_as_mainfile(filepath=path)
bpy.ops.wm.open_mainfile(filepath=path)
assert not len(bpy.data.objects), [each.name for each in objects]
print("DELETED: nothing left in the file")

# Saved and opened again, models shared or not; appended, pasted: each comes
# with its models, and with no object more in the scene.
first = fresh()
copy, = duplicate(first)
copy.location.x = 5
own, = duplicate(first)
own.location.x = 9
shown.hold_model(own, points(50), "Refined", True)
names = [each.name for each in (first, copy, own)]
path = str(pathlib.Path(FOLDER.name) / "copies.blend")
bpy.ops.wm.save_as_mainfile(filepath=path)
bpy.ops.wm.open_mainfile(filepath=path)
first, copy, own = (bpy.data.objects[name] for name in names)
for each, count in ((first, 40), (copy, 40), (own, 50)):
    expect(each, "Refined", count)
with context.temp_override(**view()):
    select(copy)
    bpy.ops.view3d.copybuffer()
    # In the same file: a copy as any other.
    bpy.ops.view3d.pastebuffer()
pasted, = (each for each in context.scene.objects if each not in (first, copy, own))
expect(pasted, "Refined", 40)
shown.hold_model(pasted, points(45), "Refined", True)
expect(copy, "Refined", 40)
for appended in (False, True):
    bpy.ops.wm.read_homefile(use_empty=True)
    if appended:
        bpy.ops.wm.append(directory=f"{path}/Object/", filename=names[1])
    else:
        with context.temp_override(**view()):
            bpy.ops.view3d.pastebuffer()
    assert context.scene.objects.keys() == [names[1]], context.scene.objects.keys()
    expect(bpy.data.objects[names[1]], "Refined", 40)
    assert shown.models_held(bpy.data.objects[names[1]]) == ("Source", "Draft", "Refined")
print("SAVED, APPENDED, PASTED: the copy with its models, and nothing more in the scene")

# A file of 1.0.0-beta or before: the copies shared the models, shown where
# the original was, and the holders named it.
clean()
first = fresh()
copy, = duplicate(first)
copy.location.x = 5
gone = fresh("gone")
kept = bpy.data.collections.new(shown.COLLECTION)
kept.use_fake_user = True
for owner in (first, gone):
    for name in ("Draft", "Refined"):
        held = shown.holder(owner, name)
        held.parent = held.openclare_source = owner
        kept.objects.link(held)
for tree in bpy.data.node_groups:
    for node in tree.nodes:
        if node.bl_idname == "GeometryNodeObjectInfo":
            node.transform_space = "RELATIVE"
expect(copy, "Refined", 40, Vector((0, 0, 1)))
select(gone)
bpy.ops.object.delete()
assert "gone" in bpy.data.objects, "not as the files of before were"
names = [first.name, copy.name]
path = str(pathlib.Path(FOLDER.name) / "before.blend")
bpy.ops.wm.save_as_mainfile(filepath=path)
bpy.ops.wm.read_homefile(use_empty=True)
bpy.ops.wm.append(directory=f"{path}/Object/", filename=names[0])
assert context.scene.objects.keys() == [names[0]], context.scene.objects.keys()
bpy.ops.wm.open_mainfile(filepath=path)
first, copy = (bpy.data.objects[name] for name in names)
expect(first, "Refined", 40)
expect(copy, "Refined", 40)
shown.hold_model(first, points(44), "Refined", True)
expect(copy, "Refined", 40)
assert shown.COLLECTION not in bpy.data.collections
bpy.ops.wm.save_as_mainfile(filepath=path)
bpy.ops.wm.open_mainfile(filepath=path)
assert sorted(each.name for each in bpy.data.objects if each.users_scene) == names and "gone" not in bpy.data.objects, bpy.data.objects.keys()
expect(bpy.data.objects[names[0]], "Refined", 44)
expect(bpy.data.objects[names[1]], "Refined", 40)
print("A FILE OF BEFORE: its copies show their models where they are, each its own")

# The forms: made again, sculpted, each object's are its own.
clean()
bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24)
ball = context.active_object
ball.openclare.detail_size = 0.2
forms.start(ball)
holder = forms.held(ball)
assert holder is not None and shown.choice(ball) == "Forms"
count = len(holder.data.vertices)
copy, = duplicate(ball)
copy.location.x = 3
context.view_layer.update()
assert forms.held(copy) == holder, "the copy asks for forms it has"
assert forms.held(ball) == holder, "duplicated, an object asks for the forms it has"
copy.openclare.detail_size = 0.4
forms.start(copy)
assert forms.held(copy) not in (None, holder) and forms.held(ball) == holder and len(holder.data.vertices) == count
copy.openclare.detail_size = 0.0
assert shown.models_held(copy) == ("Source",) and forms.held(ball) == holder
# Copied, then the forms of the original sculpted.
copy, = duplicate(ball)
sculpted = forms_sculpt.edit(context, ball)
forms_sculpt.object_mode(context, sculpted)
sculpted.data.vertices[0].co.z += 0.5
top = max(vertex.co.z for vertex in holder.data.vertices)
# The object being sculpted duplicated: an object as any other, never stored.
spare, = duplicate(sculpted)
assert forms_sculpt.source_of(spare) is None and forms_sculpt.copy_of(ball) == sculpted
forms_sculpt.store(context, sculpted)
assert spare.name in context.scene.objects and spare.openclare_forms_of is None and forms_sculpt.copy_of(ball) is None
assert forms.sculpted(ball) and not forms.sculpted(copy) and forms.held(copy) == holder
assert max(vertex.co.z for vertex in forms.held(copy).data.vertices) == top
# Sculpted forms copied, then the source of the original changed: they are
# laid on it again, not those of the copy.
copy, = duplicate(ball)
held = forms.held(ball)
assert forms.held(copy) == held
forms.MADE_AT[forms.forms_name(ball)] = -1
assert forms.given_of(ball, context.evaluated_depsgraph_get()).forms is not None
assert forms.held(ball) != held == forms.held(copy) and forms.sculpted(ball) and forms.sculpted(copy)
assert not forms.source_changed(ball)
# A copy given the name of one deleted: its forms are not taken for those.
name, uid = copy.name, copy.session_uid
forms.start(copy)
select(copy)
bpy.ops.object.delete()
forms.MADE_AT = {key: made - 1 if key[0] == uid else made for key, made in forms.MADE_AT.items()}
copy, = duplicate(ball)
assert copy.name == name and forms.held(copy) == forms.held(ball) and not forms.source_changed(copy)
print("FORMS: made again and sculpted, those of the others stay")

FOLDER.cleanup()
print("DUPLICATES OK")
