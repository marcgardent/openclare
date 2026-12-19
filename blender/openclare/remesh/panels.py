"""The panel of openclare in the Properties editor, on the tab of the
modifiers of the object, with the stack: for an object to remesh, the Mesh
Overlay whose curves it follows, its settings in blocks and the button; for
a result, how it was made; the poles of the project. The remesh is not
destructive: the object keeps its own mesh, and the modifier "openclare
Show" of its stack, which a remesh puts there, shows the model chosen
(`shown`)."""

import bpy
from bl_ui.utils import PresetPanel

from ..base import errors
from ..base.icons import ICONS
from ..base.objects import object_to_remesh
from . import curves, experimental, job, live_patches, picker, poles, preview, setup, shown
from .density import OPENCLARE_OT_density_from_shape
from .operators import OPENCLARE_OT_remesh, OPENCLARE_OT_remesh_again, OPENCLARE_OT_select_original, OPENCLARE_OT_shape_preset_add, OPENCLARE_OT_show_model, OPENCLARE_OT_stop
from .report import REPORT, report_lines
from .results import is_enabled, is_source, models_of, poles_owner, source_of
from .settings import SHAPE_PRESETS, decimating, draft_first, symmetry_axis


class StackPanel:
    """Where the panels are: in the Properties editor, on the tab of the
    modifiers of the object. Blender draws the panels of the add-ons there
    between Add Modifier and the modifiers of the stack."""

    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "modifier"


def draw_remesh(layout, operator, icon, settings=None):
    """The button that remeshes, or, while a run goes on, how far it is and
    a button to stop it. Large: it is what the panel is for. With the
    `settings` of the object remeshed, and loops to close, Draft beside it:
    the same run, its loops left as they come, to try settings quickly."""
    row = layout.row(align=True)
    row.scale_y = 2.0
    if job.RUNNING is None:
        draw_buttons(layout, row, operator, icon, settings)
    else:
        draw_progress(row, job.RUNNING)


def draw_buttons(layout, row, operator, icon, settings):
    if settings is not None and draft_first(settings):
        row.operator(operator, text="Draft", icon="SHADING_WIRE").draft = True
    row.operator(operator, icon=icon)
    if settings is not None and experimental.shown():
        draw_live_patches(layout)


def draw_live_patches(layout):
    """The toggle of Live Patches, what it says, and the button that makes
    a mesh of the patches."""
    row = layout.row(align=True)
    row.prop(bpy.context.window_manager, "openclare_live_patches", text="Live Patches", icon=experimental.ICON, toggle=True)
    on = live_patches.is_on()
    if on:
        row.operator(live_patches.OPENCLARE_OT_patches_to_mesh.bl_idname, text="", icon="MESH_GRID")
    said = live_patches.status_text()
    if said:
        layout.label(text=said, icon="ERROR" if live_patches.STATE["error"] else "INFO")


def draw_progress(row, running):
    text = "Stopping..." if running.stop.is_set() else running.stage.capitalize()
    if running.drafted is not None and not running.stop.is_set():
        text = f"Draft shown, closing the loops: {running.stage}"
    row.progress(factor=running.done, type="BAR", text=text)
    row.operator(OPENCLARE_OT_stop.bl_idname, text="", icon="CANCEL")


