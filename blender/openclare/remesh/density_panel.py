"""The panel Density (docs/DENSITY.md): which faces are made, how many or how
large, and where they are smaller. Below Forms, which it reads, and above
Computed Mesh Overlay, which reads it; it comes and goes with openclare.
What has no effect with the type and the mode chosen is not drawn."""

import bpy

from ..base.icons import draw_logo
from ..base.objects import object_to_remesh
from . import density, density_drawn, experimental, extend, forms, picker
from .place import PlacedPanel
from .settings import adapts, automatic, by_size, decimating, of_ngons, output_of, painted_by, type_of

# The menu of the type, section by section.
SECTIONS = [
    ("Quads", ("QUAD_POLYCOUNT", "QUAD_SIZE")),
    ("Triangles", ("TRIANGLE_POLYCOUNT", "TRIANGLE_SIZE", "DECIMATE")),
    ("N-gons", ("NGON_POLYCOUNT", "NGON_SIZE")),
]


def level_of(kind):
    """The level of the type `kind`: STABLE, BETA or ALPHA."""
    return experimental.VALUES["density_type"].get(kind, (experimental.STABLE,))[0]


def name_of(settings, kind):
    """The type `kind` as the menu names it."""
    return settings.bl_rna.properties["density_type"].enum_items[kind].name


class OPENCLARE_MT_density_type(bpy.types.Menu):
    """Which faces are made, by their number or by their size"""

    bl_label = "Type"
    bl_idname = "OPENCLARE_MT_density_type"

    def draw(self, context):
        settings = object_to_remesh(context).oc1_settings
        begun = False
        for section, kinds in SECTIONS:
            listed = [kind for kind in kinds if experimental.shown(level_of(kind))]
            if not listed:
                continue
            if begun:
                self.layout.separator()
            begun = True
            # The entries of a menu show no icon but which is chosen: the
            # level is marked beside the name of the section.
            heading, level = self.layout.row(), level_of(listed[0])
            if level == experimental.STABLE:
                heading.label(text=section)
            else:
                heading.label(text=section, icon=experimental.mark(heading, level))
            for kind in listed:
                self.layout.prop_enum(settings, "density_type", kind)


class OPENCLARE_MT_density_paint(bpy.types.Menu):
    """A new vertex group of the density read from the shape, or one of the object"""

    bl_label = "Vertex Group"
    bl_idname = "OPENCLARE_MT_density_paint"

    def draw(self, context):
        layout, owner = self.layout, object_to_remesh(context)
        layout.operator(density.OPENCLARE_OT_make_density_editable.bl_idname, text="New from the Shape", icon="ADD")
        if owner.vertex_groups:
            layout.separator()
        for group in owner.vertex_groups:
            layout.operator(density.OPENCLARE_OT_pick_density.bl_idname, text=group.name, translate=False,
                            icon="GROUP_VERTEX").group = group.name


def draw_asked(layout, settings):
    """How many faces, with the same as a share of those of the object, or
    how large, one size or the largest and the smallest."""
    if not by_size(settings):
        row = layout.row(align=True)
        row.prop(settings, "quads", text="Triangles" if output_of(settings) == "TRIANGLES" else "Quads")
        row.prop(settings, "quads_ratio", text="")
        return
    sizes = layout.column(align=True)
    if not adapts(settings):
        picker.draw_button(sizes, settings, text="Size")
        return
    picker.draw_button(sizes, settings, text="Largest")
    row = sizes.row(align=True)
    row.prop(settings, "smallest_quad", text="Smallest")
    row.prop(settings, "smallest_share", text="")


def draw_shown(layout, owner):
    """Show Density, and why nothing is drawn while it is on."""
    if not density_drawn.offered(owner):
        return
    row = layout.row()
    row.use_property_split = False
    row.prop(bpy.context.window_manager, "openclare_show_density", icon="HIDE_OFF", toggle=True)
    if not density_drawn.is_on():
        return
    if density_drawn.state.error is not None:
        layout.label(text=density_drawn.state.error, icon="ERROR")
    elif owner.mode == "EDIT":
        layout.label(text="Not drawn in Edit Mode", icon="INFO")


