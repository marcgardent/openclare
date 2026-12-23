"""Where the panel of openclare is in the Properties editor: with the
modifiers of the object, or with its mesh (Object Data), as the preferences
of the add-on choose.

Blender reads the tab of a panel when its class is registered: another tab
is the same classes registered again. A panel unregistered lets go of those
hung under it (`bl_parent_id`), so all of them are registered again with it,
those another add-on hung there too (the PRO edition)."""

import bpy

from . import experimental

MODIFIERS, DATA = "MODIFIERS", "DATA"
# The tab of the Properties editor for each choice, as `bl_context` names it.
CONTEXTS = {MODIFIERS: "modifier", DATA: "data"}
PANEL = "OPENCLARE_PT_panel"


class PlacedPanel:
    """A panel in the tab chosen. With the modifiers, Blender draws it
    between Add Modifier and the stack."""

    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = CONTEXTS[MODIFIERS]


def chosen():
    """The place the preferences choose: with the modifiers where they
    cannot be read (the add-on registered by a script)."""
    addon = bpy.context.preferences.addons.get(experimental.ADDON)
    if addon is None or addon.preferences is None:
        return MODIFIERS
    return addon.preferences.panel_place


def with_modifiers():
    """Whether the panel is with the modifiers now."""
    return PlacedPanel.bl_context == CONTEXTS[MODIFIERS]


def registered(base=bpy.types.Panel):
    """The panels registered, in the order they were defined."""
    for cls in base.__subclasses__():
        if cls.is_registered:
            yield cls
        yield from registered(cls)


def hung_under(name, panels):
    """Those of `panels` under the panel `name`, each before its own."""
    found = []
    for cls in panels:
        if getattr(cls, "bl_parent_id", "") == name:
            found += [cls, *hung_under(getattr(cls, "bl_idname", cls.__name__), panels)]
    return found


def apply():
    """The panels in the tab chosen; nothing to do when they are there."""
    context = CONTEXTS[chosen()]
    if PlacedPanel.bl_context == context:
        return
    panels = list(registered())
    moved = [cls for cls in panels if issubclass(cls, PlacedPanel) and not getattr(cls, "bl_parent_id", "")]
    moved += hung_under(PANEL, panels)
    for cls in reversed(moved):
        bpy.utils.unregister_class(cls)
    PlacedPanel.bl_context = context
    for cls in moved:
        bpy.utils.register_class(cls)


def reset():
    """The add-on registered next starts with the modifiers."""
    PlacedPanel.bl_context = CONTEXTS[MODIFIERS]
