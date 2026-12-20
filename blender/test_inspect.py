"""Openclare Inspect: what the viewport shows of a retopo project outside the
tools that edit it (docs/INSPECT.md). Each tool shows what it edits; outside
it, the checkboxes of the panel say; once the model shown is applied, the
curves, the poles and the mirror are the tools' alone. The helices of a
quad mesh come from the engine; the T-mesh of the patches from the last
run.

Run with (no screen needed):
blender -b --factory-startup --python-exit-code 1 --python blender/test_inspect.py"""

import math
import pathlib
import sys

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
# All off by default but the marks of the curves, which sort them once on.
assert not any(getattr(boxes, name) for name in ("poles", "curves", "helices", "patches", "symmetry"))
assert boxes.seam and boxes.hard and boxes.soft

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
# The marks sort the curves drawn outside the tool.
assert [hooks.curve_inspected(loop) for loop in (seam, sharp, soft)] == [True, True, True]
boxes.seam = False
assert [hooks.curve_inspected(loop) for loop in (seam, sharp, soft)] == [False, True, True]
boxes.hard, boxes.soft = False, False
assert [hooks.curve_inspected(loop) for loop in (seam, sharp, soft)] == [False, False, False]
# A curve with both marks: shown while either is.
sharp.seam = True
assert hooks.curve_inspected(sharp) is False
boxes.seam = True
assert hooks.curve_inspected(sharp) is True
sharp.seam = False
boxes.hard = boxes.soft = True

# The Loops tool: every curve and the cut, whatever the checkboxes say.
bpy.ops.wm.tool_set_by_id(name=tool_state.LOOPS, space_type="VIEW_3D")
owner.select_set(True)
assert overlay.parts_drawn(context, owner) == (True, True, True)

# The model shown applied: outside the tool, nothing, checkboxes or not;
# the tool still draws them, to start again.
draft = bpy.data.objects.new("draft", bpy.data.meshes.new("draft"))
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
# A run stopped before its mesh keeps nothing.
view = watching.start(owner)
for shape in shapes:
    view.receive(shape)
watching.stop()
assert owner.name not in watching.LAID
# A run that made its mesh keeps its T-mesh alone.
view = watching.start(owner)
for shape in shapes:
    view.receive(shape)
watching.stop(linger=0.05)
laid = watching.LAID[owner.name]
assert [(how, shape.path) for how, shape in laid.laid] == [("fill", "layout/patches"), ("lines", "layout/borders")]
assert tmesh.laid_for(context) == (owner, laid) and tmesh.summary(context) is None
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
experimental.assumed = False
assert helices.summary(context) == f"Helices: 0 of {len(owner.data.edges)} edges"
experimental.assumed = True
boxes.helices = False

openclare.unregister()
print("INSPECT OK")