class OPENCLARE_PT_panel(StackPanel, bpy.types.Panel):
    """For an object to remesh: how; for a result: what it was made from
    and how it went"""

    bl_label = "openclare"
    bl_idname = "OPENCLARE_PT_panel"

    @classmethod
    def poll(cls, context):
        return object_to_remesh(context) is not None

    def draw_header(self, context):
        logo = ICONS.get("openclare")
        if logo is None:
            self.layout.label(text="", icon="MOD_REMESH")
        else:
            self.layout.label(text="", icon_value=logo.icon_id)

    def draw_header_preset(self, context):
        # The presets set settings of each block below: they are the panel's.
        if is_source(context) and is_enabled(object_to_remesh(context)):
            OPENCLARE_PT_shape_presets.draw_panel_header(self.layout)

    def draw(self, context):
        if errors.FAULTS:
            errors.draw_faults(self.layout.box(), every=False)
        # For an object to remesh, the blocks below say it all.
        owner = object_to_remesh(context)
        if source_of(owner) is not None:
            self.draw_result(context, owner)
        elif setup.asking(owner):
            setup.draw_wizard(self.layout, context)
        elif not is_enabled(owner):
            self.draw_enable(context)
        elif is_source(context):
            # The questions again, to set the object up anew.
            self.layout.operator(setup.OPENCLARE_OT_setup.bl_idname, text="Setup Wizard", icon="PRESET").wizard = True

    def draw_enable(self, context):
        """An object not set up yet has the one button: its questions set the
        remesh up, and the settings come after."""
        column = self.layout.column(align=True)
        row = column.row(align=True)
        row.scale_y = 2.0
        logo = ICONS.get("openclare")
        row.operator(setup.OPENCLARE_OT_setup.bl_idname, text="Start Default",
                     icon_value=logo.icon_id if logo is not None else 0).wizard = False
        row.operator(setup.OPENCLARE_OT_setup.bl_idname, text="Start Wizard", icon="PRESET").wizard = True
        setup.wrapped(column, "Enable Remesh Project: the Default settings at once, or a few questions that set the "
                      "remesh up for this object. Its own mesh is never changed.", width=36, dim=True)

    def draw_result(self, context, owner):
        layout = self.layout
        source = source_of(owner)
        row = layout.row(align=True)
        row.label(text=f"Remeshed from {source.name}", icon="MESH_DATA")
        row.operator(OPENCLARE_OT_select_original.bl_idname, text="", icon="RESTRICT_SELECT_OFF")
        told = owner.get(REPORT)
        if told:
            box = layout.box().column(align=True)
            for line, icon in report_lines(told):
                box.label(text=line, icon=icon)
        draw_remesh(layout, OPENCLARE_OT_remesh_again.bl_idname, "FILE_REFRESH")


def draw_models(layout, owner):
    """Source | Draft | Refined side by side, the one shown pressed; those
    the object does not hold greyed out."""
    row = layout.row(align=True)
    current = shown.choice(owner)
    for name, icon in (("Source", "MESH_DATA"), ("Draft", "SHADING_WIRE"), ("Refined", "MOD_REMESH")):
        button = row.row(align=True)
        button.enabled = name == "Source" or shown.holder(owner, name) is not None
        button.operator(OPENCLARE_OT_show_model.bl_idname, text=name, icon=icon,
                        depress=current == name).model = name


class OPENCLARE_PT_shape_presets(PresetPanel, bpy.types.Panel):
    """The presets of the shape, in the header of the panel"""

    bl_label = "Shape Presets"
    preset_subdir = SHAPE_PRESETS
    preset_operator = "script.execute_preset"
    preset_add_operator = OPENCLARE_OT_shape_preset_add.bl_idname


class SourcePanel(StackPanel):
    """A block of the panel of an object to remesh, in the order of
    `bl_order`: what is read on the object, what the engine does, what comes
    out, and the button."""

    bl_parent_id = "OPENCLARE_PT_panel"

    @classmethod
    def poll(cls, context):
        owner = object_to_remesh(context)
        return is_source(context) and is_enabled(owner) and not setup.asking(owner)

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        owner = object_to_remesh(context)
        self.draw_settings(context, layout, owner, owner.openclare)


def draw_overlay(layout, owner, settings):
    """The Mesh Overlay whose curves the remesh follows, chosen among those of
    the mesh by its name; what is wrong with it said under it. Nothing for a
    mesh with no overlay: the first curve drawn makes one, followed."""
    listed = curves.overlays_of(owner)
    if listed is None:
        return
    layout.prop_search(settings, "overlay", *listed, icon="OUTLINER_DATA_GP_LAYER")
    if not settings.overlay:
        layout.label(text="No curve followed: choose a Mesh Overlay", icon="INFO")
    elif settings.overlay not in getattr(*listed):
        layout.label(text=f"The mesh has no Mesh Overlay named {settings.overlay}", icon="ERROR")


