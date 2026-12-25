"""The data openclare 0.x kept in a .blend: looked for, and said to be
there. This version does not read them, and never writes to them: they stay
in the file, for the previous version of the add-on.
"""

import bpy

MESSAGE = ("openclare 1.x does not read the data of 0.x. To go on with this work, use the previous version "
           "of the add-on.")
# The same, cut for a narrow panel.
LINES = ("openclare 1.x does not", "read the data of 0.x.", "To go on with this work,", "use the previous version",
         "of the add-on.")

# The names 0.x kept its data under: properties it registered, read here
# although they no longer are, and custom properties.
OBJECT_NAMES = ("openclare", "openclare_source", "openclare_forms", "openclare_draft", "openclare_refined",
                "openclare_forms_of", "openclare_tmesh", "openclare_computed", "openclare_curve", "openclare_report")
MESH_NAMES = ("mesh_overlays", "openclare_poles", "openclare_loops")
SCENE_NAMES = ("openclare", "openclare_inspect")
# Groups that are data only if their list is not empty.
LISTS = ("mesh_overlays", "openclare_poles", "openclare_loops")


def kept(block, name):
    """What `block` keeps under `name`, or None. Read only. Up to Blender 4.5
    a property an add-on registered is kept among the custom properties; since
    5.0 it is kept apart from them, among the system properties."""
    value = block.get(name)
    if value is None and hasattr(block, "bl_system_properties_get"):
        system = block.bl_system_properties_get(do_create=False)
        value = system.get(name) if system is not None else None
    return value


def holds(block, names):
    """Whether `block` keeps data under one of `names`."""
    for name in names:
        value = kept(block, name)
        if value is None:
            continue
        # A group of settings only looked at by 0.x is empty.
        if not hasattr(value, "keys") or isinstance(value, bpy.types.ID):
            return True
        if len(value.get("items", ())) if name in LISTS else len(value.keys()):
            return True
    return False


def of_object(owner):
    """Whether `owner`, its mesh or a curve 0.x drew on it has data of 0.x."""
    if owner is None:
        return False
    if holds(owner, OBJECT_NAMES) or (owner.type == "MESH" and holds(owner.data, MESH_NAMES)):
        return True
    return any(child.type == "CURVE" and holds(child, ("openclare_curve",)) for child in owner.children)


def found():
    """Whether the open file has data of 0.x anywhere."""
    return (any(holds(owner, OBJECT_NAMES) for owner in bpy.data.objects)
            or any(holds(mesh, MESH_NAMES) for mesh in bpy.data.meshes)
            or any(holds(scene, SCENE_NAMES) for scene in bpy.data.scenes))


def draw(layout, owner):
    """The line of the panels of `owner`, if it has data of 0.x."""
    if not of_object(owner):
        return
    column = layout.box().column(align=True)
    for n, line in enumerate(LINES):
        column.label(text=line, icon="ERROR" if n == 0 else "BLANK1")
