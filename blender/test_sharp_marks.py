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
result = remeshed(cube)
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