class OPENCLARE_PT_input(SourcePanel, bpy.types.Panel):
    """What is read on the object: the curves drawn on it, its hard edges,
    the density painted on it and the poles kept"""

    bl_label = "Input"
    bl_idname = "OPENCLARE_PT_input"
    bl_order = 0

    def draw_settings(self, context, layout, owner, settings):
        draw_overlay(layout, owner, settings)
        decimate = decimating(settings)
        # Decimate follows no hard edge.
        followed = layout.column()
        followed.active = not decimate
        column = followed.column(heading="Hard Edges")
        row = column.row(align=True)
        row.prop(settings, "use_hard_edges", text="")
        angle = row.row(align=True)
        angle.active = settings.use_hard_edges
        angle.prop(settings, "hard_edge_angle", text="")
        # The preview of what the setting does, in the 3D viewport, and
        # where it is: a ring that turns while it is being computed, a tick
        # once what is drawn is for the settings as they are, and in words
        # below.
        wm = context.window_manager
        shown = wm.openclare_show_hard_edges
        row.prop(wm, "openclare_show_hard_edges", text="", icon="HIDE_OFF" if shown else "HIDE_ON")
        if shown and preview.is_about(owner):
            status = preview.state.status
            if status in preview.BUSY:
                # As wide as an icon, not a share of the row.
                ring = row.row()
                ring.ui_units_x = 1.0
                ring.progress(factor=preview.ring_factor(), type="RING", text="")
            elif status == preview.CURRENT:
                row.label(text="", icon="CHECKMARK")
            elif status == preview.FAILED:
                row.label(text="", icon="ERROR")
            said = preview.status_text()
            if said:
                column.label(text=said)
        followed.prop(settings, "use_marked_sharp")
        if experimental.shown():
            followed.prop(settings, "use_marked_seams", icon=experimental.ICON)
        column = layout.column(align=True)
        column.prop_search(settings, "density_group", owner, "vertex_groups", icon="GROUP_VERTEX")
        factor = column.row()
        factor.enabled = bool(settings.density_group)
        factor.active = not decimate
        factor.prop(settings, "density_factor")
        if experimental.shown():
            column.operator(OPENCLARE_OT_density_from_shape.bl_idname, icon=experimental.ICON)


class OPENCLARE_PT_engine(SourcePanel, bpy.types.Panel):
    """What the engine does: where the quads are smaller, how they go round
    thin parts and follow the shape"""

    bl_label = "Remesh"
    bl_idname = "OPENCLARE_PT_engine"
    bl_order = 1

    def draw_settings(self, context, layout, owner, settings):
        layout.prop(settings, "symmetry", expand=True)
        drawn = curves.mirror_of(owner)
        if drawn != symmetry_axis(owner) and (curves.items(owner) or drawn is not None):
            said = "none" if drawn is None else "XYZ"[drawn]
            layout.label(text=f"The curves drawn are mirrored across {said}", icon="ERROR")
        # Decimate reads none of the shape.
        shaped = layout.column()
        shaped.active = not decimating(settings)
        # Sizes asked for, the quads per turn say how the size follows the
        # shape; they are with the sizes.
        adaptive = shaped.column()
        adaptive.active = experimental.effective(settings).target != "SIZE"
        adaptive.prop(settings, "adaptive_size", slider=True)
        if not experimental.shown():
            return
        shaped.prop(settings, "quads_around", icon=experimental.ICON)
        # What only the quads have: the triangles follow no direction.
        quads_only = shaped.column()
        quads_only.active = settings.output != "TRIANGLES"
        quads_only.prop(settings, "follow_curvature", icon=experimental.ICON)
        quads_only.prop(settings, "fewer_irregular", icon=experimental.ICON)
        quads_only.prop(settings, "volume_fit", slider=True, icon=experimental.ICON)


def draw_sizes(layout, settings):
    """The largest quad asked for, with its eyedropper; the smallest as a
    length and as a share of it, the two tied; and how many quads a turn of
    the shape gets."""
    sizes = layout.column(align=True)
    picker.draw_button(sizes, settings)
    smallest = sizes.row(align=True)
    smallest.prop(settings, "smallest_quad")
    smallest.prop(settings, "smallest_share", text="")
    layout.prop(settings, "quads_per_turn")


