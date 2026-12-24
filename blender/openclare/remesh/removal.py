"""openclare taken off an object, by the × in the header of its panel: the
object is then as if openclare had never been used on it, and can be set up
again as any other.

What goes is all the remesh keeps of it: its settings, its models (Forms,
Draft, Refined) and the modifier that shows them, the report, the T-mesh and
the poles of its last run. What the artist made stays: its own mesh, the
curves of the Mesh Overlays drawn on it, the vertex groups, a density written
from the shape included. A result of an earlier version, an object of its
own, keeps its mesh and forgets what it was made from.

One step of undo gives it all back.
"""

import bpy

from ..base.objects import object_to_remesh
from . import convert, curves, forms, forms_sculpt, job, picker, setup, shown, tmesh
from .report import REPORT
from .results import is_enabled, source_of

# What the add-on registers on every object and the remesh writes there.
PROPERTIES = ("openclare", "openclare_tmesh", "openclare_source", *shown.HELD.values())


def removable(owner):
    """Whether openclare is used on `owner`: there is something to remove."""
    return is_enabled(owner) or source_of(owner) is not None


def lost(owner):
    """The models of `owner` that took a run or the artist's hand to make, and
    go with openclare: not the Forms as the engine made them."""
    return [name for name in shown.models_held(owner)[1:] if name != forms.MODEL or forms.sculpted(owner)]


def warning(owner):
    """What the confirmation says is lost, and how to keep the model shown;
    None where nothing is."""
    names = lost(owner)
    if not names:
        return None
    listed = " and ".join([", ".join(names[:-1]), names[-1]] if len(names) > 1 else names)
    said = f"The {listed} will be deleted."
    if shown.choice(owner) in names:
        said += f" Apply {shown.MODIFIER} instead to keep the {shown.choice(owner)}."
    return said


def remove(owner):
    """Takes openclare off `owner`."""
    if setup.asking(owner):
        setup.close(restore=False)
    if picker.STATE["owner"] == owner.name:
        picker.STATE["on"] = False
    setup.FOUND.pop(owner.session_uid, None)
    if convert.give_up(owner):
        # Read only if the removal is undone.
        setup.FOUND[owner.session_uid] = "Hard edges not found: the search was stopped"
    forms.stop(owner)
    forms.FAILED.pop(owner.session_uid, None)
    tmesh.views.pop(owner.name, None)
    shown.release(owner)
    for name in PROPERTIES:
        owner.property_unset(name)
    for name in (REPORT, curves.FAILED):
        if name in owner:
            del owner[name]
    if not mesh_used_by_another(owner):
        owner.data.property_unset("openclare_poles")
        for curve in curves.every_item(owner):
            if curves.LET_GO in curve:
                del curve[curves.LET_GO]
    # An object follows every Mesh Overlay its mesh is given, before openclare
    # is used on it too: so it does again.
    listed = curves.overlays_of(owner)
    for overlay in getattr(*listed) if listed is not None else ():
        curves.follow(owner, overlay.name, True)


def mesh_used_by_another(owner):
    """Whether openclare is used on another object of the mesh of `owner`: the
    poles, and the curves let go of, are kept on the mesh, for them all."""
    return any(each != owner and each.data == owner.data and is_enabled(each) for each in bpy.data.objects)


class OPENCLARE_OT_remove(bpy.types.Operator):
    """Delete its settings and its models. The mesh and the curves drawn on it stay"""

    bl_idname = "object.openclare_remove"
    bl_label = "Remove openclare"
    bl_options = {"REGISTER", "UNDO", "INTERNAL"}

    @classmethod
    def poll(cls, context):
        owner = object_to_remesh(context)
        if owner is None or not owner.is_editable or not removable(owner):
            return False
        if job.running_on(owner):
            cls.poll_message_set("Stop the remesh first")
            return False
        if forms_sculpt.copy_of(owner) is not None:
            cls.poll_message_set("Its Forms are being sculpted: Done or Cancel first")
            return False
        if context.mode != "OBJECT":
            cls.poll_message_set("Go to Object Mode first")
            return False
        return True

    def invoke(self, context, event):
        said = warning(object_to_remesh(context))
        if said is None:
            return self.execute(context)
        return context.window_manager.invoke_confirm(
            self, event, title="Remove openclare", message=said, confirm_text="Remove", icon="WARNING")

    def execute(self, context):
        owner = object_to_remesh(context)
        remove(owner)
        curves.redraw_views()
        self.report({"INFO"}, f"openclare removed from {owner.name}")
        return {"FINISHED"}


CLASSES = (OPENCLARE_OT_remove,)
