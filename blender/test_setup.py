"""The dialog of Enable Remesh Project: what each answer sets, that an object
not set up has only its button, and that the dialog keeps its step while the
Quad Picker runs.

    blender -b --factory-startup --python blender/test_setup.py
"""

import math
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.remesh import picker, setup  # noqa: E402
from openclare.remesh.results import is_enabled  # noqa: E402
from openclare.remesh.settings import size_of_quads  # noqa: E402

openclare.register()
wm = bpy.context.window_manager


def fresh():
    bpy.ops.mesh.primitive_monkey_add()
    return bpy.context.active_object


def square_size(owner, count):
    return size_of_quads(owner, bpy.context.evaluated_depsgraph_get(), count)


def near(a, b, what):
    assert math.isclose(a, b, rel_tol=1e-4), f"{what}: {a} is not {b}"


# An object that was not set up has no project; the panel of its settings is
# not drawn until it is.
owner = fresh()
assert not owner.openclare.project_enabled and not is_enabled(owner)

# Skip on the first step: the Default preset, sizes asked for at 3,000 squares.
setup.enable(owner, setup.default_answers())
settings = owner.openclare
assert settings.project_enabled and is_enabled(owner)
assert settings.target == "SIZE" and settings.output == "QUADS"
near(settings.largest_quad, square_size(owner, 3000), "Largest of Default")
near(settings.smallest_share, 12.5, "Smallest")
# Start Default: no edge made curves (Convert or the questions make them);
# no setting of before set.
assert not setup.default_answers().hard and not setup.default_answers().sharp
assert not settings.use_hard_edges and not settings.use_marked_sharp and settings.shading == "BY_ANGLE"
assert settings.quads_per_turn == 12 and settings.symmetry == "NONE"

# The two first answers pick the preset; the guides start from it.
state = wm.openclare_setup
picks = {
    ("sculpt", "subdiv"): "Organic", ("hard", "subdiv"): "Hard Surface", ("scan", "subdiv"): "Scan",
    ("sculpt", "animation"): "Animation", ("hard", "lowpoly"): "Low Poly", ("scan", "print"): "Triangles",
}
for (source, use), name in picks.items():
    assert setup.preset_of(source, use) == name, (source, use)
owner = fresh()
setup.restart(owner)
assert setup.STATE["open"] and setup.STATE["owner"] == owner.name and setup.STATE["step"] == 0
state.source, state.use = "hard", "subdiv"
assert (state.hard, state.sharp) == (True, True), "Hard Surface follows hard edges and Sharp"
state.source = "sculpt"
assert (state.hard, state.sharp) == (False, False), "Organic follows neither"
state.use = "animation"
assert (state.hard, state.sharp) == (False, True), "Animation follows Sharp"

# Every preset the dialog names is a file, and its values are read as the
# panel's preset menu would set them.
for name in ("Default", "Organic", "Animation", "Hard Surface", "Low Poly", "Scan"):
    assert setup.preset_values(name)["quads_per_turn"] >= 0
assert setup.angle_of("Low Poly") == 40 and setup.angle_of("Organic") == 30

# Animation, symmetry X, Sharp followed, no materials, a size picked.
state.symmetry, state.materials = "X", False
setup.STATE["size"] = 0.25
answers = setup.answers_of(owner, state)
setup.enable(owner, answers)
settings = owner.openclare
assert settings.symmetry == "X" and not settings.export_materials and answers.sharp and not answers.hard
assert not settings.use_hard_edges and not settings.use_marked_sharp and settings.fewer_irregular == 3.0
near(settings.largest_quad, 0.25, "Largest picked")
setup.close(restore=False)
assert not setup.STATE["open"]

# Low poly: the Largest starts at the size of 1,000 equal squares.
owner = fresh()
setup.restart(owner)
state.source, state.use = "sculpt", "lowpoly"
setup.enable(owner, setup.answers_of(owner, state))
near(owner.openclare.largest_quad, square_size(owner, 1000), "Largest of 1,000 squares")
assert owner.openclare.quads_per_turn == 8 and owner.openclare.quads == 1000
setup.close(restore=False)

# 3D print: Decimate, a number of triangles, no guide followed but materials.
owner = fresh()
setup.restart(owner)
state.use, state.density = "print", "10000"
answers = setup.answers_of(owner, state)
assert answers.triangles and not answers.hard and not answers.sharp
setup.enable(owner, answers)
settings = owner.openclare
assert settings.output == "TRIANGLES" and settings.triangles_for == "SHAPE" and settings.target == "COUNT"
assert settings.quads == 10000 and not owner.data.mesh_overlays.items and settings.project_enabled
setup.close(restore=False)

