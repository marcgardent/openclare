"""The buttons of the panel: remesh, remesh again, stop, select the
original, show a model of the remesh, save a preset of the shape, follow a
Mesh Overlay or no longer."""

import bpy
from bl_operators.presets import AddPresetBase

from ..base.objects import object_to_remesh, select_only
from . import curves, extend, forms, job, shown
from .job import Background
from .remeshing import Remeshing
from .report import REPORT
from .result import smooth_by_angle
from .results import source_of
from .settings import SHAPE_NAMES, SHAPE_PRESETS, draft_first


class OPENCLARE_OT_stop(bpy.types.Operator):
    """Stop the remeshing under way. While its loops are being closed, those closed so far are kept and the result made
    with them; otherwise, or pressed again, nothing more is made"""

    bl_idname = "object.openclare_stop"
    bl_label = "Stop"

    @classmethod
    def poll(cls, context):
        return job.RUNNING is not None and not job.RUNNING.stop.is_set()

    def execute(self, context):
        if not job.RUNNING.hurry_up():
            job.RUNNING.stop.set()
        return {"FINISHED"}


class OPENCLARE_OT_remesh(Background, Remeshing, bpy.types.Operator):
    """Remesh the object into quads, as a new object next to it"""

    bl_idname = "object.openclare_remesh"
    bl_label = "Remesh to Quads"
    bl_options = {"REGISTER", "UNDO"}

    draft: bpy.props.BoolProperty(
        name="Draft",
        description="Leave the loops as they come, helices and all: most of the time a run takes is in closing them",
        options={"HIDDEN", "SKIP_SAVE"},
    )

    @classmethod
    def poll(cls, context):
        return object_to_remesh(context) is not None and context.mode == "OBJECT" and job.RUNNING is None

    # Its models go into the object remeshed (`in_place`).
    drafts = True

    def target(self, context):
        return object_to_remesh(context)

    def done(self, context, made):
        if made is None:
            return {"CANCELLED"}
        original = self.made_from
        if made.type == "MESH" and self.in_place(original):
            if self.draft:
                self.adopted(context, original, made, "Draft")
            else:
                # The draft stays beside it, made by this run or held already;
                # a result with no loops to close (triangles, the cage) drops it.
                self.adopted(context, original, made, "Refined", draft_first(original.openclare))
            return {"FINISHED"}
        self.extended(context, made)
        return {"FINISHED"}


class OPENCLARE_OT_remesh_again(Background, Remeshing, bpy.types.Operator):
    """Remesh the original of this result again, with the settings it has now, in place of this result"""

    bl_idname = "object.openclare_remesh_again"
    bl_label = "Remesh Again"
    bl_options = {"REGISTER", "UNDO"}

    # The result made by an earlier version stays an object of its own.
    drafts = False

    # Set once the user has confirmed what the extensions warned of: the run
    # then goes on in its thread from `execute`, where Blender's dialog
    # hands it.
    confirmed: bpy.props.BoolProperty(options={"HIDDEN", "SKIP_SAVE"})

    def invoke(self, context, event):
        said = extend.warnings(object_to_remesh(context))
        if said and not bpy.app.background:
            self.confirmed = True
            return context.window_manager.invoke_confirm(
                self, event, title="Remesh Again", message=" ".join(said), confirm_text="Remesh Again", icon="WARNING"
            )
        return Background.invoke(self, context, event)

    def execute(self, context):
        if self.confirmed:
            self.confirmed = False
            return Background.invoke(self, context, None)
        for said in extend.warnings(object_to_remesh(context)):
            self.report({"WARNING"}, f"openclare: {said}")
        return super().execute(context)

    @classmethod
    def poll(cls, context):
        return source_of(object_to_remesh(context)) is not None and context.mode == "OBJECT" and job.RUNNING is None

    def target(self, context):
        self.result = object_to_remesh(context)
        return source_of(self.result)

    def done(self, context, made):
        if made is None:
            return {"CANCELLED"}
        result = self.result
        try:
            result.data
        except ReferenceError:
            # The result was removed during the run: the new one stays.
            self.extended(context, made)
            return {"FINISHED"}
        # The new mesh goes into the result, which keeps its name, place,
        # settings and what else it was given; the new object goes.
        previous, mesh = result.data, made.data
        result.data = mesh
        result[REPORT] = made[REPORT]
        bpy.data.objects.remove(made)
        settings = source_of(result).openclare
        smooth_by_angle(result, settings.shading, settings.hard_edge_angle)
        if previous.users == 0:
            name = previous.name
            bpy.data.meshes.remove(previous)
            mesh.name = name
        select_only(context, result)
        self.extended(context, result)
        return {"FINISHED"}


class OPENCLARE_OT_select_original(bpy.types.Operator):
    """Select the object this result was remeshed from, and make it the active one"""

    bl_idname = "object.openclare_select_original"
    bl_label = "Select Original"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        source = source_of(object_to_remesh(context))
        return source is not None and source.name in context.view_layer.objects and context.mode == "OBJECT"

    def execute(self, context):
        source = source_of(object_to_remesh(context))
        source.hide_set(False)
        select_only(context, source)
        return {"FINISHED"}


