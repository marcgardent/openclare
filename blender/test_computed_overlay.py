"""Computed Mesh Overlay (docs/MESH_OVERLAY.md CPT-01 to CPT-17,
docs/MESH_OVERLAY_IMPLEMENTATION.md OCP-01 to OCP-17): its panel added and
removed on its own; the edges each source finds and the curves they give;
what makes them out of date; computed on a thread, stopped; the remesh that
follows them, and computes them first; applied, in one step of undo.

Run with (no screen needed):
blender -b --factory-startup --python-exit-code 1 --python blender/test_computed_overlay.py"""

import math
import pathlib
import sys
import time

import bpy
import numpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.base import engine  # noqa: E402
from openclare.remesh import computed, computed_drawn, curves, edges, forms, forms_sculpt, request, shown  # noqa: E402
from openclare.remesh.settings import BASE_PRESET  # noqa: E402

openclare.register()
context = bpy.context
PANEL = bpy.types.OPENCLARE_PT_computed
COMPUTE, APPLY = bpy.ops.object.openclare_compute, bpy.ops.object.openclare_apply_computed


def cube(name="Cube", size=2.0):
    """A cube with a computed overlay."""
    bpy.ops.mesh.primitive_cube_add(size=size)
    owner = context.active_object
    owner.name = name
    computed.of(owner).added = True
    context.view_layer.update()
    return owner


def seamed():
    """A cube, four quads to a side, with a seam along a hard edge, then
    along one that is flat."""
    owner = cube()
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.subdivide()
    bpy.ops.object.mode_set(mode="OBJECT")
    way = [(1, -1, 1), (1, 0, 1), (0, 0, 1)]
    at = {tuple(round(x) for x in vertex.co): vertex.index for vertex in owner.data.vertices}
    pairs = [{at[one], at[other]} for one, other in zip(way, way[1:])]
    for edge in owner.data.edges:
        edge.use_seam = set(edge.vertices) in pairs
    touched(owner)
    return owner


def hard_at(owner):
    """The hard edges the remesh is told of, each as a set of two points."""
    return {frozenset(tuple(round(float(x), 3) for x in end) for end in edge) for edge in curves.hard_of(owner)}


def edges_at(owner, axis, *values):
    """The edges of a cube of side 2 whose ends are at these places along
    `axis`."""
    vertices = owner.data.vertices
    return [edge for edge in owner.data.edges
            if sorted(round(vertices[v].co[axis]) for v in edge.vertices) == sorted(values)]


def touched(owner):
    """The mesh was changed by hand: told to Blender as its tools do."""
    owner.data.update()
    owner.update_tag(refresh={"DATA"})
    context.view_layer.update()


def only(owner, *sources):
    settings = computed.of(owner)
    settings.marked, settings.degrees, settings.materials = (one in sources for one in computed.SOURCES)


def compute(owner):
    context.view_layer.objects.active = owner
    assert COMPUTE() == {"FINISHED"}
    assert computed.changed(owner) is None, computed.changed(owner)
    return computed.curves_of(owner)


def length(made):
    """How many edges the curves lie along."""
    return sum(len(curve.points) - (not curve.closed) for curve in made)


def state_of(mesh):
    """The mesh and its overlays, to see that neither changed."""
    return computed.signature(mesh), [
        (one.name, [[tuple(point.co) for point in loop.points] for loop in one.items]) for one in mesh.oc1_overlays.items]


# OCP-01: a panel of its own, that needs no Remesh Project; its first settings.
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj)
bpy.ops.mesh.primitive_cube_add()
owner = context.active_object
assert not PANEL.poll(context) and not computed.has(owner)
assert not bpy.ops.object.openclare_add_computed.poll(), "not set up"
computed.of(context.active_object).added = True
settings = computed.of(owner)
assert PANEL.poll(context) and not owner.oc1_settings.project_enabled
assert not bpy.ops.object.openclare_add_computed.poll()
assert settings.marked and settings.sharp and settings.seam and settings.degrees and settings.materials
assert abs(settings.angle - math.radians(30.0)) < 1e-6 and settings.measured_on == "FORMS"
assert (settings.marked_follow, settings.degrees_follow, settings.materials_follow) == ("STRICT", "LOOSE", "LOOSE")
assert computed.status_of(owner)[0] == "Not computed yet" and not APPLY.poll()
assert settings.followed and curves.items(owner) == []
# OCP-03: with no Forms, the source is what the angle is measured on.
assert settings.measured_now == "SOURCE"

