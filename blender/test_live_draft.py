"""Live Draft: the draft of the active object made again by itself a moment
after a change, a change under way stopping the draft being made, and
nothing made again for what the add-on itself changed (the model shown), for
a model chosen by hand in the menu of the modifier, for what Remesh to
Quads made, for the object selected again or out of Edit Mode unedited, or for a change that gives the engine the same; the model
chosen stays shown while a draft is made. The looks of the timer are
made by hand, at the times given.

Run with:
scripts/blender-hidden.sh -b --factory-startup --python-exit-code 1 --python blender/test_live_draft.py"""

import pathlib
import sys

import bpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare import live, live_state, shown  # noqa: E402

openclare.register()
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4)
owner = bpy.context.active_object
owner.openclare.quads = 300
objects = len(bpy.context.scene.objects)
wm = bpy.context.window_manager


def settle():
    """Blender tells its updates, as it does between two looks."""
    bpy.context.view_layer.update()


def finish():
    live_state.state.job.thread.join()


clock = [0.0]


def look(after=0.0):
    clock[0] += after
    settle()
    live.step(clock[0])


wm.openclare_live_draft = True
look()
assert live_state.state.status == "waiting" and live_state.state.job is None
look(0.2)
assert live_state.state.job is None, "made before the object stayed as it is"
look(live.QUIET)
assert live_state.state.status == "computing" and live_state.state.job is not None


class Drawn:
    """What a layout was given to draw."""

    def __init__(self):
        self.rings = []

    def progress(self, factor, type, text):
        self.rings.append((type, text, 0.0 <= factor < 1.0))


# While the draft is made, a ring turns (the step looks again soon, to
# turn it); not once it is in.
drawn = Drawn()
assert live.draw_busy(drawn) and drawn.rings == [("RING", "Live: making the draft", True)], drawn.rings
assert live.step(clock[0]) == live.SPIN_TICK
# And over the object in the viewport, a ring of refresh: an arc round its
# centre, turned as time goes, and its arrowhead.
arc, head = live.ring_shape((100.0, 50.0), 0.25)
assert len(head) == 3 and all(abs(((x - 100.0) ** 2 + (y - 50.0) ** 2) ** 0.5 - live.RING_RADIUS) < 1e-6 for x, y in arc)
assert abs(arc[0][0] - 100.0) < 1e-6 and arc[0][1] > 50.0, arc[0]
assert live.ring_handle is not None
finish()
look(0.2)
held = owner.openclare_draft
assert held is not None and shown.choice(owner) == "Draft" and live_state.state.status == "idle", live_state.state.status
assert owner[openclare.report.REPORT]["draft"] == "1" and len(bpy.context.scene.objects) == objects
assert not live.draw_busy(Drawn()) and live.step(clock[0]) == live.TICK
first = len(held.data.polygons)
print("LIVE: first draft of", first, "faces")

# What the add-on changed (the draft shown) is no change: nothing is waited
# for, nothing made.
for _ in range(3):
    look(1.0)
    assert live_state.state.job is None and not live_state.state.pending and live_state.state.status == "idle", live_state.state.status

# A setting changed: the draft is made again; another change while it is
# being made stops it, and only the latest is shown.
owner.openclare.quads = 600
look(0.1)
assert live_state.state.status == "waiting"
look(live.QUIET)
stopped = live_state.state.job
assert stopped is not None
owner.openclare.quads = 1200
look(0.1)
assert stopped.stop.is_set() and live_state.state.status == "waiting"
stopped.thread.join()
look(live.QUIET)
finish()
look(0.2)
latest = len(owner.openclare_draft.data.polygons)
assert latest > 2 * first and shown.choice(owner) == "Draft", (first, latest)
print("LIVE: the latest change shown,", latest, "faces")

# A model chosen by hand in the menu: no change, nothing read, the choice
# stays; even with a draft the add-on did not see made (the Draft button).
def choose_by_hand(name):
    shown.socket(shown.modifier_of(owner), "Show").value = name
    owner.update_tag()


def nothing_happens(name):
    look(0.1)
    for _ in range(3):
        assert live_state.state.job is None and not live_state.state.pending and live_state.state.status == "idle", live_state.state.status
        assert shown.choice(owner) == name, (name, shown.choice(owner))
        look(live.QUIET)


live_state.state.shown = None
for name in ("Source", "Draft", "Source", "Draft"):
    choose_by_hand(name)
    nothing_happens(name)
print("LIVE: the models chosen by hand stay")

# Remesh to Quads: what it made (the refined mesh here) is up to date with
# the object as it was when it began; it is not made again, and stays.
openclare.job.RUNNING = object()
look(0.2)
refined = bpy.data.objects.new("refined", owner.openclare_draft.data.copy())
bpy.context.scene.collection.objects.link(refined)
shown.adopt(owner, refined, "Refined")
look(0.2)
openclare.job.RUNNING = None
nothing_happens("Refined")
assert owner.openclare_refined is not None and owner.openclare_draft is not None
for name in ("Draft", "Refined"):
    choose_by_hand(name)
    nothing_happens(name)
assert owner.openclare_refined is not None
print("LIVE: what Remesh to Quads made stays")

# While a draft is made, the model chosen is shown, not the source.
choose_by_hand("Draft")
nothing_happens("Draft")
owner.openclare.quads = 400
look(0.1)
look(live.QUIET)
assert live_state.state.job is not None and shown.choice(owner) == "Draft", shown.choice(owner)
finish()
look(0.2)
assert shown.choice(owner) == "Draft" and live_state.state.status == "idle"
nothing_happens("Draft")

