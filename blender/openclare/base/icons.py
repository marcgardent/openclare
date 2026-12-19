"""The logo of openclare, shown in the header of its panel."""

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



def free_icons():
    collection = ICONS.pop("collection", None)
    ICONS.clear()
    if collection is not None:
        bpy.utils.previews.remove(collection)
