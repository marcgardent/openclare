"""openclare taken off an object by the × of its panel (`remesh.removal`):
the object is as one openclare was never used on, its own mesh and the curves
drawn on it are as they were, the other objects keep what they have, undo
gives everything back, and openclare can be added again.

Run with (no screen needed):
blender -b --factory-startup --python-exit-code 1 --python blender/test_removal.py"""

import pathlib
import sys
import tempfile
from types import SimpleNamespace

import bpy
import numpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.base import engine  # noqa: E402
from openclare.remesh import (  # noqa: E402
    convert, curves, forms, forms_sculpt, job, panels, picker, place, removal, results, setup, shown, tmesh,
)
from openclare.remesh.report import REPORT  # noqa: E402

openclare.register()
context = bpy.context
FOLDER = tempfile.TemporaryDirectory()
SHOWN = {name: getattr(bpy.types, f"OPENCLARE_PT_{name}") for name in ("panel", "input", "go")}


def points(count):
    mesh = bpy.data.meshes.new("points")
    mesh.from_pydata([(0, 0, row) for row in range(count)], [], [])
    return mesh


def select(*owners):
    for each in context.selected_objects:
        each.select_set(False)
    for each in owners:
        each.select_set(True)
    context.view_layer.objects.active = owners[0]


def clean():
    for each in list(bpy.data.objects):
        bpy.data.objects.remove(each)
    bpy.data.orphans_purge(do_recursive=True)


def cube(name):
    bpy.ops.mesh.primitive_cube_add()
    context.active_object.name = name
    return context.active_object


def draw_curve(owner):
    """A curve along an edge of the cube, in its Mesh Overlay."""
    owner.data.edges[0].use_edge_sharp = True
    assert curves.convert(owner, "SHARP") == 1


def laid():
    line = numpy.array([(k, k % 2, 0) for k in range(5)], numpy.float32)
    return [("lines", engine.Shape("layout", 0, line, None, numpy.array([5], numpy.uint32), None, (1.0, 1.0, 1.0)))]


def used(name):
    """An object openclare is used on in every way, its Refined shown."""
    owner = cube(name)
    owner.modifiers.new("Bevel", "BEVEL")
    setup.enable(owner, setup.default_answers())
    draw_curve(owner)
    owner.openclare.quads = 1234
    owner.openclare.detail_size = 0.01
    forms.start(owner)
    for model, count in (("Draft", 20), ("Refined", 40)):
        shown.hold_model(owner, points(count), model, True)
    owner[REPORT] = {"quads": "40"}
    owner[curves.FAILED] = True
    curves.every_item(owner)[0][curves.LET_GO] = True
    owner.data.openclare_poles.items.add().valence = 5
    tmesh.keep(owner, laid())
    assert shown.models_held(owner) == ("Source", "Forms", "Draft", "Refined")
    return owner


def kept(owner):
    """All a file keeps of `owner` and its mesh that is not Blender's own."""
    block = {}
    for data in (owner, owner.data):
        system = getattr(data, "bl_system_properties_get", lambda: None)()
        for held in (data, system):
            for key in held.keys() if held is not None else ():
                value = held[key]
                block[type(data).__name__, key] = value.to_dict() if hasattr(value, "to_dict") else value
    # The curves are compared apart. Read once, a pointer to nothing is kept
    # empty by Blender 5.
    return {key: value for key, value in block.items() if value not in ({}, None) and key[1] != "mesh_overlays"}


def curves_of(owner):
    return [(curve.name, [tuple(point) for point in curves.points_of(curve)], curves.marks_of(curve), curve.use)
            for curve in curves.every_item(owner)]


def shape_of(mesh):
    return [tuple(vertex.co) for vertex in mesh.vertices], [tuple(face.vertices) for face in mesh.polygons]


def vertices_seen(owner):
    return len(owner.evaluated_get(context.evaluated_depsgraph_get()).data.vertices)


def expect_never_used(owner, never):
    """`owner` keeps nothing `never`, an object openclare was never used on,
    does not."""
    assert kept(owner) == kept(never), (kept(owner), kept(never))
    assert owner.openclare_source is None and tmesh.shapes_of(owner) is None
    assert [modifier.name for modifier in owner.modifiers] == [modifier.name for modifier in never.modifiers]
    assert shown.models_held(owner) == ("Source",) and shown.choice(owner) == "Source"
    assert vertices_seen(owner) == vertices_seen(never)
    assert not panels.in_use(owner) and not removal.removable(owner)
    assert curves.followed(owner) == curves.followed(never) and not curves.let_go(owner)[0]


