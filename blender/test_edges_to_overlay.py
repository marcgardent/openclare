"""Curves made of the edges selected in Edit Mode (docs/MESH_OVERLAY.md
CAL-12 to CAL-16, docs/MESH_OVERLAY_IMPLEMENTATION.md OEG-01 to OEG-05): the
runs they give and their marks, a new overlay or the active one, what greys
the actions out, the mirror, one step of undo in Edit Mode.

Run with (no screen needed):
blender -b --factory-startup --python-exit-code 1 --python blender/test_edges_to_overlay.py"""

import pathlib
import sys

import bmesh
import bpy
import numpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.bridge import from_edges  # noqa: E402
from openclare.mesh_overlay import anchor, loops  # noqa: E402
from openclare.remesh import settings  # noqa: E402

openclare.register()
context = bpy.context
NEW, ADD = bpy.ops.mesh.openclare_edges_new_overlay, bpy.ops.mesh.openclare_edges_add_to_overlay


def cube(name="Cube"):
    """A cube of side 2, alone, in Edit Mode by edges, nothing selected."""
    if context.active_object is not None and context.active_object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj)
    bpy.ops.mesh.primitive_cube_add(size=2.0)
    owner = context.active_object
    owner.name = name
    edit(owner)
    return owner


def edit(owner):
    bpy.ops.object.mode_set(mode="EDIT")
    context.tool_settings.mesh_select_mode = (False, True, False)
    bpy.ops.mesh.select_all(action="DESELECT")


def edges(edited, keep):
    """The edges of the edit mesh `edited` both of whose ends `keep` says yes
    to."""
    return [edge for edge in edited.edges if all(keep(vertex.co) for vertex in edge.verts)]


def select(owner, keep):
    edited = bmesh.from_edit_mesh(owner.data)
    for edge in edges(edited, keep):
        edge.select_set(True)
    edited.select_flush_mode()
    bmesh.update_edit_mesh(owner.data)


def top(co):
    return co.z > 0.5


def bottom(co):
    return co.z < -0.5


def state_of(owner):
    """The mode, the selection and the marks of the edit mesh."""
    edited = bmesh.from_edit_mesh(owner.data)
    return owner.mode, [(edge.select, edge.smooth, edge.seam) for edge in edited.edges]


def overlays(mesh):
    return [(one.name, [(loop.name, loop.closed, loop.sharp, loop.seam, loop.locked,
                         [tuple(round(x, 4) for x in point.co) for point in loop.points]) for loop in one.items])
            for one in mesh.oc1_overlays.items]


def on_top_edges(loop):
    points = loops.points_of(loop)
    assert numpy.allclose(points[:, 2], 1.0, atol=1e-4), points
    assert numpy.allclose(numpy.abs(points[:, :2]).max(axis=1), 1.0, atol=1e-4), points


def look():
    for _ in range(3):
        anchor.step(context)


def refused(operator):
    return not operator.poll()


# Before Blender 5.3, undo in Edit Mode would leave the curves: greyed out.
if bpy.app.version < from_edges.UNDONE_SINCE:
    owner = cube()
    select(owner, lambda co: co.z > 0.5)
    assert not NEW.poll() and not ADD.poll()
    openclare.unregister()
    print("test_edges_to_overlay: OK (greyed out before Blender 5.3)")
    sys.exit(0)

# Nothing selected: both greyed out. A mesh without overlay: nothing to add to.
owner = cube()
assert refused(NEW) and refused(ADD)
select(owner, top)
assert NEW.poll() and refused(ADD)

# A closed ring of edges: one closed curve, Strict, without mark, on the edges,
# in a new overlay, active and followed; the edit mesh as it was.
before = state_of(owner)
assert NEW() == {"FINISHED"}
assert state_of(owner) == before
project = loops.layer(owner.data)
assert [one.name for one in owner.data.oc1_overlays.items] == ["Edges"]
assert len(project.items) == 1
loop = project.items[0]
assert (loop.closed, loop.locked, loop.use, loop.sharp, loop.seam) == (True, True, True, False, False)
assert len(loop.controls), "no control point to edit the curve by"
on_top_edges(loop)
assert settings.followed_names(owner.oc1_settings) == ["Edges"]

# Anchored in Edit Mode, and still on the edges once out of it.
look()
assert loop.anchored
bpy.ops.object.mode_set(mode="OBJECT")
look()
loop = loops.layer(owner.data).items[0]
assert loop.anchored
on_top_edges(loop)

# Added to the active overlay: the curves there before are not touched.
edit(owner)
select(owner, bottom)
kept = overlays(owner.data)[0][1]
# Left out of the remesh by the user: adding to it does not tick it again.
settings.follow(owner.oc1_settings, "Edges", False)
assert ADD() == {"FINISHED"}
after = overlays(owner.data)
assert len(after) == 1 and after[0][1][:len(kept)] == kept and len(after[0][1]) == len(kept) + 1
assert loops.layer(owner.data).items[1].closed
assert settings.followed_names(owner.oc1_settings) == []

