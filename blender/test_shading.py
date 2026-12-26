"""The panel Shading (docs/SHADING.md): By Angle, Smooth and Flat, seen at
once on the draft and the refined mesh of an object, kept by a remesh, by the
file and by Apply; the sharp marks and the materials the result carries; and
the cage shown subdivided, that Apply gives as a cage (docs/DENSITY.md,
DEN-29 and DEN-30).

Run with (no screen needed):
blender -b --factory-startup --python-exit-code 1 --python blender/test_shading.py"""

import math
import pathlib
import sys
import tempfile

import bmesh
import bpy
import numpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.base import generations  # noqa: E402
from openclare.remesh import (  # noqa: E402
    cage, computed, curves, density, experimental, job, place, request, settings, setup, shading_panel, shown,
)
from openclare.remesh.edges import array_of  # noqa: E402
from openclare.remesh.operators import OPENCLARE_OT_remesh  # noqa: E402

import curves_of_edges  # noqa: E402
openclare.register()
context = bpy.context
ANGLE = math.radians(30.0)
SHADING = bpy.types.OPENCLARE_PT_shading


class Clicked(job.Background, openclare.remesh.remeshing.Remeshing):
    """The operator, clicked, without its window (`test_refined_keeps_draft.py`)."""

    drafts = clicked = True

    def __init__(self, draft):
        self.draft, self.draft_object, self.curves = draft, None, []

    def report(self, kind, message):
        pass


def click(owner, draft=False):
    """What a click of Draft (`draft`) or of Remesh to Quads does on `owner`."""
    operator = Clicked(draft)
    operator.original = owner
    if settings.decimating(owner.oc1_settings):
        assert OPENCLARE_OT_remesh.done(operator, context, operator.decimate(context, owner)) == {"FINISHED"}
        return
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


def alone(owner):
    for each in context.selected_objects:
        each.select_set(False)
    owner.select_set(True)
    context.view_layer.objects.active = owner


def turned(name, profile, step=0.05, segments=96):
    """The `profile` turned round z: a shaft, its shoulders sharp."""
    points = []
    for (a, b), (c, d) in zip(profile, profile[1:]):
        count = max(1, round(math.hypot(c - a, d - b) / step))
        points += [(a + (c - a) * k / count, b + (d - b) * k / count) for k in range(count)]
    points.append(profile[-1])
    made, rings = bmesh.new(), []
    for x, z in points:
        turns = [2.0 * math.pi * k / segments for k in range(segments)] if x > 1e-6 else [0.0]
        rings.append([made.verts.new((x * math.cos(turn), x * math.sin(turn), z)) for turn in turns])
    for low, high in zip(rings, rings[1:]):
        for k in range(segments):
            j = (k + 1) % segments
            if len(low) == 1:
                made.faces.new((low[0], high[j], high[k]))
            elif len(high) == 1:
                made.faces.new((low[k], low[j], high[0]))
            else:
                made.faces.new((low[k], low[j], high[j], high[k]))
    bmesh.ops.recalc_face_normals(made, faces=made.faces)
    mesh = bpy.data.meshes.new(name)
    made.to_mesh(mesh)
    made.free()
    owner = bpy.data.objects.new(name, mesh)
    context.scene.collection.objects.link(owner)
    alone(owner)
    return owner


def shaft(name="Shaft"):
    return turned(name, [(0, 0), (1.0, 0), (1.0, .55), (.62, .55), (.62, 1.5), (.8, 1.5), (.8, 1.85), (.34, 1.85),
                         (.34, 2.5), (0, 2.5)])


def set_up(owner, kind="QUAD_POLYCOUNT", quads=1500, **values):
    """`owner` enabled with the preset Hard Surface, for `quads` faces of the
    type `kind`."""
    setup.enable(owner, setup.Answers(preset="Hard Surface", hard=False, sharp=False))
    own = owner.oc1_settings
    own.density_type, own.quads = kind, quads
    for name, value in values.items():
        setattr(own, name, value)
    return own


