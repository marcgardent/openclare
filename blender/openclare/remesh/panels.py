"""The panel of openclare, in the Properties editor with the modifiers of the
object or with its mesh, or in the sidebar of the 3D viewport, as the
preferences choose (`place`). With the modifiers, an object openclare is not
used on (`in_use`) shows nothing of it: an entry of the menu Add Modifier
starts it. For an object to remesh, the Mesh Overlays whose curves it
follows, its settings in blocks and the button; for a result, how it was
made; the poles of the project. The remesh is not destructive: the object
keeps its own mesh, and the modifier "openclare Show" of its stack, which a
remesh puts there, shows the model chosen (`shown`)."""

import bpy
from bl_ui.utils import PresetPanel

from ..base import errors, old_data
from ..base.icons import ICONS, draw_logo
from ..base.objects import object_to_remesh
from . import computed, convert, curves, experimental, extend, forms, forms_sculpt, job, live_patches, picker, place, poles, removal, setup, shown
from .density import OPENCLARE_OT_density_from_shape
from .operators import OPENCLARE_OT_follow_overlay, OPENCLARE_OT_make_forms, OPENCLARE_OT_remesh, OPENCLARE_OT_remesh_again, OPENCLARE_OT_select_original, OPENCLARE_OT_shape_preset_add, OPENCLARE_OT_show_model, OPENCLARE_OT_stop, OPENCLARE_OT_stop_forms
from .place import PANEL, PlacedPanel
from .report import REPORT, report_lines
from .results import is_enabled, is_source, models_of, poles_owner, source_of
from .settings import SHAPE_PRESETS, decimating, draft_first, of_ngons, symmetry_axis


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
    if settings is not None and forms_sculpt.copy_of(settings.id_data) is not None:
        # Nothing is remeshed while its Forms are sculpted: Done first.
        row.enabled = False
        row.label(text="Sculpting the Forms", icon="SCULPTMODE_HLT")
        return
    if settings is not None and forms.has_forms(settings.id_data):
        draw_forms_button(row, settings.id_data)
    if settings is not None and draft_first(settings):
        row.operator(operator, text="Draft", icon="SHADING_WIRE").draft = True
    row.operator(operator, icon=icon)
    if settings is not None and experimental.shown(experimental.ALPHA):
        draw_live_patches(layout)


def draw_forms_button(row, owner, text="Forms"):
    """Forms, before Draft and under the Detail Size (`text`): makes them, or
    shows them once made; while they are made, Stop Forms. Greyed out without
    a Detail Size, and with the Forms turned off."""
    if forms.making(owner):
        row.operator(OPENCLARE_OT_stop_forms.bl_idname, icon="CANCEL",
                     text="Stopping…" if forms.stopping(owner) else "Stop Forms")
        return
    row.operator(OPENCLARE_OT_make_forms.bl_idname, text=text, icon="MOD_SMOOTH")


def draw_live_patches(layout):
    """The toggle of Live Patches, what it says, and the button that makes
    a mesh of the patches."""
    row = layout.row(align=True)
    icon = experimental.mark(row, experimental.ALPHA)
    row.prop(bpy.context.window_manager, "openclare_live_patches", text="Live Patches", icon=icon, toggle=True)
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


def in_use(owner):
    """openclare is used on `owner`: set up or being set up for a remesh, a
    result, or the copy its Forms are sculpted on."""
    return (is_enabled(owner) or setup.asking(owner) or source_of(owner) is not None
            or forms_sculpt.source_of(owner) is not None)


def draw_start(layout):
    """The buttons that set an object up for a remesh. Their tooltips say the
    rest."""
    buttons = layout.row(align=True)
    buttons.operator(setup.OPENCLARE_OT_setup.bl_idname, text="Start Default").wizard = False
    buttons.operator(setup.OPENCLARE_OT_setup.bl_idname, text="", icon="PRESET").wizard = True


def modifiable(context):
    """The object shown if the panels of openclare can be added to it: a mesh
    that is neither a result nor the copy its Forms are sculpted on."""
    owner = object_to_remesh(context)
    if owner is None or source_of(owner) is not None or forms_sculpt.source_of(owner) is not None:
        return None
    return owner


