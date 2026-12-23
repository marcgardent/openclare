"""What a file keeps under a property an openclare of before registered and
this one no longer does.

Up to Blender 4.5 a property registered by an add-on is kept among the custom
properties of its owner, where it is read by its name once it is no longer
registered. Since Blender 5.0 it is kept apart from them: a file saved there
still holds it, but nothing reads it unless it is registered again. So
`take_back` does, for the time of moving it to the custom properties, where
the code that reads old files finds it in either case.
"""

import bpy


class OpenclareOldProperty(bpy.types.PropertyGroup):
    """Stands for the property group of before: its values are read as the
    file keeps them, none declared."""


def plain(value):
    """`value` as a custom property takes it."""
    if hasattr(value, "to_dict"):
        return value.to_dict()
    if isinstance(value, list):
        return [plain(one) for one in value]
    return value.to_list() if hasattr(value, "to_list") else value


def take_back(id_type, name, blocks):
    """Moves the property group `name` that `id_type` (`bpy.types.Mesh`, say)
    had to the custom property `name` of each of `blocks` that keeps one. The
    custom property a file of Blender 4 already has stays as it is."""
    if bpy.app.version < (5, 0, 0):
        return
    bpy.utils.register_class(OpenclareOldProperty)
    setattr(id_type, name, bpy.props.PointerProperty(type=OpenclareOldProperty))
    try:
        for block in blocks:
            if block.library is not None or not block.is_property_set(name):
                continue
            if name not in block:
                kept = getattr(block, name)
                block[name] = {key: plain(kept[key]) for key in kept.keys()}
            block.property_unset(name)
    finally:
        delattr(id_type, name)
        bpy.utils.unregister_class(OpenclareOldProperty)
