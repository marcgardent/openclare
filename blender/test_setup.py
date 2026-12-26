"""The dialog of Enable Remesh Project: what each answer sets, that an object
not set up has only its button, and that the dialog keeps its step while the
Quad Picker runs.

    blender -b --factory-startup --python blender/test_setup.py
"""

import math
import sys
from pathlib import Path
from types import SimpleNamespace

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.remesh import computed, panels as panels_drawn, picker, setup  # noqa: E402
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
assert not owner.oc1_settings.project_enabled and not is_enabled(owner)

# Skip on the first step: the Default preset, sizes asked for at 3,000 squares.
setup.enable(owner, setup.default_answers())
settings = owner.oc1_settings
assert settings.project_enabled and is_enabled(owner)
assert (settings.density_type, settings.adaptive, settings.density_mode) == ("QUAD_SIZE", True, "AUTO")
near(settings.largest_quad, square_size(owner, 3000), "Largest of Default")
near(settings.smallest_share, 12.5, "Smallest")
# Skip on the first step: no edge made curves (Convert or the questions make them).
assert not setup.default_answers().hard and not setup.default_answers().sharp
assert settings.shading == "BY_ANGLE"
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
assert setup.STATE["open"] and setup.STATE["owner"] == owner.session_uid and setup.STATE["step"] == 0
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
    assert setup.preset_values(name)["adaptive"] == (name != "Hard Surface"), name
assert setup.angle_of("Low Poly") == 40 and setup.angle_of("Organic") == 30

# Animation, symmetry X, Sharp followed, a size picked.
state.symmetry = "X"
setup.STATE["size"] = 0.25
answers = setup.answers_of(owner, state)
setup.enable(owner, answers)
settings = owner.oc1_settings
assert settings.symmetry == "X" and answers.sharp and not answers.hard
assert settings.fewer_irregular == 3.0
near(settings.largest_quad, 0.25, "Largest picked")
setup.close(restore=False)
assert not setup.STATE["open"]

# Low poly: the Largest starts at the size of 1,000 equal squares.
owner = fresh()
setup.restart(owner)
state.source, state.use = "sculpt", "lowpoly"
setup.enable(owner, setup.answers_of(owner, state))
near(owner.oc1_settings.largest_quad, square_size(owner, 1000), "Largest of 1,000 squares")
assert owner.oc1_settings.quads_per_turn == 8 and owner.oc1_settings.quads == 1000
setup.close(restore=False)

# 3D print: Decimate, a number of triangles, no guide followed.
owner = fresh()
setup.restart(owner)
state.use, state.density = "print", "10000"
answers = setup.answers_of(owner, state)
assert answers.triangles and not answers.hard and not answers.sharp
setup.enable(owner, answers)
settings = owner.oc1_settings
assert settings.density_type == "DECIMATE" and settings.adaptive
assert settings.quads == 10000 and not owner.data.oc1_overlays.items and settings.project_enabled
setup.close(restore=False)

# The size picked with the Quad Picker is the answer, and questions given up
# put back what the picker changed.
owner = fresh()
setup.restart(owner)
setup.STATE["step"] = 2
before = (owner.oc1_settings.largest_quad, owner.oc1_settings.density_type)
picker.apply(owner.oc1_settings, 0.4)
for hook in picker.PICKED:
    hook(owner, 0.4)
assert setup.STATE["size"] == 0.4
setup.close()
assert (owner.oc1_settings.largest_quad, owner.oc1_settings.density_type) == before, "a given-up dialog left the pick"
assert not owner.oc1_settings.project_enabled

# The entry of Add Modifier and the button of the panel ask the questions,
# and Skip on the first step gives the Default settings; the questions again
# on an object that is enabled.
class Drawn:
    """A layout that notes the buttons drawn on it."""

    def __init__(self):
        self.drawn = []

    def operator(self, name, text="", **_):
        self.drawn.append((name, text))
        return SimpleNamespace()


owner = fresh()
menu, button = Drawn(), Drawn()
panels_drawn.draw_entries(menu, owner)
panels_drawn.draw_start(button)
assert menu.drawn == [("object.openclare_setup", "openclare")], menu.drawn
assert button.drawn == [("object.openclare_setup", "Setup Wizard")], button.drawn
assert not bpy.ops.object.openclare_add_forms.poll() and not bpy.ops.object.openclare_add_computed.poll()
assert bpy.ops.object.openclare_setup() == {"FINISHED"} and setup.asking(owner)
assert not owner.oc1_settings.project_enabled and setup.STATE["step"] == 0
assert not bpy.types.OPENCLARE_PT_input.poll(bpy.context), "the blocks hide while the questions are asked"
assert bpy.ops.object.openclare_setup_go(action="SKIP") == {"FINISHED"} and not setup.asking(owner)
settings = owner.oc1_settings
assert settings.project_enabled and (settings.density_type, settings.adaptive) == ("QUAD_SIZE", True)
near(settings.largest_quad, square_size(owner, 3000), "Largest after Skip")
assert not settings.forms_added and not computed.of(owner).added
assert bpy.types.OPENCLARE_PT_input.poll(bpy.context)
assert bpy.ops.object.openclare_add_forms.poll() and bpy.ops.object.openclare_add_computed.poll()
assert bpy.ops.object.openclare_setup() == {"FINISHED"} and setup.asking(owner)
setup.close()