def addable(owner):
    """The entries that add to `owner` a panel it does not have, from the top
    down: (operator, name, icon, what it is given)."""
    entries = []
    if not forms.has_forms(owner):
        entries.append((removal.OPENCLARE_OT_add_forms.bl_idname, "Forms", {"icon": "MOD_SMOOTH"}, {}))
    if not computed.has(owner):
        entries.append((computed.OPENCLARE_OT_add_computed.bl_idname, "Computed Mesh Overlay",
                        {"icon": "MOD_EDGESPLIT"}, {}))
    if not in_use(owner):
        logo = ICONS.get("openclare")
        entries.append((setup.OPENCLARE_OT_setup.bl_idname, "openclare",
                        {"icon_value": logo.icon_id if logo is not None else 0}, {"wizard": False}))
        entries.append((setup.OPENCLARE_OT_setup.bl_idname, "Setup Wizard", {"icon": "PRESET"}, {"wizard": True}))
    return entries


def draw_entries(layout, owner):
    for operator, text, icon, given in addable(owner):
        button = layout.operator(operator, text=text, **icon)
        for name, value in given.items():
            setattr(button, name, value)


def draw_menu_entry(menu, context):
    """In the menu Add Modifier, while the panels are with the modifiers:
    those of openclare the object does not have. No type of modifier can be
    added to Blender from Python: the entries are buttons."""
    owner = modifiable(context)
    if owner is None or not place.with_modifiers() or not addable(owner):
        return
    menu.layout.separator()
    draw_entries(menu.layout, owner)


class OPENCLARE_MT_add(bpy.types.Menu):
    """The panels of openclare the object does not have"""

    bl_label = "Add openclare Modifier"
    bl_idname = "OPENCLARE_MT_add"

    def draw(self, context):
        owner = modifiable(context)
        if owner is not None:
            draw_entries(self.layout, owner)


class OPENCLARE_PT_add(PlacedPanel, bpy.types.Panel):
    """Out of the tab of the modifiers, where Add Modifier has no entry of
    openclare: the button that adds its panels. Also the line that says an
    object has data of openclare 0.x, while the panel openclare is not
    there to say it"""

    bl_label = "Add openclare Modifier"
    bl_idname = "OPENCLARE_PT_add"
    bl_options = {"HIDE_HEADER"}

    @classmethod
    def poll(cls, context):
        if not place.with_modifiers() and modifiable(context) is not None:
            return True
        owner = object_to_remesh(context)
        return old_data.of_object(owner) and not OPENCLARE_PT_panel.poll(context)

    def draw(self, context):
        if not OPENCLARE_PT_panel.poll(context):
            old_data.draw(self.layout, object_to_remesh(context))
        if place.with_modifiers() or modifiable(context) is None:
            return
        row = self.layout.row()
        row.enabled = bool(addable(modifiable(context)))
        row.menu(OPENCLARE_MT_add.bl_idname, icon="ADD")


class OPENCLARE_PT_forms(PlacedPanel, bpy.types.Panel):
    """The source with the details smaller than the Detail Size smoothed out,
    for what is below to read"""

    bl_label = "Forms"
    bl_idname = "OPENCLARE_PT_forms"

    @classmethod
    def poll(cls, context):
        owner = modifiable(context)
        return owner is not None and forms.has_forms(owner)

    def draw_header(self, context):
        owner = object_to_remesh(context)
        row = self.layout.row()
        # Not turned off under the hand that sculpts them.
        row.enabled = forms_sculpt.copy_of(owner) is None
        row.prop(owner.oc1_settings, "forms_on", text="")
        draw_logo(self.layout)

    def draw_header_preset(self, context):
        self.layout.operator(removal.OPENCLARE_OT_remove_forms.bl_idname, text="", icon="X", emboss=False)

    def draw(self, context):
        owner = object_to_remesh(context)
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        # Turned off, greyed out as a modifier turned off.
        layout.active = owner.oc1_settings.forms_on
        draw_forms(layout, owner, owner.oc1_settings)


