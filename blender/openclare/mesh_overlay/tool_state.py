"""The Loops tool as Blender holds it (column.py): whether it is the active
tool, the mode picked in its column and the filter of its header, both kept
on the tool; the mesh it draws on; and where its column is in the region.
Nothing here draws or registers: the modes, the column and its operators are
above it (`draw`, `edit`, `keyboard`, `column`), and each reads the tool
here."""

import bpy

from . import hooks, loops

# The one tool of the loops in the toolbar, and its modes, picked in the
# column beside the toolbar (column.py): what a press does. A mode is kept on
# the tool, in the settings of OPENCLARE_OT_loops_mode.
LOOPS = "openclare.loops"
MODE_OPERATOR = "object.openclare_loops_mode"
MODES = {
    "KEYBOARD": LOOPS, "DRAW": "openclare.loop_draw", "RING": "openclare.loop_ring", "DELETE": "openclare.loop_delete",
    "EDIT": "openclare.loop_edit", "SLIDE": "openclare.loop_slide", "PULL": "openclare.loop_pull", "ADD": "openclare.loop_add",
    "REMOVE": "openclare.loop_remove", "DISSOLVE": "openclare.loop_dissolve", "SIMPLIFY": "openclare.loop_simplify", "EXTRUDE": "openclare.loop_extrude",
    "PIN": "openclare.loop_pin", "SPLIT": "openclare.loop_split",
}
# The modes of the points: Pin (`keyboard.OPENCLARE_TL_loop_pin`), Split and
# Extrude Point.
PIN, SPLIT, EXTRUDE = MODES["PIN"], MODES["SPLIT"], MODES["EXTRUDE"]
# The operator of the clicks of the keyboard mode, whose settings hold the
# pen of its header (`keyboard.OPENCLARE_OT_loops_select`).
SELECT_OPERATOR = "object.openclare_loops_select"
# What the Loops tool works on, as Vertex, Edge, Face in Blender's Edit Mode
# (docs/MESH_OVERLAY.md OUT-05): its points, whole curves, or its pins; kept on the tool
# with its mode.
FILTERS = ("POINTS", "CURVES", "PINS")
# The modes in the order of the column, in blocks by what they act on:
# Select (the keyboard mode, that of the button of the toolbar, lit when the
# tool is taken); the loops; the points; the pins.
BLOCKS = (
    (LOOPS,),
    (MODES["DRAW"], MODES["EDIT"], MODES["RING"], MODES["SLIDE"], MODES["PULL"], MODES["SIMPLIFY"], MODES["DELETE"]),
    (MODES["ADD"], EXTRUDE, MODES["REMOVE"], MODES["DISSOLVE"]),
    (PIN, SPLIT),
)
# The modes that are experimental features of the Alpha level (a prototype,
# broken on many shapes: docs/FEATURES.md): in the column only while the
# host shows those (`hooks.experimental_shown`), drawn in red there.
ALPHA_MODES = frozenset({MODES["PULL"]})
# The column for each filter (FILTERS, docs/MESH_OVERLAY.md OUT-05): Select and Draw
# always, then the modes of what the filter works on.
SHOWN = {
    "POINTS": (BLOCKS[0] + BLOCKS[1][:1], BLOCKS[2]),
    "CURVES": (BLOCKS[0] + BLOCKS[1][:1], BLOCKS[1][1:]),
    "PINS": (BLOCKS[0] + BLOCKS[1][:1], BLOCKS[3]),
}
# The sizes of the column, in widget units of Blender's interface (20 pixels
# at a scale of 1).
BUTTON, GAP, PADDING, SPACE, MARGIN, TEXT = 2.0, 0.15, 0.25, 0.35, 0.3, 3.2
# The modifier keys of a key of the keymaps, in the order `signature` names
# them.
MODIFIERS = ("shift", "ctrl", "alt")
# A stroke under way draws its own circle: the cursor waits. Each modal
# operator of the tools is in it while it runs (`drawing`).
DRAWING = set()


def drawing():
    """Whether an operator of the tools is running: a stroke, a drag, a
    move. One that ended without taking itself out, as an error in its
    invoke would leave it, is dropped here: Blender has freed it, and its
    data says so. Else the column would show no tooltip, and the tools no
    cursor, for the rest of the session. The set is made again: a freed
    operator no longer hashes as it did, and `discard` would not find it."""
    running = []
    for operator in DRAWING:
        try:
            operator.as_pointer()
        except ReferenceError:
            continue
        running.append(operator)
    if len(running) != len(DRAWING):
        DRAWING.clear()
        DRAWING.update(running)
    return bool(DRAWING)


class LoopTool:
    """A mode of the Loops tool (column.py): its name and help in the column,
    its press and keys, the settings of the header. Its icon is drawn by
    glyphs.py."""


def drawable(owner):
    """Whether `owner` is a mesh the tools can draw on: a mesh with faces (a
    mesh of points or edges only has no surface to lay a loop on)."""
    return owner is not None and owner.type == "MESH" and len(owner.data.polygons) > 0


def target(context):
    """The mesh the tools draw on: the active object, if it is a mesh with
    faces and selected; None otherwise."""
    owner = context.active_object
    return owner if drawable(owner) and owner.select_get() else None


