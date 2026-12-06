"""The Shortcuts popover of the Loops tool, in its keyboard mode: the list of
its keys, in groups. The keys are read from the tool's keymap in the user's
key configuration, so a key changed in the Preferences shows as it is; only
what each one does is written here."""

import bpy

from . import draw, keyboard

GROUPS = ("Choose", "Move", "Edit", "Pins")

# What each key of the keyboard mode does, by the signature of its event in
# `keyboard.OPENCLARE_TL_loops_keyboard.bl_keymap` (column.signature). Keys
# with the same words share a row. A key missing here goes to the group of
# its operator (GROUP_OF) with the operator's name, or under "Other"; one here
# and not in the keymap does not show.
WORDS = {
    "LEFTMOUSE:CLICK": ("Choose", "A point; its line, the whole loop"),
    "LEFTMOUSE:CLICK:shift": ("Choose", "Add or take away"),
    "A:PRESS": ("Choose", "All"),
    "A:PRESS:alt": ("Choose", "None"),
    "I:PRESS:ctrl": ("Choose", "Invert"),
    "L:PRESS": ("Choose", "The loop under the mouse"),
    "L:PRESS:shift": ("Choose", "Take away the loop under the mouse"),
    "L:PRESS:ctrl": ("Choose", "Linked: the whole loops of the points chosen"),
    "LEFTMOUSE:CLICK_DRAG": ("Choose", "Lasso, from nothing"),
    "LEFTMOUSE:CLICK_DRAG:shift": ("Choose", "Lasso: add"),
    "LEFTMOUSE:CLICK_DRAG:ctrl": ("Choose", "Lasso: take away"),
    "LEFTMOUSE:PRESS": ("Move", "Drag: move what is pressed"),
    "G:PRESS": ("Move", "Move on the surface"),
    "R:PRESS": ("Move", "Turn"),
    "S:PRESS": ("Move", "Scale"),
    "LEFTMOUSE:CLICK:ctrl": ("Edit", "Add a point"),
    "E:PRESS": ("Edit", "Extrude from the chosen end"),
    "X:PRESS": ("Edit", "Delete the points chosen: the loop cut there"),
    "DEL:PRESS": ("Edit", "Delete the points chosen: the loop cut there"),
    "X:PRESS:ctrl": ("Edit", "Dissolve the points chosen: the line kept"),
    "V:PRESS": ("Edit", "Handle type"),
    "P:PRESS": ("Pins", "Pin what a lasso takes"),
    "P:PRESS:alt": ("Pins", "Unpin the points chosen"),
    "Y:PRESS": ("Pins", "Split: unpin, or cut the loop at the points chosen"),
    "C:PRESS:alt": ("Edit", "Close the loop, or open it"),
    "SPACE:PRESS:shift": ("Other", "The modes, in a menu"),
    "ONE:PRESS": ("Choose", "Work on points"),
    "TWO:PRESS": ("Choose", "Work on whole curves"),
    "THREE:PRESS": ("Choose", "Work on pins"),
    "LEFTMOUSE:CLICK:alt": ("Edit", "Put a point on the line clicked"),
    "MIDDLEMOUSE:PRESS": ("Edit", "Alt+click, when Emulate 3 Button Mouse makes it a middle click"),
    "F:PRESS": ("Edit", "Join two points chosen"),
    "P:PRESS:ctrl": ("Edit", "Join two points chosen"),
    "E:PRESS:ctrl": ("Edit", "Mark the loops chosen: Sharp, Seam"),
}

# The group of a key not in WORDS, by its operator.
GROUP_OF = {
    "object.openclare_loops_select": "Choose",
    "object.openclare_loops_select_all": "Choose",
    "object.openclare_loops_lasso": "Choose",
    "object.openclare_loop_edit": "Move",
    "object.openclare_loops_transform": "Move",
    "object.openclare_loops_add": "Edit",
    "object.openclare_loops_delete": "Edit",
    "object.openclare_loops_dissolve": "Edit",
    "object.openclare_loops_join": "Edit",
    "wm.call_menu": "Edit",
    "object.openclare_loops_unpin": "Pins",
    "object.openclare_loops_middle_click": "Edit",
    "object.openclare_loops_split": "Pins",
    "object.openclare_loops_select_linked": "Choose",
    "object.openclare_loops_cyclic": "Edit",
}

def tool_keymap(context):
    """The keymap of the Loops tool as the user has it, or None."""
    from bl_ui.space_toolsystem_common import keymap_from_id

    name = keymap_from_id(context, "VIEW_3D", draw.LOOPS)
    if not name:
        return None
    configs = context.window_manager.keyconfigs
    for config in (configs.user, configs.addon, configs.default):
        found = config.keymaps.get(name) if config is not None else None
        if found is not None:
            return found
    return None