def draw_computed_source(layout, owner, source, count):
    """The foldable block of a source of the computed overlay: its checkbox,
    its name and how many curves it gave (`count`, None before they are
    computed), then its settings. Returns the layout of these, None while it
    is folded."""
    settings = computed.of(owner)
    name = {computed.MARKED: "marked", computed.DEGREES: "degrees", computed.MATERIALS: "materials"}[source]
    header, body = layout.panel(f"OPENCLARE_computed_{name}")
    header.use_property_split = False
    header.prop(settings, name, text=computed.NAMES[source])
    if count is not None:
        row = header.row()
        row.alignment = "RIGHT"
        row.label(text=f"{count}")
    if body is None:
        return None
    # Unticked, greyed out as a modifier turned off.
    body.active = getattr(settings, name)
    return body.column()


def draw_computed(layout, owner):
    """The three sources, then where the curves are, and the two buttons."""
    settings = computed.of(owner)
    counts = computed.counts(owner) if computed.computed(owner) else {}
    column = draw_computed_source(layout, owner, computed.MARKED, counts.get(computed.MARKED))
    if column is not None:
        row = column.row(align=True, heading="Edges")
        row.prop(settings, "sharp", toggle=True)
        row.prop(settings, "seam", toggle=True)
        column.row().prop(settings, "marked_follow", expand=True)
    column = draw_computed_source(layout, owner, computed.DEGREES, counts.get(computed.DEGREES))
    if column is not None:
        column.prop(settings, "angle")
        # Split by hand, as the properties around are: a prop_enum under the
        # property split draws its name in the label column.
        split = column.split(factor=0.4)
        split.use_property_split = False
        name = split.row()
        name.alignment = "RIGHT"
        name.label(text="Measured On")
        row = split.row(align=True)
        row.prop_enum(settings, "measured_now", computed.SOURCE)
        smooth = row.row(align=True)
        smooth.enabled = forms.detail_of(owner) > 0.0
        smooth.prop_enum(settings, "measured_now", computed.FORMS)
        column.row().prop(settings, "degrees_follow", expand=True)
    column = draw_computed_source(layout, owner, computed.MATERIALS, counts.get(computed.MATERIALS))
    if column is not None:
        column.row().prop(settings, "materials_follow", expand=True)
    text, icon = computed.status_of(owner)
    layout.label(text=text, icon=icon)
    row = layout.row(align=True)
    row.scale_y = 1.5
    if computed.computing(owner):
        row.operator(computed.OPENCLARE_OT_stop_computing.bl_idname, icon="CANCEL")
    else:
        row.operator(computed.OPENCLARE_OT_compute.bl_idname, icon="FILE_REFRESH")
    row.operator(computed.OPENCLARE_OT_apply_computed.bl_idname, icon="CHECKMARK")


class OPENCLARE_PT_computed(PlacedPanel, bpy.types.Panel):
    """The curves computed from the edges of the object, until they are
    applied"""

    bl_label = "Computed Mesh Overlay"
    bl_idname = "OPENCLARE_PT_computed"

    @classmethod
    def poll(cls, context):
        return computed.has(modifiable(context))

    def draw_header(self, context):
        draw_logo(self.layout)

    def draw_header_preset(self, context):
        self.layout.operator(computed.OPENCLARE_OT_remove_computed.bl_idname, text="", icon="X", emboss=False)

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        draw_computed(layout, object_to_remesh(context))