# The cross: added again, it has its first settings.
settings.angle, settings.marked, settings.degrees_follow = 1.0, False, "STRICT"
compute(owner)
assert bpy.ops.object.openclare_remove_computed() == {"FINISHED"}
assert not PANEL.poll(context) and not computed.curves_of(owner)
computed.of(context.active_object).added = True
settings = computed.of(owner)
assert abs(settings.angle - math.radians(30.0)) < 1e-6 and settings.marked and settings.degrees_follow == "LOOSE"
assert not computed.computed(owner) and not len(settings.curves)
print("PANEL: added, removed, its first settings")

# Degrees: the twelve edges of a cube, each a curve of its own, cut where
# they branch (CPT-05), without marks (CPT-06), Loose.
owner = cube()
before = state_of(owner.data)
made = compute(owner)
assert len(made) == 12 and all(len(curve.points) == 2 and not curve.closed for curve in made)
assert all(curve.source == "DEGREES" and not (curve.sharp or curve.seam or curve.locked) for curve in made)
assert made[0].name == "Degrees 1" and computed.status_of(owner)[0] == "12 curves"
# CPT-12: neither the mesh nor its overlays change.
assert state_of(owner.data) == before and not len(owner.data.oc1_overlays.items)
computed.of(owner).angle = math.radians(95.0)
assert computed.status_of(owner)[0] == "Out of date: a setting changed"
assert len(computed.curves_of(owner)) == 12, "shown until the next Compute"
assert compute(owner) == [] and computed.status_of(owner)[0] == "No edge found" and not APPLY.poll()

# Marked Edges: cut where the marks change, a ring closed, Strict; the edges
# it takes are not those of Degrees too (CPT-04).
owner = cube()
for edge in edges_at(owner, 2, 1, 1):
    edge.use_edge_sharp = True
touched(owner)
made = compute(owner)
assert computed.counts(owner) == {"MARKED": 1, "DEGREES": 8, "MATERIALS": 0}, computed.counts(owner)
assert made[0].closed and len(made[0].points) == 4 and made[0].sharp and not made[0].seam and made[0].locked
assert length(made) == 12
# Two edges of the ring made seams as well: three curves, that meet where the
# marks change.
ring = edges_at(owner, 2, 1, 1)
ring[0].use_seam = True
touched(owner)
assert computed.status_of(owner)[0] == "Out of date: the mesh changed"
made = [curve for curve in compute(owner) if curve.source == "MARKED"]
assert sorted((curve.sharp, curve.seam, len(curve.points), curve.closed) for curve in made) == [
    (True, False, 4, False), (True, True, 2, False)], made
# An edge marked as a seam only, that meets the ring at a corner: the ring is
# cut there too.
edges_at(owner, 2, -1, 1)[0].use_seam = True
touched(owner)
made = [curve for curve in compute(owner) if curve.source == "MARKED"]
assert length(made) == 5 and sum(curve.seam and not curve.sharp for curve in made) == 1
# The hard edges are kept apart: a seam that goes on past one is one curve,
# and the hard edge under it is known.
kept = owner
owner = seamed()
for measured in ("SOURCE", "FORMS"):
    computed.of(owner).measured_on = measured
    made = [curve for curve in compute(owner) if curve.source == "MARKED"]
    assert [(len(curve.points), curve.seam, curve.sharp) for curve in made] == [(3, True, False)], measured
    hard = hard_at(owner)
    assert frozenset({(1, -1, 1), (1, 0, 1)}) in hard and frozenset({(1, 0, 1), (0, 0, 1)}) not in hard, (measured, hard)
    assert len(hard) == 24, (measured, len(hard))
