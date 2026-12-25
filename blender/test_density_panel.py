"""The panel Density (docs/DENSITY.md): its types and what the engine is given
for each, one size without Adaptive, Auto read from the shape or the Forms,
Make Editable written into a new vertex group that gives back the sizes of
Auto, Manual, back to Auto, and what is shown on the object.

Run with (no screen needed):
blender -b --factory-startup --python-exit-code 1 --python blender/test_density_panel.py"""

import math
import pathlib
import sys

import bpy
import numpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.base import keys  # noqa: E402
from openclare.remesh import (  # noqa: E402
    density, density_drawn, density_panel, experimental, forms, picker, place, preview, request, settings, setup,
    shape_sizes, shown,
)

openclare.register()
context = bpy.context
DENSITY = bpy.types.OPENCLARE_PT_density
KINDS = [kind for _, kinds in density_panel.SECTIONS for kind in kinds]


def egg(name, pieces=1):
    """An egg, its bends tighter at its ends, twice if in two `pieces`, the
    second half as large."""
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24)
    owner = context.active_object
    if pieces == 2:
        bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=0.5, location=(3.0, 0.0, 0.0))
        owner.select_set(True)
        context.view_layer.objects.active = owner
        bpy.ops.object.join()
    owner.name = name
    for vertex in owner.data.vertices:
        vertex.co.z *= 2.5
    context.view_layer.update()
    assert bpy.ops.object.openclare_setup(wizard=False) == {"FINISHED"}
    return owner


def given(owner):
    """What the engine is given for `owner`: its settings and the weights."""
    evaluated = shown.evaluated(owner, context.evaluated_depsgraph_get())
    return request.engine_settings_of(owner, evaluated, evaluated.data)


def sizes(owner):
    """The size asked for at each vertex, as the run of the engine has it."""
    evaluated = shown.evaluated(owner, context.evaluated_depsgraph_get())
    return shape_sizes.sizes_now(owner, evaluated, evaluated.data)


def refused(operator, **options):
    try:
        operator(**options)
    except RuntimeError as error:
        return str(error)
    raise AssertionError(f"{operator} was not refused")


owner = egg("Egg")
own = owner.oc1_settings

# Where it is, and what it is set up with (DEN-01, DEN-03, DEN-25).
top = list(place.TOP)
assert top.index("OPENCLARE_PT_forms") < top.index("OPENCLARE_PT_density") < top.index("OPENCLARE_PT_computed")
assert DENSITY.poll(context)
assert (own.density_type, own.adaptive, own.density_mode) == ("QUAD_SIZE", True, "AUTO")
listed = own.bl_rna.properties["density_type"].enum_items.keys()
assert listed == KINDS and set(KINDS) == set(settings.TYPES), listed
for gone in ("output", "target", "triangles_for", "shape_quads_per_turn", "shape_adaptive_size"):
    assert gone not in own.bl_rna.properties, gone
assert not hasattr(bpy.types, "OBJECT_OT_openclare_density_from_shape")

# Each type, as the engine is given it (DEN-06).
own.largest_quad, own.smallest_share = 0.4, 25.0
for kind in KINDS:
    own.density_type, own.quads = kind, 1200
    asked, weights = given(owner)
    makes, sized = settings.TYPES[kind]
    assert weights is None and "density_contrast" not in asked, asked
    if sized:
        smallest = 0.4 if makes == "CAGE" else 0.1
        assert math.isclose(asked["largest_quad"], 0.4, rel_tol=1e-5), asked
        assert math.isclose(asked["smallest_quad"], smallest, rel_tol=1e-5), asked
    else:
        assert "largest_quad" not in asked and asked["quads"] == 1200, asked
    assert (asked.get("method") == "triangles") == (makes == "TRIANGLES"), asked
    assert bool(asked["quads_around"]) == (makes != "CAGE"), (kind, asked)
    assert settings.decimating(own) == (kind == "DECIMATE")

# A type of a level hidden is remeshed as quads, and not listed (DEN-07).
own.density_type = "NGON_SIZE"
experimental.assumed = experimental.STABLE
assert settings.type_of(own) == "QUAD_SIZE" and not settings.of_ngons(own)
own.density_type = "CAGE_POLYCOUNT"
assert settings.type_of(own) == "QUAD_POLYCOUNT"
assert not [name for name in ("quads_around", "density_type") if name in experimental.SETTINGS]
experimental.assumed = experimental.ALPHA