class OPENCLARE_PT_panel(PlacedPanel, bpy.types.Panel):
    """For an object to remesh: how; for a result: what it was made from
    and how it went"""

    bl_label = "openclare"
    bl_idname = PANEL

    @classmethod
    def poll(cls, context):
        # Only on an object openclare is used on: the menu Add Modifier starts
        # it (`draw_menu_entry`), or out of the modifiers the button above
        # (`OPENCLARE_PT_add`). An extension (the PRO edition) hangs panels of
        # its own under this one, for any mesh.
        owner = object_to_remesh(context)
        return owner is not None and (in_use(owner) or bool(extend.EXTENSIONS))

    def draw_header(self, context):
        draw_logo(self.layout)

    def draw_header_preset(self, context):
        # The presets set settings of each block below: they are the panel's.
        if is_source(context) and is_enabled(object_to_remesh(context)):
            OPENCLARE_PT_shape_presets.draw_panel_header(self.layout)
        if removal.removable(object_to_remesh(context)):
            # Last, as on the panel of a modifier.
            self.layout.operator(removal.OPENCLARE_OT_remove.bl_idname, text="", icon="X", emboss=False)

    def draw(self, context):
        if errors.FAULTS:
            errors.draw_faults(self.layout.box(), every=False)
        # For an object to remesh, the blocks below say it all.
        owner = object_to_remesh(context)
        old_data.draw(self.layout, owner)
        if forms_sculpt.source_of(owner) is not None:
            forms_sculpt.draw_copy(self.layout, owner)
        elif source_of(owner) is not None:
            self.draw_result(context, owner)
        elif setup.asking(owner):
            setup.draw_wizard(self.layout, context)
        elif not is_enabled(owner):
            draw_start(self.layout)
        elif is_source(context):
            # The questions again, to set the object up anew.
            self.layout.operator(setup.OPENCLARE_OT_setup.bl_idname, text="Setup Wizard", icon="PRESET").wizard = True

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
    """Source | Forms | Draft | Refined side by side, the one shown pressed;
    those the object does not hold greyed out. Forms only with a Detail
    Size."""
    row = layout.row(align=True)
    current = shown.choice(owner)
    models = [("Source", "MESH_DATA"), ("Draft", "SHADING_WIRE"), ("Refined", "MOD_REMESH")]
    if shown.holder(owner, "Forms") is not None or forms.detail_of(owner) > 0.0:
        models.insert(1, ("Forms", "MOD_SMOOTH"))
    if forms.sculpted(owner):
        # Sculpted, the Forms say so.
        models = [(name, "SCULPTMODE_HLT" if name == "Forms" else icon) for name, icon in models]
    for name, icon in models:
        button = row.row(align=True)
        # The Forms turned off are kept, and not offered.
        off = name == "Forms" and not owner.oc1_settings.forms_on
        button.enabled = name == "Source" or shown.holder(owner, name) is not None and not off
        button.operator(OPENCLARE_OT_show_model.bl_idname, text=name, icon=icon,
                        depress=current == name).model = name


class OPENCLARE_PT_shape_presets(PresetPanel, bpy.types.Panel):
    """The presets of the shape, in the header of the panel"""

    bl_label = "Shape Presets"
    preset_subdir = SHAPE_PRESETS
    preset_operator = "script.execute_preset"
    preset_add_operator = OPENCLARE_OT_shape_preset_add.bl_idname


class SourcePanel(PlacedPanel):
    """A block of the panel of an object to remesh, in the order of
    `bl_order`: what is read on the object, what the engine does, what comes
    out, and the button."""

    bl_parent_id = PANEL

    @classmethod
    def poll(cls, context):
        owner = object_to_remesh(context)
        return is_source(context) and is_enabled(owner) and not setup.asking(owner)

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        owner = object_to_remesh(context)
        self.draw_settings(context, layout, owner, owner.oc1_settings)


class OPENCLARE_UL_followed_overlays(bpy.types.UIList):
    """The Mesh Overlays of the mesh: a checkbox, ticked when the remesh
    follows its curves, the name and the number of curves. Renaming, adding
    and removing are done in the Mesh Overlays panel."""

    def draw_item(self, context, layout, data, overlay, icon, active_data, active_property, index=0, flt_flag=0):
        on = overlay.name in curves.followed(object_to_remesh(context))
        row = layout.row(align=True)
        button = row.operator(OPENCLARE_OT_follow_overlay.bl_idname, text="",
                              icon="CHECKBOX_HLT" if on else "CHECKBOX_DEHLT", emboss=False)
        button.overlay, button.follow = overlay.name, not on
        row.label(text=overlay.name, translate=False)
        count = row.row()
        count.alignment = "RIGHT"
        count.label(text=f"{len(overlay.items)}")