class OPENCLARE_OT_make_forms(bpy.types.Operator):
    """Show the Forms of this object, its details smaller than its Detail Size smoothed out: made first, on a thread of
    their own, if none are held of its shape now"""

    bl_idname = "object.openclare_make_forms"
    bl_label = "Forms"
    bl_options = {"REGISTER", "INTERNAL"}

    @classmethod
    def poll(cls, context):
        owner = object_to_remesh(context)
        if owner is not None and forms.detail_of(owner) <= 0.0:
            cls.poll_message_set("Set a Detail Size first, in the panel Forms" if forms.size_of(owner) <= 0.0
                                 else "Turn the Forms on first")
            return False
        return owner is not None and not forms.making(owner)

    def execute(self, context):
        owner = object_to_remesh(context)
        if forms.held(owner) is not None:
            shown.offer(owner)
            shown.modifier_of(owner).show_viewport = True
            shown.choose(owner, forms.MODEL)
        else:
            forms.start(owner)
        return {"FINISHED"}


class OPENCLARE_OT_stop_forms(bpy.types.Operator):
    """Stop making the Forms of this object: those it had, if any, stay"""

    bl_idname = "object.openclare_stop_forms"
    bl_label = "Stop"
    bl_options = {"REGISTER", "INTERNAL"}

    @classmethod
    def poll(cls, context):
        owner = object_to_remesh(context)
        return forms.making(owner) and not forms.stopping(owner)

    def execute(self, context):
        forms.stop(object_to_remesh(context))
        forms.redraw()
        return {"FINISHED"}


class OPENCLARE_OT_show_model(bpy.types.Operator):
    """Show this model of the remesh in the object: its source, the draft or the refined mesh"""

    bl_idname = "object.openclare_show_model"
    bl_label = "Show Model"
    bl_options = {"REGISTER", "UNDO", "INTERNAL"}

    model: bpy.props.EnumProperty(items=[(name, name, "") for name in shown.CHOICES])

    @classmethod
    def poll(cls, context):
        return object_to_remesh(context) is not None

    def execute(self, context):
        owner = object_to_remesh(context)
        if self.model != "Source" and shown.holder(owner, self.model) is None:
            return {"CANCELLED"}
        if shown.modifier_of(owner) is None:
            if self.model == "Source":
                # Without the modifier, its source is what it shows.
                return {"FINISHED"}
            # The modifier was removed: back, to show the model.
            shown.offer(owner)
        shown.modifier_of(owner).show_viewport = True
        shown.choose(owner, self.model)
        return {"FINISHED"}


class OPENCLARE_OT_shape_preset_add(AddPresetBase, bpy.types.Operator):
    """Save the settings of the shape as a preset, or remove a preset that was saved"""

    bl_idname = "object.openclare_shape_preset_add"
    bl_label = "Add Shape Preset"
    preset_menu = "OPENCLARE_PT_shape_presets"
    preset_subdir = SHAPE_PRESETS
    preset_defines = ["settings = bpy.context.object.openclare"]
    preset_values = [f"settings.{name}" for name in SHAPE_NAMES]


class OPENCLARE_OT_follow_overlay(bpy.types.Operator):
    """Follow the curves of this Mesh Overlay in the remesh, or no longer: an overlay not followed is kept, and can be
    followed again"""

    bl_idname = "object.openclare_follow_overlay"
    bl_label = "Follow Mesh Overlay"
    bl_options = {"REGISTER", "UNDO", "INTERNAL"}

    overlay: bpy.props.StringProperty(name="Mesh Overlay", options={"SKIP_SAVE"})
    follow: bpy.props.BoolProperty(name="Follow", default=True, options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return object_to_remesh(context) is not None

    def execute(self, context):
        owner = object_to_remesh(context)
        curves.follow(owner, self.overlay, self.follow)
        curves.redraw_views()
        return {"FINISHED"}


class OPENCLARE_OT_forget_inputs(bpy.types.Operator):
    """Stop saying that the remesh no longer reads the edges a file of before followed: Hard Edges, Marked Sharp,
    Marked Seams"""

    bl_idname = "object.openclare_forget_inputs"
    bl_label = "Understood"
    bl_options = {"REGISTER", "UNDO", "INTERNAL"}

    @classmethod
    def poll(cls, context):
        return object_to_remesh(context) is not None

    def execute(self, context):
        settings = object_to_remesh(context).openclare
        settings.use_hard_edges = settings.use_marked_sharp = settings.use_marked_seams = False
        return {"FINISHED"}


CLASSES = (
    OPENCLARE_OT_forget_inputs,
    OPENCLARE_OT_follow_overlay,
    OPENCLARE_OT_remesh,
    OPENCLARE_OT_remesh_again,
    OPENCLARE_OT_stop,
    OPENCLARE_OT_select_original,
    OPENCLARE_OT_make_forms,
    OPENCLARE_OT_stop_forms,
    OPENCLARE_OT_show_model,
    OPENCLARE_OT_shape_preset_add,
)
