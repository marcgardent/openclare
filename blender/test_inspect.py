"""Openclare Inspect: what the viewport shows of a retopo project outside the
tools that edit it (docs/INSPECT.md). Each tool shows what it edits; outside
it, the checkboxes of the panel say; once the model shown is applied, the
curves, the poles and the mirror are the tools' alone. The helices of a
quad mesh come from the engine; the T-mesh of the patches from the last
run, kept in the file.

Run with (no screen needed):
blender -b --factory-startup --python-exit-code 1 --python blender/test_inspect.py"""

import math
import pathlib
import shutil
import sys
import tempfile

import bpy
import numpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.base import engine, inspect  # noqa: E402
from openclare.mesh_overlay import hooks, loops, overlay, tool_state  # noqa: E402
from openclare.remesh import experimental, helices, live_patches, poles, shown, tmesh, watching  # noqa: E402

openclare.register()
context = bpy.context
boxes = context.scene.openclare_inspect

# The panel, in the sidebar of the 3D viewport, tab openclare.
panel = bpy.types.OPENCLARE_PT_inspect
assert (panel.bl_space_type, panel.bl_region_type, panel.bl_category) == ("VIEW_3D", "UI", "openclare")
assert panel.bl_label == "Openclare Inspect"
# All off by default but Strict, Loose and Let Go, which sort the curves
# once on.
assert not any(getattr(boxes, name) for name in ("poles", "curves", "helices", "patches", "symmetry"))
assert boxes.strict and boxes.loose and boxes.let_go

# A sphere with three curves: one marked Seam, one Sharp, one with neither.
for owner in list(bpy.data.objects):
    bpy.data.objects.remove(owner)
bpy.ops.mesh.primitive_uv_sphere_add()
owner = context.active_object


def ring(z, count=32):
    r = math.sqrt(1.0 - z * z)
    return [(r * math.cos(2 * math.pi * k / count), r * math.sin(2 * math.pi * k / count), z) for k in range(count)]


loops.add(owner.data, ring(-0.5), True, (False, True))
loops.add(owner.data, ring(0.0), True, (True, False))
loops.add(owner.data, ring(0.5), True, (False, False))
seam, sharp, soft = loops.layer(owner.data).items
assert (seam.seam, sharp.sharp, soft.seam or soft.sharp) == (True, True, False)

# Another tool than the curves': nothing of them drawn.
bpy.ops.wm.tool_set_by_id(name="builtin.select_box", space_type="VIEW_3D")
assert overlay.parts_drawn(context, owner) == (False, False, False)
# The checkboxes draw the curves and the cut of their mirror apart.
boxes.curves = True
assert overlay.parts_drawn(context, owner) == (False, True, False)
boxes.symmetry = True
assert overlay.parts_drawn(context, owner) == (False, True, True)
boxes.curves = False
assert overlay.parts_drawn(context, owner) == (False, False, True)
boxes.curves = boxes.symmetry = False
# Follow sorts the curves drawn outside the tool, whatever their marks:
# Strict the curves the quads keep to, Loose the others.
soft.locked = False
assert [hooks.curve_inspected(loop) for loop in (seam, sharp, soft)] == [True, True, True]
boxes.strict = False
assert [hooks.curve_inspected(loop) for loop in (seam, sharp, soft)] == [False, False, True]
boxes.loose = False
assert [hooks.curve_inspected(loop) for loop in (seam, sharp, soft)] == [False, False, False]
boxes.strict = True
assert [hooks.curve_inspected(loop) for loop in (seam, sharp, soft)] == [True, True, False]
boxes.loose, soft.locked = True, True

# The Loops tool: every curve and the cut, whatever the checkboxes say.
bpy.ops.wm.tool_set_by_id(name=tool_state.LOOPS, space_type="VIEW_3D")
owner.select_set(True)
assert overlay.parts_drawn(context, owner) == (True, True, True)

# The model shown applied: outside the tool, nothing, checkboxes or not;
# the tool still draws them, to start again.
draft = bpy.data.objects.new("draft", owner.data.copy())
owner.openclare_draft = draft
assert shown.modifier_of(owner) is None and shown.applied(owner) and hooks.ended(owner)
assert overlay.parts_drawn(context, owner) == (True, True, True)
bpy.ops.wm.tool_set_by_id(name="builtin.select_box", space_type="VIEW_3D")
boxes.curves = boxes.symmetry = True
assert overlay.parts_drawn(context, owner) == (False, False, False)
assert overlay.mirrored_shown(context) is None, "the mirror of an ended project is drawn"
owner.openclare_draft = None
assert overlay.mirrored_shown(context) is owner
boxes.curves = boxes.symmetry = False

