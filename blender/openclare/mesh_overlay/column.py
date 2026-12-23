"""The Loops tool: one button in the toolbar of the 3D viewport, and while it
is the active tool, a column beside the toolbar with its modes, drawn on the
GPU as Blender draws the brushes of Sculpt Mode beside its own. A click in
the column picks the mode: what a press of the tool does (Draw Loop, Edit
Loop...). The mode is kept on the tool, so each workspace has its own.

The modes are the classes of draw.py and edit.py whose names start with
OPENCLARE_TL_loop: each gives its name and help, its press and its keys, and
the settings of the header. The press of every mode is in the keymap of the
tool; the operator of a mode that is not the one picked lets the press pass
(`tool_state.other_mode`). A key is handed to the mode picked
(`keyboard.OPENCLARE_OT_loops_key`), so that E, V and F do what they did in each.
"""

import math

import blf
import bpy
import gpu
from bl_ui import space_toolsystem_common as toolsystem
from bl_ui.space_toolsystem_common import ToolSelectPanelHelper, _activate_by_item
from gpu_extras.batch import batch_for_shader

from ..base import engine, errors, glyphs, pixels
from ..base.icons import draw_logo
from . import attributes, draw, edit, hooks, keyboard, loops, mirror, overlay, pull, radius, shortcuts, tool_state
from .overlay import curve_colour

# The classes of the modes, in the blocks of the column (`tool_state.BLOCKS`,
# by their ids).
_MODES = {mode.bl_idname: mode for mode in (
    keyboard.OPENCLARE_TL_loops_keyboard, draw.OPENCLARE_TL_loop_draw, edit.OPENCLARE_TL_loop_edit,
    draw.OPENCLARE_TL_loop_ring, edit.OPENCLARE_TL_loop_slide, pull.OPENCLARE_TL_loop_pull, edit.OPENCLARE_TL_loop_simplify,
    draw.OPENCLARE_TL_loop_delete, edit.OPENCLARE_TL_loop_add, keyboard.OPENCLARE_TL_loop_extrude,
    edit.OPENCLARE_TL_loop_remove, edit.OPENCLARE_TL_loop_dissolve, keyboard.OPENCLARE_TL_loop_pin, keyboard.OPENCLARE_TL_loop_split,
)}
BLOCKS = tuple(tuple(_MODES[idname] for idname in block) for block in tool_state.BLOCKS)
MODE_CLASSES = {mode.bl_idname: mode for block in BLOCKS for mode in block}
FILTER_ICONS = {"POINTS": "VERTEXSEL", "CURVES": "EDGESEL", "PINS": "PINNED"}


KEYS = {idname: key for key, idname in tool_state.MODES.items()}

BACKDROP = (0.11, 0.11, 0.11, 0.85)
FACE = (0.24, 0.24, 0.24, 1.0)
HOVERED = (0.33, 0.33, 0.33, 1.0)
PICKED = (0.278, 0.447, 0.702, 1.0)
# The face of a mode of the Alpha level, as Blender's red of an alert.
ALPHA = (0.45, 0.16, 0.16, 1.0)
TIP = (0.09, 0.09, 0.09, 0.95)


def rounded(x, y, width, height, radius, steps=4):
    """The corners of a rectangle with rounded corners, round its centre."""
    corners = []
    for cx, cy, start in ((x + width - radius, y + height - radius, 0), (x + radius, y + height - radius, 90),
                          (x + radius, y + radius, 180), (x + width - radius, y + radius, 270)):
        for step in range(steps + 1):
            angle = math.radians(start + 90 * step / steps)
            corners.append((cx + radius * math.cos(angle), cy + radius * math.sin(angle), 0.0))
    return corners


def fill(corners, colour):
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
    context = bpy.context
    if not tool_state.column_shown(context):
        return
    (x, y, width, height), buttons = tool_state.column_layout(context)
    size = tool_state.unit(context)
    picked = tool_state.loop_tool(context)
    gpu.state.blend_set("ALPHA")
    fill(rounded(x, y, width, height, 0.3 * size), BACKDROP)
    for mode, left, bottom, side in buttons:
        face = PICKED if mode == picked else ALPHA if mode in tool_state.ALPHA_MODES else FACE
        fill(rounded(left, bottom, side, side, 0.2 * size), face)
        inset = 0.12 * side
        draw_icon(mode, left + inset, bottom + inset, side - 2 * inset)
    gpu.state.blend_set("NONE")


