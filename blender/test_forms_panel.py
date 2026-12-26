"""The panel Forms: added and removed on its own, with no Remesh Project,
turned off by the checkbox of its header; the menu that adds the panels of
openclare, and what the × of each takes.

Run with (no screen needed):
blender -b --factory-startup --python-exit-code 1 --python blender/test_forms_panel.py"""

import pathlib
import sys
from types import SimpleNamespace

import bpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.remesh import forms, forms_sculpt, panels, place, removal, setup, shown  # noqa: E402

openclare.register()
context = bpy.context
FORMS = bpy.types.OPENCLARE_PT_forms
PANEL = bpy.types.OPENCLARE_PT_panel
ADD = bpy.types.OPENCLARE_PT_add
COMPUTED = "Computed Mesh Overlay"


class Menu:
    """A menu that notes the entries drawn on it."""

    def __init__(self):
        self.drawn, self.layout = [], self

    def separator(self):
        pass

    def operator(self, name, text, **_):
        self.drawn.append(text)
        return SimpleNamespace()


def entries():
    menu = Menu()
    panels.draw_menu_entry(menu, context)
    return menu.drawn


def ball(name):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16)
    owner = context.active_object
    owner.name = name
    bpy.context.view_layer.update()
    return owner


owner = ball("Ball")
assert entries() == ["openclare"]
assert not FORMS.poll(context) and not PANEL.poll(context) and not ADD.poll(context)
# Not set up: neither panel can be added (OCP-15).
assert not bpy.ops.object.openclare_add_forms.poll() and not bpy.ops.object.openclare_add_computed.poll()

# Set up, both are offered.
setup.enable(owner, setup.default_answers())
assert entries() == ["Forms", COMPUTED]
assert bpy.ops.object.openclare_add_forms() == {"FINISHED"}
assert FORMS.poll(context) and PANEL.poll(context)
assert entries() == [COMPUTED]
assert owner.oc1_settings.forms_on and owner.oc1_settings.detail_size == 0.0

# The size set back to 0, the panel stays.
owner.oc1_settings.detail_size = 0.1
forms.start(owner)
assert forms.held(owner) is not None and shown.choice(owner) == "Forms"

# Off: kept, and nothing reads them; the source is shown.
owner.oc1_settings.forms_on = False
assert FORMS.poll(context)
assert shown.holder(owner, "Forms") is not None and shown.choice(owner) == "Source"
assert forms.held(owner) is None and forms.detail_of(owner) == 0.0 and not forms.stale(owner)
assert forms.given_of(owner, context.evaluated_depsgraph_get()) is None
assert forms.status_of(owner)[0].startswith("Forms made"), forms.status_of(owner)
assert not bpy.ops.object.openclare_make_forms.poll() and not bpy.ops.object.openclare_edit_forms.poll()
owner.oc1_settings.forms_on = True
assert forms.held(owner) is not None

# openclare added, then its × alone: the Forms and their settings stay.
setup.enable(owner, setup.default_answers())
assert PANEL.poll(context) and FORMS.poll(context) and entries() == [COMPUTED]
owner.oc1_settings.quads = 1234
shown.hold_model(owner, bpy.data.meshes.new("draft"), "Draft", True)
assert removal.warning(owner) == f"The Draft will be deleted. Apply {shown.MODIFIER} instead to keep the Draft."
assert bpy.ops.object.openclare_remove() == {"FINISHED"}
assert not PANEL.poll(context) and FORMS.poll(context) and entries() == ["openclare"]
assert shown.models_held(owner) == ("Source", "Forms") and forms.held(owner) is not None
assert abs(owner.oc1_settings.detail_size - 0.1) < 1e-6 and owner.oc1_settings.quads != 1234

# The × of Forms: its own panel only; added again, its first settings.
setup.enable(owner, setup.default_answers())
owner.oc1_settings.forms_on = False
assert bpy.ops.object.openclare_remove_forms() == {"FINISHED"}
assert PANEL.poll(context) and not FORMS.poll(context) and owner.oc1_settings.project_enabled
assert entries() == ["Forms", COMPUTED]
assert shown.models_held(owner) == ("Source",) and shown.modifier_of(owner) is None
bpy.ops.object.openclare_add_forms()
assert owner.oc1_settings.forms_on and owner.oc1_settings.detail_size == 0.0

# A Detail Size, or Forms, and nothing added: the panel is there.
old = ball("Old")
old.oc1_settings["detail_size"] = 0.1
assert not old.oc1_settings.forms_added and FORMS.poll(context) and old.oc1_settings.forms_on
forms.start(old)
old.oc1_settings["detail_size"] = 0.0
assert shown.holder(old, "Forms") is not None and FORMS.poll(context)

# Sculpted, the Forms stay through the × of openclare.
owner = ball("Sculpted")
owner.oc1_settings.detail_size = 0.1
forms.start(owner)
copy = forms_sculpt.edit(context, owner)
assert not FORMS.poll(context) and not ADD.poll(context)
forms_sculpt.object_mode(context, copy)
forms_sculpt.store(context, copy)
setup.enable(owner, setup.default_answers())
assert removal.lost(owner) == []
bpy.ops.object.openclare_remove()
assert forms.sculpted(owner) and forms.held(owner) is not None

# Out of the modifiers: the button above, no entry in Add Modifier, and no
# panel openclare on an object that does not use it.
place.chosen = lambda: place.SIDEBAR
place.apply()
ADD = bpy.types.OPENCLARE_PT_add
FORMS = bpy.types.OPENCLARE_PT_forms
PANEL = bpy.types.OPENCLARE_PT_panel
owner = ball("Aside")
assert ADD.poll(context) and not PANEL.poll(context) and entries() == []
assert [text for _, text, _ in panels.addable(owner)] == ["openclare"]
setup.enable(owner, setup.default_answers())
assert [text for _, text, _ in panels.addable(owner)] == ["Forms", COMPUTED]
bpy.ops.object.openclare_add_forms()
assert [text for _, text, _ in panels.addable(owner)] == [COMPUTED]
bpy.ops.object.openclare_add_computed()
assert ADD.poll(context) and not panels.addable(owner), "shown, greyed out"
openclare.unregister()
print("FORMS PANEL OK")