assert APPLY() == {"FINISHED"} and not computed.has(owner) and hard_at(owner) == hard
curves.follow(owner, "Computed", False)
assert not hard_at(owner), "those of the curves followed only"
owner = seamed()
only(owner, "MARKED")
assert len(compute(owner)) == 1 and not hard_at(owner), "nothing found by its angle"
# In a mesh made to be subdivided, the seam is a full crease up a side of 45
# degrees, which its angle alone would not make it, and none across the end.
bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=1, depth=2, end_fill_type="TRIFAN")
owner = context.active_object
computed.of(owner).added = True
at = {tuple(round(x) for x in vertex.co): vertex.index for vertex in owner.data.vertices}
pairs = [{at[0, 1, -1], at[0, 1, 1]}, {at[0, 1, 1], at[0, 0, 1]}]
for edge in owner.data.edges:
    edge.use_seam = set(edge.vertices) in pairs
touched(owner)
made = compute(owner)
assert [len(curve.points) for curve in made if curve.seam] == [3]
owner.oc1_settings.project_enabled = True
owner.oc1_settings.quads = 400
axis_curves, _ = curves.loops_of(owner, None)
source = owner.data
source.calc_loop_triangles()


def creased(**more):
    settings_given, density = request.engine_settings_of(owner, owner, source)
    given = request.engine_input(source, BASE_PRESET, {**settings_given, **more}, density, curves=axis_curves,
                                 curve_marks=curves.loops_of(owner, None)[1], creases=True, hard=curves.hard_of(owner))
    out = request.engine_run(given)
    points = out.positions.reshape(-1, 3)
    pairs, weights = out.creases
    weight = {frozenset(pair): float(one) for pair, one in zip(pairs.reshape(-1, 2).tolist(), weights)}
    along, of_curve = out.curve_edges
    seams = [k for k, one in enumerate(made) if one.seam]
    told = [(points[pair].mean(axis=0), weight.get(frozenset(pair.tolist()), 0.0))
            for pair, k in zip(along.reshape(-1, 2), of_curve) if k in seams]
    return [w for middle, w in told if middle[2] < 0.999], [w for middle, w in told if middle[2] >= 0.999]


up, across = creased(fitter="limit-surface")
assert len(up) > 3 and set(up) == {1.0}, up
assert len(across) > 2 and set(across) == {0.0}, across
up, _ = creased()
assert up and max(up) < 1.0, "nothing is told without that fitter"
owner = context.view_layer.objects.active = kept
# One of the two marks alone.
only(owner, "MARKED")
computed.of(owner).sharp = False
made = compute(owner)
assert length(made) == 2 and all(curve.seam and not curve.sharp for curve in made), [c.seam for c in made]
computed.of(owner).seam = False
assert compute(owner) == []
# Follow is read as it is set: nothing to compute again.
computed.of(owner).seam = True
compute(owner)
computed.of(owner).marked_follow = "LOOSE"
assert computed.changed(owner) is None and not computed.curves_of(owner)[0].locked
print("SOURCES: marked edges and angles, an edge gives one curve")

# Materials: the edges between two materials, those of the slots (two slots
# of one material are one).
owner = cube()
only(owner, "MATERIALS")
assert compute(owner) == []
red, blue = bpy.data.materials.new("red"), bpy.data.materials.new("blue")
for material in (red, blue, red):
    owner.data.materials.append(material)
top = next(face.index for face in owner.data.polygons if face.normal.z > 0.5)
owner.data.polygons[top].material_index = 2
touched(owner)
assert compute(owner) == [], "the same material in two slots"
owner.data.polygons[top].material_index = 1
touched(owner)
made = compute(owner)
assert len(made) == 1 and made[0].closed and len(made[0].points) == 4 and not (made[0].sharp or made[0].seam)
owner.material_slots[1].material = red
assert computed.status_of(owner)[0] == "Out of date: the materials changed"
owner.material_slots[1].material = blue
assert computed.changed(owner) is None
only(owner, *computed.SOURCES)
compute(owner)
assert computed.counts(owner) == {"MARKED": 0, "DEGREES": 12, "MATERIALS": 0}, "each edge once"
# A face whose slot is not there has the last one.
assert len(edges.edges_between_materials(owner.data, [0, 1])) == 4
assert len(edges.edges_between_materials(owner.data, [0])) == 0
print("MATERIALS: one curve round the face of another material")

