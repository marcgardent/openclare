"""The preferences of the add-on: where its panel is (`place`), the
experimental features shown (`experimental`), and the threads the engine
computes on."""

import os

import bpy

from ..base import engine
from . import experimental, place
from .experimental import ALPHA, BETA, ICON, STABLE


def moved(preferences, context):
    place.apply()


def threads_changed(preferences, context):
    engine.set_threads(preferences.threads)


class OpenclarePreferences(bpy.types.AddonPreferences):
    bl_idname = experimental.ADDON

    panel_place: bpy.props.EnumProperty(
        name="Show openclare In",
        description="Where the panel of openclare is",
        items=[
            (place.MODIFIERS, "Modifiers", "With the modifiers of the object. Nothing is shown there until openclare is "
             "added from the menu Add Modifier", "MODIFIER", 0),
            (place.DATA, "Object Data", "With the mesh of the object, beside its Mesh Overlays", "MESH_DATA", 1),
            (place.SIDEBAR, "3D View Sidebar", "In the sidebar of the 3D viewport (N), tab openclare", "VIEW3D", 2),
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
             "with a flask: Follow Curvature, Fewer Irregular Vertices, Volume Fit, Materials, N-gons, the poles and "
             "their tool",
             ICON, 1),
            (ALPHA, "Alpha", "Besides, the prototypes, broken on many shapes in practice, marked with a flask in "
             "red: Live Patches, SubD Cage, Pull to Hard Edges", ICON, 2),
        ],
        default=STABLE,
        update=experimental.toggled,
    )
    threads: bpy.props.IntProperty(
        name="Threads",
        description="Most threads openclare computes on, from the next computation on. 0: automatic, all the "
        "threads of the machine. Fewer leave the machine to other work; the meshes are the same",
        default=0,
        min=0,
        max=os.cpu_count() or 1,
        update=threads_changed,
    )

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.row().prop(self, "panel_place", expand=True)
        layout.row().prop(self, "features", expand=True)
        layout.prop(self, "threads")


def register():
    bpy.utils.register_class(OpenclarePreferences)
    # What was saved; none where the add-on is registered by a script.
    addon = bpy.context.preferences.addons.get(experimental.ADDON)
    saved = 0 if addon is None or addon.preferences is None else addon.preferences.threads
    engine.set_threads(saved)


def unregister():
    bpy.utils.unregister_class(OpenclarePreferences)