# The picker sizes the faces of the family chosen.
for before, after in (("QUAD_POLYCOUNT", "QUAD_SIZE"), ("DECIMATE", "TRIANGLE_SIZE"), ("CAGE_SIZE", "CAGE_SIZE"),
                      ("NGON_POLYCOUNT", "NGON_SIZE"), ("TRIANGLE_POLYCOUNT", "TRIANGLE_SIZE")):
    own.density_type = before
    picker.apply(own, 0.3)
    assert own.density_type == after and math.isclose(own.largest_quad, 0.3, rel_tol=1e-6)

# A size first asked for is that of as many faces as the number: the edge of
# a triangle is longer than that of a square of its area.
found = {}
for makes in ("QUAD", "TRIANGLE"):
    own.density_type, own.quads, own.largest_quad = f"{makes}_POLYCOUNT", 1000, 0.0
    own.density_type = f"{makes}_SIZE"
    found[makes] = own.largest_quad
assert math.isclose(found["TRIANGLE"] / found["QUAD"], settings.EQUILATERAL ** -0.5, rel_tol=1e-4), found

# Without Adaptive, one size: neither the bends, nor the thin parts, nor the
# paint; what is set is kept (DEN-09, DEN-10).
own.density_type, own.largest_quad, own.smallest_share = "QUAD_SIZE", 0.4, 25.0
own.quads_per_turn, own.quads_around = 16, 5
own.adaptive = False
asked, _ = given(owner)
assert asked["largest_quad"] == asked["smallest_quad"], asked
assert (asked["adaptivity"], asked["quads_a_turn"], asked["quads_around"]) == (0.0, 0, 0), asked
even = sizes(owner)
assert numpy.allclose(even, 0.4, rtol=1e-3), (even.min(), even.max())
own.density_type = "QUAD_POLYCOUNT"
even = sizes(owner)
assert numpy.ptp(even) < 1e-3 * even.max(), (even.min(), even.max())
own.adaptive = True
assert (own.quads_per_turn, own.quads_around) == (16, 5)
assert numpy.ptp(sizes(owner)) > 0.1 * sizes(owner).max()

# Decimate without Adaptive: triangles of one size, by the engine (DEN-14).
own.density_type, own.adaptive, own.quads = "DECIMATE", False, 600
assert not settings.decimating(own) and settings.output_of(own) == "TRIANGLES"
assert bpy.ops.object.openclare_remesh() == {"FINISHED"}
made = context.active_object
assert {len(face.vertices) for face in made.data.polygons} == {3}
assert made[keys.REPORT].get("method") != "decimate"
bpy.data.objects.remove(made)
context.view_layer.objects.active = owner
owner.select_set(True)
own.adaptive = True

# Make Editable, by size: a weight of 0 is the Largest, 1 the Smallest, and
# the paint gives back the sizes Auto had (DEN-16, DEN-19).
own.density_type, own.largest_quad, own.smallest_share = "QUAD_SIZE", 0.4, 25.0
own.quads_per_turn, own.quads_around = 24, 0
auto = sizes(owner)
before = (len(owner.data.vertices), density.signature_of(owner))
assert bpy.ops.object.openclare_make_density_editable() == {"FINISHED"}
assert own.density_mode == "MANUAL" and own.density_group == "Density" == owner.vertex_groups.active.name
assert (len(owner.data.vertices), density.signature_of(owner)) == before and owner.mode == "OBJECT"
asked, weights = given(owner)
assert math.isclose(asked["density_contrast"], 16.0, rel_tol=1e-4) and asked["quads_a_turn"] == 0, asked
expected = numpy.clip(2.0 * numpy.log(0.4 / auto) / math.log(16.0), 0.0, 1.0)
assert numpy.allclose(weights, expected, atol=2e-3), numpy.abs(weights - expected).max()
painted = sizes(owner)
assert numpy.quantile(numpy.abs(painted / auto - 1.0), 0.95) < 0.05, numpy.quantile(painted / auto, [0, .05, .5, .95, 1])
for weight, size in ((0.0, 0.4), (1.0, 0.1)):
    owner.vertex_groups["Density"].add(range(len(owner.data.vertices)), weight, "REPLACE")
    owner.data.update()
    context.view_layer.update()
    assert numpy.allclose(sizes(owner), size, rtol=0.01), (weight, sizes(owner))