# What the object is with its modifiers (CPT-03: the curves lie on it).
owner = cube()
only(owner, "DEGREES")
compute(owner)
array = owner.modifiers.new("Array", "ARRAY")
array.count = 2
array.relative_offset_displace = (2.0, 0.0, 0.0)
context.view_layer.update()
assert computed.status_of(owner)[0] == "Out of date: the mesh changed"
assert len(compute(owner)) == 24
array.show_viewport = False
context.view_layer.update()
assert computed.changed(owner) == "the mesh changed" and len(compute(owner)) == 12
# Moved, nothing changed; put back as it was, nor.
owner.location.x = 3.0
context.view_layer.update()
assert computed.changed(owner) is None
owner.data.vertices[0].co.x -= 0.5
touched(owner)
assert computed.changed(owner) == "the mesh changed"
owner.data.vertices[0].co.x += 0.5
touched(owner)
assert computed.changed(owner) is None, "the mesh is what it was"
# Edited: said while it is edited, and once it is.
bpy.ops.object.mode_set(mode="EDIT")
assert not COMPUTE.poll() and not APPLY.poll()
bpy.ops.object.mode_set(mode="OBJECT")
assert computed.changed(owner) is None
# While it is edited its changes are counted; read again once it is not.
import bmesh  # noqa: E402

bpy.ops.object.mode_set(mode="EDIT")
bm = bmesh.from_edit_mesh(owner.data)
bm.verts.ensure_lookup_table()
bm.verts[0].co.x -= 0.5
bmesh.update_edit_mesh(owner.data)
context.view_layer.update()
assert computed.changed(owner) == "the mesh changed"
bm.verts[0].co.x += 0.5
bmesh.update_edit_mesh(owner.data)
bpy.ops.object.mode_set(mode="OBJECT")
assert computed.changed(owner) is None
print("OUT OF DATE: the mesh, its modifiers")

# CPT-07: with a mirror, the curves that reach the side drawn on; that of the
# Symmetry, or of a Mirror modifier.
owner = cube()
only(owner, "DEGREES")
compute(owner)
owner.oc1_settings.symmetry = "X"
assert computed.status_of(owner)[0] == "Out of date: the mirror changed"
made = compute(owner)
assert len(made) == 8 and all(curve.points[:, 0].max() > 0.0 for curve in made)
# Their mirror images are drawn with them.
assert len(computed_drawn.lines_of(owner)) == 12
owner.oc1_settings.symmetry = "NONE"
print("MIRROR: one side computed, both drawn")

# OCP-09: with a Remesh Project, the edges too small for the quads are left
# out, and another size makes the curves out of date.
bpy.ops.mesh.primitive_cube_add(size=2.0)
bpy.ops.mesh.primitive_cube_add(size=0.02, location=(3.0, 0.0, 0.0))
context.view_layer.objects.active.select_set(True)
bpy.data.objects[-1].select_set(True)
small = context.active_object
large = next(obj for obj in bpy.data.objects if obj.name != small.name and obj.dimensions.x > 1.9 and not computed.has(obj))
for obj in bpy.data.objects:
    obj.select_set(obj in (small, large))
context.view_layer.objects.active = large
bpy.ops.object.join()
owner = large
computed.of(context.active_object).added = True
only(owner, "DEGREES")
assert len(compute(owner)) == 24, "no Remesh Project: every edge"
owner.oc1_settings.project_enabled = True
assert computed.status_of(owner)[0] == "Out of date: the size of the faces changed"
owner.oc1_settings.quads = 200
made = compute(owner)
assert len(made) == 12, len(made)
owner.oc1_settings.quads = 300
assert computed.status_of(owner)[0] == "Out of date: the size of the faces changed"
only(owner, "MARKED")
compute(owner)
owner.oc1_settings.quads = 400
assert computed.changed(owner) is None, "the size leaves out no marked edge"
print("SIZES: too small for the quads, left out")

# OCP-03, OCP-13: measured on the Forms, made first; the curves lie on the
# source. A ball with a grain: every edge of it is sharper than a few degrees,
# none of its Forms.
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5)
owner = context.active_object
grain = numpy.random.default_rng(1)
positions = numpy.empty(3 * len(owner.data.vertices), numpy.float32)
owner.data.vertices.foreach_get("co", positions)
positions = positions.reshape(-1, 3) * (1.0 + 0.05 * grain.random((len(owner.data.vertices), 1), numpy.float32))
owner.data.vertices.foreach_set("co", positions.ravel())
equator = [edge for edge in owner.data.edges
           if (positions[list(edge.vertices), 2] > 0.0).sum() == 1][:1]