# What is the same again makes nothing: another object selected, then this
# one again; Edit Mode and back with nothing edited.
other = bpy.data.objects.new("other", bpy.data.meshes.new("other"))
bpy.context.scene.collection.objects.link(other)
view_layer = bpy.context.view_layer


def select(chosen):
    for each in view_layer.objects:
        each.select_set(each == chosen)
    view_layer.objects.active = chosen


select(other)
look(1.0)
select(owner)
nothing_happens("Draft")
bpy.ops.object.mode_set(mode="EDIT")
look(1.0)
bpy.ops.object.mode_set(mode="OBJECT")
nothing_happens("Draft")
print("LIVE: selected again, out of Edit Mode unedited: nothing made")

# Edited in Edit Mode: made again once out of it.
import bmesh  # noqa: E402

bpy.ops.object.mode_set(mode="EDIT")
edited = bmesh.from_edit_mesh(owner.data)
edited.verts.ensure_lookup_table()
edited.verts[3].co.z += 0.2
bmesh.update_edit_mesh(owner.data)
look(1.0)
bpy.ops.object.mode_set(mode="OBJECT")
look(0.1)
assert live_state.state.status == "waiting", live_state.state.status
look(live.QUIET)
assert live_state.state.job is not None
finish()
look(0.2)
assert shown.choice(owner) == "Draft" and live_state.state.status == "idle"
nothing_happens("Draft")
print("LIVE: edited in Edit Mode, made again")

# An edge marked sharp in Edit Mode, nothing moved: a change, read again;
# the engine is given the same (Marked Sharp is off), nothing is made.
bpy.ops.object.mode_set(mode="EDIT")
edited = bmesh.from_edit_mesh(owner.data)
edited.edges.ensure_lookup_table()
edited.edges[5].smooth = False
bmesh.update_edit_mesh(owner.data)
look(1.0)
bpy.ops.object.mode_set(mode="OBJECT")
look(0.1)
assert live_state.state.status == "waiting", live_state.state.status
look(live.QUIET)
assert live_state.state.job is None and live_state.state.status == "idle", live_state.state.status
nothing_happens("Draft")
print("LIVE: an edge marked sharp in Edit Mode, read again")

# The shape changed: made again.
owner.data.vertices[0].co.z += 0.3
owner.data.update()
look(0.1)
look(live.QUIET)
assert live_state.state.job is not None
finish()
look(0.2)
assert shown.choice(owner) == "Draft"

# The buttons of the panel: the three models side by side, those the object
# does not hold greyed out, the one shown pressed; a click shows it, and is
# no change.
class Row:
    def __init__(self, buttons):
        self.buttons, self.enabled = buttons, True

    def row(self, align=False):
        return Row(self.buttons)

    def operator(self, idname, text, icon, depress):
        self.buttons.append((text, self.enabled, depress))
        return type("Properties", (), {})()


class Layout:
    def __init__(self):
        self.rows = []

    def row(self, align=False):
        self.rows.append(Row([]))
        return self.rows[-1]


def buttons():
    layout = Layout()
    openclare.panels.draw_models(layout, owner)
    return [button for row in layout.rows for button in row.buttons]


assert owner.openclare_refined is None
assert buttons() == [("Source", True, False), ("Draft", True, True), ("Refined", False, False)], buttons()
with bpy.context.temp_override(object=owner, active_object=owner):
    assert bpy.ops.object.openclare_show_model(model="Source") == {"FINISHED"}
    nothing_happens("Source")
    assert buttons() == [("Source", True, True), ("Draft", True, False), ("Refined", False, False)], buttons()
    assert bpy.ops.object.openclare_show_model(model="Refined") == {"CANCELLED"}
    assert bpy.ops.object.openclare_show_model(model="Draft") == {"FINISHED"}
    nothing_happens("Draft")
refined = bpy.data.objects.new("refined", owner.openclare_draft.data.copy())
bpy.context.scene.collection.objects.link(refined)
shown.adopt(owner, refined, "Refined")
look(0.2)
assert buttons() == [("Source", True, False), ("Draft", True, False), ("Refined", True, True)], buttons()
with bpy.context.temp_override(object=owner, active_object=owner):
    assert bpy.ops.object.openclare_show_model(model="Draft") == {"FINISHED"}
    nothing_happens("Draft")
assert buttons() == [("Source", True, False), ("Draft", True, True), ("Refined", True, False)], buttons()
print("LIVE: the models side by side in the panel")

# Turned off and on again with nothing changed: nothing made again. Nor for
# a draft made by hand (the Draft button) while it was off, from the object
# as it is.
wm.openclare_live_draft = False
wm.openclare_live_draft = True
nothing_happens("Draft")
wm.openclare_live_draft = False
owner.openclare.quads = 350
settle()
began = live_state.key_of(owner)
by_hand = bpy.data.objects.new("by hand", owner.openclare_draft.data.copy())
bpy.context.scene.collection.objects.link(by_hand)
shown.adopt(owner, by_hand, "Draft")
live_state.made_by_hand(owner, began)
wm.openclare_live_draft = True
nothing_happens("Draft")
print("LIVE: turned on, nothing made for a draft up to date")

# The poles placed, a point and a valence each, are part of what is looked
# at: the same poles give the same, another valence another.
import numpy  # noqa: E402

pole = [(numpy.array([0.0, 1.0, 2.0], numpy.float32), 5)]
assert live_state.frozen(pole) == live_state.frozen([(numpy.array([0.0, 1.0, 2.0], numpy.float32), 5)])
assert live_state.frozen(pole) != live_state.frozen([(numpy.array([0.0, 1.0, 2.0], numpy.float32), 3)])
hash(live_state.frozen(pole))

# Off: nothing looked at.
wm.openclare_live_draft = False
assert live.step(clock[0] + 10.0) is None
print("LIVE DRAFT OK")