# The poles: always with the Poles tool, else while their checkbox is on and
# no tool of the curves is the active one, where they would be taken for
# its points.
assert experimental.shown()
assert not poles.drawn(context)
bpy.ops.wm.tool_set_by_id(name=poles.OPENCLARE_TL_poles.bl_idname, space_type="VIEW_3D")
assert inspect.active_tool(context) == "openclare.poles" and poles.drawn(context)
bpy.ops.wm.tool_set_by_id(name="builtin.select_box", space_type="VIEW_3D")
boxes.poles = True
assert poles.drawn(context)
bpy.ops.wm.tool_set_by_id(name=tool_state.LOOPS, space_type="VIEW_3D")
assert not poles.drawn(context)
boxes.poles = False
assert "show" not in poles.OpenclarePoles.bl_rna.properties, "the checkbox of the poles is Inspect's"
bpy.ops.wm.tool_set_by_id(name="builtin.select_box", space_type="VIEW_3D")

# Patches: the T-mesh of the last remesh that made its mesh, as the run
# showed it; not Live Patches, whose toggle stays under Remesh to Quads.
boxes.patches = True
assert not live_patches.is_on()
assert tmesh.summary(context) == "Patches: remesh the object to see its T-mesh"
square = numpy.array([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], numpy.float32)
shapes = [engine.Shape("layout/patches", 0, square, numpy.array([0, 1, 2, 0, 2, 3], numpy.uint32), None,
                       numpy.zeros(4), (1.0, 1.0, 1.0)),
          engine.Shape("layout/borders", 0, square, None, numpy.array([4], numpy.uint32), None, (1.0, 1.0, 0.0)),
          engine.Shape("quantization/best-grid", 0, square, None, None, None, (1.0, 1.0, 1.0))]
# A run stopped before its mesh hands nothing on.
view = watching.start(owner)
for shape in shapes:
    view.receive(shape)
assert watching.stop() is None
assert tmesh.laid_for(context) == (owner, None)
# A run that made its mesh hands its T-mesh alone on, in the space of the
# object: the engine was given it stretched.
view = watching.start(owner, (2.0, 1.0, 1.0))
for shape in shapes:
    view.receive(shape)
laid = watching.stop(linger=0.05)
assert [(how, shape.path) for how, shape in laid] == [("fill", "layout/patches"), ("lines", "layout/borders")]
assert laid[0][1].positions[1].tolist() == [0.5, 0.0, 0.0]
# Kept in the object, it is drawn from there, read once.
tmesh.keep(owner, laid)
_, kept = tmesh.laid_for(context)
assert [(how, shape.path) for how, shape in kept.laid] == [("fill", "layout/patches"), ("lines", "layout/borders")]
assert tmesh.laid_for(context)[1] is kept and tmesh.summary(context) is None
assert kept.laid[0][1].indices.tolist() == [0, 1, 2, 0, 2, 3] and kept.laid[1][1].counts.tolist() == [4]
# Not among the custom properties the artist sees.
assert "openclare_tmesh" in owner.bl_rna.properties and owner.bl_rna.properties["openclare_tmesh"].is_runtime
boxes.patches = False
assert tmesh.summary(context) is None

# The helices: a torus of quads whose rows close one column on has a helix
# round its tube, half of its edges; the torus as Blender makes it, none.
def torus(shift, nu=24, nv=12):
    index = lambda i, j: (i % nu) * nv + (j % nv)  # noqa: E731
    positions = []
    for i in range(nu):
        for j in range(nv):
            u, v = 2 * math.pi * i / nu, 2 * math.pi * j / nv
            positions.append(((1 + 0.4 * math.cos(v)) * math.cos(u), (1 + 0.4 * math.cos(v)) * math.sin(u),
                              0.4 * math.sin(v)))
    faces = []
    for i in range(nu):
        for j in range(nv):
            up_i, up_j = (i + shift, 0) if j + 1 == nv else (i, j + 1)
            faces.append((index(i, j), index(i + 1, j), index(up_i + 1, up_j), index(up_i, up_j)))
    mesh = bpy.data.meshes.new(f"torus {shift}")
    mesh.from_pydata(positions, [], faces)
    mesh.validate()
    made = bpy.data.objects.new(mesh.name, mesh)
    context.collection.objects.link(made)
    return made


twisted, plain = torus(1), torus(0)
for made, expected in ((twisted, 24 * 12), (plain, 0)):
    mesh = made.data
    positions = numpy.empty(3 * len(mesh.vertices), numpy.float32)
    mesh.vertices.foreach_get("co", positions)
    sizes = numpy.full(len(mesh.polygons), 4, numpy.uint32)
    corners = numpy.empty(len(mesh.loops), numpy.uint32)
    mesh.loops.foreach_get("vertex_index", corners)
    found = engine.helix_edges(positions, sizes, corners, len(mesh.edges))
    assert len(found) == expected, (made.name, len(found))
    edges = {tuple(sorted(edge.vertices)) for edge in mesh.edges}
    assert all(tuple(sorted(pair)) in edges for pair in found.tolist())