def items_by_signature(keymap):
    """The keymap items of the tool that are keys of the keyboard mode, by the
    signature of that key in the mode's own keymap. A key goes to the mode
    through `object.openclare_loops_key`, its signature its property; a plain
    left press or click is in the tool's keymap itself."""
    from .column import MODIFIERS, OPENCLARE_OT_loops_key, signature

    plain = {(idname, event["value"]): signature(event)
             for idname, event, _ in keyboard.OPENCLARE_TL_loops_keyboard.bl_keymap
             if event["type"] == "LEFTMOUSE" and not any(event.get(key) for key in MODIFIERS)}
    found = {}
    for item in keymap.keymap_items if keymap is not None else ():
        if not item.active:
            continue
        if item.idname == OPENCLARE_OT_loops_key.bl_idname:
            key = item.properties.key
        else:
            key = plain.get((item.idname, item.value))
        if key:
            found.setdefault(key, []).append(item)
    return found


def operator_name(idname):
    group, name = idname.split(".")
    try:
        return getattr(getattr(bpy.ops, group), name).get_rna_type().name
    except (AttributeError, KeyError):
        return idname


def rows(keymap):
    """[(group, words, [keymap items], [signatures])], in the order of the
    groups, then of the mode's keymap; keys with the same words in one row."""
    from .column import signature

    items = items_by_signature(keymap)
    found = {}
    for idname, event, _ in keyboard.OPENCLARE_TL_loops_keyboard.bl_keymap:
        key = signature(event)
        group, words = WORDS.get(key, (GROUP_OF.get(idname, "Other"), operator_name(idname)))
        row = found.setdefault((group, words), ([], []))
        row[0].extend(items.get(key, ()))
        row[1].append(key)
    order = GROUPS + ("Other",)
    return [(group, words, kmis, keys) for (group, words), (kmis, keys)
            in sorted(found.items(), key=lambda entry: order.index(entry[0][0]))]


def icons(item):
    """How a keymap item is drawn, as (icon, text) pairs: its modifiers held,
    then its key or button, with Blender's own event icons, those of its
    status bar. A key with no icon is written."""
    names = bpy.types.UILayout.bl_rna.functions["label"].parameters["icon"].enum_items.keys()
    held = [(icon, text) for flag, icon, text in (("shift", "EVENT_SHIFT", ""), ("ctrl", "EVENT_CTRL", ""),
                                                  ("alt", "EVENT_ALT", ""), ("oskey", "EVENT_OS", ""))
            if getattr(item, flag) == 1]
    if item.type == "LEFTMOUSE":
        key = "MOUSE_LMB_DRAG" if item.value == "CLICK_DRAG" else "MOUSE_LMB"
    elif item.type in {"RIGHTMOUSE", "MIDDLEMOUSE"}:
        key = "MOUSE_" + item.type[0] + "MB"
    else:
        key = "EVENT_" + item.type
    return held + [(key, "") if key in names else (None, item.type.title())]


def written(key):
    """A signature as words, when the keymap is not there to draw it."""
    kind, value, *held = key.split(":")
    kind = {"LEFTMOUSE": "Click" if value == "CLICK" else "Drag" if value == "CLICK_DRAG" else "Press",
            "DEL": "Delete"}.get(kind, kind)
    return "+".join([name.capitalize() for name in held] + [kind])


class OPENCLARE_PT_loops_shortcuts(bpy.types.Panel):
    """The keys of the keyboard mode of the Loops tool"""

    bl_space_type = "VIEW_3D"
    bl_region_type = "HEADER"
    bl_label = "Shortcuts"
    bl_ui_units_x = 15

    def draw(self, context):
        layout = self.layout
        layout.label(text="Loops: keyboard mode")
        last = None
        for group, words, kmis, keys in rows(tool_keymap(context)):
            if group != last:
                layout.separator()
                layout.label(text=group)
                last = group
            split = layout.split(factor=0.3)
            left = split.row()
            if kmis:
                # One label for each icon: template_event_from_keymap_item
                # draws some of them faded.
                for item in kmis:
                    for icon, text in icons(item):
                        left.label(text=text, icon=icon or "NONE")
            else:
                left.label(text=" / ".join(written(key) for key in keys))
            split.label(text=words)


def draw_button(layout):
    layout.popover(OPENCLARE_PT_loops_shortcuts.__name__, text="Shortcuts", icon="HELP")


CLASSES = (OPENCLARE_PT_loops_shortcuts,)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