def click():
    """What the two × do once confirmed: that of openclare, then that of
    Forms, which the first leaves."""
    assert bpy.ops.object.openclare_remove.poll()
    assert bpy.ops.object.openclare_remove() == {"FINISHED"}
    if forms.has_forms(context.active_object):
        assert bpy.ops.object.openclare_remove_forms() == {"FINISHED"}


# Used in every way, then removed: nothing left of it, but the mesh and the
# curves, as on an object with the same curves openclare was never used on.
clean()
never = cube("never")
never.modifiers.new("Bevel", "BEVEL")
draw_curve(never)
select(never)
assert not bpy.ops.object.openclare_remove.poll(), "nothing to remove"
owner = used("owner")
select(owner)
BEVELLED = vertices_seen(never)
mesh, shape, drawn = owner.data, shape_of(owner.data), curves_of(owner)
assert vertices_seen(owner) == 40 and SHOWN["panel"].poll(context) and SHOWN["go"].poll(context)
assert removal.warning(owner) == ("The Draft and Refined will be deleted. Apply openclare Show instead to keep the "
                                  "Refined.")
shown.choose(owner, "Source")
assert removal.warning(owner) == "The Draft and Refined will be deleted."
shown.choose(owner, "Refined")
context.view_layer.update()
bpy.ops.ed.undo_push(message="Used")
click()
expect_never_used(owner, never)
assert owner.data == mesh and shape_of(mesh) == shape and curves_of(owner) == drawn and len(drawn) == 1
assert not SHOWN["panel"].poll(context) and not SHOWN["input"].poll(context)
assert not [each.name for each in bpy.data.objects if each not in (owner, never)], "a holder is left"
assert not [each.name for each in bpy.data.meshes if each not in (owner.data, never.data)], "a model is left"
assert not [tree.name for tree in bpy.data.node_groups if tree.name.startswith(shown.GROUP)]
print("REMOVED: nothing left, the mesh and the curves as they were")

# Undone, done again, undone: everything is back, then gone.
bpy.ops.ed.undo_push(message="Removed")
for _ in range(2):
    bpy.ops.ed.undo()
    owner, never = bpy.data.objects["owner"], bpy.data.objects["never"]
    assert vertices_seen(owner) == 40 and shown.models_held(owner) == ("Source", "Forms", "Draft", "Refined")
    assert owner.openclare.quads == 1234 and owner.openclare.project_enabled and owner[REPORT]["quads"] == "40"
    assert len(owner.data.openclare_poles.items) == 1 and tmesh.shapes_of(owner) is not None
    assert curves.let_go(owner)[1] and curves_of(owner) == drawn and forms.held(owner) is not None
    bpy.ops.ed.redo()
    owner, never = bpy.data.objects["owner"], bpy.data.objects["never"]
    expect_never_used(owner, never)
print("UNDO AND REDO: all of it back, then gone")

# Added again: as the first time.
select(owner)
for each in (owner, never):
    setup.enable(each, setup.default_answers())
assert owner.openclare.quads == never.openclare.quads == setup.DEFAULT_COUNT
assert curves.followed(owner) == curves.followed(never) != []
shown.hold_model(owner, points(25), "Draft", True)
assert vertices_seen(owner) == 25 and removal.lost(owner) == ["Draft"]
click()
# Saved and opened: nothing comes back.
path = str(pathlib.Path(FOLDER.name) / "removed.blend")
bpy.ops.wm.save_as_mainfile(filepath=path)
bpy.ops.wm.open_mainfile(filepath=path)
owner = bpy.data.objects["owner"]
assert not panels.in_use(owner) and len(owner.modifiers) == 1 and curves_of(owner) == drawn
assert sorted(bpy.data.objects.keys()) == ["never", "owner"]
print("ADDED AGAIN, SAVED: as the first time")

# Nothing made: no question. The Forms as the engine made them are no loss.
clean()
owner = cube("owner")
setup.enable(owner, setup.default_answers())
assert removal.warning(owner) is None
owner.openclare.detail_size = 0.01
forms.start(owner)
assert forms.held(owner) is not None and removal.warning(owner) is None
shown.holder(owner, "Forms")[forms.SCULPTED] = True
assert removal.lost(owner) == []
click()
assert shown.models_held(owner) == ("Source",)