def draw_computed_row(layout, owner):
    """The computed overlay, above the Mesh Overlays and as a row of their
    list: whether the remesh follows it, and its number of curves."""
    settings = computed.of(owner)
    row = layout.box().row(align=True)
    row.use_property_split = False
    row.prop(settings, "followed", text="", icon="CHECKBOX_HLT" if settings.followed else "CHECKBOX_DEHLT",
             emboss=False)
    row.label(text=computed.NAME)
    count = row.row()
    count.alignment = "RIGHT"
    count.label(text=f"{len(settings.curves)}")


def draw_overlays(layout, owner):
    """The computed overlay of the object, then the list of the Mesh Overlays of the mesh, the one the tools draw in
    highlighted: those whose curves the remesh follows ticked, one after the
    other. Unticked, an overlay is kept and no longer followed. Nothing for a
    mesh with no overlay: the first curve drawn makes one, followed."""
    listed = curves.overlays_of(owner)
    if listed is None and not computed.has(owner):
        return
    column = layout.column(align=True)
    column.label(text="Curves")
    if computed.has(owner):
        draw_computed_row(column, owner)
    if listed is not None:
        overlays, items = listed
        column.template_list(
            "OPENCLARE_UL_followed_overlays", "", overlays, items, overlays, "active",
            rows=min(len(getattr(overlays, items)), 6), maxrows=6,
        )
    if not curves.followed(owner) and not computed.followed(owner):
        column.label(text="No curve followed: tick a Mesh Overlay", icon="INFO")


def draw_hard_search(layout, owner):
    """The hard edges Enable seeks on a thread of their own: while it does,
    and what it came to."""
    if convert.searching(owner):
        layout.box().label(text=f"Finding the hard edges of {owner.name}…", icon="TIME")
    elif setup.FOUND.get(owner.session_uid):
        layout.label(text=setup.FOUND[owner.session_uid], icon="INFO")


def draw_let_go(layout, owner, settings):
    """What the last remesh of `owner` let go of, said until the next one:
    the Strict curves it could not hold, when it made nothing, with what to
    do; or the Loose curves it made no edge along."""
    let_go, failed = curves.let_go(owner)
    if not let_go:
        return
    box = layout.box().column(align=True)
    named = ", ".join(curve.name for curve in let_go[:3]) + (f" and {len(let_go) - 3} more" if len(let_go) > 3 else "")
    if failed:
        box.label(text="Too many constraints for this quad size", icon="ERROR")
        box.label(text="Ask for more quads" if settings.target == "COUNT" else "Make the quads smaller")
        box.label(text=f"or simplify the curves let go: {named}")
        if any(isinstance(curve, computed.Curve) for curve in let_go):
            box.label(text="or set the computed ones to Loose")
    else:
        box.label(text=f"{len(let_go)} Loose curve{'s' if len(let_go) > 1 else ''} let go: {named}", icon="INFO")
    box.label(text="Openclare Inspect > Let Go shows them")


def draw_forms(layout, owner, settings):
    """The Detail Size with its eyedropper, then where its Forms are: being
    made and since when, made, out of date, with the buttons to see those
    held and to edit them."""
    column = layout.column(align=True)
    picker.draw_button(column, settings, "DETAIL")
    status = forms.status_of(owner)
    if status is None:
        return
    text, icon, ready = status
    box = column.box().column(align=True)
    box.label(text=text, icon=icon)
    if forms_sculpt.copy_of(owner) is not None:
        box.label(text="Sculpting the Forms", icon="SCULPTMODE_HLT")
        return
    if not ready:
        # Beside the size, the same button as before Draft.
        draw_forms_button(box, owner, "Make Forms")
    if shown.holder(owner, forms.MODEL) is not None:
        # Out of date too: they are still to be seen until made again.
        seen = shown.choice(owner) == forms.MODEL
        row = box.row(align=True)
        row.operator(OPENCLARE_OT_show_model.bl_idname, text="Show Forms", icon="MOD_SMOOTH",
                     depress=seen).model = forms.MODEL
        row.operator(OPENCLARE_OT_show_model.bl_idname, text="Show Source", icon="MESH_DATA",
                     depress=not seen).model = "Source"
    if ready:
        row = box.row(align=True)
        row.operator(forms_sculpt.OPENCLARE_OT_edit_forms.bl_idname, icon="SCULPTMODE_HLT")
        if forms.sculpted(owner):
            row.operator(forms_sculpt.OPENCLARE_OT_make_forms_again.bl_idname, icon="FILE_REFRESH")


