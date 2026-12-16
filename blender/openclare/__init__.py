"""openclare: automatic quad retopology, as a Blender add-on (Community
edition).

A panel in the Properties editor, on the tab of the mesh of an object
(Object Data), remeshes the object into quads with the settings it keeps.
The result is a new object, next to the original, which is left as it is;
shown, the same panel says what it was made from and how, and remeshes it
again. A toggle beside the angle of the hard edges shows in the 3D viewport
the edges the quads will follow, and those left out (see `preview`). Curves
drawn on the model, with the tools of the toolbar (see `draw`) or by hand,
give the result lines of edges, or of hard edges, along them. On a cage in
Edit Mode under a Catmull-Clark Subdivision Surface, the reflection check
lists and draws what will make a reflection pinch or wobble once it is
subdivided (see `reflection`).

The add-on is cut in two modules that know nothing of each other: the
curves drawn on a mesh (`mesh_overlay`) and the remesh (`remesh`), both on
`base`; `bridge` alone imports both and puts them together. A test reads
the imports to keep it so (blender/test_module_imports.py).
"""

import os
import sys

import bpy

from . import bridge
# What the PRO edition and the scripts call by these names, from before the
# add-on was cut in modules.
from .base import engine  # noqa: F401
from .remesh import extend  # noqa: F401

ADDON_FOLDER = os.path.dirname(os.path.abspath(__file__))


def package_of(registered):
    """The add-on that registered the class `registered`."""
    module = sys.modules.get(registered.__module__)
    return getattr(module, "__package__", None) or registered.__module__


def register():
    # Another openclare is enabled (the PRO edition, or this add-on from a
    # second repository): registering over it would leave both half made.
    there = getattr(bpy.types, "OPENCLARE_PT_panel", None)
    if there is not None:
        raise RuntimeError(f"openclare is already enabled ({package_of(there)}): disable it first")
    bridge.register(__name__, ADDON_FOLDER)


def unregister():
    bridge.unregister(ADDON_FOLDER)
