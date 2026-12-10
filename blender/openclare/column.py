"""The Loops tool: one button in the toolbar of the 3D viewport, and while it
is the active tool, a column beside the toolbar with its modes, drawn on the
GPU as Blender draws the brushes of Sculpt Mode beside its own. A click in
the column picks the mode: what a press of the tool does (Draw Loop, Edit
Loop...). The mode is kept on the tool, so each workspace has its own.

The modes are the classes of draw.py and edit.py whose names start with
OPENCLARE_TL_loop: each gives its name and help, its press and its keys, and
the settings of the header. The press of every mode is in the keymap of the
tool; the operator of a mode that is not the one picked lets the press pass
(`draw.other_mode`). A key is handed to the mode picked
(`OPENCLARE_OT_loops_key`), so that E, V and F do what they did in each.
"""

import bpy

from . import draw, edit, errors, glyphs, keyboard, mirror, shortcuts

# The modes in the order of the column, in blocks by what they act on:
# Select (the keyboard mode, that of the button of the toolbar, lit when the
# tool is taken); the loops; the points; the pins.
BLOCKS = (
    (keyboard.OPENCLARE_TL_loops_keyboard,),
    (draw.OPENCLARE_TL_loop_draw, edit.OPENCLARE_TL_loop_edit, draw.OPENCLARE_TL_loop_ring,
     edit.OPENCLARE_TL_loop_slide, edit.OPENCLARE_TL_loop_simplify, draw.OPENCLARE_TL_loop_delete),
    (edit.OPENCLARE_TL_loop_add, keyboard.OPENCLARE_TL_loop_extrude, edit.OPENCLARE_TL_loop_remove),
    (keyboard.OPENCLARE_TL_loop_pin, keyboard.OPENCLARE_TL_loop_split),
)
MODE_CLASSES = {mode.bl_idname: mode for block in BLOCKS for mode in block}
# The column for each filter (draw.FILTERS, docs/DOM.md R12): Select and
# Draw always, then the modes of what the filter works on.
SHOWN = {
    "POINTS": (BLOCKS[0] + BLOCKS[1][:1], BLOCKS[2]),
    "CURVES": (BLOCKS[0] + BLOCKS[1][:1], BLOCKS[1][1:]),
    "PINS": (BLOCKS[0] + BLOCKS[1][:1], BLOCKS[3]),
}
FILTER_ICONS = {"POINTS": "VERTEXSEL", "CURVES": "EDGESEL", "PINS": "PINNED"}


def blocks(context):
    """The blocks of the column as the filter of the tool shows them."""
    return SHOWN[draw.select_filter(context)]


def filter_for(idname):
    """The first filter whose column shows the mode `idname`."""
    return next(key for key in draw.FILTERS
                if any(mode.bl_idname == idname for block in SHOWN[key] for mode in block))


KEYS = {idname: key for key, idname in draw.MODES.items()}

# The sizes of the column, in widget units of Blender's interface (20 pixels
# at a scale of 1).
BUTTON, GAP, PADDING, SPACE, MARGIN, TEXT = 2.0, 0.15, 0.25, 0.35, 0.3, 3.2
BACKDROP = (0.11, 0.11, 0.11, 0.85)
FACE = (0.24, 0.24, 0.24, 1.0)
HOVERED = (0.33, 0.33, 0.33, 1.0)
PICKED = (0.278, 0.447, 0.702, 1.0)
TIP = (0.09, 0.09, 0.09, 0.95)


def unit(context):
    return 20.0 * context.preferences.system.ui_scale


def shown(context):
    """Whether the column is drawn: the Loops tool is the active tool of
    Object Mode, in a 3D viewport in Object Mode."""
    tool = draw.active_tool(context)
    return (tool is not None and tool.idname == draw.LOOPS and context.mode == "OBJECT"
            and context.area is not None and context.area.type == "VIEW_3D")