class OPENCLARE_PT_input(SourcePanel, bpy.types.Panel):
    """What is read on the object: the curves of the Mesh Overlays followed
    and the density painted on it. Its edges, hard, marked sharp or as
    seams, are read only once made curves (`computed`)"""

    bl_label = "Input"
    bl_idname = "OPENCLARE_PT_input"
    bl_order = 0

    def draw_settings(self, context, layout, owner, settings):
        draw_overlays(layout, owner)
        decimate = decimating(settings)
        draw_hard_search(layout, owner)
        draw_let_go(layout, owner, settings)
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
        axis = symmetry_axis(owner)
        for name, drawn in curves.mirrors_of(owner):
            if drawn != axis:
                said = "none" if drawn is None else "XYZ"[drawn]
                layout.label(text=f"The curves of {name} are mirrored across {said}", icon="ERROR")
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
        # One button a value, those of a level hidden left out. Not split: a
        # prop_enum under the property split draws its name in the label
        # column and leaves the button empty.
        outputs = layout.row(align=True)
        outputs.use_property_split = False
        outputs.prop_enum(settings, "output", "QUADS")
        outputs.prop_enum(settings, "output", "TRIANGLES")
        for name, (level, _) in experimental.VALUES["output"].items():
            if experimental.shown(level):
                marked = outputs.row(align=True)
                marked.prop_enum(settings, "output", name, icon=experimental.mark(marked, level))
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
        if shown:
            carried.prop(settings, "export_materials", icon=experimental.ICON)
        carried.prop(settings, "export_sharp_edges", text="Sharp")
        followed.prop(settings, "shading", expand=True)
        # The angle shades By Angle, and cuts the N-gons along the edges
        # sharper than it.
        if settings.shading == "BY_ANGLE" or of_ngons(settings):
            followed.prop(settings, "hard_edge_angle")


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
        draw_remesh(self.layout, OPENCLARE_OT_remesh.bl_idname, "MOD_REMESH", owner and owner.oc1_settings)


class OPENCLARE_PT_poles(PlacedPanel, bpy.types.Panel):
    """The poles of the retopo project, on a result: those of the last
    result, drawn on it, and those touched by hand with the Poles tool,
    which the next remesh keeps"""

    bl_label = "Poles"
    bl_idname = "OPENCLARE_PT_poles"
    bl_parent_id = PANEL
    bl_options = {"DEFAULT_CLOSED"}

    @classmethod
    def poll(cls, context):
        return poles_owner(object_to_remesh(context)) is not None and experimental.shown()

    def draw_header(self, context):
        self.layout.label(text="", icon=experimental.ICON)

    def draw(self, context):
        layout = self.layout
        project = poles_owner(object_to_remesh(context)).data.oc1_poles
        if not project.items:
            layout.label(text="A result of triangles has no poles", icon="INFO")
            return
        layout.label(text=poles.summary(project))
        layout.label(text="The Poles tool moves, adds, pins and removes them", icon="INFO")
        row = layout.row(align=True)
        row.operator(poles.OPENCLARE_OT_poles_free.bl_idname)
        row.operator(poles.OPENCLARE_OT_poles_clear.bl_idname)


CLASSES = (
    OPENCLARE_UL_followed_overlays,
    OPENCLARE_PT_shape_presets,
    OPENCLARE_MT_add,
    OPENCLARE_PT_add,
    OPENCLARE_PT_forms,
    OPENCLARE_PT_computed,
    OPENCLARE_PT_panel,
    OPENCLARE_PT_input,
    OPENCLARE_PT_engine,
    OPENCLARE_PT_output,
    OPENCLARE_PT_go,
    OPENCLARE_PT_poles,
)


def register():
    bpy.types.OBJECT_MT_modifier_add.append(draw_menu_entry)


def unregister():
    bpy.types.OBJECT_MT_modifier_add.remove(draw_menu_entry)
