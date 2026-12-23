"""The marks a result carries are those the user made, and no other.

    blender -b --factory-startup --python-exit-code 1 --python blender/test_sharp_marks.py

Sharp marks on the result come from edges marked sharp on the original, or
from loops drawn as sharp: never from an angle the add-on found by itself,
whether to follow a hard edge or to shade. Crease weights are not carried:
retopology makes the low poly, which is not subdivided.
"""

import math
import sys
from pathlib import Path

import bmesh
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import openclare  # noqa: E402

openclare.register()

TOP = 1.0


def alone(obj):
    for other in bpy.context.selected_objects:
        other.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def dense_cube(location):
    """A cube of side 2 cut in a grid, edges marked on nothing yet."""
    bpy.ops.mesh.primitive_cube_add(location=location)
    cube = bpy.context.active_object
    mesh = bmesh.new()
    mesh.from_mesh(cube.data)
    bmesh.ops.subdivide_edges(mesh, edges=mesh.edges[:], cuts=7, use_grid_fill=True)
    mesh.to_mesh(cube.data)
    mesh.free()
    return cube


def on_top_rim(co):
    return abs(co.z - TOP) < 1e-3 and (abs(abs(co.x) - 1.0) < 1e-3 or abs(abs(co.y) - 1.0) < 1e-3)


def remeshed(obj):
    alone(obj)
    assert bpy.ops.object.openclare_remesh() == {"FINISHED"}
    return bpy.context.active_object


# The options a user cannot ask for any more: crease weights on the result,
# and on a loop.
assert "export_creases" not in openclare.remesh.settings.OpenclareSettings.bl_rna.properties
assert "crease" not in openclare.mesh_overlay.loops.OpenclareLoop.bl_rna.properties

# A cube with nothing marked, its hard edges made curves (Convert to Mesh
# Overlay), with the defaults: Carry Sharp on, shaded By Angle. Nothing is
# marked sharp on the result, and no crease is given.
cube = dense_cube((0.0, 0.0, 0.0))
settings = cube.openclare
for key, value in openclare.remesh.settings.SHAPES["hard-surface"].items():
    setattr(settings, key, value)
settings.quads = 600
assert settings.export_sharp_edges and settings.shading == "BY_ANGLE"
assert openclare.remesh.curves.convert(cube, "HARD", settings.hard_edge_angle) == 12
converted = cube.data.mesh_overlays.items["Hard Edges"].items
assert all(loop.locked for loop in converted)
# Strict, the twelve edges meeting at the corners are all held, by so few
# quads too (#539).
remeshed(cube)
assert openclare.remesh.curves.let_go(cube) == ([], False)
print("HELD: the twelve Strict edges, by 600 quads")
# A Strict ring on the top, smaller than a quad, is not: nothing is made, and
# the curves are named, with what to do.
turns = [2.0 * math.pi * k / 32 for k in range(32)]
ring = [(0.5 + 0.015 * math.cos(turn), 0.5 + 0.015 * math.sin(turn), TOP) for turn in turns]
openclare.mesh_overlay.loops.add(cube.data, ring, True, (), name="Ring")
converted["Ring"].locked = True
try:
    remeshed(cube)
    raise AssertionError("a Strict ring smaller than a quad held: the case is no longer a failing one")
except RuntimeError as error:
    assert "Hard Edges 1" in str(error) and "Set Follow to Loose" in str(error), error
# Said until the next remesh: the curves let go marked, the panel's box,
# Openclare Inspect's red band and line.
let_go, failed = openclare.remesh.curves.let_go(cube)
assert failed and {loop.name for loop in let_go} == {loop.name for loop in converted}
log = []


class Box:
    def box(self):
        return self

    def column(self, **_):
        return self

    def label(self, text="", icon="NONE"):
        log.append(text)