# The object of the panel alone, several selected; the copies keep theirs, on
# a mesh of their own (Shift+D) or the same (Alt+D).
clean()
first = used("first")
select(first)
bpy.ops.object.duplicate()
copy = context.active_object
select(first)
bpy.ops.object.duplicate(linked=True)
linked = context.active_object
assert linked.data == first.data != copy.data
select(first, copy, linked)
click()
assert not panels.in_use(first) and vertices_seen(first) == BEVELLED
for each in (copy, linked):
    assert vertices_seen(each) == 40 and removal.removable(each) and each.openclare.quads == 1234
    assert shown.models_held(each) == ("Source", "Forms", "Draft", "Refined") and each[REPORT]["quads"] == "40"
    assert len(each.data.openclare_poles.items) == 1 and curves.let_go(each)[0]
# The last of those that share the mesh takes the poles away.
select(linked)
click()
assert not len(first.data.openclare_poles.items) and len(copy.data.openclare_poles.items) == 1
assert vertices_seen(copy) == 40
print("COPIES: those of the others stay")

# While a remesh runs on the object, while its Forms are sculpted, out of
# Object Mode: not offered. Another object is free.
clean()
other, owner = used("other"), used("owner")
job.RUNNING = SimpleNamespace(view=SimpleNamespace(owner_name="owner"))
select(owner)
assert not bpy.ops.object.openclare_remove.poll()
select(other)
assert bpy.ops.object.openclare_remove.poll()
job.RUNNING = None
select(owner)
sculpted = forms_sculpt.edit(context, owner)
assert not removal.removable(sculpted)
forms_sculpt.object_mode(context, sculpted)
owner.hide_set(False)
select(owner)
assert not bpy.ops.object.openclare_remove.poll()
forms_sculpt.cancel(context, sculpted)
select(owner)
bpy.ops.object.mode_set(mode="EDIT")
assert not bpy.ops.object.openclare_remove.poll()
bpy.ops.object.mode_set(mode="OBJECT")
assert bpy.ops.object.openclare_remove.poll()

# While its hard edges are sought: they are given up, no curve comes after.
found = []
search = convert.Search(owner, 0.5, lambda *told: found.append(told))
assert convert.searching(owner)
before = curves_of(owner)
click()
search.thread.join()
assert search.poll() is None and not found and not convert.searching(owner) and curves_of(owner) == before
# While the questions are asked again, and a size picked.
setup.enable(owner, setup.default_answers())
setup.restart(owner)
picker.STATE.update(owner="owner", on=True)
click()
assert not setup.asking(owner) and not picker.STATE["on"] and not panels.in_use(owner)
picker.STATE.update(owner="", on=False)
print("AT WORK: refused, or stopped")

# A result of an earlier version, an object of its own: its mesh stays, and
# the object it was made from keeps openclare.
clean()
source = used("source")
made = bpy.data.objects.new("source.quads", points(30))
context.collection.objects.link(made)
made.openclare_source = source
made[REPORT] = {"quads": "30"}
select(made)
assert results.source_of(made) == source and SHOWN["panel"].poll(context) and removal.warning(made) is None
click()
assert not panels.in_use(made) and REPORT not in made and len(made.data.vertices) == 30
assert vertices_seen(source) == 40 and panels.in_use(source) and len(source.data.openclare_poles.items) == 1

# The menu of a file of before Forms; a modifier renamed.
select(source)
modifier = shown.modifier_of(source)
modifier.node_group = shown.group(shown.BEFORE_FORMS)
modifier.name = "Show"
click()
assert [each.name for each in source.modifiers] == ["Bevel"] and not panels.in_use(source)
print("EARLIER VERSIONS: a result, a modifier of before")

# With the panel elsewhere, the button that adds it takes its place.
setup.enable(source, setup.default_answers())
place.chosen = lambda: place.SIDEBAR
place.apply()
click()
assert bpy.types.OPENCLARE_PT_add.poll(context) and panels.addable(source)
assert not bpy.types.OPENCLARE_PT_panel.poll(context) and not bpy.types.OPENCLARE_PT_input.poll(context)

FOLDER.cleanup()
openclare.unregister()
print("REMOVAL OK")