# The size picked with the Quad Picker is the answer, and questions given up
# put back what the picker changed.
owner = fresh()
setup.restart(owner)
setup.STATE["step"] = 2
before = (owner.openclare.largest_quad, owner.openclare.target)
picker.apply(owner.openclare, 0.4)
for hook in picker.PICKED:
    hook(owner, 0.4)
assert setup.STATE["size"] == 0.4
setup.close()
assert (owner.openclare.largest_quad, owner.openclare.target) == before, "a given-up dialog left the pick"
assert not owner.openclare.project_enabled

# Start Default enables at once, Start Wizard asks; the wizard again on an
# object that is enabled.
owner = fresh()
assert bpy.ops.object.openclare_setup(wizard=False) == {"FINISHED"} and owner.openclare.project_enabled
assert not setup.asking(owner)
assert bpy.ops.object.openclare_setup(wizard=True) == {"FINISHED"} and setup.asking(owner)
assert not bpy.types.OPENCLARE_PT_input.poll(bpy.context), "the blocks hide while the questions are asked"
setup.close()
assert bpy.types.OPENCLARE_PT_input.poll(bpy.context)

# The panel: an object not set up has the one line that starts it; once it is, the blocks.
owner = fresh()
panel, start = bpy.types.OPENCLARE_PT_panel, bpy.types.OPENCLARE_PT_start
assert start.poll(bpy.context) and not panel.poll(bpy.context) and bpy.types.OPENCLARE_PT_input.poll(bpy.context) is False
setup.enable(owner, setup.default_answers())
assert panel.poll(bpy.context) and not start.poll(bpy.context) and bpy.types.OPENCLARE_PT_input.poll(bpy.context) is True

# The modifier offers the models there are, and applying it ends the project.
from openclare.remesh import shown  # noqa: E402


def adopt(owner, name, keep=True):
    bpy.ops.mesh.primitive_cube_add()
    made = bpy.context.active_object
    shown.adopt(owner, made, name, keep)
    bpy.context.view_layer.objects.active = owner


def items(owner):
    switch = next(n for n in shown.modifier_of(owner).node_group.nodes if n.bl_idname == "GeometryNodeMenuSwitch")
    return tuple(item.name for item in switch.enum_items)


owner = fresh()
setup.enable(owner, setup.default_answers())
adopt(owner, "Draft")
assert items(owner) == ("Source", "Draft"), items(owner)
assert shown.choice(owner) == "Draft"
adopt(owner, "Refined", keep=True)
assert items(owner) == ("Source", "Draft", "Refined"), items(owner)
assert shown.choice(owner) == "Refined"
adopt(owner, "Draft")
assert items(owner) == ("Source", "Draft") and owner.openclare_refined is None
adopt(owner, "Refined", keep=False)
assert items(owner) == ("Source", "Refined") and owner.openclare_draft is None
assert shown.choice(owner) == "Refined"
adopt(owner, "Draft")
adopt(owner, "Refined")
bpy.ops.object.select_all(action="DESELECT")
owner.select_set(True)
bpy.context.view_layer.objects.active = owner
bpy.ops.object.modifier_apply(modifier=shown.MODIFIER)
assert shown.applied(owner) and not is_enabled(owner) and not bpy.types.OPENCLARE_PT_input.poll(bpy.context)
assert start.poll(bpy.context) and not panel.poll(bpy.context)
setup.enable(owner, setup.default_answers())
assert owner.openclare_draft is None and owner.openclare_refined is None and is_enabled(owner)

# Triangles go into the object as its Refined model, in the Show modifier.
owner = fresh()
answers = setup.default_answers()
answers.preset = setup.TRIANGLES
setup.enable(owner, answers)
from types import SimpleNamespace  # noqa: E402
from openclare.remesh.job import Background  # noqa: E402
click = SimpleNamespace(clicked=True, drafts=True)
assert Background.in_place(click, owner), "triangles go into the object, as its Refined model"
owner.openclare.output = "QUADS"
assert Background.in_place(click, owner)
owner.openclare.output = "CAGE"
assert not Background.in_place(click, owner)

print("SETUP OK")
