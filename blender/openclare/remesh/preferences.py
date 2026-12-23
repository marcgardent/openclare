"""The preferences of the add-on: where its panel is (`place`), and the
experimental features shown (`experimental`)."""

import bpy

from . import experimental, place
from .experimental import ALPHA, BETA, ICON, STABLE


def moved(preferences, context):
    place.apply()


class OpenclarePreferences(bpy.types.AddonPreferences):
    bl_idname = experimental.ADDON

    panel_place: bpy.props.EnumProperty(
        name="Show openclare In",
        description="The tab of the Properties editor the panel of openclare is on",
        items=[
            (place.MODIFIERS, "Modifiers", "With the modifiers of the object: one line until the object uses openclare",
             "MODIFIER", 0),
            (place.DATA, "Object Data", "With the mesh of the object, beside its Mesh Overlays", "MESH_DATA", 1),
        ],
        default=place.MODIFIERS,
        update=moved,
    )
    features: bpy.props.EnumProperty(
        name="Experimental Features",
        description="The features shown: the stable ones, and the experimental ones up to a level",
        items=[
            (STABLE, "Stable", "The stable features only. The experimental ones are left out of the panels and the "
             "toolbar, and a remesh gives them their default values", "NONE", 0),
            (BETA, "Beta", "The stable features, and those that work on the common cases but lack tests, marked "
             "with a flask: Density from Shape, Quads Around Thin Parts, Follow Curvature, Fewer Irregular "
             "Vertices, Volume Fit, Materials, triangles for simulation, N-gons, the poles and their tool",
             ICON, 1),
            (ALPHA, "Alpha", "Besides, the prototypes, broken on many shapes in practice, marked with a flask in "
             "red: Live Patches, SubD Cage, Pull to Hard Edges", ICON, 2),
        ],
        default=STABLE,
        update=experimental.toggled,
    )

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.row().prop(self, "panel_place", expand=True)
        layout.row().prop(self, "features", expand=True)


def register():
    bpy.utils.register_class(OpenclarePreferences)


def unregister():
    bpy.utils.unregister_class(OpenclarePreferences)
