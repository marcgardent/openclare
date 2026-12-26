"""The materials of a result are those of the file, not the copies Blender
evaluates: it frees these at a later update of the scene, and a mesh that
still holds them has Blender write in memory that is no longer theirs, then
crash, here or far from here.

An object of two materials is remeshed, then deleted, and the file saved and
opened again: what a user does, and what crashed Blender each time.

Run with:
blender -b --factory-startup --python-exit-code 1 --python blender/test_result_materials.py
"""

import pathlib
import sys
import tempfile

import bpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402

openclare.register()


def sheet_of_two():
    """A flat grid, its left half of one material and its right of another,
    with a modifier, for what is read of it to be evaluated."""
    bpy.ops.wm.read_homefile(use_empty=True)
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=12, y_subdivisions=12, size=2.0)
    sheet = bpy.context.active_object
    for name in ("body", "trim"):
        sheet.data.materials.append(bpy.data.materials.new(name))
    for polygon in sheet.data.polygons:
        polygon.material_index = int(polygon.center.x < 0.0)
    sheet.modifiers.new("subdivide", "SUBSURF").subdivision_type = "SIMPLE"
    sheet.oc1_settings.quads = 200
    return sheet


def check(result, when):
    """`result` has the two materials of the file, each on some faces."""
    held = list(result.data.materials)
    assert held == [bpy.data.materials["body"], bpy.data.materials["trim"]], (when, held)
    assert not any(material.is_evaluated for material in held), (when, held)
    assert {polygon.material_index for polygon in result.data.polygons} == {0, 1}, when


for output in ("QUAD_POLYCOUNT", "TRIANGLE_POLYCOUNT"):
    sheet = sheet_of_two()
    sheet.oc1_settings.density_type = output
    assert bpy.ops.object.openclare_remesh() == {"FINISHED"}
    result = bpy.context.active_object
    assert result != sheet
    check(result, "made")
    # Counted as users of the materials, or saving would leave these out.
    assert all(material.users == 2 for material in bpy.data.materials), [m.users for m in bpy.data.materials]
    name = result.name
    bpy.data.objects.remove(sheet)
    bpy.context.view_layer.update()
    check(result, "the original deleted")
    with tempfile.TemporaryDirectory() as folder:
        path = str(pathlib.Path(folder) / "saved.blend")
        bpy.ops.wm.save_as_mainfile(filepath=path)
        bpy.ops.wm.open_mainfile(filepath=path)
    check(bpy.data.objects[name], "opened again")
    print("RESULT MATERIALS", output, "kept once the original is deleted, and once the file is opened again")

# Clicked, the run goes on in a thread while the user works: the scene may be
# evaluated anew, and its copies freed, before the result is made.
sheet = sheet_of_two()
evaluated = sheet.evaluated_get(bpy.context.evaluated_depsgraph_get())
source = evaluated.to_mesh()
given = openclare.remesh.request.engine_input(source, "organic", {"quads": 200}, materials=True, copy=True)
evaluated.to_mesh_clear()
assert given.materials == list(sheet.data.materials), given.materials
print("RESULT MATERIALS a run in the background is given those of the file")
