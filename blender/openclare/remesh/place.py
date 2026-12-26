"""Where the panel of openclare is, as the preferences of the add-on choose:
with the modifiers of the object or with its mesh (Object Data), in the
Properties editor, or in the sidebar of the 3D viewport (N), tab openclare,
above Openclare Inspect.

Blender reads the place of a panel when its class is registered: another
place is the same classes registered again. A panel unregistered lets go of
those hung under it (`bl_parent_id`), and one is only hung under a panel of
its own editor: all of them are registered again with it, at its place,
those another add-on hung there too (the PRO edition)."""

import bpy

from . import experimental

MODIFIERS, DATA, SIDEBAR = "MODIFIERS", "DATA", "SIDEBAR"
PANEL = "OPENCLARE_PT_panel"
# The panels of openclare under no other, from the top down: the button that
# adds them, out of the modifiers, the panels Forms, Density and Computed Mesh
# Overlay, that of the remesh, and Shading: each reads what is above it.
TOP = ("OPENCLARE_PT_add", "OPENCLARE_PT_forms", "OPENCLARE_PT_density", "OPENCLARE_PT_computed", PANEL,
       "OPENCLARE_PT_shading")


def properties(tab):
    return {"bl_space_type": "PROPERTIES", "bl_region_type": "WINDOW", "bl_context": tab, "bl_category": ""}


# What a panel says of its place, for each choice.
PLACES = {
    MODIFIERS: properties("modifier"),
    DATA: properties("data"),
    SIDEBAR: {"bl_space_type": "VIEW_3D", "bl_region_type": "UI", "bl_context": "", "bl_category": "openclare"},
}
# Where the panels are now, and what the classes moved said of their place
# themselves, given back by `unregister`: {class: {name: value}}, UNSAID for
# what they left to their base class.
STATE = {"place": MODIFIERS}
OWN = {}
UNSAID = object()


class PlacedPanel:
    """A panel at the place chosen: with the modifiers until `apply` moves
    it, where Blender draws it between Add Modifier and the stack."""

    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "modifier"


def chosen():
    """The place the preferences choose: with the modifiers where they
    cannot be read (the add-on registered by a script)."""
    addon = bpy.context.preferences.addons.get(experimental.ADDON)
    if addon is None or addon.preferences is None:
        return MODIFIERS
    return addon.preferences.panel_place


def with_modifiers():
    """Whether the panel is with the modifiers now."""
    return STATE["place"] == MODIFIERS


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


def put(cls, said):
    """`cls` says of its place what `said` does; what it said is kept."""
    own = OWN.setdefault(cls, {})
    for name, value in said.items():
        own.setdefault(name, cls.__dict__.get(name, UNSAID))
        setattr(cls, name, value)


def apply():
    """The panels at the place chosen; nothing to do when they are there."""
    wanted = chosen()
    top = [getattr(bpy.types, name, None) for name in TOP]
    if wanted == STATE["place"] or None in top:
        return
    moved = [*top, *hung_under(PANEL, list(registered()))]
    for cls in reversed(moved):
        bpy.utils.unregister_class(cls)
    STATE["place"] = wanted
    for cls in moved:
        put(cls, PLACES[wanted])
    for cls in moved:
        bpy.utils.register_class(cls)


def redraw():
    """The editors the panel is in, drawn again."""
    kind = PLACES[STATE["place"]]["bl_space_type"]
    for window in getattr(bpy.context.window_manager, "windows", ()):
        for area in window.screen.areas if window.screen else ():
            if area.type == kind:
                area.tag_redraw()


def register():
    # Once every add-on is registered: one that hangs panels under this one
    # after it (the PRO edition) finds it where it was written for. Without
    # interface there is no panel to place.
    if not bpy.app.background:
        bpy.app.timers.register(apply, first_interval=0.0, persistent=True)


def unregister():
    """The panels unregistered, their classes say again what they said."""
    if bpy.app.timers.is_registered(apply):
        bpy.app.timers.unregister(apply)
    STATE["place"] = MODIFIERS
    for cls, own in OWN.items():
        for name, value in own.items():
            if value is UNSAID:
                delattr(cls, name)
            else:
                setattr(cls, name, value)
    OWN.clear()