class Seen:
    """What Blender shows of `owner`: its counts, its faces smooth or not,
    the edges marked sharp and how far each is bent."""

    def __init__(self, owner):
        context.view_layer.update()
        mesh = owner.evaluated_get(context.evaluated_depsgraph_get()).data
        self.counts = shown.counts_of(mesh)
        self.positions = array_of(mesh, "positions")
        self.sharp = array_of(mesh, "sharp")
        self.smooth = {bool(face.use_smooth) for face in mesh.polygons}
        self.materials = array_of(mesh, "materials")
        self.names = [material.name if material else None for material in mesh.materials]
        made = bmesh.new()
        made.from_mesh(mesh)
        self.angles = numpy.array([edge.calc_face_angle(0.0) for edge in made.edges])
        made.free()

    def check(self, angle):
        """Smooth, sharp across the edges sharper than `angle` alone: but for
        those within a hundredth of a degree of it."""
        clear = numpy.abs(self.angles - angle) > math.radians(0.01)
        assert self.smooth == {True}, self.smooth
        assert (self.sharp == (self.angles > angle))[clear].all(), (self.sharp.sum(), (self.angles > angle).sum())


# The panel (SHD-01 to SHD-03, SHD-05, SHD-08) ----------------------------------------


class Layout:
    """A layout that keeps the settings and the texts drawn on it."""

    def __init__(self):
        self.props, self.texts = [], []

    def prop(self, _owner, name, **_):
        self.props.append(name)

    def label(self, text="", **_):
        self.texts.append(text)


def drawn(owner):
    layout = Layout()
    shading_panel.draw_shading(layout, owner)
    return layout.props, layout.texts


owner = shaft()
assert not SHADING.poll(context)
own = set_up(owner)
assert SHADING.poll(context) and density.has(owner)
assert place.TOP[-2:] == (place.PANEL, "OPENCLARE_PT_shading")
assert not hasattr(bpy.types, "OPENCLARE_PT_output")
for gone in ("export_materials", "export_sharp_edges"):
    assert gone not in own.bl_rna.properties, gone
assert own.bl_rna.properties["shading"].enum_items.keys() == ["BY_ANGLE", "SMOOTH", "FLAT"]
unseen = "Source shown: only a result is shaded"
assert drawn(owner) == (["shading_angle"], [unseen])
own.shading = "SMOOTH"
assert drawn(owner) == ([], ["Every face smooth", unseen])
own.shading = "FLAT"
assert drawn(owner) == ([], ["Every face flat", unseen])
own.shading = "BY_ANGLE"

# A remesh keeps By Angle (SHD-09) -------------------------------------------------------

# The hard edges followed, as Enable Remesh Project has them: the shoulders
# of the result are as sharp as those of the shaft.
assert curves_of_edges.write(owner, "HARD", own.hard_edge_angle)[1] >= 7
source = Seen(owner)
click(owner)
assert shown.models_held(owner) == ("Source", "Draft", "Refined") and shown.choice(owner) == "Refined"
assert drawn(owner) == (["shading_angle"], [])
refined = Seen(owner)
refined.check(ANGLE)
assert refined.sharp.sum() > 100, f"{refined.sharp.sum()} sharp edges: By Angle was lost"
assert not array_of(shown.holder(owner, "Refined").data, "sharp").any(), "marked on the mesh held"
print("SHADING kept by a remesh:", int(refined.sharp.sum()), "sharp edges on", refined.counts[2], "faces")

# At once, and nothing but the shading (SHD-04, SHD-06, SHD-07) -------------------------


def same_shape(one, other):
    return one.counts == other.counts and numpy.array_equal(one.positions, other.positions)


generation = generations.generation_of(owner.name)
own.shading_angle = math.radians(60.0)
wider = Seen(owner)
wider.check(math.radians(60.0))
assert same_shape(refined, wider)
own.shading_angle = math.radians(1.0)
narrow = Seen(owner)
narrow.check(math.radians(1.0))
assert narrow.sharp.sum() > refined.sharp.sum()
own.shading = "SMOOTH"
smooth = Seen(owner)
assert smooth.smooth == {True} and not smooth.sharp.any() and same_shape(refined, smooth)
own.shading = "FLAT"
flat = Seen(owner)
assert flat.smooth == {False} and not flat.sharp.any() and same_shape(refined, flat)
shown.choose(owner, "Draft")
assert Seen(owner).smooth == {False}
own.shading, own.shading_angle = "BY_ANGLE", ANGLE
Seen(owner).check(ANGLE)
shown.choose(owner, "Source")
after = Seen(owner)
assert after.smooth == source.smooth and not after.sharp.any() and same_shape(source, after)
assert generations.generation_of(owner.name) == generation, "the shading was counted as a change of the shape"
# Flat Parts Angle is another value (SHD-21).
own.hard_edge_angle = math.radians(50.0)
assert math.isclose(own.shading_angle, ANGLE, rel_tol=1e-5)
own.hard_edge_angle = ANGLE
print("SHADING changed at once, on the draft and the refined mesh alone")

