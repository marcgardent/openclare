"""The overlays of a mesh (`Mesh.oc1_overlays`): several per mesh, the
tools drawing in the active one, each with its own mirror, kept by the file;
and the remesh of an object following the overlays its settings name
(`OpenclareSettings.followed`), whichever is active, several at once, each
dropped by unticking it, through a rename, an undo and an Apply of the
modifier that shows its result.

Run with:
blender -b --factory-startup --python-exit-code 1 --python blender/test_mesh_overlays.py"""

import math
import pathlib
import sys
import tempfile

import bpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare import bridge  # noqa: E402
from openclare.mesh_overlay import attributes, draw, loops, mirror  # noqa: E402
from openclare.remesh import curves as remesh_curves, settings as remesh_settings, shown  # noqa: E402

openclare.register()


def ring(height, count=90):
    radius = math.sqrt(1.0 - height * height)
    return [(radius * math.cos(a), radius * math.sin(a), height) for a in (2 * math.pi * k / count for k in range(count))]


# The curves carry the attributes the remesh declares (D3): Remesh With
# listed, Locked a setting, Sharp and Seam marks; the overlay names none.
assert attributes.names() == ["use", "locked", "sharp", "seam"]
assert [one.name for one in attributes.listed()] == ["use"] and [one.name for one in attributes.settings()] == ["locked"]
assert [one.name for one in attributes.marks()] == ["sharp", "seam"]
known = loops.OpenclareLoop.bl_rna.properties
assert all(name in known for name in attributes.names()) and known["locked"].default and not known["sharp"].default
tool = bpy.ops.object.openclare_draw_loop.get_rna_type().properties
assert "sharp" in tool and "seam" in tool and "locked" not in tool
# The colour of a curve is that of its last mark on.
assert attributes.colour((True, True), None) == attributes.DECLARED["seam"].colour
assert attributes.colour((True, False), None) == attributes.DECLARED["sharp"].colour
assert attributes.colour((False, False), "plain") == "plain"
print("ATTRIBUTES: declared by bridge, kept by the overlay under their names")

bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4)
ball = bpy.context.active_object
overlays = ball.data.oc1_overlays

# A mesh starts with no overlay: read, it has no curve; written, it refuses.
assert len(overlays.items) == 0 and loops.layer(ball.data) is loops.NO_OVERLAY
assert not loops.layer(ball.data).items and loops.owner_shown(bpy.context) is None
try:
    loops.put(loops.layer(ball.data), "active", 0)
    raise AssertionError("wrote in no overlay")
except TypeError:
    pass

# The first curve drawn makes the first overlay, named "Overlay".
draw.kept(bpy.context, ball, ring(0.0), True, (False, False), None, 0.02)
assert [one.name for one in overlays.items] == ["Overlay"] and overlays.active == 0
# The first overlay of a mesh is followed by its object's remesh.
assert remesh_settings.followed_names(ball.oc1_settings) == ["Overlay"]
first = loops.layer(ball.data)
assert len(first.items) == 1 and loops.overlay_of(first.items[0]) == first

# A second overlay, made active: the tools draw in it, the first keeps its own.
with bpy.context.temp_override(object=ball, active_object=ball):
    assert bpy.ops.object.mesh_overlay_add() == {"FINISHED"}
assert [one.name for one in overlays.items] == ["Overlay", "Overlay.001"] and overlays.active == 1
assert not loops.layer(ball.data).items
draw.kept(bpy.context, ball, ring(0.4), True, (True, False), None, 0.02)
draw.kept(bpy.context, ball, ring(-0.4), True, (False, True), None, 0.02)
second = loops.layer(ball.data)
assert len(second.items) == 2 and len(overlays.items[0].items) == 1
assert loops.overlay_of(second.items[1]) == second

# The remesh reads the active overlay.
curves, marks = bridge.loops_of(ball.data)
assert len(curves) == 2 and marks == [(True, False), (False, True)], marks
overlays.active = 0
curves, marks = bridge.loops_of(ball.data)
assert len(curves) == 1 and marks == [(False, False)], marks

# Each overlay has its own mirror.
mirror.toggle(ball, "X")
assert mirror.axis_of(ball) == 0 and overlays.items[0].mirror == "X" and overlays.items[1].mirror == "NONE"
assert mirror.axis_of(ball, overlays.items[1]) is None
overlays.active = 1
assert mirror.axis_of(ball) is None
mirror.toggle(ball, "Z")
assert mirror.axis_of(ball) == 2 and overlays.items[0].mirror == "X"
mirror.toggle(ball, "Z")
assert mirror.axis_of(ball) is None

# Hidden, an overlay is not drawn; the others are.
overlays.items[0].show = False
assert loops.shown_layers(ball.data) == [overlays.items[1]]
overlays.items[0].show = True

# The active overlay removed: the one before it becomes active.
with bpy.context.temp_override(object=ball, active_object=ball):
    assert bpy.ops.object.mesh_overlay_remove() == {"FINISHED"}
assert [one.name for one in overlays.items] == ["Overlay"] and overlays.active == 0
assert len(loops.layer(ball.data).items) == 1
print("OVERLAYS: two overlays, each drawn in while active, each with its mirror")

