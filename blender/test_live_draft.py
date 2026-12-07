"""Live Draft: the draft of the active object made again by itself a moment
after a change, a change under way stopping the draft being made, and
nothing made again for what the add-on itself changed (the model shown) or
for a change that gives the engine the same. The looks of the timer are
made by hand, at the times given.

Run with:
scripts/blender-hidden.sh -b --factory-startup --python-exit-code 1 --python blender/test_live_draft.py"""

import pathlib
import sys

import bpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare import live, shown  # noqa: E402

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
    live.state.job.thread.join()


clock = [0.0]


def look(after=0.0):
    clock[0] += after
    settle()
    live.step(clock[0])


wm.openclare_live_draft = True
look()
assert live.state.status == "waiting" and live.state.job is None
look(0.2)
assert live.state.job is None, "made before the object stayed as it is"
look(live.QUIET)
assert live.state.status == "computing" and live.state.job is not None
finish()
look(0.2)
held = owner.openclare_draft
assert held is not None and shown.choice(owner) == "Draft" and live.state.status == "idle", live.state.status
assert owner[openclare.REPORT]["draft"] == "1" and len(bpy.context.scene.objects) == objects
first = len(held.data.polygons)
print("LIVE: first draft of", first, "faces")

# What the add-on changed (the draft shown) is no change: nothing is waited
# for, nothing made.
for _ in range(3):
    look(1.0)
    assert live.state.job is None and not live.state.pending and live.state.status == "idle", live.state.status

# A setting changed: the draft is made again; another change while it is
# being made stops it, and only the latest is shown.
owner.openclare.quads = 600
look(0.1)
assert live.state.status == "waiting"
look(live.QUIET)
stopped = live.state.job
assert stopped is not None
owner.openclare.quads = 1200
look(0.1)
assert stopped.stop.is_set() and live.state.status == "waiting"
stopped.thread.join()
look(live.QUIET)
finish()
look(0.2)
latest = len(owner.openclare_draft.data.polygons)
assert latest > 2 * first and shown.choice(owner) == "Draft", (first, latest)
print("LIVE: the latest change shown,", latest, "faces")

# A model chosen by hand in the menu: read again, but the same is given to
# the engine; nothing is made and the choice stays.
shown.socket(shown.modifier_of(owner), "Show").value = "Source"
owner.update_tag()
look(0.1)
look(live.QUIET)
assert live.state.job is None and shown.choice(owner) == "Source", (live.state.job, shown.choice(owner))
for _ in range(2):
    look(1.0)
    assert live.state.job is None and shown.choice(owner) == "Source"

# The shape changed: made again.
owner.data.vertices[0].co.z += 0.3
owner.data.update()
look(0.1)
look(live.QUIET)
assert live.state.job is not None
finish()
look(0.2)
assert shown.choice(owner) == "Draft"

# Off: nothing looked at.
wm.openclare_live_draft = False
assert live.step(clock[0] + 10.0) is None
print("LIVE DRAFT OK")