def layout(context, region=None):
    """The column in the region: its backdrop (x, y, width, height) and its
    buttons (mode, x, y, size), from the top, in pixels of the region. Next
    to the toolbar when the toolbar is over the region, below the headers
    that are over it."""
    region = region or context.region
    size = unit(context)
    left, top = 0.0, float(region.height)
    for other in context.area.regions:
        if other.width <= 1 or other.height <= 1:
            continue
        if other.type == "TOOLS" and other.x <= region.x + region.width / 2:
            left = max(left, other.x + other.width - region.x)
        if other.type in {"HEADER", "TOOL_HEADER"} and other.y >= region.y + region.height / 2:
            top = min(top, other.y - region.y)
    overlay = getattr(context.space_data, "overlay", None)
    if overlay is not None and overlay.show_overlays and overlay.show_text:
        # Below the name of the view and of the object, written at the top.
        top -= TEXT * size
    x = left + MARGIN * size
    y = top - MARGIN * size - PADDING * size
    buttons = []
    for number, block in enumerate(blocks(context)):
        if number:
            y -= SPACE * size
        for mode in block:
            y -= BUTTON * size
            buttons.append((mode.bl_idname, x + PADDING * size, y, BUTTON * size))
            y -= GAP * size
    y += GAP * size - PADDING * size
    width = (BUTTON + 2 * PADDING) * size
    return (x, y, width, top - MARGIN * size - y), buttons


def hit(context, mouse):
    """The mode of the button under `mouse` (in the region), the column
    itself ("") if it is between buttons, or None outside it."""
    if not shown(context) or context.region is None or context.region.type != "WINDOW":
        return None
    (x, y, width, height), buttons = layout(context)
    if not (x <= mouse[0] <= x + width and y <= mouse[1] <= y + height):
        return None
    for mode, left, bottom, size in buttons:
        if left <= mouse[0] <= left + size and bottom <= mouse[1] <= bottom + size:
            return mode
    return ""


def rounded(x, y, width, height, radius, steps=4):
    """The corners of a rectangle with rounded corners, round its centre."""
    import math

    corners = []
    for cx, cy, start in ((x + width - radius, y + height - radius, 0), (x + radius, y + height - radius, 90),
                          (x + radius, y + radius, 180), (x + width - radius, y + radius, 270)):
        for step in range(steps + 1):
            angle = math.radians(start + 90 * step / steps)
            corners.append((cx + radius * math.cos(angle), cy + radius * math.sin(angle), 0.0))
    return corners


def fill(corners, colour):
    import gpu
    from gpu_extras.batch import batch_for_shader

    shader = gpu.shader.from_builtin("UNIFORM_COLOR")
    centre = (sum(c[0] for c in corners) / len(corners), sum(c[1] for c in corners) / len(corners), 0.0)
    triangles = []
    for a, b in zip(corners, corners[1:] + corners[:1]):
        triangles += [centre, a, b]
    shader.bind()
    shader.uniform_float("color", colour)
    batch_for_shader(shader, "TRIS", {"pos": triangles}).draw(shader)


# The triangles of each icon, made once.
ICONS = {}


def draw_icon(name, x, y, size):
    import gpu
    from gpu_extras.batch import batch_for_shader

    if name not in ICONS:
        positions, colours = [], []
        for corners, colour in glyphs.triangles(name):
            positions += [(cx, cy, 0.0) for cx, cy in corners]
            colours += [colour] * 3
        ICONS[name] = (positions, colours)
    positions, colours = ICONS[name]
    placed = [(x + px * size, y + py * size, 0.0) for px, py, _ in positions]
    shader = gpu.shader.from_builtin("SMOOTH_COLOR")
    batch_for_shader(shader, "TRIS", {"pos": placed, "color": colours}).draw(shader)


@errors.guarded
def draw_column():
    """The column, in the region of the 3D viewport (a handler of it)."""
    import gpu

    context = bpy.context
    if not shown(context):
        return
    (x, y, width, height), buttons = layout(context)
    size = unit(context)
    picked = draw.loop_tool(context)
    gpu.state.blend_set("ALPHA")
    fill(rounded(x, y, width, height, 0.3 * size), BACKDROP)
    for mode, left, bottom, side in buttons:
        fill(rounded(left, bottom, side, side, 0.2 * size), PICKED if mode == picked else FACE)
        inset = 0.12 * side
        draw_icon(mode, left + inset, bottom + inset, side - 2 * inset)
    gpu.state.blend_set("NONE")


def wrapped(font, text, width):
    import blf

    lines, line = [], ""
    for word in text.split():
        tried = f"{line} {word}".strip()
        if line and blf.dimensions(font, tried)[0] > width:
            lines.append(line)
            line = word
        else:
            line = tried
    return lines + [line] if line else lines