def draw_auto(layout, owner, settings):
    """The shape says where: what is read of it, and the way to paint it."""
    if not decimating(settings):
        layout.prop(settings, "quads_per_turn" if by_size(settings) else "adaptive_size",
                    **({} if by_size(settings) else {"slider": True}))
        layout.prop(settings, "quads_around")
    on_forms = forms.detail_of(owner) > 0.0 and not decimating(settings)
    if on_forms and forms.stale(owner):
        layout.label(text="Auto: the Forms are out of date", icon="ERROR")
    else:
        layout.label(text=f"Auto: read from the {'Forms' if on_forms else 'shape'}", icon="CHECKMARK")
    draw_shown(layout, owner)
    row = layout.row(align=True)
    row.scale_y = 1.5
    row.operator(density.OPENCLARE_OT_make_density_editable.bl_idname, icon="GREASEPENCIL")
    row.menu(OPENCLARE_MT_density_paint.bl_idname, text="", icon="DOWNARROW_HLT")


def draw_manual(layout, owner, settings):
    """A vertex group says where: which, how much, and the way back."""
    layout.prop_search(settings, "density_group", owner, "vertex_groups", icon="GROUP_VERTEX")
    if not decimating(settings):
        if not by_size(settings):
            layout.prop(settings, "density_factor")
        layout.prop(settings, "quads_around")
    painted = painted_by(settings)
    if not painted:
        layout.label(text="No vertex group: pick one", icon="ERROR")
    elif painted not in owner.vertex_groups:
        layout.label(text=f"No vertex group named {painted}: pick one", icon="ERROR", translate=False)
    else:
        layout.label(text="Manual: read from the paint", icon="BRUSH_DATA")
        if density.changed_since(owner):
            layout.label(text="The object changed since it was painted", icon="INFO")
    if not decimating(settings) and forms.stale(owner):
        layout.label(text="The Forms are out of date", icon="ERROR")
    draw_shown(layout, owner)
    row = layout.row(align=True)
    row.scale_y = 1.5
    row.operator(density.OPENCLARE_OT_paint_density.bl_idname, icon="WPAINT_HLT")
    row.operator(density.OPENCLARE_OT_density_auto.bl_idname, icon="LOOP_BACK")


def draw_density(layout, owner):
    settings = owner.oc1_settings
    draw_asked(layout, settings)
    for variant in extend.VARIANTS:
        variant.draw_number(layout, settings)
    if of_ngons(settings):
        layout.prop(settings, "hard_edge_angle")
    if extend.any_of("one_size", settings):
        return
    header, body = layout.panel("OPENCLARE_density_adaptive")
    header.use_property_split = False
    header.prop(settings, "adaptive")
    if body is None or not settings.adaptive:
        return
    column = body.column()
    if automatic(settings):
        draw_auto(column, owner, settings)
    else:
        draw_manual(column, owner, settings)


class OPENCLARE_PT_density(PlacedPanel, bpy.types.Panel):
    """Which faces are made, how many or how large, and where they are
    smaller"""

    bl_label = "Density"
    bl_idname = "OPENCLARE_PT_density"

    @classmethod
    def poll(cls, context):
        return density.has(object_to_remesh(context))

    def draw_header(self, context):
        draw_logo(self.layout)

    def draw_header_preset(self, context):
        settings = object_to_remesh(context).oc1_settings
        # A menu has no frame in a header: the arrow says it is one.
        # Nor does Blender leave room for the arrow: the width is given.
        row, name = self.layout.row(), name_of(settings, type_of(settings))
        row.ui_units_x = 2.0 + 0.32 * len(name)
        row.menu(OPENCLARE_MT_density_type.bl_idname, text=name, icon="DOWNARROW_HLT")

    def draw(self, context):
        self.layout.use_property_split = True
        self.layout.use_property_decorate = False
        draw_density(self.layout, object_to_remesh(context))


CLASSES = (OPENCLARE_MT_density_type, OPENCLARE_MT_density_paint, OPENCLARE_PT_density)
