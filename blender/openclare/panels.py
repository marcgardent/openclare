"""The panel of openclare in the Properties editor, on the tab of the mesh
of the object: for an object to remesh, its settings in blocks and the
button; for a result, how it was made; the loops and the poles of the
project."""

import bpy
from bl_ui.utils import PresetPanel

from . import draw, errors, experimental, job, live_patches, loop_rows, loops, picker, poles, preview, shown
from .density import OPENCLARE_OT_density_from_shape
from .icons import ICONS
from .objects import is_source, models_of, object_to_remesh, poles_owner, source_of
from .operators import (
    OPENCLARE_OT_remesh,
    OPENCLARE_OT_remesh_again,
    OPENCLARE_OT_select_original,
    OPENCLARE_OT_shape_preset_add,
    OPENCLARE_OT_show_model,
    OPENCLARE_OT_stop,
)
from .report import REPORT, report_lines
from .settings import SHAPE_PRESETS, decimating, draft_first


class DataPanel:
    """Where the panels are: in the Properties editor, on the tab of the
    mesh of the object."""

    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "data"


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
    if settings is not None:
        draw_live_patches(layout)


def draw_live_patches(layout):
    """The toggle of Live Patches, what it says, and the button that makes
    a mesh of the patches."""
    row = layout.row(align=True)
    row.prop(bpy.context.window_manager, "openclare_live_patches", text="Live Patches", icon="REC", toggle=True)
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


class OPENCLARE_PT_panel(DataPanel, bpy.types.Panel):
    """For an object to remesh: how; for a result: what it was made from
    and how it went"""

    bl_label = "openclare"
    bl_idname = "OPENCLARE_PT_panel"
    # Before Animation and Custom Properties. Blender keeps the order a file
    # saved for the panels it knew, and puts the others after: dragged up
    # by its handle, the panel stays there.
    bl_order = -1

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
        if is_source(context):
            OPENCLARE_PT_shape_presets.draw_panel_header(self.layout)

    def draw(self, context):
        if errors.FAULTS:
            errors.draw_faults(self.layout.box(), every=False)
        # For an object to remesh, the blocks below say it all.
        owner = object_to_remesh(context)
        if source_of(owner) is not None:
            self.draw_result(context, owner)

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


class SourcePanel(DataPanel):
    """A block of the panel of an object to remesh, in the order of
    `bl_order`: what is read on the object, what the engine does, what comes
    out, and the button."""

    bl_parent_id = "OPENCLARE_PT_panel"

    @classmethod
    def poll(cls, context):
        return is_source(context)

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        owner = object_to_remesh(context)
        self.draw_settings(context, layout, owner, owner.openclare)


class OPENCLARE_PT_input(SourcePanel, bpy.types.Panel):
    """What is read on the object: its hard edges, the density painted on it,
    the curves drawn on it and the poles kept"""

    bl_label = "Input"
    bl_idname = "OPENCLARE_PT_input"
    bl_order = 0

    def draw_settings(self, context, layout, owner, settings):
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
            outputs = layout.row(align=True)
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


class OPENCLARE_PT_poles(DataPanel, bpy.types.Panel):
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


class OPENCLARE_UL_loops(bpy.types.UIList):
    """The loops of the project as the outliner lists collections: a
    checkbox that takes one out of the remesh, its name (double click to
    rename), its quads, and an eye that hides it in the viewport. The rest of
    the loop chosen is in the panel below (`OPENCLARE_PT_loop`)."""

    # The quads along each loop, in the order of the loops, as the panel last
    # had them (`loop_rows.quads_shown`): set before the list is drawn.
    rows = []

    def draw_item(self, context, layout, data, loop, icon, active_data, active_property, index=0, flt_flag=0):
        quads = self.rows[index] if index < len(self.rows) else None
        row = layout.row(align=True)
        row.prop(loop, "use", text="")
        name = row.row(align=True)
        name.active = loop.use
        name.prop(loop, "name", text="", emboss=False, icon="ERROR" if loop_rows.red(quads) else "CURVE_PATH")
        name.label(text=loop_rows.row_text(quads) if loop.use else "left out")
        if any(loop.mirror):
            name.label(text="", icon="MOD_MIRROR")
        row.prop(loop, "hide", text="", icon="HIDE_ON" if loop.hide else "HIDE_OFF", emboss=False)