def draw_hover(context, mouse):
    """With the mouse over the column (`mouse` in the window): the button
    under it lit, and its name and help beside it. Whether the mouse is over
    the column, for the cursor of the tool not to be drawn there."""
    import blf
    import gpu

    region = context.region
    if region is None:
        return False
    corner = (region.x, region.y)
    under = hit(context, (mouse[0] - corner[0], mouse[1] - corner[1]))
    if under is None:
        return False
    if not under:
        return True
    _, buttons = layout(context)
    mode, left, bottom, side = next(button for button in buttons if button[0] == under)
    left, bottom = left + corner[0], bottom + corner[1]
    size = unit(context)
    gpu.state.blend_set("ALPHA")
    if under != draw.loop_tool(context):
        fill(rounded(left, bottom, side, side, 0.2 * size), HOVERED)
        inset = 0.12 * side
        draw_icon(mode, left + inset, bottom + inset, side - 2 * inset)
    font = 0
    cls = MODE_CLASSES[mode]
    blf.size(font, 0.6 * size)
    lines = wrapped(font, cls.bl_description, 14.0 * size)
    leading = 0.9 * size
    width = max([blf.dimensions(font, text)[0] for text in [cls.bl_label] + lines]) + size
    height = leading * (len(lines) + 1) + 0.8 * size
    tip_x, tip_top = left + side + 0.4 * size, bottom + side
    fill(rounded(tip_x, tip_top - height, width, height, 0.2 * size), TIP)
    y = tip_top - 0.4 * size - 0.65 * size
    for number, text in enumerate([cls.bl_label] + lines):
        blf.color(font, *((1.0, 1.0, 1.0, 1.0) if number == 0 else (0.78, 0.78, 0.78, 1.0)))
        blf.position(font, tip_x + 0.5 * size, y, 0)
        blf.draw(font, text)
        y -= leading
    gpu.state.blend_set("NONE")
    return True


def set_mode(context, mode):
    tool = draw.active_tool(context)
    tool.operator_properties(draw.MODE_OPERATOR).mode = KEYS[mode]
    for area in context.screen.areas if context.screen is not None else ():
        area.tag_redraw()


class OPENCLARE_OT_loops_mode(bpy.types.Operator):
    """Pick what a press of the Loops tool does"""

    bl_idname = draw.MODE_OPERATOR
    bl_label = "Loops Mode"
    bl_options = {"INTERNAL"}

    mode: bpy.props.EnumProperty(
        name="Mode",
        items=[(key, MODE_CLASSES[idname].bl_label, MODE_CLASSES[idname].bl_description)
               for key, idname in draw.MODES.items()],
        default="KEYBOARD",
    )
    filter: bpy.props.EnumProperty(
        name="Select",
        description="What the tool works on, as Vertex, Edge, Face in Edit Mode (1, 2, 3)",
        items=[("POINTS", "Points", "Points: a click or a lasso takes control points (1)", FILTER_ICONS["POINTS"], 0),
               ("CURVES", "Curves", "Curves: a click or a lasso takes whole curves (2)", FILTER_ICONS["CURVES"], 1),
               ("PINS", "Pins", "Pins: a click or a lasso takes pinned points only (3)", FILTER_ICONS["PINS"], 2)],
        default="POINTS",
        update=lambda self, context: filter_changed(context),
    )

    @classmethod
    def poll(cls, context):
        tool = draw.active_tool(context)
        return tool is not None and tool.idname == draw.LOOPS

    def execute(self, context):
        set_mode(context, draw.MODES[self.mode])
        return {"FINISHED"}


def filter_changed(context):
    """A mode the new filter does not show gives way to Select. What is
    chosen stays as it was: the keys act on it in every filter (R12)."""
    tool = draw.active_tool(context)
    if tool is None or tool.idname != draw.LOOPS:
        return
    shown = {mode.bl_idname for block in blocks(context) for mode in block}
    if draw.loop_tool(context) not in shown:
        set_mode(context, draw.LOOPS)
    for area in context.screen.areas if context.screen is not None else ():
        area.tag_redraw()


class OPENCLARE_OT_loops_filter(bpy.types.Operator):
    """What the Loops tool works on: points, whole curves or pins, as Vertex, Edge, Face (1, 2, 3)"""

    bl_idname = "object.openclare_loops_filter"
    bl_label = "Loops Filter"
    bl_options = {"INTERNAL"}

    filter: bpy.props.EnumProperty(items=[(key, key.title(), "") for key in draw.FILTERS])

    def execute(self, context):
        tool = draw.active_tool(context)
        if tool is None or tool.idname != draw.LOOPS:
            return {"CANCELLED"}
        tool.operator_properties(draw.MODE_OPERATOR).filter = self.filter
        return {"FINISHED"}