# The panel: an object not set up has none, the menu Add Modifier starts it; once it is, the blocks.
owner = fresh()
panel = bpy.types.OPENCLARE_PT_panel
assert not panel.poll(bpy.context) and bpy.types.OPENCLARE_PT_input.poll(bpy.context) is False
setup.enable(owner, setup.default_answers())
assert panel.poll(bpy.context) and bpy.types.OPENCLARE_PT_input.poll(bpy.context) is True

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
assert items(owner) == ("Source", "Draft") and owner.oc1_refined is None
adopt(owner, "Refined", keep=False)
assert items(owner) == ("Source", "Refined") and owner.oc1_draft is None
assert shown.choice(owner) == "Refined"
adopt(owner, "Draft")
adopt(owner, "Refined")
bpy.ops.object.select_all(action="DESELECT")
owner.select_set(True)
bpy.context.view_layer.objects.active = owner
bpy.ops.object.modifier_apply(modifier=shown.MODIFIER)
assert shown.applied(owner) and not is_enabled(owner) and not bpy.types.OPENCLARE_PT_input.poll(bpy.context)
assert not panel.poll(bpy.context)
setup.enable(owner, setup.default_answers())
assert owner.oc1_draft is None and owner.oc1_refined is None and is_enabled(owner)

# Triangles go into the object as its Refined model, in the Show modifier.
owner = fresh()
answers = setup.default_answers()
answers.preset = setup.TRIANGLES
setup.enable(owner, answers)
from openclare.remesh.job import Background  # noqa: E402
click = SimpleNamespace(clicked=True, drafts=True)
assert Background.in_place(click, owner), "triangles go into the object, as its Refined model"
owner.oc1_settings.density_type = "QUAD_POLYCOUNT"
assert Background.in_place(click, owner)
owner.oc1_settings.density_type = "CAGE_POLYCOUNT"
assert Background.in_place(click, owner), "a cage goes into the object, shown subdivided"

# OCP-07: the answers add the panels they need, write no overlay and compute
# nothing.
from openclare.remesh import computed, forms  # noqa: E402


def two_coloured():
    """A cube whose top is of another material."""
    bpy.ops.mesh.primitive_cube_add()
    owner = bpy.context.active_object
    for name in ("one", "other"):
        owner.data.materials.append(bpy.data.materials.new(name))
    owner.data.polygons[0].material_index = 1
    return owner


def panels(owner):
    return forms.has_forms(owner), computed.has(owner)


def answered(owner, **answers):
    """The questions asked of `owner`, answered as `answers` say, enabled."""
    setup.restart(owner)
    for name, value in answers.items():
        setattr(state, name, value)
    setup.enable(owner, setup.answers_of(owner, state))
    setup.close(restore=False)


def sources(owner):
    kept = computed.of(owner)
    return kept.degrees, kept.marked, kept.materials


def untouched(owner):
    """No curve written, nothing computed."""
    assert not owner.data.oc1_overlays.items and not computed.computed(owner) and not computed.computing(owner)
    assert shown.holder(owner, forms.MODEL) is None and not forms.making(owner)


# Skip on the first step adds neither.
owner = two_coloured()
setup.enable(owner, setup.default_answers())
assert panels(owner) == (False, False)
untouched(owner)

# Every answer: both panels, each source, the angle of the preset.
owner = two_coloured()
setup.restart(owner)
assert state.materials and not state.smooth and state.detail_size == 0.0, "materials ticked, smoothing not"
state.smooth = True
near(state.detail_size, square_size(owner, 3000) / 8.0, "Detail Size of the smallest quad")
setup.close()
answered(owner, source="hard", use="lowpoly", smooth=True, detail_size=0.2)
assert panels(owner) == (True, True)
kept = computed.of(owner)
assert kept.followed and sources(owner) == (True, True, True) and (kept.sharp, kept.seam) == (True, False)
near(kept.angle, math.radians(40.0), "angle of Low Poly")
assert kept.marked_follow == "STRICT" and kept.degrees_follow == kept.materials_follow == "LOOSE"
assert owner.oc1_settings.forms_on
near(owner.oc1_settings.detail_size, 0.2, "Detail Size")
untouched(owner)

# Asked again, left unticked: the Forms off and the sources unticked, no
# panel removed.
answered(owner, hard=False, sharp=False, materials=False)
assert panels(owner) == (True, True) and sources(owner) == (False, False, False)
assert not owner.oc1_settings.forms_on
near(owner.oc1_settings.detail_size, 0.2, "Detail Size kept")

# Skip on the first step leaves the panels there are, and so do the questions for triangles.
answered(owner, source="hard", smooth=True)
before = sources(owner), owner.oc1_settings.forms_on
setup.enable(owner, setup.default_answers())
answered(owner, use="print")
assert (sources(owner), owner.oc1_settings.forms_on) == before

# Nothing ticked: no panel. One material: none to follow.
bpy.ops.mesh.primitive_cube_add()
owner = bpy.context.active_object
setup.restart(owner)
assert not state.materials
state.materials = True
assert not setup.answers_of(owner, state).materials
setup.close()
answered(owner, source="sculpt", use="subdiv")
assert panels(owner) == (False, False)
untouched(owner)

# Materials alone: the panel with that source only. The first remesh computes.
owner = two_coloured()
answered(owner)
assert panels(owner) == (False, True) and sources(owner) == (False, False, True)
assert computed.out_of_date(owner)
bpy.context.view_layer.objects.active = owner
computed.compute(owner)
assert len(computed.of(owner).curves) > 0 and not owner.data.oc1_overlays.items

print("SETUP OK")