openclare.remesh.panels.draw_let_go(Box(), cube, settings)
assert log[0] == "Too many constraints for this quad size" and log[1] == "Ask for more quads", log
assert "Hard Edges 1" in log[2] and "and 10 more" in log[2] and "Let Go" in log[3], log
inspect_panel = openclare.bridge.inspect
boxes = bpy.context.scene.openclare_inspect
boxes.strict = False
assert all(inspect_panel.curve_inspected(loop) for loop in converted)
assert inspect_panel.curve_band(converted[0]) == openclare.mesh_overlay.overlay.RED
boxes.let_go = False
assert not inspect_panel.curve_inspected(converted[0]) and inspect_panel.curve_band(converted[0]) is None
boxes.strict = boxes.let_go = True
print("LET GO: the Strict curves said, in the panel and in Inspect")
# Loose, the quads follow them where they can; the curves let go before are
# no longer said.
for loop in converted:
    loop.locked = False
result = remeshed(cube)
let_go, failed = openclare.remesh.curves.let_go(cube)
assert not failed and all(loop.locked is False for loop in let_go), (len(let_go), failed)
print("LET GO after the Loose run:", len(let_go), "curves made no edge along")
mesh = result.data
sharp = sum(edge.use_edge_sharp for edge in mesh.edges)
print("UNMARKED cube:", len(mesh.polygons), "quads,", sharp, "sharp edges")
assert sharp == 0, f"{sharp} sharp edges nobody marked"
assert "crease_edge" not in mesh.attributes, "crease weights nobody asked for"
# Still shaded By Angle: smooth, and the shading sharp across the edges of
# the cube, by a Smooth by Angle modifier instead of marks.
assert all(face.use_smooth for face in mesh.polygons)
evaluated = result.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
shaded_sharp = sum(edge.use_edge_sharp for edge in evaluated.edges)
result.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh_clear()
print("SHADING By Angle:", shaded_sharp, "edges shaded sharp by the modifier")
assert shaded_sharp >= 12, shaded_sharp
# Shaded Smooth after Remesh Again: the modifier goes, the result is smooth all over.
settings.shading = "SMOOTH"
alone(result)
assert bpy.ops.object.openclare_remesh_again() == {"FINISHED"}
assert not any(modifier.type == "NODES" for modifier in result.modifiers), list(result.modifiers)
settings.shading = "BY_ANGLE"
alone(result)
assert bpy.ops.object.openclare_remesh_again() == {"FINISHED"}
assert sum(modifier.type == "NODES" for modifier in result.modifiers) == 1, list(result.modifiers)

# The same cube with the four edges round its top marked sharp, made curves
# marked Sharp, and its hard edges plain curves: the edges of the result
# along the first are sharp, and those along the eight other edges of the
# cube are not.
cube = dense_cube((6.0, 0.0, 0.0))
for edge in cube.data.edges:
    ends = [cube.data.vertices[v].co for v in edge.vertices]
    edge.use_edge_sharp = all(on_top_rim(co) for co in ends) and abs(ends[0].z - ends[1].z) < 1e-6
settings = cube.openclare
for key, value in openclare.remesh.settings.SHAPES["hard-surface"].items():
    setattr(settings, key, value)
settings.quads = 600
assert openclare.remesh.curves.convert(cube, "SHARP") == 1
# The hard edges but those marked sharp: the eight others, one curve.
assert openclare.remesh.curves.convert(cube, "HARD", settings.hard_edge_angle, ("SHARP",)) >= 1
result = remeshed(cube)
mesh = result.data
sharp = [edge for edge in mesh.edges if edge.use_edge_sharp]
rim = [edge for edge in mesh.edges if all(on_top_rim(mesh.vertices[v].co) for v in edge.vertices)]
print("MARKED top rim:", len(sharp), "sharp edges,", len(rim), "edges along the rim")
assert len(rim) >= 8 and len(sharp) == len(rim), (len(sharp), len(rim))
assert all(all(on_top_rim(mesh.vertices[v].co) for v in edge.vertices) for edge in sharp)

# Carry Sharp off: not even the marked ones, nor those of the curves marked
# Sharp.
settings.export_sharp_edges = False
mesh = remeshed(cube).data
assert not any(edge.use_edge_sharp for edge in mesh.edges)

print("SHARP MARKS OK")