class OPENCLARE_OT_loops_pick(bpy.types.Operator):
    """Pick the mode of the Loops tool in its column, if the press is there"""

    bl_idname = "object.openclare_loops_pick"
    bl_label = "Pick Loops Mode"
    bl_options = {"INTERNAL"}

    def invoke(self, context, event):
        under = hit(context, (event.mouse_region_x, event.mouse_region_y))
        if under is None:
            return {"PASS_THROUGH"}
        if under:
            # The mode lit already, clicked again: back to the keyboard mode.
            set_mode(context, draw.LOOPS if under == draw.loop_tool(context) else under)
        return {"FINISHED"}


class OPENCLARE_OT_loops_key(bpy.types.Operator):
    """A key of the Loops tool: a key of the curves, whatever mode is lit"""

    bl_idname = "object.openclare_loops_key"
    bl_label = "Loops Key"
    bl_options = {"INTERNAL"}

    key: bpy.props.StringProperty(options={"HIDDEN", "SKIP_SAVE"})

    def invoke(self, context, event):
        # The keys of the curves work whatever mode is lit (docs/DOM.md R2):
        # a mode has no key of its own, only its plain press or click.
        found = [entry for entry in keyboard.OPENCLARE_TL_loops_keyboard.bl_keymap if signature(entry[1]) == self.key]
        if not found:
            return {"PASS_THROUGH"}
        idname, _, extra = found[0]
        given = dict(extra["properties"]) if extra else {}
        group, name = idname.split(".")
        done = getattr(getattr(bpy.ops, group), name)("INVOKE_DEFAULT", **given)
        if "PASS_THROUGH" in done:
            # Not for the curves (a middle drag, an Alt+drag with the
            # emulation): on to Blender, which turns the view.
            return {"PASS_THROUGH"}
        return {"FINISHED"} if done & {"FINISHED", "RUNNING_MODAL"} else {"CANCELLED"}


MODIFIERS = ("shift", "ctrl", "alt")


def plain_left(mode):
    """The values of the plain left presses and clicks of `mode`'s keymap."""
    return {event["value"] for _, event, _ in mode.bl_keymap
            if event["type"] == "LEFTMOUSE" and not any(event.get(key) for key in MODIFIERS)}


# The modes that act on a click only (Split, Extrude, Delete): a drag in
# them is theirs too, and does nothing, rather than reach Blender's own drag,
# which moves the object.
CLICK_ONLY = {idname for idname, mode in MODE_CLASSES.items() if plain_left(mode) == {"CLICK"}}


class OPENCLARE_OT_loops_drag_nothing(bpy.types.Operator):
    """A drag in a mode of the Loops tool that acts on a click: nothing moved"""

    bl_idname = "object.openclare_loops_drag_nothing"
    bl_label = "Loops Drag"
    bl_options = {"INTERNAL"}

    def invoke(self, context, event):
        if draw.other_mode(context, event, CLICK_ONLY) or draw.loop_tool(context) not in CLICK_ONLY:
            return {"PASS_THROUGH"}
        return {"FINISHED"}


def signature(event):
    """An event of a keymap as a word: "E:PRESS", "LEFTMOUSE:CLICK:ctrl"."""
    return ":".join([event["type"], event["value"]] + [key for key in MODIFIERS if event.get(key)])


def keymap():
    """The press of the column first, and a drag that does nothing in a mode
    acting on a click only, then the plain presses and clicks of each mode (each lets the others' pass, the settings of the tool given to
    its operator), then the keys and the clicks with a modifier, all of the
    curves (docs/DOM.md R2)."""
    entries = [(OPENCLARE_OT_loops_pick.bl_idname, {"type": "LEFTMOUSE", "value": "PRESS"}, None),
               (OPENCLARE_OT_loops_drag_nothing.bl_idname, {"type": "LEFTMOUSE", "value": "CLICK_DRAG"}, None)]
    handed = []
    # The keyboard mode's last, its press taking what the others let pass.
    modes = [MODE_CLASSES[idname] for idname in draw.MODES.values() if idname != draw.LOOPS] + [MODE_CLASSES[draw.LOOPS]]
    for mode in modes:
        for idname, event, _ in mode.bl_keymap:
            if event["type"] == "LEFTMOUSE" and not any(event.get(key) for key in MODIFIERS):
                press = (idname, dict(event), None)
                if press not in entries:
                    entries.append(press)
            elif event not in handed:
                handed.append(dict(event))
    return tuple(entries) + tuple(
        (OPENCLARE_OT_loops_key.bl_idname, event, {"properties": [("key", signature(event))]}) for event in handed)


