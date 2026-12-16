"""The preview of the hard edges is not computed again for a trip into Edit
Mode and back with nothing edited (Marc, 12 December 2026: an object with a
Subdivision modifier, Object, Edit, Object Mode, and the hard edges were
found again). Blender tells going into Edit Mode, and coming out of it, as
updates of the geometry: neither is a change of shape (`generations`). An
edit made in Edit Mode still is one.

The steps of the preview's timer are taken by hand, as in test_addon.py.

Run with blender -b --factory-startup --python-exit-code 1 --python blender/test_preview_edit_mode.py"""

import pathlib
import sys

import bmesh
import bpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.base import generations  # noqa: E402
from openclare.remesh import preview  # noqa: E402

openclare.register()

bpy.ops.mesh.primitive_monkey_add()
owner = bpy.context.active_object
owner.modifiers.new("subdivide", "SUBSURF").levels = 1
owner.openclare.target, owner.openclare.quads, owner.openclare.use_hard_edges = "COUNT", 2000, True
bpy.context.view_layer.update()
bpy.context.window_manager.openclare_show_hard_edges = True

NOW = [0.0]


def steps(seconds):
    """The timer's steps for `seconds`; the jobs started along the way, each
    waited for before the next step."""
    started = []
    end = NOW[0] + seconds
    while NOW[0] < end:
        NOW[0] += preview.TICK
        preview.step(NOW[0])
        job = preview.state.job
        if job is not None:
            if job not in started:
                started.append(job)
            job.thread.join()
    return started


assert len(steps(2.0)) == 1, "the edges were not found once"
assert preview.state.status == preview.CURRENT, (preview.state.status, preview.state.error)
shape, shown, generation = preview.state.shape, preview.state.shown, generations.generation_of(owner.name)

# Into Edit Mode, a while there, and out, nothing edited: nothing found again,
# the mesh not read again, the lines drawn the same.
for _ in range(2):
    bpy.ops.object.mode_set(mode="EDIT")
    assert not steps(2.0), "the edges found again on going into Edit Mode"
    assert generations.generation_of(owner.name) == generation
    bpy.ops.object.mode_set(mode="OBJECT")
    assert not steps(2.0), "the edges found again on coming out of Edit Mode"
    assert generations.generation_of(owner.name) == generation
    assert preview.state.status == preview.CURRENT and not preview.state.stale
    assert preview.state.shape is shape and preview.state.shown is shown

# A vertex moved in Edit Mode is a change of shape: the edges are found again
# there, and once more out of it, on the mesh as edited.
bpy.ops.object.mode_set(mode="EDIT")
edit_mesh = bmesh.from_edit_mesh(owner.data)
edit_mesh.verts.ensure_lookup_table()
edit_mesh.verts[0].co.z += 0.3
bmesh.update_edit_mesh(owner.data)
assert len(steps(2.0)) == 1, "an edit in Edit Mode not seen"
assert generations.generation_of(owner.name) != generation
bpy.ops.object.mode_set(mode="OBJECT")
assert len(steps(2.0)) == 1, "the edited mesh not read on coming out of Edit Mode"
assert preview.state.status == preview.CURRENT and preview.state.shape is not shape

print("PREVIEW EDIT MODE OK")
