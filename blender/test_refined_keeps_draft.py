"""Remesh to Quads keeps the draft: after Draft, it makes the refined mesh
alone and leaves the draft as it is; on an object with no draft, it makes
the draft first, then the refined mesh. Either way the object ends with
both, Draft and Refined.

    blender -b --factory-startup --python blender/test_refined_keeps_draft.py

The operator, clicked, runs in a thread its modal events drive; they need a
window, so the run is driven here by hand, as `test_addon.py` does.
"""

import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.remesh import job, setup, shown  # noqa: E402
from openclare.remesh.operators import OPENCLARE_OT_remesh  # noqa: E402

openclare.register()


class Clicked(job.Background, openclare.remesh.remeshing.Remeshing):
    """The operator, clicked (Draft or Remesh to Quads), without its window."""

    drafts = clicked = True

    def __init__(self, draft):
        self.draft, self.draft_object, self.curves = draft, None, []

    def report(self, kind, message):
        pass


def fresh():
    bpy.ops.mesh.primitive_monkey_add()
    owner = bpy.context.active_object
    setup.enable(owner, setup.default_answers())
    owner.openclare.quads = 400
    return owner


def click(owner, draft):
    """What a click of Draft (`draft`) or of Remesh to Quads does on
    `owner`, to the end: the draft shown first if it comes first, then the
    result taken into the object. Whether the draft came first."""
    operator = Clicked(draft)
    operator.original = owner
    first = operator.draft_comes_first(owner)
    given, release = operator.begin(bpy.context, owner, copy=True)
    release()
    run = job.Run(given, draft=first)
    run.thread.start()
    run.thread.join()
    assert run.error is None, run.error
    if first:
        operator.show_draft(bpy.context, run)
    made = operator.finish(bpy.context, owner, run.made, run.given)
    assert OPENCLARE_OT_remesh.done(operator, bpy.context, made) == {"FINISHED"}
    return first


# Draft, then Remesh to Quads: the draft made by its button is kept, the
# same object holding the same mesh, and the refined mesh comes beside it.
owner = fresh()
assert not click(owner, draft=True)
draft = owner.openclare_draft
assert draft is not None and owner.openclare_refined is None and shown.choice(owner) == "Draft"
draft_mesh, draft_faces = draft.data.name, len(draft.data.polygons)
assert not click(owner, draft=False), "the draft was made again"
assert owner.openclare_draft is draft and draft.data.name == draft_mesh and len(draft.data.polygons) == draft_faces
assert owner.openclare_refined is not None and shown.choice(owner) == "Refined"
assert shown.models_held(owner) == ("Source", "Draft", "Refined")
print("DRAFT THEN REFINED OK")

# Remesh to Quads alone: the draft comes first, then the refined mesh, and
# both stay.
owner = fresh()
assert click(owner, draft=False), "no draft first"
assert owner.openclare_draft is not None and owner.openclare_refined is not None
assert owner.openclare_draft.data != owner.openclare_refined.data and shown.choice(owner) == "Refined"
assert shown.models_held(owner) == ("Source", "Draft", "Refined")
# Again: the draft it holds is kept, only the refined mesh is made anew.
draft = owner.openclare_draft
assert not click(owner, draft=False)
assert owner.openclare_draft is draft and owner.openclare_refined is not None
print("REFINED ALONE OK")

# Draft again, after both: a draft alone drops the refined mesh, made with
# other settings (as before).
assert not click(owner, draft=True)
assert owner.openclare_draft is not None and owner.openclare_refined is None
print("REFINED KEEPS DRAFT OK")