class OPENCLARE_PT_loops(DataPanel, bpy.types.Panel):
    """The loops of the retopo project: lines on the object the result is to
    have edges along"""

    bl_label = "Loops"
    bl_idname = "OPENCLARE_PT_loops"
    bl_parent_id = "OPENCLARE_PT_input"
    bl_options = {"DEFAULT_CLOSED"}

    @classmethod
    def poll(cls, context):
        return is_source(context)

    def draw(self, context):
        layout = self.layout
        owner = object_to_remesh(context)
        project = owner.data.openclare_loops
        if not project.items:
            layout.label(text="Draw with the Draw Loop tool (T)", icon="INFO")
        else:
            layout.label(text=loops.summary(project))
            OPENCLARE_UL_loops.rows = loop_rows.quads_shown(owner) or []
            if loop_rows.QUADS["field"] is not None and loop_rows.QUADS["field_key"] == loop_rows.field_key(owner):
                layout.label(text=loop_rows.QUADS["field"].said())
            row = layout.row()
            row.template_list(
                "OPENCLARE_UL_loops", "", project, "items", project, "active", rows=min(max(len(project.items), 3), 10)
            )
            side = row.column(align=True)
            gone = side.row()
            gone.enabled = 0 <= project.active < len(project.items)
            gone.operator(draw.OPENCLARE_OT_loop_delete.bl_idname, text="", icon="X").index = project.active
            layout.prop(project, "show")
            layout.operator(loops.OPENCLARE_OT_loops_clear.bl_idname)
        # The curve objects of before the loops, which a remesh no longer
        # reads: made loops here.
        curves = loops.old_curves(owner)
        if curves:
            box = layout.box()
            box.label(text=f"{len(curves)} curves of an older openclare, no longer read", icon="OUTLINER_OB_CURVE")
            box.operator(loops.OPENCLARE_OT_curves_to_loops.bl_idname)


class OPENCLARE_PT_loop(DataPanel, bpy.types.Panel):
    """The loop chosen in the list of the loops: what the remesh is to do
    along it, and its mirrors"""

    bl_label = "Loop"
    bl_idname = "OPENCLARE_PT_loop"
    bl_parent_id = "OPENCLARE_PT_loops"

    @classmethod
    def poll(cls, context):
        owner = object_to_remesh(context)
        return owner is not None and loops.chosen(owner.data) is not None

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        loop = loops.chosen(object_to_remesh(context).data)
        layout.prop(loop, "name")
        layout.active = loop.use
        layout.prop(loop, "locked")
        column = layout.column(heading="Mark")
        column.prop(loop, "sharp", icon="EDGE_SHARP")
        column.prop(loop, "seam", icon="EDGE_SEAM")
        row = layout.row(heading="Mirror", align=True)
        for k, axis in enumerate("XYZ"):
            row.prop(loop, "mirror", index=k, text=axis, toggle=True)
        across = [axis for axis, on, crosses in zip("XYZ", loop.mirror, loops.crossed(loops.points_of(loop)))
                  if on and crosses]
        if across:
            layout.label(text=f"It crosses the {', '.join(across)} plane: it is its own mirror there", icon="INFO")


CLASSES = (
    OPENCLARE_PT_shape_presets,
    OPENCLARE_PT_panel,
    OPENCLARE_PT_input,
    OPENCLARE_PT_engine,
    OPENCLARE_PT_output,
    OPENCLARE_PT_go,
    OPENCLARE_UL_loops,
    OPENCLARE_PT_loops,
    OPENCLARE_PT_loop,
    OPENCLARE_PT_poles,
)