# Room for fewer than there are: as many as there is room for.
assert len(engine.helix_edges(positions, sizes, corners, 3)) == 0
mesh = twisted.data
positions = numpy.empty(3 * len(mesh.vertices), numpy.float32)
mesh.vertices.foreach_get("co", positions)
corners = numpy.empty(len(mesh.loops), numpy.uint32)
mesh.loops.foreach_get("vertex_index", corners)
assert len(engine.helix_edges(positions, sizes, corners, 5)) == 5

# What the panel says of the helices of the active object, once shown.
context.view_layer.objects.active = twisted
assert helices.summary(context) is None
boxes.helices = True
assert helices.summary(context) == f"Helices: {24 * 12} of {len(twisted.data.edges)} edges", helices.summary(context)
context.view_layer.objects.active = owner
assert helices.summary(context) == f"Helices: 0 of {len(owner.data.edges)} edges", helices.summary(context)
# Not experimental: the same with the experimental features hidden.
experimental.assumed = "STABLE"
assert helices.summary(context) == f"Helices: 0 of {len(owner.data.edges)} edges"
experimental.assumed = "ALPHA"
boxes.helices = False

# A line loses the points it bends by less than the tolerance, not more.
line = numpy.array([(0, 0, 0), (1, 0.001, 0), (2, 0, 0), (3, 0.5, 0), (4, 0, 0)], numpy.float64)
assert tmesh.simplified(line, 0.01).tolist() == [True, False, True, True, True]
assert tmesh.simplified(line, 1.0).tolist() == [True, False, False, False, True]

# A remesh, its file saved and opened again: the patches are drawn as they
# were, from the file. They weigh little in it.
for made in list(bpy.data.objects):
    bpy.data.objects.remove(made)
bpy.ops.mesh.primitive_monkey_add()
monkey = context.active_object
monkey.modifiers.new("subdivide", "SUBSURF").levels = 2
evaluated = monkey.evaluated_get(context.evaluated_depsgraph_get())
source = evaluated.to_mesh()
given = openclare.remesh.request.engine_input(source, "organic", {"quads": 800}, copy=True)
evaluated.to_mesh_clear()
view = watching.start(monkey)
job = openclare.remesh.job.Run(given, view=view)
job.thread.start()
job.thread.join()
assert job.error is None and job.made is not None, job.error
laid = watching.stop(linger=0.05)
# The monkey is three pieces, each with its rectangles, borders and cuts.
assert sorted({how for how, _ in laid}) == ["fill", "lines"] and len(laid) == 9, [shape.path for _, shape in laid]
folder = pathlib.Path(tempfile.mkdtemp(prefix="openclare-tmesh-"))
# Compressed, as Blender 5 saves unless told otherwise, and Blender 4 does not.
bpy.ops.wm.save_as_mainfile(filepath=str(folder / "without.blend"), compress=True)
tmesh.keep(monkey, laid)
kept = tmesh.shapes_of(monkey)
# The rectangles kept as they were drawn; the lines with fewer points,
# their ends kept.
for (how, before), (_, after) in zip(laid, kept):
    if how == "fill":
        assert all(numpy.array_equal(getattr(before, name), getattr(after, name))
                   for name in ("positions", "indices", "values")), before.path
    else:
        assert len(after.counts) == len(before.counts) and (after.counts >= 2).all(), before.path
        assert len(after.positions) <= len(before.positions), before.path
        ends = lambda shape: shape.positions[numpy.cumsum(shape.counts) - 1]  # noqa: E731
        assert numpy.array_equal(ends(before), ends(after)), before.path
assert sum(len(shape.positions) for _, shape in kept) < sum(len(shape.positions) for _, shape in laid)
bpy.ops.wm.save_as_mainfile(filepath=str(folder / "with.blend"), compress=True)
weight = (folder / "with.blend").stat().st_size - (folder / "without.blend").stat().st_size
print("T-MESH IN THE FILE", weight, "BYTES", "OF", (folder / "with.blend").stat().st_size)
assert weight < 48 * 1024, weight
name = monkey.name
bpy.ops.wm.open_mainfile(filepath=str(folder / "with.blend"))
context = bpy.context
monkey = bpy.data.objects[name]
context.view_layer.objects.active = monkey
context.scene.openclare_inspect.patches = True
assert tmesh.summary(context) is None
_, read = tmesh.laid_for(context)
assert [(how, shape.path) for how, shape in read.laid] == [(how, shape.path) for how, shape in laid]
for (_, before), (_, after) in zip(kept, read.laid):
    assert numpy.array_equal(before.positions, after.positions), before.path
    for array in ("indices", "counts", "values"):
        old, new = getattr(before, array), getattr(after, array)
        assert (old is None and new is None) or numpy.array_equal(old, new), (before.path, array)
# A file without it: nothing to draw.
bpy.ops.wm.open_mainfile(filepath=str(folder / "without.blend"))
context = bpy.context
context.view_layer.objects.active = bpy.data.objects[name]
context.scene.openclare_inspect.patches = True
assert tmesh.summary(context) == "Patches: remesh the object to see its T-mesh"
shutil.rmtree(folder)

openclare.unregister()
print("INSPECT OK")