equator[0].use_edge_sharp = True
touched(owner)
computed.of(context.active_object).added = True
settings = computed.of(owner)
only(owner, "DEGREES")
rough = len(compute(owner))
assert rough > 100, rough
context.active_object.oc1_settings.forms_added = True
assert computed.changed(owner) is None, "no Detail Size yet"
owner.oc1_settings.detail_size = 0.3
assert settings.measured_now == "FORMS" and computed.status_of(owner)[0] == "Out of date: the Forms changed"
assert forms.held(owner) is None
smooth = len(compute(owner))
assert forms.held(owner) is not None and shown.choice(owner) == "Source", "made first, not shown"
assert smooth < rough / 10, (smooth, rough)
owner.oc1_settings.forms_on = False
assert settings.measured_now == "SOURCE" and settings.measured_on == "FORMS"
assert computed.status_of(owner)[0] == "Out of date: the Forms changed"
owner.oc1_settings.forms_on = True
assert computed.changed(owner) is None
forms.start(owner)
assert computed.status_of(owner)[0] == "Out of date: the Forms changed", "made again"
compute(owner)
copy = forms_sculpt.edit(context, owner)
forms_sculpt.object_mode(context, copy)
forms_sculpt.store(context, copy)
assert computed.status_of(owner)[0] == "Out of date: the Forms changed", "sculpted"
compute(owner)
settings.measured_now = "SOURCE"
assert settings.measured_on == "SOURCE" and computed.changed(owner) == "a setting changed"
assert len(compute(owner)) == rough
owner.oc1_settings.forms_on = False
assert computed.changed(owner) is None, "not measured on them"
# OCP-12: the marks are read on the object, whatever the Forms.
owner.oc1_settings.forms_on = True
settings.measured_now = "FORMS"
only(owner, "MARKED")
assert len(compute(owner)) == 1
print(f"FORMS: {rough} curves on the source, {smooth} on its Forms")

# On the Forms of a cube, whose vertices are its own, an edge marked is still
# found once.
owner = cube()
for edge in edges_at(owner, 2, 1, 1):
    edge.use_edge_sharp = True
touched(owner)
context.active_object.oc1_settings.forms_added = True
owner.oc1_settings.detail_size = 0.1
made = compute(owner)
assert computed.counts(owner)["MARKED"] == 1 and length(
    [curve for curve in made if curve.source == "DEGREES" and (abs(curve.points[:, 2] - 1.0) < 1e-4).all()]) == 0
drawn = numpy.concatenate([curve.points for curve in made if curve.source == "DEGREES"])
assert float(numpy.sort(1.0 - abs(drawn), axis=1)[:, :2].max()) < 1e-4, "on the edges of the source"

# CPT-09: on a thread of its own, Blender free meanwhile; stopped, the curves
# of before stay. Held at the start of its work to be looked at.
owner = cube()
only(owner, "DEGREES")
compute(owner)
computed.of(owner).angle = math.radians(40.0)
find, go = computed.Reading.find, computed.threading.Event()


def held(reading):
    go.wait(30.0)
    return find(reading)


computed.Reading.find = held
assert computed.start(owner) is None and computed.computing(owner)
assert computed.status_of(owner)[0].startswith("Finding the hard edges… "), computed.status_of(owner)
assert not COMPUTE.poll() and not APPLY.poll() and bpy.ops.object.openclare_stop_computing.poll()
first = computed.JOBS[owner.session_uid]
assert bpy.ops.object.openclare_stop_computing() == {"FINISHED"}
assert not computed.computing(owner) and first.reading.stop.is_set() and len(computed.curves_of(owner)) == 12
go.set()
first.thread.join()
assert isinstance(first.error, engine.Stopped) and first.poll() is None and not first.kept
assert computed.status_of(owner)[0] == "Out of date: a setting changed"
# Left to its end, it is kept.
computed.start(owner, undo=False)
second = computed.JOBS[owner.session_uid]
second.thread.join()
assert second.poll() is None and second.kept and computed.changed(owner) is None
# Removed meanwhile: nothing comes back.
computed.of(owner).angle = 1.0
go.clear()
computed.start(owner, undo=False)
third = computed.JOBS[owner.session_uid]
bpy.ops.object.openclare_remove_computed()
go.set()
third.thread.join()
assert third.poll() is None and not computed.has(owner) and not computed.curves_of(owner)


