"""The logo of openclare, shown in the header of its panel."""

import os

import bpy
import bpy.utils.previews


# The logo of openclare, shown in the header of its panel; loaded by register().
ICONS = {}
PIPELINE_STEPS = 5


def load_icons():
    collection = bpy.utils.previews.new()
    collection.load("openclare", os.path.join(os.path.dirname(os.path.dirname(__file__)), "icons", "openclare.png"), "IMAGE")
    # One picture of the pipeline for each step of the dialog that sets a
    # project up (see `remesh.setup`).
    for number in range(1, PIPELINE_STEPS + 1):
        name = f"pipeline_{number}"
        collection.load(name, os.path.join(os.path.dirname(os.path.dirname(__file__)), "icons", f"{name}.png"), "IMAGE")
    ICONS["collection"] = collection
    ICONS["openclare"] = collection["openclare"]
    for number in range(1, PIPELINE_STEPS + 1):
        ICONS[f"pipeline_{number}"] = collection[f"pipeline_{number}"]


def free_icons():
    collection = ICONS.pop("collection", None)
    ICONS.clear()
    if collection is not None:
        bpy.utils.previews.remove(collection)