# A hidden overlay takes no curve.
loops.layer(owner.data).show = False
assert refused(ADD) and NEW.poll()

# The marks of the edges, cut where they change, read from the edit mesh before
# it is written to the mesh; a vertex moved there too.
owner = cube()
edited = bmesh.from_edit_mesh(owner.data)
ring = edges(edited, top)
ring[0].smooth = False
ring[1].seam = True
for vertex in edited.verts:
    if vertex.co.z > 0.5:
        vertex.co.z = 1.5
select(owner, top)
before = state_of(owner)
assert NEW() == {"FINISHED"}
assert state_of(owner) == before
made = loops.layer(owner.data).items
assert sorted((loop.sharp, loop.seam) for loop in made) == [(False, False), (False, True), (True, False)], \
    [(loop.sharp, loop.seam) for loop in made]
assert not any(loop.closed for loop in made)
assert all(numpy.allclose(loops.points_of(loop)[:, 2], 1.5, atol=1e-4) for loop in made)

# Edges that branch: one curve a run.
owner = cube()
select(owner, lambda co: True)
assert NEW() == {"FINISHED"}
assert len(loops.layer(owner.data).items) == 12

# With a mirror: only the curves reaching the side drawn on.
owner = cube()
bpy.ops.object.mode_set(mode="OBJECT")
owner.modifiers.new("Mirror", "MIRROR")
edit(owner)
sides = lambda co: co.x > 0.5 and co.z > 0.5  # noqa: E731
others = lambda co: co.x < -0.5 and co.z > 0.5  # noqa: E731
select(owner, sides)
select(owner, others)
assert NEW() == {"FINISHED"}
made = loops.layer(owner.data).items
assert len(made) == 1 and loops.points_of(made[0])[:, 0].min() > 0.5, overlays(owner.data)
# The mirror of the overlay written into.
loops.layer(owner.data).mirror_side = "NEGATIVE"
assert ADD() == {"FINISHED"}
made = loops.layer(owner.data).items
assert len(made) == 2 and loops.points_of(made[1])[:, 0].max() < -0.5, overlays(owner.data)
# Nothing on the side drawn on: nothing made.
bpy.ops.mesh.select_all(action="DESELECT")
select(owner, sides)
kept = overlays(owner.data)
assert ADD() == {"CANCELLED"} and overlays(owner.data) == kept

# Several objects in Edit Mode: the active one only.
owner = cube()
bpy.ops.object.mode_set(mode="OBJECT")
bpy.ops.mesh.primitive_cube_add(location=(5.0, 0.0, 0.0))
other = context.active_object
other.select_set(True)
owner.select_set(True)
context.view_layer.objects.active = owner
edit(owner)
assert other.mode == "EDIT"
select(owner, top)
select(other, top)
assert NEW() == {"FINISHED"}
assert len(owner.data.oc1_overlays.items) == 1 and not other.data.oc1_overlays.items

# One step of undo in Edit Mode takes each action back, redo gives it again;
# a later step undone leaves the curves.
for operator, had in ((NEW, False), (ADD, True)):
    owner = cube()
    select(owner, top)
    if had:
        assert NEW() == {"FINISHED"}
        bpy.ops.mesh.select_all(action="DESELECT")
        select(owner, bottom)
    bpy.ops.ed.undo_push(message="selected")
    before, edit_state = overlays(owner.data), state_of(owner)
    assert operator("EXEC_DEFAULT", True) == {"FINISHED"}
    look()
    made = overlays(context.active_object.data)
    assert made != before
    bpy.ops.ed.undo()
    owner = context.active_object
    assert overlays(owner.data) == before, (operator, overlays(owner.data))
    assert state_of(owner) == edit_state
    bpy.ops.ed.redo()
    owner = context.active_object
    assert overlays(owner.data) == made
    assert state_of(owner) == edit_state
    look()
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.ed.undo_push(message="all")
    bpy.ops.ed.undo()
    owner = context.active_object
    assert overlays(owner.data) == made and state_of(owner) == edit_state
    bpy.ops.ed.undo()
    assert overlays(context.active_object.data) == before

# The menus.
assert any(getattr(f, "__name__", "") == "draw_entries"
           for f in bpy.types.VIEW3D_MT_edit_mesh_edges._dyn_ui_initialize())
assert any(getattr(f, "__name__", "") == "draw_context_entries"
           for f in bpy.types.VIEW3D_MT_edit_mesh_context_menu._dyn_ui_initialize())

openclare.unregister()
print("test_edges_to_overlay: OK")