# The engine is not given it (SHD-13).
evaluated = shown.evaluated(owner, context.evaluated_depsgraph_get())
told = []
for own.shading in ("SMOOTH", "FLAT", "BY_ANGLE"):
    told.append(request.engine_settings_of(owner, evaluated, evaluated.data)[0])
assert told[0] == told[1] == told[2] and told[0]["edge_angle"] == "none", told

# Another remesh, then the file opened again (SHD-09).
shown.choose(owner, "Refined")
own.quads = 1200
click(owner)
again = Seen(owner)
again.check(ANGLE)
assert again.counts != refined.counts and again.sharp.any()
with tempfile.TemporaryDirectory() as folder:
    path = str(pathlib.Path(folder) / "saved.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path)
    bpy.ops.wm.open_mainfile(filepath=path)
context = bpy.context
owner = bpy.data.objects["Shaft"]
own = owner.oc1_settings
opened = Seen(owner)
opened.check(ANGLE)
assert same_shape(again, opened) and (again.sharp == opened.sharp).all()
own.shading = "SMOOTH"
assert not Seen(owner).sharp.any()
own.shading = "BY_ANGLE"
print("SHADING kept by the file")

# Apply (SHD-12): the edges sharper than Angle are marked.
alone(owner)
assert bpy.ops.object.modifier_apply(modifier=shown.MODIFIER) == {"FINISHED"}
assert shown.applied(owner) and not owner.modifiers and not SHADING.poll(context)
assert (array_of(owner.data, "sharp") == again.sharp).all() and all(face.use_smooth for face in owner.data.polygons)
print("SHADING applied:", int(again.sharp.sum()), "edges marked sharp")

# Decimate (SHD-10).
owner = shaft("Decimated")
own = set_up(owner, "DECIMATE", 2000, adaptive=True)
click(owner)
assert shown.choice(owner) == "Refined"
Seen(owner).check(ANGLE)
assert Seen(owner).sharp.sum() > 50
own.shading = "FLAT"
assert Seen(owner).smooth == {False}
print("SHADING on Decimate")

# The marks of the curves (SHD-14, SHD-15) ------------------------------------------------


def on_rim(position):
    """On the rim of the foot of the shaft."""
    return abs(position[2]) < 1e-3 and abs(math.hypot(position[0], position[1]) - 1.0) < 0.02


owner = shaft("Marked")
for edge in owner.data.edges:
    edge.use_edge_sharp = all(on_rim(owner.data.vertices[v].co) for v in edge.vertices)
own = set_up(owner, shading="SMOOTH")
click(owner)
assert not Seen(owner).sharp.any(), "an edge marked sharp, carried without a curve"
assert curves_of_edges.write(owner, "SHARP")[1] == 1
for own.shading in ("SMOOTH", "FLAT"):
    click(owner)
    seen = Seen(owner)
    held = shown.holder(owner, "Refined").data
    marked = [edge for edge in held.edges if edge.use_edge_sharp]
    assert len(marked) >= 8 and seen.sharp.sum() == len(marked), (len(marked), seen.sharp.sum())
    assert all(on_rim(held.vertices[v].co) for edge in marked for v in edge.vertices)
print("SHARP marks: those of the curve marked Sharp,", len(marked), "edges, whatever the shading")

# The materials (SHD-17 to SHD-19) ----------------------------------------------------------


def materials(owner, *names):
    owner.data.materials.clear()
    for name in names:
        owner.data.materials.append(bpy.data.materials.get(name) or bpy.data.materials.new(name))


def painted(name, *names):
    """The shaft, its half towards x of the second of the materials `names`,
    the rest of the first."""
    owner = shaft(name)
    materials(owner, *names)
    owner.data.polygons.foreach_set("material_index", [int(face.center.x > 0.0) for face in owner.data.polygons])
    return owner


# Hidden, the experimental features take no material away (SHD-19).
stable = {"QUAD_POLYCOUNT", "TRIANGLE_POLYCOUNT", "DECIMATE"}
for kind in ("QUAD_POLYCOUNT", "TRIANGLE_POLYCOUNT", "DECIMATE", "NGON_POLYCOUNT", "CAGE_POLYCOUNT"):
    experimental.assumed = experimental.STABLE if kind in stable else experimental.ALPHA
    # Two, each face that under it.
    owner = painted(f"Two {kind}", "body", "trim")
    set_up(owner, kind, 800, adaptive=kind == "DECIMATE")
    click(owner)
    seen = Seen(owner)
    assert seen.names == ["body", "trim"], (kind, seen.names)
    # One across the border has one of the two.
    held, clear = shown.holder(owner, "Refined").data, 0
    for face in held.polygons:
        along = [held.vertices[v].co.x for v in face.vertices]
        if max(along) < 0.01 or min(along) > -0.01:
            clear += 1
            assert face.material_index == int(min(along) > -0.01), (kind, along)
    assert clear > 0.7 * len(held.polygons), (kind, clear, len(held.polygons))
    assert set(seen.materials.tolist()) == {0, 1}, kind
    # One alone, and one alone used of two (SHD-17).
    for used, names in ((0, ("body",)), (1, ("body", "trim"))):
        owner = shaft(f"One {kind} {used}")
        materials(owner, *names)
        owner.data.polygons.foreach_set("material_index", [used] * len(owner.data.polygons))
        set_up(owner, kind, 300, adaptive=kind == "DECIMATE")
        click(owner)
        seen = Seen(owner)
        assert seen.names == list(names) and set(seen.materials.tolist()) == {used}, (kind, used, seen.names)
experimental.assumed = experimental.ALPHA
print("MATERIALS taken by every type, one material alone too")

# Linked to the object rather than to its mesh.
owner = painted("Linked", "body", "trim")
owner.material_slots[1].link = "OBJECT"
owner.material_slots[1].material = bpy.data.materials.new("own")
set_up(owner, quads=300)
click(owner)
assert [material.name for material in shown.holder(owner, "Refined").data.materials] == ["body", "own"]


def across(owner):
    """The faces of the refined mesh of `owner` with corners on both sides of
    the border of its materials."""
    mesh, both = shown.holder(owner, "Refined").data, 0
    for face in mesh.polygons:
        sides = [mesh.vertices[v].co.x for v in face.vertices]
        both += min(sides) < -0.01 and max(sides) > 0.01
    return both


# The border is a line of edges only by its curve (SHD-18).
owner = painted("Border", "body", "trim")
set_up(owner, quads=600)
owner.rotation_euler.z = 0.3
click(owner)
assert openclare.remesh.report.last_report.get("materials") == 2
without = across(owner)
assert bpy.ops.object.openclare_add_computed() == {"FINISHED"}
sources = computed.of(owner)
sources.marked, sources.degrees, sources.materials = False, False, True
computed.compute(owner)
click(owner)
print("MATERIALS border:", without, "faces across it, then", across(owner), "with its curve")
assert without > 0 and across(owner) == 0

# The cage (SHD-11, DEN-29, DEN-30) -------------------------------------------------------------

owner = turned("Vase", [(0, 0), (.6, 0), (.75, .5), (.5, 1.2), (.35, 1.7), (.5, 2.1), (0, 2.1)])
materials(owner, "body")
own = set_up(owner, "CAGE_POLYCOUNT", 250)
objects = {each.name for each in bpy.data.objects if each.users_scene}
click(owner)
assert {each.name for each in bpy.data.objects if each.users_scene} == objects, "the cage has an object of its own"
assert [modifier.name for modifier in owner.modifiers] == [shown.MODIFIER]
held = shown.holder(owner, "Refined").data
quads = len(held.polygons)
seen = Seen(owner)
assert seen.counts[2] == 16 * quads and seen.counts == shown.counts_of(held, 2), (seen.counts, quads)
seen.check(ANGLE)
# As Blender's own modifier would have it.
twin = bpy.data.objects.new("Twin", held.copy())
context.scene.collection.objects.link(twin)
cage.subdivided(twin)
beside = Seen(twin)
assert beside.counts == seen.counts and numpy.abs(beside.positions - seen.positions).max() < 1e-5
bpy.data.objects.remove(twin)
print("CAGE shown subdivided:", quads, "quads,", seen.counts[2], "faces seen")

# The vertices along each edge of the cage are where `lines_of` says.
lines = cage.lines_of(held, 2)
positions, corners = seen.positions.reshape(-1, 3), array_of(held, "ends").reshape(-1, 2)
lengths = numpy.linalg.norm(positions[lines[..., 0]] - positions[lines[..., 1]], axis=2)
straight = numpy.linalg.norm(positions[corners[:, 0]] - positions[corners[:, 1]], axis=1)
assert (lengths.sum(axis=1) < 1.5 * straight).all() and (lengths > 0.0).all()


def applied(owner, seen, sharp=None):
    """`owner` is its cage, subdivided by Blender to what was `seen`."""
    context.view_layer.update()
    held = shown.holder(owner, "Refined").data
    assert len(owner.data.polygons) == len(held.polygons), (len(owner.data.polygons), len(held.polygons))
    assert numpy.array_equal(array_of(owner.data, "positions"), array_of(held, "positions"))
    (modifier,) = owner.modifiers
    assert (modifier.type, modifier.levels, modifier.render_levels, modifier.use_creases) == ("SUBSURF", 2, 2, True)
    now = Seen(owner)
    # Where a crease ends, the node and the modifier of Blender 4.5 are apart by
    # a few ten-thousandths; they are the same from 5.2 on.
    apart, allowed = numpy.abs(now.positions - seen.positions).max(), 1e-5 if bpy.app.version >= (5, 2) else 1e-3
    assert now.counts == seen.counts and apart < allowed, apart
    assert now.smooth == seen.smooth and now.names == seen.names
    assert shown.applied(owner)
    return array_of(owner.data, "sharp")


# A crease all round the foot, for a sharp line of the cage to be marked.
creased = held.attributes.get("crease_edge") or held.attributes.new("crease_edge", "FLOAT", "EDGE")
rim = [abs(held.vertices[a].co.z) < 0.03 and abs(held.vertices[b].co.z) < 0.03
       and min(math.hypot(*held.vertices[v].co.xy) for v in (a, b)) > 0.4
       for a, b in (edge.vertices for edge in held.edges)]
creased.data.foreach_set("value", [float(on) for on in rim])
held.update()
seen = Seen(owner)
seen.check(ANGLE)
along = seen.sharp.sum()
bpy.ops.ed.undo_push(message="before")
alone(owner)
assert bpy.ops.object.modifier_apply(modifier=shown.MODIFIER) == {"FINISHED"}
marks = applied(owner, seen)
print("CAGE applied:", int(marks.sum()), "of its edges sharp, for", int(along), "sharp once subdivided")
assert (marks.sum() > 0) == (along >= 4)
bpy.ops.ed.undo_push(message="Apply")
owner.location.x = 3.0
bpy.ops.ed.undo_push(message="moved")

# One undo takes the move back, one more Apply; and redo.
bpy.ops.ed.undo()
owner = bpy.data.objects["Vase"]
assert owner.location.x == 0.0
assert (applied(owner, seen) == marks).all()
bpy.ops.ed.undo()
owner = bpy.data.objects["Vase"]
assert shown.choice(owner) == "Refined" and [modifier.name for modifier in owner.modifiers] == [shown.MODIFIER]
back = Seen(owner)
assert same_shape(back, seen) and (back.sharp == seen.sharp).all()
assert SHADING.poll(context)
bpy.ops.ed.redo()
owner = bpy.data.objects["Vase"]
assert (applied(owner, seen) == marks).all()
print("CAGE applied: undone and redone")

# Flat, applied.
bpy.ops.ed.undo()
owner = bpy.data.objects["Vase"]
owner.oc1_settings.shading = "FLAT"
flat = Seen(owner)
assert flat.smooth == {False} and not flat.sharp.any()
alone(owner)
assert bpy.ops.object.modifier_apply(modifier=shown.MODIFIER) == {"FINISHED"}
assert not applied(owner, flat).any()

# The presets (SHD-20) and Enable Remesh Project (SHD-22) ---------------------------------------

wanted = {"Default": ("BY_ANGLE", 30.0), "Hard Surface": ("BY_ANGLE", 30.0), "Low Poly": ("BY_ANGLE", 40.0),
          "Organic": ("SMOOTH", 30.0), "Animation": ("SMOOTH", 30.0), "Scan": ("SMOOTH", 30.0)}
for name, (shading, degrees) in wanted.items():
    values = setup.preset_values(name)
    assert values["shading"] == shading, (name, values)
    assert math.isclose(math.degrees(values["shading_angle"]), degrees, rel_tol=1e-5), (name, values)
    assert math.isclose(math.degrees(values["hard_edge_angle"]), degrees, rel_tol=1e-5), (name, values)
    owner = shaft(name)
    setup.enable(owner, setup.Answers(preset=name, hard=False, sharp=False))
    own = owner.oc1_settings
    assert own.shading == shading and math.isclose(math.degrees(own.shading_angle), degrees, rel_tol=1e-5), name
assert {"shading", "shading_angle", "hard_edge_angle"} <= set(settings.SHAPE_NAMES)
owner = shaft("Started")
assert bpy.ops.object.openclare_setup(wizard=False) == {"FINISHED"} and owner.oc1_settings.shading == "BY_ANGLE"
assert "shading" not in bpy.context.window_manager.openclare_setup.bl_rna.properties
print("SHADING OK")