def nothing_to_draw_on(mouse):
    """A click of the tools with no selected mesh to draw on: it selects what
    is under the mouse, as a click does, so that a mesh can be chosen, and
    is the tool's: a drag moves nothing."""
    bpy.ops.view3d.select(location=(int(mouse[0]), int(mouse[1])))
    return {"CANCELLED"}


def hidden(operator, owner):
    """Whether the overlay the tools draw in is hidden, which `operator` says:
    no tool draws in it nor takes its curves (docs/MESH_OVERLAY.md CAL-06,
    CAL-11, GES-16)."""
    said = loops.hidden_said(owner.data)
    if said:
        operator.report({"WARNING"}, said)
    return bool(said)


def nothing_taken(operator, context, owner, mouse):
    """A press at `mouse` that took no curve: `operator` says why, where one
    that no tool takes is drawn there (docs/MESH_OVERLAY.md CPT-14)."""
    said = hooks.click_said(context, owner, mouse)
    if said:
        operator.report({"WARNING"}, said)


def active_tool(context):
    """The active tool of Object Mode, or None."""
    workspace = getattr(context, "workspace", None)
    return workspace.tools.from_space_view3d_mode("OBJECT", create=False) if workspace is not None else None


def select_filter(context):
    """What the Loops tool works on: "POINTS", "CURVES" or "PINS"."""
    tool = active_tool(context)
    if tool is None or tool.idname != LOOPS:
        return "POINTS"
    return tool.operator_properties(MODE_OPERATOR).filter


def loop_tool(context):
    """The mode of the Loops tool, if it is the active tool (as
    "openclare.loop_draw"; LOOPS for its keyboard mode); None otherwise."""
    tool = active_tool(context)
    if tool is None:
        return None
    if tool.idname == LOOPS:
        mode = MODES[tool.operator_properties(MODE_OPERATOR).mode]
        # A mode picked while it was shown, hidden since: Select.
        return mode if mode_shown(mode) else LOOPS
    # A mode given as the tool itself (bench/tools_profile.py).
    return tool.idname if tool.idname in MODES.values() else None


def pen_mode(context):
    """What a plain click or lasso of the keyboard mode does to the choice,
    as the header says (docs/MESH_OVERLAY.md SEL-06): SET, EXTEND or SUBTRACT, the
    buttons of Blender's select tools, for a pen that holds no key."""
    tool = active_tool(context)
    if tool is None or tool.idname != LOOPS:
        return "SET"
    return tool.operator_properties(SELECT_OPERATOR).pen_mode


def other_mode(context, event, modes):
    """Whether a press on the Loops tool is not for `modes`: for another of
    its modes, or for its column. The operator lets it pass to the next."""
    tool = active_tool(context)
    area, region = context.area, context.region
    if tool is None or tool.idname != LOOPS or area is None or area.type != "VIEW_3D":
        return False
    if region is None or region.type != "WINDOW":
        return False
    if column_hit(context, (event.mouse_region_x, event.mouse_region_y)) is not None:
        return True
    return loop_tool(context) not in modes


def mode_shown(idname):
    """Whether the mode `idname` is in the column: an Alpha one only while
    the host shows the Alpha features."""
    return idname not in ALPHA_MODES or hooks.experimental_shown()


def blocks(context):
    """The blocks of the column (modes by their ids) as the filter of the
    tool shows them, the Alpha modes left out while they are hidden."""
    return tuple(tuple(mode for mode in block if mode_shown(mode)) for block in SHOWN[select_filter(context)])


def filter_for(idname):
    """The first filter whose column shows the mode `idname`."""
    return next(key for key in FILTERS if any(idname in block for block in SHOWN[key]))


def unit(context):
    return 20.0 * context.preferences.system.ui_scale


def column_shown(context):
    """Whether the column is drawn: the Loops tool is the active tool of
    Object Mode, in a 3D viewport in Object Mode."""
    tool = active_tool(context)
    return (tool is not None and tool.idname == LOOPS and context.mode == "OBJECT"
            and context.area is not None and context.area.type == "VIEW_3D")


def column_layout(context, region=None):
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
            buttons.append((mode, x + PADDING * size, y, BUTTON * size))
            y -= GAP * size
    y += GAP * size - PADDING * size
    width = (BUTTON + 2 * PADDING) * size
    return (x, y, width, top - MARGIN * size - y), buttons


def column_hit(context, mouse):
    """The mode of the button under `mouse` (in the region), the column
    itself ("") if it is between buttons, or None outside it."""
    if not column_shown(context) or context.region is None or context.region.type != "WINDOW":
        return None
    (x, y, width, height), buttons = column_layout(context)
    if not (x <= mouse[0] <= x + width and y <= mouse[1] <= y + height):
        return None
    for mode, left, bottom, size in buttons:
        if left <= mouse[0] <= left + size and bottom <= mouse[1] <= bottom + size:
            return mode
    return ""


def signature(event):
    """An event of a keymap as a word: "E:PRESS", "LEFTMOUSE:CLICK:ctrl"."""
    return ":".join([event["type"], event["value"]] + [key for key in MODIFIERS if event.get(key)])