# Back to Auto at once; the group stays, and another is written beside it
# (DEN-16, DEN-21).
assert bpy.ops.object.openclare_density_auto() == {"FINISHED"}
assert own.density_mode == "AUTO" and "Density" in owner.vertex_groups and settings.painted_by(own) == ""
assert given(owner)[1] is None and numpy.allclose(sizes(owner), auto)
assert bpy.ops.object.openclare_make_density_editable() == {"FINISHED"}
assert own.density_group == "Density.001" and len(owner.vertex_groups) == 2

# Pick a group: nothing is written in it (DEN-17).
bpy.ops.object.openclare_density_auto()
assert bpy.ops.object.openclare_pick_density(group="Density") == {"FINISHED"}
assert settings.painted_by(own) == "Density" and len(owner.vertex_groups) == 2
assert numpy.allclose(given(owner)[1], 1.0)
assert "no vertex group" in refused(bpy.ops.object.openclare_pick_density, group="None such")

# Several pieces, by number: the number is shared as the run shares it, the
# paint keeps the sizes of Auto up to one factor (DEN-19).
pair = egg("Pair", pieces=2)
pair_own = pair.oc1_settings
pair_own.density_type, pair_own.quads, pair_own.adaptive_size, pair_own.quads_around = "QUAD_POLYCOUNT", 2000, 100.0, 0
pair_own.density_factor = 100.0
auto = sizes(pair)
assert bpy.ops.object.openclare_make_density_editable() == {"FINISHED"}
ratio = sizes(pair) / auto
assert numpy.quantile(ratio, 0.95) / numpy.quantile(ratio, 0.05) < 1.08, numpy.quantile(ratio, [0.05, 0.5, 0.95])

# A Factor too low is said, with the one that would do (DEN-20).
bpy.ops.object.openclare_density_auto()
pair_own.density_factor = 1.5
said = density.make_editable(pair, context.evaluated_depsgraph_get())
assert said is not None and "% of the object" in said and "Factor of" in said, said
bpy.ops.object.openclare_density_auto()
pair_own.density_factor = 1.0
assert "Factor of 1" in refused(bpy.ops.object.openclare_make_density_editable)

# Not in Edit Mode.
bpy.ops.object.mode_set(mode="EDIT")
assert not bpy.ops.object.openclare_make_density_editable.poll()
bpy.ops.object.mode_set(mode="OBJECT")

# Weight Paint opens on the group, and the object changed since is said
# (DEN-18, DEN-22).
owner.select_set(True)
context.view_layer.objects.active = owner
assert not density.changed_since(owner)
owner.vertex_groups.active_index = 1
assert bpy.ops.object.openclare_paint_density() == {"FINISHED"}
assert owner.mode == "WEIGHT_PAINT" and owner.vertex_groups.active.name == "Density"
bpy.ops.object.mode_set(mode="OBJECT")
owner.vertex_groups["Density"].add([0, 1, 2], 0.25, "REPLACE")
owner.data.update()
context.view_layer.update()
assert not density.changed_since(owner), "painting changes no shape"
owner.data.vertices[0].co.z += 0.25
owner.data.update()
context.view_layer.update()
assert density.changed_since(owner)
assert given(owner)[1] is not None

# Manual with no group: the thin parts alone (DEN-23).
own.density_group, own.quads_around = "", 6
asked, weights = given(owner)
assert weights is None and asked["quads_a_turn"] == 0 and asked["quads_around"] == 6, asked
assert not bpy.ops.object.openclare_paint_density.poll()

# Decimate: the group in Manual alone, the paint of the whole range (DEN-14).
own.density_mode, own.density_type, own.quads = "AUTO", "DECIMATE", 500
assert bpy.ops.object.openclare_make_density_editable() == {"FINISHED"}
weights = numpy.array([group.weight for vertex in owner.data.vertices for group in vertex.groups
                       if owner.vertex_groups[group.group].name == own.density_group])
assert weights.min() < 0.05 and weights.max() > 0.95, (weights.min(), weights.max())
assert not density_drawn.offered(owner)

# The angle of the N-gons is that of the hard edges (DEN-28).
own.density_type, own.hard_edge_angle = "NGON_POLYCOUNT", math.radians(41.0)
assert math.isclose(given(owner)[0]["edge_angle"], 41.0, abs_tol=1e-3)
assert own.bl_rna.properties["hard_edge_angle"].name == "Flat Parts Angle"