def failing(_reading):
    raise engine.EngineError("no luck")


computed.Reading.find = failing
owner = cube()
try:
    COMPUTE()
except RuntimeError as error:
    assert "no luck" in str(error)
else:
    raise AssertionError("not said")
assert computed.status_of(owner)[0] == "Not computed: no luck"
before_remesh = computed.BeforeRemesh(owner)
before_remesh.job.thread.join()
before_remesh.job.poll()
assert not before_remesh.going() and "no luck" in before_remesh.said()
computed.Reading.find = find
# Stopped, a remesh says so, and no failure: an error opens a popup over the
# viewport, which takes the clicks of the tools. So also once its thread has
# seen the stop.
go.clear()
computed.Reading.find = held
owner = cube()
before_remesh = computed.BeforeRemesh(owner)
before_remesh.set()
go.set()
before_remesh.job.thread.join()
assert isinstance(before_remesh.job.error, engine.Stopped)
assert before_remesh.said() == "stopped, nothing made" and before_remesh.failed is None
computed.Reading.find = find
compute(owner)
print("COMPUTE: on a thread, stopped, failed")

# OCP-05: the curves followed, those computed first; unticked, not followed.
owner = cube()
for edge in edges_at(owner, 2, 1, 1):
    edge.use_edge_sharp = True
touched(owner)
compute(owner)
openclare.mesh_overlay.loops.add(owner.data, numpy.array([(-0.5, 0.0, 1.0), (0.5, 0.0, 1.0)]), False, (False, False), "Drawn")
context.view_layer.update()
assert computed.changed(owner) is None, "a curve drawn is no change of the mesh"
assert [curve.name for curve in curves.items(owner)][::9] == ["Marked Edges 1", "Drawn"]
sent, marks = curves.loops_of(owner, None)
assert len(sent) == 10 and marks[0] == (True, False) and [one[3] for one in sent] == [False] + 8 * [True] + [False]
assert curves.names_of(owner, None)[0] == "Marked Edges 1" and len(curves.names_of(owner, None)) == 10
# The curves let go of, by their place among those sent.
curves.mark_let_go(owner, None, [0, 9], failed=True)
assert [curve.name for curve in curves.let_go(owner)[0]] == ["Marked Edges 1", "Drawn"]
curves.mark_let_go(owner, None, [], failed=False)
assert curves.let_go(owner) == ([], False)
computed.of(owner).followed = False
assert [curve.name for curve in curves.items(owner)] == ["Drawn"]
computed.of(owner).followed = True

# OCP-06: a remesh computes them first when they are out of date, and not when
# they are not followed.
owner.data.oc1_overlays.items[0].items.clear()
owner.oc1_settings.project_enabled = True
owner.oc1_settings.quads = 300
assert computed.out_of_date(owner)
assert bpy.ops.object.openclare_remesh() == {"FINISHED"}
result = context.active_object
assert computed.changed(owner) is None and result is not owner and not computed.has(result)
on_top = sum(1 for edge in result.data.edges if edge.use_edge_sharp)
assert on_top >= 8, on_top
context.view_layer.objects.active = owner
owner.oc1_settings.quads = 320
computed.of(owner).followed = False
stamp = computed.of(owner).stamp
assert bpy.ops.object.openclare_remesh() == {"FINISHED"}
assert computed.of(owner).stamp == stamp and computed.out_of_date(owner)
print(f"REMESH: computed first, {on_top} edges sharp along them")

# The cross of openclare leaves the computed overlay (OCP-15).
context.view_layer.objects.active = owner
count = len(computed.curves_of(owner))
assert bpy.ops.object.openclare_remove() == {"FINISHED"}
assert computed.has(owner) and len(computed.curves_of(owner)) == count and computed.of(owner).followed

# CPT-15, CPT-16: applied as they are shown, in a new overlay, the active one.
owner = cube()
for edge in edges_at(owner, 2, 1, 1):
    edge.use_edge_sharp = True