class OPENCLARE_TL_loops(bpy.types.WorkSpaceTool):
    """The Loops tool: the mode picked in its column says what a press does."""

    bl_space_type = "VIEW_3D"
    bl_context_mode = "OBJECT"
    bl_idname = draw.LOOPS
    bl_label = "Loops (openclare)"
    bl_description = (
        "Draw and edit the loops of the selected mesh, for its result to have edges along them. Picked here, "
        "the keys of Blender's curves: click to choose points, G, R, S, X, Ctrl+X, Ctrl+click, E. The column beside "
        "the toolbar picks a mode instead: draw a loop, ring a limb, delete a loop, edit or slide it, add or "
        "delete a point, simplify it; clicked again, back to the keys"
    )
    bl_icon = glyphs.icon_path("loops")
    bl_widget = None
    bl_keymap = keymap()

    def draw_settings(context, layout, tool, *, extra=False):
        mode = MODE_CLASSES[draw.MODES[tool.operator_properties(draw.MODE_OPERATOR).mode]]
        settings = getattr(mode, "draw_settings", None)
        if extra:
            if mode is draw.OPENCLARE_TL_loop_draw:
                settings(context, layout, tool, extra=True)
            return
        layout.prop(tool.operator_properties(draw.MODE_OPERATOR), "filter", expand=True, icon_only=True)
        layout.label(text=mode.bl_label)
        if settings is not None:
            settings(context, layout, tool)
        mirror.draw_header(context, layout)
        if mode is keyboard.OPENCLARE_TL_loops_keyboard:
            shortcuts.draw_button(layout)


def watch_activation(shown):
    """A click on the button of the Loops tool, active already or not, puts
    it in its keyboard mode. Blender says nothing of a tool set again: the
    function its button runs is wrapped, and given back."""
    from bl_ui import space_toolsystem_common as toolsystem

    if not shown:
        toolsystem.activate_by_id = getattr(toolsystem.activate_by_id, "openclare_wrapped", toolsystem.activate_by_id)
        return
    if hasattr(toolsystem.activate_by_id, "openclare_wrapped"):
        return
    wrapped = toolsystem.activate_by_id

    def activate_by_id(context, space_type, idname, *, as_fallback=False):
        done = wrapped(context, space_type, idname, as_fallback=as_fallback)
        if done and idname == draw.LOOPS and space_type == "VIEW_3D":
            try:
                set_mode(context, draw.LOOPS)
            except Exception:  # noqa: BLE001 - only the mode is not set back
                pass
        return done

    activate_by_id.openclare_wrapped = wrapped
    toolsystem.activate_by_id = activate_by_id


class OPENCLARE_MT_loops_modes(bpy.types.Menu):
    """The modes of the Loops tool, as Shift Space lists Blender's tools"""

    bl_label = "Loops Modes"
    bl_idname = "OPENCLARE_MT_loops_modes"

    def draw(self, context):
        layout = self.layout
        for number, block in enumerate(blocks(context)):
            if number:
                layout.separator()
            for mode in block:
                layout.operator(OPENCLARE_OT_loops_mode.bl_idname, text=mode.bl_label).mode = KEYS[mode.bl_idname]


HANDLES = []
CLASSES = (OPENCLARE_OT_loops_mode, OPENCLARE_OT_loops_pick, OPENCLARE_OT_loops_key, OPENCLARE_OT_loops_filter,
           OPENCLARE_OT_loops_drag_nothing, OPENCLARE_MT_loops_modes)


def register():
    keyboard.register()
    shortcuts.register()
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    HANDLES.append(bpy.types.SpaceView3D.draw_handler_add(draw_column, (), "WINDOW", "POST_PIXEL"))
    watch_activation(True)


def unregister():
    watch_activation(False)
    while HANDLES:
        bpy.types.SpaceView3D.draw_handler_remove(HANDLES.pop(), "WINDOW")
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
    shortcuts.unregister()
    keyboard.unregister()
    ICONS.clear()