# Show Density: the colours of the sizes, at the vertices of the object, and
# none where it is not offered (DEN-13).
own.density_type, own.density_mode = "QUAD_SIZE", "AUTO"
own.largest_quad, own.smallest_share, own.quads_per_turn = 0.4, 12.5, 24
manager = context.window_manager
assert not manager.openclare_show_density
manager.openclare_show_density = True


def drawn(now=0.0):
    until = now + 60.0
    while now < until:
        density_drawn.step(now)
        if density_drawn.state.drawn_key is not None and not density_drawn.state.measuring:
            return density_drawn.state
        shape_sizes.wait()
        now += 0.2
    raise AssertionError((density_drawn.state.error, "nothing drawn"))


state = drawn()
assert len(state.weights) == len(state.points) == len(state.normals) == 3 * len(owner.data.loop_triangles)
assert -0.001 <= state.weights.min() < state.weights.max() <= 1.001
tips = numpy.abs(state.points[:, 2]) > 2.3
assert state.weights[tips].mean() > state.weights[~tips].mean(), "the tips bend most"
key = state.drawn_key
own.quads_per_turn = 8
density_drawn.step(100.0)
assert state.drawn_key == key and state.measuring, "the colours stay while the setting is measured"
assert drawn(100.0).drawn_key != key
for name, value in (("density_type", "DECIMATE"), ("adaptive", False), ("density_type", "CAGE_SIZE")):
    was = getattr(own, name)
    setattr(own, name, value)
    assert density_drawn.owner_shown() is None, name
    density_drawn.step(200.0)
    assert state.owner is None
    setattr(own, name, was)

# On the Forms while they are on, given at the vertices of the object
# (DEN-02), and not while they are out of date (DEN-12).
bpy.ops.object.openclare_add_forms()
own.detail_size = 0.3
assert forms.stale(owner)
density_drawn.step(300.0)
assert state.owner is None and not bpy.ops.object.openclare_make_density_editable.poll()
bpy.ops.object.openclare_make_forms()
shown.choose(owner, "Source")
assert not forms.stale(owner)
on_forms = sizes(owner)
assert len(on_forms) == len(owner.data.vertices) and numpy.isfinite(on_forms).all()
assert bpy.ops.object.openclare_make_density_editable() == {"FINISHED"}
assert numpy.quantile(numpy.abs(sizes(owner) / on_forms - 1.0), 0.9) < 0.08
# Painting leaves the Forms up to date; an edit of the shape does not.
bpy.ops.object.openclare_paint_density()
owner.vertex_groups[own.density_group].add(range(40), 1.0, "REPLACE")
owner.data.update()
context.view_layer.update()
assert not forms.stale(owner)
assert not numpy.allclose(sizes(owner), on_forms)
bpy.ops.object.mode_set(mode="OBJECT")
owner.data.vertices[0].co.z += 0.1
owner.data.update()
context.view_layer.update()
assert forms.stale(owner)
own.forms_on = False
off = sizes(owner)
assert len(off) == len(on_forms)
manager.openclare_show_density = False
density_drawn.step(400.0)

# The hard edges preview and the presets go with it (DEN-26).
assert preview.key_of(owner)
values = setup.preset_values("Hard Surface")
assert values["adaptive"] is False and values["quads_per_turn"] == 12, values
assert all(setup.preset_values(name)["adaptive"] for name in ("Default", "Organic", "Animation", "Low Poly", "Scan"))

# The questions (DEN-25).
setup.enable(owner, setup.Answers("Hard Surface", hard=False, sharp=False))
assert (own.density_type, own.adaptive, own.density_mode) == ("QUAD_SIZE", False, "AUTO")
setup.enable(owner, setup.Answers("Triangles", count=1000))
assert (own.density_type, own.adaptive, own.quads) == ("DECIMATE", True, 1000)

# It goes with openclare, and leaves the paint (DEN-03, DEN-24).
groups = [group.name for group in owner.vertex_groups]
assert bpy.ops.object.openclare_remove() == {"FINISHED"}
assert not DENSITY.poll(context) and [group.name for group in owner.vertex_groups] == groups

openclare.unregister()
openclare.register()
openclare.unregister()
print("density panel: ok")
