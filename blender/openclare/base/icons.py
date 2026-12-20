"""The logo of openclare, shown in the header of its panels."""

import os

import bpy
import bpy.utils.previews


# The logo of openclare, shown in the header of its panel; loaded by register().
ICONS = {}


def load_icons():
    collection = bpy.utils.previews.new()
    collection.load("openclare", os.path.join(os.path.dirname(os.path.dirname(__file__)), "icons", "openclare.png"), "IMAGE")
    ICONS["collection"] = collection
    ICONS["openclare"] = collection["openclare"]


def draw_logo(layout):
    """The logo, as an icon with no text: in the header of a panel."""
    logo = ICONS.get("openclare")
    if logo is None:
        layout.label(text="", icon="MOD_REMESH")
    else:
        layout.label(text="", icon_value=logo.icon_id)


def free_icons():
    collection = ICONS.pop("collection", None)
    ICONS.clear()
    if collection is not None:
        bpy.utils.previews.remove(collection)
