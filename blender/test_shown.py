"""The model an object shows, by the menu of its "openclare Show" modifier:
the one chosen is seen, and stays shown when another model is added or
dropped, in Blender 4.5 as in later ones.

Run with (no screen needed):
blender -b --factory-startup --python-exit-code 1 --python blender/test_shown.py"""

import pathlib
import sys

import bpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.remesh import shown  # noqa: E402

openclare.register()
owner = bpy.context.object


def points(count):
    """A mesh told apart from the others by its number of vertices."""
    mesh = bpy.data.meshes.new("points")
    mesh.from_pydata([(0, 0, row) for row in range(count)], [], [])
    return mesh


def seen():
    """The model chosen, and the vertices Blender shows."""
    evaluated = owner.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return shown.choice(owner), len(evaluated.data.vertices)


def expect(model, count):
    assert seen() == (model, count), (seen(), model, count)


shown.hold_model(owner, points(20), "Draft", True)
expect("Draft", 20)
# A model added without being shown, its item before the one shown.
shown.hold_model(owner, points(30), "Forms", False)
expect("Draft", 20)
shown.hold_model(owner, points(40), "Refined", True)
expect("Refined", 40)
# Another model dropped.
shown.drop_model(owner, "Forms")
expect("Refined", 40)
shown.choose(owner, "Source")
expect("Source", 8)
shown.choose(owner, "Draft")
expect("Draft", 20)
# Its mesh made again.
shown.hold_model(owner, points(25), "Draft", False)
expect("Draft", 25)
# The model shown dropped.
shown.drop_model(owner, "Draft")
expect("Source", 8)
print("models shown: chosen, kept when others come and go")