class OPENCLARE_PT_output(SourcePanel, bpy.types.Panel):
    """What comes out: quads or triangles, how many, what they carry, how
    they are shaded"""

    bl_label = "Output"
    bl_idname = "OPENCLARE_PT_output"
    bl_order = 2

    def draw_settings(self, context, layout, owner, settings):
        shown = experimental.shown()
        if shown:
            layout.prop(settings, "output", expand=True)
        else:
            # Not split: a prop_enum under the property split draws its name in
            # the label column and leaves the button empty.
            outputs = layout.row(align=True)
            outputs.use_property_split = False
            outputs.prop_enum(settings, "output", "QUADS")
            outputs.prop_enum(settings, "output", "TRIANGLES")
        decimate = decimating(settings)
        if settings.output == "TRIANGLES":
            if shown:
                layout.prop(settings, "triangles_for", expand=True)
            if decimate:
                # The best there is for it is Blender's own: it is used.
                layout.label(text="By Blender's Decimate (Collapse): closest to the shape", icon="MOD_DECIM")
        target = layout.row()
        target.active = not decimate
        target.prop(settings, "target", expand=True)
        if settings.target == "SIZE" and not decimate:
            draw_sizes(layout, settings)
        else:
            # The number and its share of the faces of the object, tied.
            count = layout.row(align=True)
            count.prop(settings, "quads", text="Triangles" if settings.output == "TRIANGLES" else "Quads")
            count.prop(settings, "quads_ratio", text="")
        # What Decimate does not follow.
        followed = layout.column()
        followed.active = not decimate
        carried = followed.column(heading="Carry", align=True)
        carried.prop(settings, "export_materials")
        carried.prop(settings, "export_sharp_edges", text="Sharp")
        followed.prop(settings, "shading", expand=True)


class OPENCLARE_PT_go(SourcePanel, bpy.types.Panel):
    """The button, under all the settings"""

    bl_label = "Remesh to Quads"
    bl_idname = "OPENCLARE_PT_go"
    bl_options = {"HIDE_HEADER"}
    bl_order = 3

    def draw(self, context):
        owner = object_to_remesh(context)
        if owner is not None:
            # Which model of the remesh the object shows.
            draw_models(self.layout, owner)
        told = owner.get(REPORT) if owner is not None and models_of(owner) else None
        if told:
            # How the models shown in the Modifiers panel were made.
            box = self.layout.box().column(align=True)
            for line, icon in report_lines(told):
                box.label(text=line, icon=icon)
        draw_remesh(self.layout, OPENCLARE_OT_remesh.bl_idname, "MOD_REMESH", owner and owner.openclare)


class OPENCLARE_PT_poles(StackPanel, bpy.types.Panel):
    """The poles of the retopo project, on a result: those of the last
    result, drawn on it, and those touched by hand with the Poles tool,
    which the next remesh keeps"""

    bl_label = "Poles"
    bl_idname = "OPENCLARE_PT_poles"
    bl_parent_id = "OPENCLARE_PT_panel"
    bl_options = {"DEFAULT_CLOSED"}

    @classmethod
    def poll(cls, context):
        return poles_owner(object_to_remesh(context)) is not None and experimental.shown()

    def draw_header(self, context):
        self.layout.label(text="", icon=experimental.ICON)

    def draw(self, context):
        layout = self.layout
        project = poles_owner(object_to_remesh(context)).data.openclare_poles
        if not project.items:
            layout.label(text="A result of triangles has no poles", icon="INFO")
            return
        layout.label(text=poles.summary(project))
        layout.prop(project, "show")
        layout.label(text="The Poles tool moves, adds, pins and removes them", icon="INFO")
        row = layout.row(align=True)
        row.operator(poles.OPENCLARE_OT_poles_free.bl_idname)
        row.operator(poles.OPENCLARE_OT_poles_clear.bl_idname)


CLASSES = (
    OPENCLARE_PT_shape_presets,
    OPENCLARE_PT_panel,
    OPENCLARE_PT_input,
    OPENCLARE_PT_engine,
    OPENCLARE_PT_output,
    OPENCLARE_PT_go,
    OPENCLARE_PT_poles,
)
