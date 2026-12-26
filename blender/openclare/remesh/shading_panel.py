"""The panel Shading (docs/SHADING.md): how the faces of the result are
shaded. Below openclare, whose result it reads, and it comes and goes with
it. A change is seen at once: the modifier that shows the result shades it
(`shown.shade`)."""

import bpy

from ..base.icons import draw_logo
from ..base.objects import object_to_remesh
from . import density, shown
from .place import PlacedPanel


class OPENCLARE_MT_shading(bpy.types.Menu):
    """How the faces of the result are shaded"""

    bl_label = "Shading"
    bl_idname = "OPENCLARE_MT_shading"

    def draw(self, context):
        self.layout.props_enum(object_to_remesh(context).oc1_settings, "shading")


def shading_item(settings):
    """The shading chosen, as the menu names it and says what it does."""
    return settings.bl_rna.properties["shading"].enum_items[settings.shading]


def draw_shading(layout, owner):
    settings = owner.oc1_settings
    if settings.shading == "BY_ANGLE":
        layout.prop(settings, "shading_angle")
    else:
        layout.label(text=shading_item(settings).description, icon="INFO")
    seen = shown.choice(owner)
    if seen not in shown.SHADED:
        layout.label(text=f"{seen} shown: only a result is shaded", icon="INFO")


class OPENCLARE_PT_shading(PlacedPanel, bpy.types.Panel):
    """How the faces of the result are shaded"""

    bl_label = "Shading"
    bl_idname = "OPENCLARE_PT_shading"

    @classmethod
    def poll(cls, context):
        # Both come and go with openclare.
        return density.has(object_to_remesh(context))

    def draw_header(self, context):
        draw_logo(self.layout)

    def draw_header_preset(self, context):
        # As the menu of the panel Density.
        row, name = self.layout.row(), shading_item(object_to_remesh(context).oc1_settings).name
        row.ui_units_x = 2.0 + 0.32 * len(name)
        row.menu(OPENCLARE_MT_shading.bl_idname, text=name, icon="DOWNARROW_HLT")

    def draw(self, context):
        self.layout.use_property_split = True
        self.layout.use_property_decorate = False
        draw_shading(self.layout, object_to_remesh(context))


CLASSES = (OPENCLARE_MT_shading, OPENCLARE_PT_shading)