touched(owner)
made = [(curve.name, curve.points.tolist(), curve.closed, curve.sharp, curve.seam, curve.locked) for curve in compute(owner)]
openclare.mesh_overlay.loops.add_layer(owner.data, "Face")
computed.of(owner).angle = 1.0
assert computed.changed(owner) and APPLY.poll(), "out of date, they are applied as shown"
bpy.ops.ed.undo_push(message="before")
assert APPLY() == {"FINISHED"}
overlays = owner.data.oc1_overlays
assert [one.name for one in overlays.items] == ["Face", "Computed"] and overlays.active == 1
assert not computed.has(owner) and not PANEL.poll(context)
applied = overlays.items[1].items
assert [(loop.name, [list(point.co) for point in loop.points], loop.closed, loop.sharp, loop.seam, loop.locked)
        for loop in applied] == made
assert all(len(loop.controls) >= 2 for loop in applied)
assert curves.followed(owner) == ["Face", "Computed"]
# One step of undo gives it all back.
bpy.ops.ed.undo_push(message="Apply")
bpy.ops.ed.undo()
owner = context.active_object
assert [one.name for one in owner.data.oc1_overlays.items] == ["Face"]
assert len(computed.curves_of(owner)) == len(made) and computed.changed(owner) == "a setting changed"
# Not followed, the overlay it becomes is not either; one that cannot be
# written leaves everything as it was.
computed.of(owner).followed = False
give_points = openclare.mesh_overlay.edit_session.give_points


def refused(*_):
    raise ValueError("refused")


openclare.mesh_overlay.edit_session.give_points = refused
before = state_of(owner.data)
try:
    computed.apply(owner)
except ValueError:
    pass
assert state_of(owner.data) == before and owner.data.oc1_overlays.active == 0 and len(computed.curves_of(owner)) == len(made)
openclare.mesh_overlay.edit_session.give_points = give_points
assert computed.apply(owner) == "Computed" and curves.followed(owner) == ["Face"]
print("APPLY: a new overlay, one step of undo")

# Kept in the file, with what they were computed for; a copy has its own.
owner = cube("Saved")
compute(owner)
bpy.ops.object.duplicate()
twin = context.active_object
assert twin is not owner and computed.changed(twin) is None and len(computed.curves_of(twin)) == 12
computed.of(twin).angle = 1.0
assert computed.changed(twin) and computed.changed(owner) is None
folder = pathlib.Path(bpy.app.tempdir)
bpy.ops.wm.save_as_mainfile(filepath=str(folder / "computed.blend"))
bpy.ops.wm.open_mainfile(filepath=str(folder / "computed.blend"))
assert not computed.MADE_AT and not computed.JOBS
owner = bpy.data.objects["Saved"]
assert len(computed.curves_of(owner)) == 12 and computed.changed(owner) is None
print("FILE: saved with the object")

# The dashes: as long as the line in all, one at each end of it, gaps between.
line = numpy.array([(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (1.0, 1.0, 0.0)], numpy.float32)
drawn = computed_drawn.dashes(line, 0.1).reshape(-1, 2, 3)
total = float(numpy.linalg.norm(drawn[:, 1] - drawn[:, 0], axis=1).sum())
assert abs(total / 2.0 - computed_drawn.DASH) < 0.05, total
assert numpy.allclose(drawn[0, 0], line[0]) and numpy.allclose(drawn[-1, 1], line[-1])
short = computed_drawn.dashes(line, 100.0).reshape(-1, 2, 3)
assert numpy.allclose(short[0, 0], line[0]) and numpy.allclose(short[-1, 1], line[-1]) and len(short) == 2
print("DASHES OK")

# A large mesh is read, computed and compared in no time.
bpy.ops.mesh.primitive_grid_add(x_subdivisions=700, y_subdivisions=700)
owner = context.active_object
computed.of(context.active_object).added = True
began = time.monotonic()
compute(owner)
took = time.monotonic() - began
began = time.monotonic()
for _ in range(100):
    computed.status_of(owner)
assert time.monotonic() - began < 1.0, "read again at each draw"
print(f"LARGE: {len(owner.data.polygons):,} faces in {took:.1f} s")

openclare.unregister()
assert not hasattr(bpy.types.Object, "oc1_computed")
print("COMPUTED OVERLAY OK")