# A second mesh with an overlay of its own, followed; both kept by the file.
bpy.ops.mesh.primitive_uv_sphere_add(location=(4.0, 0.0, 0.0))
sphere = bpy.context.active_object
sphere.oc1_settings.symmetry = "Y"
loops.add(sphere.data, ring(0.2), True, (True, False))
path = pathlib.Path(tempfile.mkdtemp()) / "saved.blend"
bpy.ops.wm.save_as_mainfile(filepath=str(path))
bpy.ops.wm.open_mainfile(filepath=str(path))
assert remesh_settings.followed_names(bpy.data.objects["Sphere"].oc1_settings) == ["Overlay"]
assert [len(one.items) for one in bpy.data.meshes["Icosphere"].oc1_overlays.items] == [1]
print("SAVED: the overlays and what follows them are kept")


# The remesh follows the overlays its settings name, not the active one: two
# overlays, each with a sharp ring, one above, one below.
def alone(target):
    for other in bpy.context.selected_objects:
        other.select_set(False)
    bpy.context.view_layer.objects.active = target
    target.select_set(True)


def sharp_heights(obj):
    """The heights of the vertices of the sharp edges of what `obj` shows."""
    mesh = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    heights = {round(mesh.vertices[v].co.z, 1) for edge in mesh.edges if edge.use_edge_sharp for v in edge.vertices}
    obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh_clear()
    return heights


def remeshed(obj):
    """What the remesh of `obj` made: the object it is held in."""
    alone(obj)
    assert bpy.ops.object.openclare_remesh() == {"FINISHED"}
    return bpy.context.active_object


bpy.ops.mesh.primitive_uv_sphere_add(location=(0.0, 8.0, 0.0), segments=48, ring_count=24)
head = bpy.context.active_object
head.oc1_settings.quads, head.oc1_settings.adaptive_size = 600, 0.0
draw.kept(bpy.context, head, ring(0.5), True, (True, False), None, 0.02)
with bpy.context.temp_override(object=head, active_object=head):
    assert bpy.ops.object.mesh_overlay_add() == {"FINISHED"}
draw.kept(bpy.context, head, ring(-0.5), True, (True, False), None, 0.02)
named = [one.name for one in head.data.oc1_overlays.items]
# Each new overlay is followed: the remesh reads both, the first first.
assert named == ["Overlay", "Overlay.001"], named
assert remesh_settings.followed_names(head.oc1_settings) == named
assert remesh_curves.followed(head) == named
assert remesh_curves.overlays_of(head) == (head.data.oc1_overlays, "items")
assert len(remesh_curves.loops_of(head, None)[0]) == 2
assert [loop.points[0].co[2] > 0 for loop in remesh_curves.items(head)] == [True, False]
assert sharp_heights(remeshed(head)) == {0.5, -0.5}, sharp_heights(bpy.context.active_object)


def follow(obj, name, on):
    alone(obj)
    assert bpy.ops.object.openclare_follow_overlay(overlay=name, follow=on) == {"FINISHED"}


# Unticked, an overlay is kept and no longer followed: the active one, the
# second, is not read.
follow(head, "Overlay.001", False)
assert remesh_curves.followed(head) == ["Overlay"] and len(head.data.oc1_overlays.items[1].items) == 1
assert len(remesh_curves.loops_of(head, None)[0]) == 1
assert sharp_heights(remeshed(head)) == {0.5}, sharp_heights(bpy.context.active_object)
follow(head, "Overlay.001", True)
follow(head, "Overlay", False)
assert remesh_curves.followed(head) == ["Overlay.001"]
below = remeshed(head)
assert sharp_heights(below) == {-0.5}, sharp_heights(below)
below = below.name

# Renamed, the overlay is followed under its new name; another object of
# another mesh is left as it was.
head.data.oc1_overlays.items[1].name = "Below"
assert remesh_settings.followed_names(head.oc1_settings) == ["Below"]
assert remesh_settings.followed_names(bpy.data.objects["Sphere"].oc1_settings) == ["Overlay"]
# A name the mesh has not: nothing followed, no curve.
remesh_settings.set_followed(head.oc1_settings, ["Nowhere"])
assert remesh_curves.loops_of(head, None) == ([], []) and not remesh_curves.items(head)
remesh_settings.set_followed(head.oc1_settings, ["Overlay"])

# The choice is undone as any other setting.
if bpy.ops.ed.undo_push.poll():
    bpy.ops.ed.undo_push(message="Follow Overlay")
    remesh_settings.set_followed(head.oc1_settings, ["Below"])
    bpy.ops.ed.undo_push(message="Follow Below")
    name = head.name
    bpy.ops.ed.undo()
    head = bpy.data.objects[name]
    assert remesh_curves.followed(head) == ["Overlay"], remesh_curves.followed(head)
    print("UNDO: the overlays followed are undone")

# The result taken into the object, as a click does, shown by the modifier
# "openclare Show": Apply makes it the mesh of the object.
shown.adopt(head, bpy.data.objects[below], "Refined")
held = shown.modifier_of(head)
assert held is not None and shown.choice(head) == "Refined"
alone(head)
with bpy.context.temp_override(object=head, active_object=head):
    assert bpy.ops.object.modifier_apply(modifier=held.name) == {"FINISHED"}
assert shown.modifier_of(head) is None and sharp_heights(head) == {-0.5}, sharp_heights(head)
assert [one.name for one in head.data.oc1_overlays.items] == ["Overlay", "Below"]
print("APPLY: the model shown is the mesh of the object")
print("FOLLOWED: the remesh follows the overlays named in its settings, several at once, renamed or not")