def wrapped(font, text, width):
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
    region = context.region
    if region is None:
        return False
    corner = (region.x, region.y)
    under = tool_state.column_hit(context, (mouse[0] - corner[0], mouse[1] - corner[1]))
    if under is None:
        return False
    if not under:
        return True
    _, buttons = tool_state.column_layout(context)
    mode, left, bottom, side = next(button for button in buttons if button[0] == under)
    left, bottom = left + corner[0], bottom + corner[1]
    size = tool_state.unit(context)
    gpu.state.blend_set("ALPHA")
    if under != tool_state.loop_tool(context):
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
        title = (1.0, 0.45, 0.45, 1.0) if mode in tool_state.ALPHA_MODES else (1.0, 1.0, 1.0, 1.0)
        blf.color(font, *(title if number == 0 else (0.78, 0.78, 0.78, 1.0)))
        blf.position(font, tip_x + 0.5 * size, y, 0)
        blf.draw(font, text)
        y -= leading
    gpu.state.blend_set("NONE")
    return True


def set_mode(context, mode):
    tool = tool_state.active_tool(context)
    tool.operator_properties(tool_state.MODE_OPERATOR).mode = KEYS[mode]
    for area in context.screen.areas if context.screen is not None else ():
        area.tag_redraw()


class OPENCLARE_OT_loops_mode(bpy.types.Operator):
    """Pick what a press of the Draw on Mesh tool does"""

    bl_idname = tool_state.MODE_OPERATOR
    bl_label = "Draw on Mesh Mode"
    bl_options = {"INTERNAL"}

    mode: bpy.props.EnumProperty(
        name="Mode",
        items=[(key, MODE_CLASSES[idname].bl_label, MODE_CLASSES[idname].bl_description)
               for key, idname in tool_state.MODES.items()],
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
        tool = tool_state.active_tool(context)
        return tool is not None and tool.idname == tool_state.LOOPS

    def execute(self, context):
        set_mode(context, tool_state.MODES[self.mode])
        return {"FINISHED"}


def filter_changed(context):
    """A mode the new filter does not show gives way to Select. What is
    chosen stays as it was: the keys act on it in every filter (OUT-07)."""
    tool = tool_state.active_tool(context)
    if tool is None or tool.idname != tool_state.LOOPS:
        return
    shown = {mode for block in tool_state.blocks(context) for mode in block}
    if tool_state.loop_tool(context) not in shown:
        set_mode(context, tool_state.LOOPS)
    for area in context.screen.areas if context.screen is not None else ():
        area.tag_redraw()


class OPENCLARE_OT_loops_filter(bpy.types.Operator):
    """What the Draw on Mesh tool works on: points, whole curves or pins, as Vertex, Edge, Face (1, 2, 3)"""

    bl_idname = "object.openclare_loops_filter"
    bl_label = "Draw on Mesh Filter"
    bl_options = {"INTERNAL"}

    filter: bpy.props.EnumProperty(items=[(key, key.title(), "") for key in tool_state.FILTERS])

    def execute(self, context):
        tool = tool_state.active_tool(context)
        if tool is None or tool.idname != tool_state.LOOPS:
            return {"CANCELLED"}
        tool.operator_properties(tool_state.MODE_OPERATOR).filter = self.filter
        return {"FINISHED"}


class OPENCLARE_OT_loops_pick(bpy.types.Operator):
    """Pick the mode of the Draw on Mesh tool in its column, if the press is there"""

    bl_idname = "object.openclare_loops_pick"
    bl_label = "Pick Draw on Mesh Mode"
    bl_options = {"INTERNAL"}

    def invoke(self, context, event):
        under = tool_state.column_hit(context, (event.mouse_region_x, event.mouse_region_y))
        if under is None:
            return {"PASS_THROUGH"}
        if under:
            # The mode lit already, clicked again: back to the keyboard mode.
            set_mode(context, tool_state.LOOPS if under == tool_state.loop_tool(context) else under)
        return {"FINISHED"}


def plain_left(mode):
    """The values of the plain left presses and clicks of `mode`'s keymap."""
    return {event["value"] for _, event, _ in mode.bl_keymap
            if event["type"] == "LEFTMOUSE" and not any(event.get(key) for key in tool_state.MODIFIERS)}


# The modes that act on a click only (Split, Extrude, Delete): a drag in
# them is theirs too, and does nothing, rather than reach Blender's own drag,
# which moves the object.
CLICK_ONLY = {idname for idname, mode in MODE_CLASSES.items() if plain_left(mode) == {"CLICK"}}


class OPENCLARE_OT_loops_drag_nothing(bpy.types.Operator):
    """A drag in a mode of the Draw on Mesh tool that acts on a click: nothing moved"""

    bl_idname = "object.openclare_loops_drag_nothing"
    bl_label = "Draw on Mesh Drag"
    bl_options = {"INTERNAL"}

    def invoke(self, context, event):
        if tool_state.other_mode(context, event, CLICK_ONLY) or tool_state.loop_tool(context) not in CLICK_ONLY:
            return {"PASS_THROUGH"}
        return {"FINISHED"}


def keymap():
    """The press of the column first, and a drag that does nothing in a mode
    acting on a click only, then the plain presses and clicks of each mode (each lets the others' pass, the settings of the tool given to
    its operator), then the keys and the clicks with a modifier, all of the
    curves (docs/MESH_OVERLAY.md GES-03)."""
    entries = [(OPENCLARE_OT_loops_pick.bl_idname, {"type": "LEFTMOUSE", "value": "PRESS"}, None),
               (OPENCLARE_OT_loops_drag_nothing.bl_idname, {"type": "LEFTMOUSE", "value": "CLICK_DRAG"}, None)]
    handed = []
    # The keyboard mode's last, its press taking what the others let pass.
    modes = [MODE_CLASSES[idname] for idname in tool_state.MODES.values() if idname != tool_state.LOOPS] + [MODE_CLASSES[tool_state.LOOPS]]
    for mode in modes:
        for idname, event, _ in mode.bl_keymap:
            if event["type"] == "LEFTMOUSE" and not any(event.get(key) for key in tool_state.MODIFIERS):
                press = (idname, dict(event), None)
                if press not in entries:
                    entries.append(press)
            elif event not in handed:
                handed.append(dict(event))
    return tuple(entries) + tuple(
        (keyboard.OPENCLARE_OT_loops_key.bl_idname, event, {"properties": [("key", tool_state.signature(event))]}) for event in handed)


class OPENCLARE_TL_loops(bpy.types.WorkSpaceTool):
    """The Draw on Mesh tool: the mode picked in its column says what a press does."""

    bl_space_type = "VIEW_3D"
    bl_context_mode = "OBJECT"
    bl_idname = tool_state.LOOPS
    bl_label = "Draw on Mesh"
    bl_description = "Draw and edit curves on the mesh: Blender's curve keys here, one mode at a time in the column"
    bl_icon = glyphs.icon_path("loops")
    bl_widget = None
    bl_keymap = keymap()

    def draw_settings(context, layout, tool, *, extra=False):
        mode = MODE_CLASSES[tool_state.MODES[tool.operator_properties(tool_state.MODE_OPERATOR).mode]]
        settings = getattr(mode, "draw_settings", None)
        if extra:
            if mode is draw.OPENCLARE_TL_loop_draw:
                settings(context, layout, tool, extra=True)
            return
        draw_logo(layout)
        layout.prop(tool.operator_properties(tool_state.MODE_OPERATOR), "filter", expand=True, icon_only=True)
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
    if not shown:
        toolsystem.activate_by_id = getattr(toolsystem.activate_by_id, "openclare_wrapped", toolsystem.activate_by_id)
        return
    if hasattr(toolsystem.activate_by_id, "openclare_wrapped"):
        return
    wrapped = toolsystem.activate_by_id

    def activate_by_id(context, space_type, idname, *, as_fallback=False):
        done = wrapped(context, space_type, idname, as_fallback=as_fallback)
        if done and idname == tool_state.LOOPS and space_type == "VIEW_3D":
            try:
                set_mode(context, tool_state.LOOPS)
            except Exception:  # noqa: BLE001 - only the mode is not set back
                pass
        return done

    activate_by_id.openclare_wrapped = wrapped
    toolsystem.activate_by_id = activate_by_id


class OPENCLARE_MT_loops_modes(bpy.types.Menu):
    """The modes of the Draw on Mesh tool, as Shift Space lists Blender's tools"""

    bl_label = "Draw on Mesh Modes"
    bl_idname = "OPENCLARE_MT_loops_modes"

    def draw(self, context):
        layout = self.layout
        for number, block in enumerate(tool_state.blocks(context)):
            if number:
                layout.separator()
            for mode in block:
                row = layout.row()
                alpha = mode in tool_state.ALPHA_MODES
                row.alert = alpha
                row.operator(OPENCLARE_OT_loops_mode.bl_idname, text=MODE_CLASSES[mode].bl_label,
                             icon="EXPERIMENTAL" if alpha else "NONE").mode = KEYS[mode]


HANDLES = []
CLASSES = (OPENCLARE_OT_loops_mode, OPENCLARE_OT_loops_pick, keyboard.OPENCLARE_OT_loops_key, OPENCLARE_OT_loops_filter,
           OPENCLARE_OT_loops_drag_nothing, OPENCLARE_MT_loops_modes)


def register():
    draw.register()
    pull.register()
    radius.register()
    keyboard.register()
    shortcuts.register()
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    HANDLES.append(bpy.types.SpaceView3D.draw_handler_add(draw_column, (), "WINDOW", "POST_PIXEL"))
    watch_activation(True)
    put_cursor()
    bpy.app.handlers.load_post.append(file_loaded)
    if not bpy.app.timers.is_registered(follow_cursor):
        bpy.app.timers.register(follow_cursor, first_interval=LOOK_FOR_CURSOR, persistent=True)


def unregister():
    if bpy.app.timers.is_registered(follow_cursor):
        bpy.app.timers.unregister(follow_cursor)
    CURSORS.clear()
    if file_loaded in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(file_loaded)
    take_cursor()
    watch_activation(False)
    while HANDLES:
        bpy.types.SpaceView3D.draw_handler_remove(HANDLES.pop(), "WINDOW")
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
    shortcuts.unregister()
    keyboard.unregister()
    ICONS.clear()
    radius.unregister()
    pull.unregister()
    draw.unregister()


# The cursor of the tools when there is nothing to draw on, and the cursor
# last given to the tool of each window: (idname of the tool, disabled).
DISABLED = "STOP"


CURSORS = {}


LOOK_FOR_CURSOR = 0.2


def disabled_in(view_layer):
    """Whether the tools have nothing to draw on in `view_layer`."""
    owner = view_layer.objects.active
    return not tool_state.drawable(owner) or not owner.select_get(view_layer=view_layer)


@errors.guarded(fallback=LOOK_FOR_CURSOR)
def follow_cursor():
    """The timer that gives the tools of each window the cursor of a thing
    that cannot be done while the active object is not a selected mesh, and
    theirs again once it is. Blender gives a tool one cursor, set when it
    is made active: the tool is made active again with the other one."""
    window_manager = getattr(bpy.context, "window_manager", None)
    for window in window_manager.windows if window_manager is not None else ():
        tool = window.workspace.tools.from_space_view3d_mode("OBJECT", create=False)
        if tool is None or tool.idname != tool_state.LOOPS or window.view_layer is None:
            CURSORS.pop(window.as_pointer(), None)
            continue
        disabled = disabled_in(window.view_layer)
        if CURSORS.get(window.as_pointer()) == (tool.idname, disabled):
            continue
        try:
            with bpy.context.temp_override(window=window):
                tools = ToolSelectPanelHelper._tool_class_from_space_type("VIEW_3D")
                item, index = tools._tool_get_by_id(bpy.context, tool.idname)
                if item is None:
                    continue
                cursor = DISABLED if disabled else (item.cursor or "DEFAULT")
                _activate_by_item(bpy.context, "VIEW_3D", item._replace(cursor=cursor), index)
        except Exception:  # noqa: BLE001 - only the cursor is lost, if Blender changes its tool system
            pass
        CURSORS[window.as_pointer()] = (tool.idname, disabled)
    return LOOK_FOR_CURSOR


# The handle of the cursor drawn while a tool of the loops is the active one.
CURSOR = []


def take_cursor():
    while CURSOR:
        bpy.types.WindowManager.draw_cursor_remove(CURSOR.pop())


def put_cursor():
    take_cursor()
    CURSOR.append(bpy.types.WindowManager.draw_cursor_add(draw_cursor, (), "VIEW_3D", "WINDOW"))


@bpy.app.handlers.persistent
@errors.guarded
def file_loaded(*_):
    """The cursor of the tools put back: Blender keeps those drawn on its
    window manager, and a file opened with its interface replaces that one,
    the cursor lost with it, and the tooltips of the column. Opened without,
    the cursor is still there: taken out first, it is not drawn twice."""
    put_cursor()


@errors.guarded
def draw_cursor(mouse):
    """The cursor of the tools (`draw_cursor_hover`), which never raises: it
    is drawn at every move of the mouse, and a mesh the engine takes for no
    surface (its shown shape has no triangle) is nothing to hover."""
    try:
        draw_cursor_hover(mouse)
    except engine.EngineError:
        pass


def draw_cursor_hover(mouse):
    """While a tool of the loops is active and there is a
    mesh to draw on, what a press would do, round the mouse: the circle of
    the snap for Draw (see `draw_snap`), in the colour of the marks to come;
    the circle of the brush for Pull to Hard Edges; the loop that would go, in
    red, for Delete."""
    context = bpy.context
    if not tool_state.drawing() and draw_hover(context, mouse):
        return
    owner = tool_state.target(context)
    tool = tool_state.loop_tool(context)
    if tool_state.drawing() or owner is None or tool is None:
        return
    # The cursor is drawn in the coordinates of the window, the loops are
    # found in those of the region.
    corner = (context.region.x, context.region.y)
    in_region = (mouse[0] - corner[0], mouse[1] - corner[1])
    if tool == draw.OPENCLARE_TL_loop_delete.bl_idname:
        index, screen = draw.loop_pressed(context, owner, in_region, draw.BRUSH_PIXELS)
        if index is not None:
            draw.draw_doomed(context, screen + corner, loops.layer(owner.data).items[index].closed, mouse)
        return
    if (tool in edit.IDS or tool == tool_state.LOOPS) and loops.layer(owner.data).show:
        edit.draw_hover(context, owner, tool, mouse, corner)
        return
    if tool == tool_state.SPLIT and loops.layer(owner.data).show:
        keyboard.draw_split_hover(context, owner, mouse, corner)
        return
    if tool == pull.MODE:
        properties = pull.tool_properties(context)
        if properties is not None:
            overlay.draw_brush(context, mouse, properties.radius, (1.0, 0.6, 0.2, 1.0), pull.LABEL)
        return
    if tool == tool_state.EXTRUDE:
        overlay.draw_brush(context, mouse, pixels.PICK, (1.0, 1.0, 1.0, 1.0), keyboard.extrude_word(owner, in_region, context))
        return
    properties = draw.draw_tool_properties(context)
    if properties is None:
        return
    colour = curve_colour(attributes.marks_of(properties))
    draw.draw_snap(context, mouse, properties.snap_radius, hooks.edge_snap(properties), colour)
    draw.draw_mirror_side(context, owner, mouse, corner, properties)


def tools(shown):
    """The Loops tool put in the toolbar, or taken out (when the add-on
    is)."""
    if shown:
        bpy.utils.register_tool(OPENCLARE_TL_loops, separator=True)
    else:
        bpy.utils.unregister_tool(OPENCLARE_TL_loops)
