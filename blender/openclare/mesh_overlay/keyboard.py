"""The keyboard mode of the Loops tool: the mode of its button in the
toolbar, no mode of the column lit. The loops are edited with the keys of
Blender's curves in Edit Mode, the keymap of the tool coming before that of
Object Mode while it is active:

- a click on a control point chooses it, Shift+click adds or takes it away,
  a click on the line chooses the whole loop, a click on nothing chooses
  none; A chooses every point, Alt+A none. A press and a drag moves what is
  pressed, as Edit Loop does.
- G moves the points chosen on the surface, R turns them round their middle
  and S scales them from it; on one point alone, R and S turn and scale its
  handles. The mouse moves them on the screen, each is laid back on the
  surface under it. A click or Enter keeps it, Esc or the right button puts
  it back.
- X or Delete deletes the points chosen; a loop left with fewer than two, or
  all chosen, goes.
- Ctrl+click, as in Blender: with nothing chosen, a new point alone where
  clicked; with a point chosen, an extrusion from it to the click (from an
  end, the loop goes on; from inside a loop, a new loop pinned to it).
  Alt+click puts a point on the loop clicked. E extrudes from the point
  chosen, the new point following the mouse until a click (docs/MESH_OVERLAY.md EXT-04).
- V sets the type of the handles, as in Edit Loop.
- A drag from nothing draws a lasso: the points inside are chosen, Shift
  adds them, Ctrl takes them away.
- P then a lasso pins what it takes (`pins`): only points are pinned, made
  one place. Two points; a point and a loop running through it, a point put
  on the loop there; two loops crossing in it, a point put in each at the
  crossing. Alt+P unpins the points chosen.
- F joins two points chosen (docs/MESH_OVERLAY.md CON-15): the two ends of a loop
  close it; of two loops, the loop of one is completed by a new point at
  the other, pinned with it.

The points chosen are kept while Blender runs, not in the file.
"""

import math

import bpy
import gpu
import numpy
from gpu_extras.batch import batch_for_shader

from ..base import bezier, errors, mesh_surface, pixels
from . import (
    attributes, edit, edit_session, hooks, loops, mirror, moving, overlay, picking, pin_cycles, pins, point_edits, radius,
    rollback, selection,
    tool_state,
)


def in_keyboard_mode(context, event):
    """Whether a press or a key is for the keys of the curves: not on the
    column; a plain left press or click only in the keyboard mode, every
    other key and click in any mode (docs/MESH_OVERLAY.md GES-02), as the tool hands
    them on (`keyboard.OPENCLARE_OT_loops_key`)."""
    tool = tool_state.active_tool(context)
    if tool is None or tool.idname != tool_state.LOOPS:
        return True
    plain = event.type == "LEFTMOUSE" and not (event.shift or event.ctrl or event.alt or event.oskey)
    return not tool_state.other_mode(context, event, {tool_state.LOOPS} if plain else set(tool_state.MODES.values()))


def alt_click_emulated(context):
    """Whether Blender turns Alt+click into a middle click before the tool
    sees it: Emulate 3 Button Mouse on, with Alt (Preferences > Input). With
    the OS key, Alt+click comes through as it is."""
    inputs = context.preferences.inputs
    return inputs.use_mouse_emulate_3_button and inputs.mouse_emulate_3_button_modifier == "ALT"


class OPENCLARE_OT_loops_middle_click(bpy.types.Operator):
    """Alt+click when Emulate 3 Button Mouse makes it a middle click: on a curve or a soft pin, a click there does what
Alt+click does; a drag, or a press elsewhere, turns the view as before"""

    bl_idname = "object.openclare_loops_middle_click"
    bl_label = "Alt+Click (Emulated Middle Click)"
    bl_options = {"INTERNAL"}

    def invoke(self, context, event):
        if not alt_click_emulated(context) or not in_keyboard_mode(context, event):
            return {"PASS_THROUGH"}
        owner = tool_state.target(context)
        if owner is None:
            return {"PASS_THROUGH"}
        mouse = (event.mouse_region_x, event.mouse_region_y)
        on_line = picking.pick(context, owner, mouse, ("LINE",)) is not None
        near_pin = any(
            (at := pixels.to_screen(context, owner, soft)) is not None and math.dist((at.x, at.y), mouse) <= pixels.PICK
            for soft in pins.soft_pins(owner))
        if not (on_line or near_pin):
            return {"PASS_THROUGH"}
        self.press = mouse
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        mouse = (event.mouse_region_x, event.mouse_region_y)
        if event.type == "MOUSEMOVE" and math.dist(mouse, self.press) > context.preferences.inputs.drag_threshold_mouse:
            # A drag: the view turns, as Alt+drag does with the emulation.
            bpy.ops.view3d.rotate("INVOKE_DEFAULT")
            return {"FINISHED"}
        if event.type == "MIDDLEMOUSE" and event.value == "RELEASE":
            done = bpy.ops.object.openclare_loops_add("INVOKE_DEFAULT", True, on_line=True)
            return {"FINISHED"} if "FINISHED" in done else {"CANCELLED"}
        if event.type in {"ESC", "RIGHTMOUSE"}:
            return {"CANCELLED"}
        return {"RUNNING_MODAL"}


class OPENCLARE_OT_loops_select(bpy.types.Operator):
    """Choose the control point clicked, or the whole curve if its line is clicked, or none"""

    bl_idname = "object.openclare_loops_select"
    bl_label = "Select Curve Points"
    bl_options = {"REGISTER"}

    extend: bpy.props.BoolProperty(name="Extend", description="Add to the points chosen, or take away", default=False,
                                   options={"SKIP_SAVE"})
    pen_mode: bpy.props.EnumProperty(
        name="Mode",
        description="What a click or a lasso does to the points chosen; Shift and Ctrl held still add and take away",
        items=[("SET", "Set", "A new choice", "SELECT_SET", 0),
               ("EXTEND", "Extend", "Add to the points chosen", "SELECT_EXTEND", 1),
               ("SUBTRACT", "Subtract", "Take away from the points chosen", "SELECT_SUBTRACT", 2)],
        default="SET")

    def invoke(self, context, event):
        if not in_keyboard_mode(context, event):
            return {"PASS_THROUGH"}
        owner = tool_state.target(context)
        mouse = (event.mouse_region_x, event.mouse_region_y)
        if owner is None:
            return tool_state.nothing_to_draw_on(mouse)
        kind = tool_state.select_filter(context)
        found = picking.take(context, owner, mouse, ("POINT",) if kind == "PINS" else ("POINT", "LINE"))
        if found is not None and kind == "CURVES":
            # A click on a point of a curve takes the curve whole.
            found = ("LINE",) + tuple(found[1:])
        elif found is not None and kind == "PINS" and not selection.is_pinned(loops.layer(owner.data).items[found[1]].controls[found[2]]):
            found = None
        # Shift toggles; with no key held, the header's mode (a pen).
        mode = "TOGGLE" if self.extend else tool_state.pen_mode(context)
        now = {} if mode == "SET" else selection.chosen(owner)
        if found is None:
            tool_state.nothing_taken(self, context, owner, mouse)
            selection.choose(owner, now)
            return {"FINISHED"}
        selection.click_choose(owner, found, mode, now)
        return {"FINISHED"}


class OPENCLARE_OT_loops_select_all(bpy.types.Operator):
    """Choose every control point of the curves shown, or none"""

    bl_idname = "object.openclare_loops_select_all"
    bl_label = "Select All Curve Points"
    bl_options = {"REGISTER"}

    action: bpy.props.EnumProperty(items=[("SELECT", "Select", ""), ("DESELECT", "Deselect", ""),
                                          ("INVERT", "Invert", "")], default="SELECT")

    def execute(self, context):
        owner = tool_state.target(context)
        if owner is None:
            return {"CANCELLED"}
        if tool_state.hidden(self, owner):
            return {"CANCELLED"}
        items = loops.layer(owner.data).items
        if self.action != "DESELECT":
            for k, loop in enumerate(items):
                if loops.visible(loop):
                    edit_session.give_points(context, owner, k)
        every = selection.filtered(owner, {k: set(range(len(loop.controls))) for k, loop in enumerate(items) if loops.visible(loop)},
                         tool_state.select_filter(context))
        if self.action == "SELECT":
            selection.choose(owner, every)
        elif self.action == "INVERT":
            now = selection.chosen(owner)
            selection.choose(owner, {k: points - now.get(k, set()) for k, points in every.items()})
        else:
            selection.choose(owner, {})
        return {"FINISHED"}


class OPENCLARE_OT_loops_select_linked(bpy.types.Operator):
    """Choose every point of the curves that hold a point chosen (Ctrl L); or, L, of the curve under the mouse, Shift L
taking them away"""

    bl_idname = "object.openclare_loops_select_linked"
    bl_label = "Select Linked Curve Points"
    bl_options = {"REGISTER"}

    pick: bpy.props.BoolProperty(name="Under the Mouse", default=False, options={"SKIP_SAVE"})
    deselect: bpy.props.BoolProperty(name="Deselect", default=False, options={"SKIP_SAVE"})

    def invoke(self, context, event):
        self.mouse = (event.mouse_region_x, event.mouse_region_y)
        return self.execute(context)

    def execute(self, context):
        owner = tool_state.target(context)
        if owner is None:
            return {"CANCELLED"}
        items = loops.layer(owner.data).items
        now = selection.chosen(owner)
        if not self.pick:
            selection.choose(owner, {k: set(range(len(items[k].controls))) for k in now})
            return {"FINISHED"}
        found = picking.take(context, owner, getattr(self, "mouse", (0, 0)), ("POINT", "LINE"))
        if found is None:
            self.report({"WARNING"}, "Select Linked: point at a curve")
            return {"CANCELLED"}
        k = found[1]
        if self.deselect:
            now.pop(k, None)
        else:
            now[k] = set(range(len(items[k].controls)))
        selection.choose(owner, now)
        return {"FINISHED"}


class OPENCLARE_OT_loops_cyclic(bpy.types.Operator):
    """Close the curves of the points chosen, or open those that are closed, as Blender's Toggle Cyclic (Alt C)"""

    bl_idname = "object.openclare_loops_cyclic"
    bl_label = "Toggle Cyclic"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        owner = tool_state.target(context)
        if owner is None or not selection.chosen(owner):
            self.report({"WARNING"}, "Toggle Cyclic: choose a point of the curve")
            return {"CANCELLED"}
        done_any, before = False, rollback.Kept(owner)
        for k in sorted(edit_session.settled_sides(context, owner, selection.chosen(owner))):
            session = edit_session.Session(context, owner, k)
            if not session.curve:
                continue
            if not session.closed and len(session.curve) < 3:
                self.report({"WARNING"}, "Toggle Cyclic: a curve of two points cannot close")
                continue
            session.closed = not session.closed
            done_any |= session.take(session.curve)
        if not done_any:
            before.put_back()
        loops.redraw_views()
        return {"FINISHED"} if done_any else {"CANCELLED"}


# The items of the menu of the marks, kept: Blender reads the strings of the
# items a function gives after it returns.
# Blender keeps pointers to the strings of the items a callback returns,
# not the strings: a list once returned is kept for good, never changed in
# place, or Blender reads freed memory and may crash.
MARK_ITEMS = {}


def mark_items(_self, _context):
    """The marks declared (`attributes`), each by its name in capitals."""
    items = tuple((one.name.upper(), one.label, one.description) for one in attributes.marks())
    return MARK_ITEMS.setdefault(items, list(items))


class OPENCLARE_OT_loops_mark(bpy.types.Operator):
    """Mark the curves of the points chosen, or clear the mark, as Blender's Mark Sharp and Mark Seam"""

    bl_idname = "object.openclare_loops_mark"
    bl_label = "Mark Curves"
    bl_options = {"REGISTER", "UNDO"}

    mark: bpy.props.EnumProperty(name="Mark", items=mark_items)
    clear: bpy.props.BoolProperty(name="Clear", description="Take the mark away")

    def execute(self, context):
        owner = tool_state.target(context)
        found = selection.chosen(owner) if owner is not None else {}
        if not found:
            self.report({"WARNING"}, "Mark: choose a point of each curve to mark")
            return {"CANCELLED"}
        name = self.mark.lower()
        items = loops.layer(owner.data).items
        for k in found:
            setattr(items[k], name, not self.clear)
        count = len(found)
        word = self.mark.title()
        self.report({"INFO"}, f"{'Cleared' if self.clear else 'Marked'} {word} on {count} curve{'s' if count != 1 else ''}")
        loops.redraw_views()
        return {"FINISHED"}


class OPENCLARE_MT_loops_mark(bpy.types.Menu):
    """The marks of the curves of the points chosen, as Blender's Edge menu (Ctrl E)"""

    bl_label = "Mark"
    bl_idname = "OPENCLARE_MT_loops_mark"

    def draw(self, context):
        layout = self.layout
        # As Blender's Edge menu lists its marks, Seam before Sharp: the
        # last declared first; the icon on Mark alone.
        for k, mark in enumerate(reversed(attributes.marks())):
            if k:
                layout.separator()
            for clear in (False, True):
                one = layout.operator(OPENCLARE_OT_loops_mark.bl_idname,
                                      text=f"{'Clear' if clear else 'Mark'} {mark.label}",
                                      icon="NONE" if clear else mark.icon)
                one.mark, one.clear = mark.name.upper(), clear


class OPENCLARE_OT_loops_transform_button(bpy.types.Operator):
    """Move, turn or scale the points chosen from a button: the pen moves them, a tap keeps, the side button puts
back"""

    bl_idname = "object.openclare_loops_transform_button"
    bl_label = "Transform from the Header"
    bl_options = {"INTERNAL"}

    kind: bpy.props.EnumProperty(items=[("MOVE", "Move", ""), ("ROTATE", "Rotate", ""), ("SCALE", "Scale", "")],
                                 default="MOVE", options={"SKIP_SAVE"})

    def invoke(self, context, event):
        owner = tool_state.target(context)
        if owner is None or not selection.chosen(owner):
            self.report({"WARNING"}, "Choose the points first")
            return {"CANCELLED"}
        area = context.area
        region = next((region for region in area.regions if region.type == "WINDOW"), None) if area else None
        if region is None:
            return {"CANCELLED"}
        # Run in the viewport, the mouse read there, not in the header.
        with context.temp_override(area=area, region=region):
            return bpy.ops.object.openclare_loops_transform("INVOKE_DEFAULT", kind=self.kind)


def placed(kind, at, middle, mouse, start):
    """Where a point at `at` on the screen goes as the mouse goes from
    `start` to `mouse`: moved with it, turned round `middle`, or scaled from
    it."""
    if kind == "MOVE":
        return (at[0] + mouse[0] - start[0], at[1] + mouse[1] - start[1])
    if kind == "ROTATE":
        angle = (math.atan2(mouse[1] - middle[1], mouse[0] - middle[0])
                 - math.atan2(start[1] - middle[1], start[0] - middle[0]))
        x, y = at[0] - middle[0], at[1] - middle[1]
        return (middle[0] + x * math.cos(angle) - y * math.sin(angle), middle[1] + x * math.sin(angle) + y * math.cos(angle))
    was = math.dist(start, middle)
    ratio = math.dist(mouse, middle) / was if was > 1e-6 else 1.0
    return (middle[0] + (at[0] - middle[0]) * ratio, middle[1] + (at[1] - middle[1]) * ratio)


class OPENCLARE_OT_loops_transform(bpy.types.Operator):
    """Move, turn or scale the control points chosen on the surface, as G, R and S do"""

    bl_idname = "object.openclare_loops_transform"
    bl_label = "Transform Curve Points"
    bl_options = {"REGISTER", "UNDO"}

    kind: bpy.props.EnumProperty(
        items=[("MOVE", "Move", ""), ("ROTATE", "Rotate", ""), ("SCALE", "Scale", "")], default="MOVE",
        options={"SKIP_SAVE"})
    # A point just put at an end (E): it follows the mouse from where it is.
    follow: bpy.props.BoolProperty(default=False, options={"SKIP_SAVE", "HIDDEN"})

    def invoke(self, context, event):
        if not in_keyboard_mode(context, event):
            return {"PASS_THROUGH"}
        mouse = (event.mouse_region_x, event.mouse_region_y)
        owner = tool_state.target(context)
        if owner is None:
            return {"CANCELLED"}
        if tool_state.hidden(self, owner):
            return {"CANCELLED"}
        found = selection.chosen(owner)
        if not found:
            pressed = picking.take(context, owner, mouse, ("POINT",))
            if pressed is None:
                return {"CANCELLED"}
            found = {pressed[1]: {pressed[2]}}
            selection.choose(owner, found)
        self.owner, self.start = owner, mouse
        alone = sum(map(len, found.values())) == 1
        turned = alone and self.kind != "MOVE" and not self.follow
        self.moving = moving.Moving(context, owner, found if turned or self.follow else moving.with_pins(owner, found))
        self.tree = self.moving.tree
        every = self.moving.ats()
        if not every:
            return {"CANCELLED"}
        self.handles = None
        if turned:
            # One point alone: R and S turn and scale its handles.
            session, ats = self.moving.sessions[0]
            n = next(iter(ats))
            ends = picking.handle_ends(context, owner, session.loop, [n])[n]
            self.handles = (n, [moving.screen(context, owner, end) if end is not None else None for end in ends])
        self.middle = (sum(at[0] for at in every) / len(every), sum(at[1] for at in every) / len(every))
        tool_state.DRAWING.add(self)
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def apply(self, context, mouse):
        """The points after the mouse has gone to `mouse`: whether every loop
        could be laid."""
        if self.handles is None:
            move = (lambda curve, _closed, n, place, surface: pins.led(curve, n, place, surface)) if self.follow else None
            return self.moving.to(context, lambda at: placed(self.kind, at, self.middle, mouse, self.start), move=move)
        session = self.moving.sessions[0][0]
        n, ends = self.handles
        n = session.where(n)
        if n is None:
            return False
        curve, closed = session.start, session.closed
        point = curve[n][0]
        middle = moving.screen(context, self.owner, point) or self.middle
        for side, end in zip((1, 2), ends):
            if end is None:
                continue
            place = pixels.hit(context, self.owner, self.tree, placed(self.kind, end, middle, mouse, self.start))
            arm = session.paper.log(point, tuple(place)) if place is not None else None
            if arm is not None and bezier.norm(arm) > 1e-12:
                curve = bezier.handle_moved(curve, closed, n, side, bezier.add(point, arm), session.surface)
        return session.take(curve, hurried=True)

    def modal(self, context, event):
        if event.type == "MOUSEMOVE":
            mouse = (event.mouse_region_x, event.mouse_region_y)
            laid = self.apply(context, mouse)
            words = {"MOVE": "Move", "ROTATE": "Rotate", "SCALE": "Scale"}[self.kind]
            context.workspace.status_text_set(
                edit.TORN if not laid else f"{words}: click or Enter to keep, Esc to put back")
            loops.redraw_views()
            return {"RUNNING_MODAL"}
        if event.value == "PRESS" and event.type in {"LEFTMOUSE", "RET", "NUMPAD_ENTER", "SPACE"}:
            self.stop(context)
            if self.follow:
                # E: each new point that landed on a point, the connection rule.
                project = loops.layer(self.owner.data)
                new = {project.items[session.index].controls[n].id for session, ats in self.moving.sessions for n in ats}
                land_new(self, context, self.owner, new)
            return {"FINISHED"}
        if event.value == "PRESS" and event.type in {"ESC", "RIGHTMOUSE"}:
            self.moving.put_back()
            self.stop(context)
            return {"CANCELLED"}
        return {"RUNNING_MODAL"}

    def stop(self, context):
        tool_state.DRAWING.discard(self)
        context.workspace.status_text_set(None)
        loops.redraw_views()

    def cancel(self, context):
        """Ended by Blender: what it shows goes; the curves are left as they
        are, their data maybe gone already."""
        self.stop(context)


NOTHING_TO_SPLIT = "Split: no point chosen is pinned or inside a curve (an end cannot split it)"


def split_said(operator, context, owner, found):
    """`found` split (`point_edits.split_chosen`), its words or why nothing
    was done reported. {"FINISHED"} or {"CANCELLED"}."""
    try:
        said = point_edits.split_chosen(context, owner, found)
    except pins.Refused as why:
        operator.report({"WARNING"}, str(why))
        return {"CANCELLED"}
    if said is None:
        operator.report({"WARNING"}, NOTHING_TO_SPLIT)
        return {"CANCELLED"}
    operator.report({"INFO"}, said)
    return {"FINISHED"}


class OPENCLARE_OT_loops_split(bpy.types.Operator):
    """Detach the points chosen, as Blender's Split: a pinned point unpinned, a curve cut in two at any other point
    that is not an end"""

    bl_idname = "object.openclare_loops_split"
    bl_label = "Split Curve Points"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        owner = tool_state.target(context)
        if owner is None or not selection.chosen(owner):
            return {"CANCELLED"}
        return split_said(self, context, owner, selection.chosen(owner))


def split_word(owner, k, n):
    """What a click of Split does to point n of loop k: "Unpin point", "Split
    loop", or None for an end that is not pinned."""
    loop = loops.layer(owner.data).items[k]
    if not len(loop.controls):
        # An end of a line with no control points yet (`picking.points_shown`).
        return None
    control = loop.controls[n]
    if control.pin_kind or control.mirror_axis:
        return "Unpin point"
    if loop.closed and len(loop.points) > 2 or 0 < n < len(loop.controls) - 1:
        return "Split curve"
    return None


class OPENCLARE_OT_loop_split_click(bpy.types.Operator):
    """Click a point: unpinned if it is pinned, else the curve split there"""

    bl_idname = "object.openclare_loop_split_click"
    bl_label = "Split by Clicking"
    bl_options = {"REGISTER", "UNDO"}

    def invoke(self, context, event):
        if tool_state.other_mode(context, event, {tool_state.SPLIT}):
            return {"PASS_THROUGH"}
        owner = tool_state.target(context)
        if owner is None:
            return {"PASS_THROUGH"}
        mouse = (event.mouse_region_x, event.mouse_region_y)
        found = picking.take(context, owner, mouse, ("POINT",))
        if found is None:
            tool_state.nothing_taken(self, context, owner, mouse)
            return {"CANCELLED"}
        _, k, n = found
        if split_word(owner, k, n) is None:
            self.report({"WARNING"}, "Split: an end that is not pinned cannot split its curve")
            return {"CANCELLED"}
        return split_said(self, context, owner, {k: {n}})


def draw_split_hover(context, owner, mouse, corner):
    """In the Split mode, the point under the mouse ringed, with what a click
    would do to it."""
    found = picking.pick(context, owner, (mouse[0] - corner[0], mouse[1] - corner[1]), ("POINT",))
    if found is None:
        return
    word = split_word(owner, found[1], found[2])
    if word is not None:
        overlay.draw_brush(context, mouse, pixels.PICK, overlay.PINNED if word == "Unpin point" else (1.0, 1.0, 1.0, 1.0), word)


class OPENCLARE_OT_loops_delete(bpy.types.Operator):
    """Delete the control points chosen and their segments: a curve is cut there, a closed one opened; a piece left
    with fewer than two points goes"""

    bl_idname = "object.openclare_loops_delete"
    bl_label = "Delete Curve Points"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        return point_edits.take_away(self, context, point_edits.delete_points)


class OPENCLARE_OT_loops_dissolve(bpy.types.Operator):
    """Dissolve the control points chosen, as Blender's Dissolve Vertices: the curve keeps its line, the handles of
    the points left fitted to it; their pins go with them"""

    bl_idname = "object.openclare_loops_dissolve"
    bl_label = "Dissolve Curve Points"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        return point_edits.take_away(self, context, point_edits.dissolve_points)


def landing(context, owner, point):
    """How near a point must land on another to meet it: the pixels a press
    takes (`pixels.PICK`), in the space of the object, where it is."""
    co = tuple(loops.layer(owner.data).items[point[0]].controls[point[1]].co)
    return pixels.PICK * pixels.pixel_at(context, owner, co)


def land_new(operator, context, owner, ids):
    """The connection rule for each point just extruded, of the ids `ids`
    (docs/MESH_OVERLAY.md CON-06): by their ids, as a point landed may close or merge loops.
    What it made stays chosen."""
    project = loops.layer(owner.data)
    met = set()
    for one in ids:
        where = pin_cycles.by_id(project).get(one)
        if where is not None:
            point = where[:2]
            done(operator, pins.land, context, owner, point, landing(context, owner, point), met)
    there = pin_cycles.by_id(project)
    selection.choose_ids(owner, ids if all(one in there for one in ids) else ids | met)


def done(operator, action, *arguments):
    """`action` run, its words or why it was refused reported: the one way
    the pins' gestures end. {"FINISHED"} or {"CANCELLED"}."""
    try:
        said = action(*arguments)
    except pins.Refused as why:
        operator.report({"WARNING"}, str(why))
        return {"CANCELLED"}
    if isinstance(said, str):
        operator.report({"INFO"}, said)
    loops.redraw_views()
    return {"FINISHED"}


class OPENCLARE_OT_loops_add(bpy.types.Operator):
    """Ctrl+click: a new point where clicked if none is chosen, or the points chosen extruded to the click, as E;
Alt+click: a point on the curve clicked (docs/MESH_OVERLAY.md EDI-10)"""

    bl_idname = "object.openclare_loops_add"
    bl_label = "Add Curve Point"
    bl_options = {"REGISTER", "UNDO"}

    # E: the new points then follow the mouse, instead of going to the click.
    extrude: bpy.props.BoolProperty(default=False, options={"SKIP_SAVE", "HIDDEN"})
    # Alt+click: a point on the loop clicked, nothing else.
    on_line: bpy.props.BoolProperty(default=False, options={"SKIP_SAVE", "HIDDEN"})

    def invoke(self, context, event):
        if not in_keyboard_mode(context, event) and tool_state.loop_tool(context) != tool_state.EXTRUDE:
            return {"PASS_THROUGH"}
        mouse = (event.mouse_region_x, event.mouse_region_y)
        owner = tool_state.target(context)
        if owner is None or tool_state.hidden(self, owner):
            return {"CANCELLED"}
        place = pixels.hit(context, owner, mesh_surface.surface_tree(context, owner), mouse)
        if self.on_line:
            return done(self, self.on_loop, context, owner, mouse, place)
        if not self.extrude and not selection.chosen(owner):
            # Nothing chosen: a point alone, a new loop to extrude from.
            if place is None:
                return {"CANCELLED"}
            if mirror.on_image(owner, tuple(place)):
                # On the side of the mirror's images: nothing is drawn there.
                self.report({"WARNING"}, mirror.refusal(owner))
                return {"CANCELLED"}
            point = (point_edits.lone_point(owner, place), 0)
            self.show(owner, point)
            # Near the cut of the mirror: on it (docs/MESH_OVERLAY.md MIR-16).
            return done(self, pins.land_on_mirror, context, owner, point, landing(context, owner, point))
        if not self.extrude and place is None:
            return {"CANCELLED"}
        return self.extrude_chosen(context, owner, None if self.extrude else mouse)

    def extrude_chosen(self, context, owner, mouse):
        """The one extrusion of Ctrl+click and E (docs/MESH_OVERLAY.md): every
        point chosen extruded, the points of one pin once. With `mouse`, the
        new points go there, their middle under it; without, they follow it."""
        project = loops.layer(owner.data)
        found = selection.chosen(owner)
        if not found:
            self.report({"WARNING"}, "Choose a point first")
            return {"CANCELLED"}
        loops.give_ids(project)
        # By their ids, as an extrusion from a start moves the points after
        # it; the ends first, to be the ones extruded of a pin chosen.
        sources = sorted(((k, n) for k, points in found.items() for n in points),
                         key=lambda point: not pins.is_end(owner, *point))
        places, ids = [], []
        for k, n in sources:
            co = tuple(project.items[k].controls[n].co)
            if not any(pins.same_place(co, other) for other in places):
                places.append(co)
                ids.append(project.items[k].controls[n].id)
        targets = [None] * len(ids) if mouse is None else self.targets(context, owner, places, mouse)
        made, refused = set(), None
        for one, target in zip(ids, targets):
            source = pin_cycles.by_id(project).get(one)
            if source is None or (mouse is not None and target is None):
                continue
            try:
                k, n = pins.extrude(context, owner, *source[:2], target)
            except pins.Refused as why:
                refused = why
                continue
            made.add(project.items[k].controls[n].id)
        if refused is not None:
            self.report({"WARNING"}, str(refused))
        if not made:
            return {"CANCELLED"}
        selection.choose_ids(owner, made)
        if mouse is None:
            bpy.ops.object.openclare_loops_transform("INVOKE_DEFAULT", kind="MOVE", follow=True)
        else:
            land_new(self, context, owner, made)
        loops.redraw_views()
        return {"FINISHED"}

    @staticmethod
    def targets(context, owner, places, mouse):
        """Where the points extruded from `places` go on a click at `mouse`:
        as on the screen, moved together, their middle to the mouse; None off
        the object."""
        tree = mesh_surface.surface_tree(context, owner)
        ats = [moving.screen(context, owner, place) for place in places]
        seen = [at for at in ats if at is not None]
        if not seen:
            return [None] * len(places)
        middle = (sum(at[0] for at in seen) / len(seen), sum(at[1] for at in seen) / len(seen))
        return [None if at is None else pixels.hit(context, owner, tree, placed("MOVE", at, middle, mouse, middle))
                for at in ats]

    @staticmethod
    def show(owner, point):
        project = loops.layer(owner.data)
        loops.put(project, "active", point[0])
        loops.put(project, "control", point[1])
        selection.choose(owner, {point[0]: {point[1]}})

    def on_loop(self, context, owner, mouse, place):
        """Alt+click (docs/MESH_OVERLAY.md EDI-10, EDI-11): a point on the loop
        clicked; on a soft pin, the curves pinned there. What is chosen does
        not count."""
        for soft in pins.soft_pins(owner):
            at = pixels.to_screen(context, owner, soft)
            if at is not None and math.dist((at.x, at.y), mouse) <= pixels.PICK:
                lines = [k for k, loop in enumerate(loops.layer(owner.data).items)
                         if loops.visible(loop) and len(loop.points) >= 2
                         and min(math.dist(soft, tuple(point)) for point in loops.points_of(loop)) < 2.0 * mesh_surface.step_of(owner)]
                met = set()
                words = pins.pin_inside(context, owner, {}, lines[:2],
                                        lambda at: math.dist(at, soft) < mesh_surface.step_of(owner), met)
                selection.choose_ids(owner, met)
                return words
        found = picking.pick(context, owner, mouse, ("LINE",))
        if found is None or place is None:
            raise pins.Refused("Alt+click on a curve, or on a soft pin")
        point, words = pins.alt_click(context, owner, found[1], place)
        self.show(owner, point)
        return words


class OPENCLARE_OT_loops_join(bpy.types.Operator):
    """Join two points chosen (docs/MESH_OVERLAY.md CON-15): the two ends of a curve close it; of two curves, the curve of one is
completed by a new point at the other, pinned with it"""

    bl_idname = "object.openclare_loops_join"
    bl_label = "Join Curve Points"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        owner = tool_state.target(context)
        if owner is None or tool_state.hidden(self, owner):
            return {"CANCELLED"}
        taken = sorted((k, n) for k, points in selection.chosen(owner).items() for n in points)
        project = loops.layer(owner.data)
        # The point of the loop edited last first: its loop is completed.
        taken.sort(key=lambda point: point[0] != project.active)
        # What the join makes: the points joined and those it puts in.
        met, first_new = selection.chosen_ids(owner), project.next_id
        if len(taken) == 2:
            made = done(self, pins.join, context, owner, *taken)
        else:
            made = done(self, pins.pin_inside, context, owner, selection.chosen(owner), [], None)
        if made == {"FINISHED"}:
            selection.choose_ids(owner, met | set(range(first_new, loops.layer(owner.data).next_id)))
        return made


class OPENCLARE_OT_loops_unpin(bpy.types.Operator):
    """Take the pins of the points chosen away: they no longer hold on a point or a curve"""

    bl_idname = "object.openclare_loops_unpin"
    bl_label = "Unpin Curve Points"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        owner = tool_state.target(context)
        if owner is None:
            return {"CANCELLED"}
        count = pins.unpin_chosen(owner, selection.chosen(owner))
        if not count:
            self.report({"WARNING"}, "None of the points chosen is pinned")
            return {"CANCELLED"}
        self.report({"INFO"}, f"Unpinned {count} point{'s' if count != 1 else ''}")
        loops.redraw_views()
        return {"FINISHED"}


def inside(point, polygon):
    """Whether `point` (x, y) is inside `polygon`, a list of (x, y), by the
    even-odd rule."""
    x, y = point
    count, j = False, len(polygon) - 1
    for i in range(len(polygon)):
        (xi, yi), (xj, yj) = polygon[i], polygon[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            count = not count
        j = i
    return count


PIN_WAITING = "Pin: drag a lasso round two points, a point and a curve, or a crossing; Esc gives up"


class OPENCLARE_OT_loops_lasso(bpy.types.Operator):
    """Choose the control points inside a lasso drawn from nothing: Shift adds them, Ctrl takes them away. P, or the
Pin mode: pin what the lasso takes"""

    bl_idname = "object.openclare_loops_lasso"
    bl_label = "Lasso Select Curve Points"
    bl_options = {"REGISTER", "UNDO"}

    mode: bpy.props.EnumProperty(
        items=[("SET", "Set", ""), ("ADD", "Add", ""), ("SUB", "Subtract", ""), ("PIN", "Pin", "")], default="SET",
        options={"SKIP_SAVE"})
    # P: the lasso begins at the next press, not at a drag already under way.
    wait: bpy.props.BoolProperty(default=False, options={"SKIP_SAVE", "HIDDEN"})

    def invoke(self, context, event):
        if tool_state.other_mode(context, event, {tool_state.LOOPS, tool_state.PIN}):
            return {"PASS_THROUGH"}
        owner = tool_state.target(context)
        if owner is None:
            return {"PASS_THROUGH"}
        if tool_state.hidden(self, owner):
            return {"CANCELLED"}
        self.owner = owner
        if self.mode == "SET":
            # No key held: the header's mode (a pen).
            self.mode = {"EXTEND": "ADD", "SUBTRACT": "SUB"}.get(tool_state.pen_mode(context), "SET")
        if tool_state.loop_tool(context) == tool_state.PIN:
            # The keymap gives a plain press no settings: the mode says it.
            self.mode = "PIN"
        elif event.value == "PRESS" and not self.wait:
            return {"PASS_THROUGH"}
        if self.wait:
            self.path = []
            context.workspace.status_text_set(PIN_WAITING)
        elif event.value == "PRESS":
            self.path = [(event.mouse_region_x, event.mouse_region_y)]
        else:
            # From where the drag began, not where it is noticed.
            start = (event.mouse_prev_press_x - context.region.x, event.mouse_prev_press_y - context.region.y)
            self.path = [start, (event.mouse_region_x, event.mouse_region_y)]
        self.handler = bpy.types.SpaceView3D.draw_handler_add(self.draw_path, (), "WINDOW", "POST_PIXEL")
        context.window_manager.modal_handler_add(self)
        loops.redraw_views()
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        if event.type == "MOUSEMOVE":
            if self.path:
                self.path.append((event.mouse_region_x, event.mouse_region_y))
                context.area.tag_redraw()
            return {"RUNNING_MODAL"}
        if self.wait and not self.path:
            if event.type == "LEFTMOUSE" and event.value == "PRESS":
                self.path = [(event.mouse_region_x, event.mouse_region_y)]
                return {"RUNNING_MODAL"}
            if event.type in {"ESC", "RIGHTMOUSE"} and event.value == "PRESS":
                self.stop(context)
                return {"CANCELLED"}
            # The view is still turned and zoomed while the lasso waits.
            return {"PASS_THROUGH"}
        if event.type == "LEFTMOUSE" and event.value == "RELEASE":
            self.stop(context)
            if self.mode == "PIN":
                points, lines = self.inside_lasso(context)
                return self.pin(context, points, lines, self.keep(context))
            bare = self.without_controls()
            self.choose_inside(context)
            # A choice is no change to undo, but for the points a curve that
            # had none was given.
            return {"FINISHED"} if self.without_controls() != bare else {"CANCELLED"}
        if event.type in {"ESC", "RIGHTMOUSE"}:
            self.stop(context)
            return {"CANCELLED"}
        return {"RUNNING_MODAL"}

    def without_controls(self):
        return sum(not len(loop.controls) for loop in loops.layer(self.owner.data).items)

    def pin(self, context, points, lines, keep):
        # Refused, what the lasso took stays chosen, to be seen.
        selection.choose(self.owner, points)
        tree = mesh_surface.surface_tree(context, self.owner)
        met = set()

        def pinned():
            # Round a stretch of the cut of the mirror: on it (docs/MESH_OVERLAY.md MIR-17).
            said = pins.mirror_lasso(context, self.owner, points, lines, keep,
                                lambda place: pixels.seen(context, self.owner, tree, place), met)
            return said if said is not None else pins.pin_inside(context, self.owner, points, lines, keep, met)

        made = done(self, pinned)
        if made == {"FINISHED"}:
            selection.choose_ids(self.owner, met)
        return made

    def keep(self, context):
        def inside_it(place):
            at = pixels.to_screen(context, self.owner, place)
            return at is not None and inside((at.x, at.y), self.path)

        return inside_it

    def points_inside(self, context):
        """The control points inside the lasso, {loop: indices}; a loop that
        has none yet is given its own when one of its ends is inside."""
        owner = self.owner
        tree = mesh_surface.surface_tree(context, owner)

        def taken(loop):
            found = set()
            for n, place in enumerate(picking.points_shown(loop)):
                at = pixels.to_screen(context, owner, place)
                if at is not None and inside((at.x, at.y), self.path) and pixels.seen(context, owner, tree, place):
                    found.add(n)
            return found

        points = {}
        for k, loop in enumerate(loops.layer(owner.data).items):
            found = taken(loop) if loops.visible(loop) else None
            if found and not len(loop.controls):
                found = taken(loop) if edit_session.give_points(context, owner, k) else None
            if found:
                points[k] = found
        return points

    def inside_lasso(self, context):
        """The control points inside the lasso, and the other loops whose
        line runs through it."""
        points = self.points_inside(context)
        return points, self.lines_inside(context, points)

    def lines_inside(self, context, skip):
        """The visible loops but `skip` whose line runs through the lasso."""
        owner = self.owner
        tree = mesh_surface.surface_tree(context, owner)
        lines = []
        xs, ys = [x for x, _ in self.path], [y for _, y in self.path]
        for k, loop in enumerate(loops.layer(owner.data).items):
            if not loops.visible(loop) or k in skip or not len(loop.points):
                continue
            line = loops.points_of(loop)
            screen = pixels.screen_of(context, owner, line)
            near = numpy.flatnonzero((screen[:, 0] >= min(xs)) & (screen[:, 0] <= max(xs))
                                     & (screen[:, 1] >= min(ys)) & (screen[:, 1] <= max(ys)))
            if any(inside(tuple(screen[i]), self.path) and pixels.seen(context, owner, tree, tuple(map(float, line[i])))
                   for i in near):
                lines.append(k)
        return lines

    def choose_inside(self, context):
        owner = self.owner
        found = {} if self.mode == "SET" else {k: set(points) for k, points in selection.chosen(owner).items()}
        taken = self.points_inside(context)
        if tool_state.select_filter(context) == "CURVES":
            # A curve is taken as soon as the lasso touches its line (OUT-05).
            for k in self.lines_inside(context, taken):
                loop = loops.layer(owner.data).items[k]
                if len(loop.controls) or edit_session.give_points(context, owner, k):
                    taken[k] = set(range(len(loops.layer(owner.data).items[k].controls)))
        # What the filter takes of what the lasso went round (docs/MESH_OVERLAY.md OUT-05).
        for k, points in selection.filtered(owner, taken, tool_state.select_filter(context)).items():
            if self.mode == "SUB":
                found.get(k, set()).difference_update(points)
            else:
                found.setdefault(k, set()).update(points)
        selection.choose(owner, found)

    def stop(self, context):
        bpy.types.SpaceView3D.draw_handler_remove(self.handler, "WINDOW")
        if self.wait:
            context.workspace.status_text_set(None)
        loops.redraw_views()

    def cancel(self, context):
        self.stop(context)

    @errors.guarded
    def draw_path(self):
        if len(self.path) < 2:
            return
        region = bpy.context.region
        shader = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
        gpu.state.blend_set("ALPHA")
        shader.bind()
        shader.uniform_float("viewportSize", (region.width, region.height))
        shader.uniform_float("lineWidth", 1.5)
        shader.uniform_float("color", (1.0, 1.0, 1.0, 0.8))
        points = [(x, y, 0.0) for x, y in self.path + self.path[:1]]
        batch_for_shader(shader, "LINE_STRIP", {"pos": points}).draw(shader)
        gpu.state.blend_set("NONE")


class OPENCLARE_OT_loop_pin_drag(bpy.types.Operator):
    """Drag a control point and drop it on another point, or on another curve (a point is put there): the two are pinned,
one place"""

    bl_idname = "object.openclare_loop_pin_drag"
    bl_label = "Pin by Dragging"
    bl_options = {"REGISTER", "UNDO"}

    def invoke(self, context, event):
        if tool_state.other_mode(context, event, {tool_state.PIN}):
            return {"PASS_THROUGH"}
        owner = tool_state.target(context)
        if owner is None:
            return {"PASS_THROUGH"}
        mouse = (event.mouse_region_x, event.mouse_region_y)
        found = picking.take(context, owner, mouse, ("POINT",))
        if found is None:
            # Not on a point: the press draws a lasso, which pins.
            tool_state.nothing_taken(self, context, owner, mouse)
            return bpy.ops.object.openclare_loops_lasso("INVOKE_DEFAULT", mode="PIN")
        self.owner, self.point, self.mouse, self.target = owner, found[1:], mouse, None
        selection.choose(owner, {found[1]: {found[2]}})
        self.handler = bpy.types.SpaceView3D.draw_handler_add(self.draw_drag, (), "WINDOW", "POST_PIXEL")
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def under(self, context):
        """What the point would be dropped on: ("POINT", loop, index), or
        ("LINE", loop) of another loop; None."""
        owner, mouse = self.owner, self.mouse
        found = picking.take(context, owner, mouse, ("POINT",))
        if found is not None and tuple(found[1:]) != tuple(self.point) and (
                found[1] != self.point[0] or pins.is_end(owner, *self.point) and pins.is_end(owner, *found[1:])):
            # Not a point of its own loop, but its other end, to close it.
            return found
        found = picking.pick(context, owner, mouse, ("LINE",))
        if found is not None and found[1] != self.point[0]:
            return found
        if mirror.near_cut(context, owner, mouse, pixels.PICK):
            return ("MIRROR",)
        return None

    def modal(self, context, event):
        if event.type == "MOUSEMOVE":
            self.mouse = (event.mouse_region_x, event.mouse_region_y)
            self.target = self.under(context)
            context.area.header_text_set(
                "Pin: drop on a point or on another curve" if self.target is None
                else "Drop: pinned on the mirror" if self.target[0] == "MIRROR"
                else "Drop: merged with this end" if self.target[0] == "POINT" and pins.is_end(self.owner, *self.point)
                and pins.is_end(self.owner, *self.target[1:])
                else "Drop: pinned with this point" if self.target[0] == "POINT"
                else "Drop: a point put on this curve, and pinned with it")
            context.area.tag_redraw()
            return {"RUNNING_MODAL"}
        if event.type == "LEFTMOUSE" and event.value == "RELEASE":
            self.stop(context)
            target = self.under(context)
            if target is None:
                tool_state.nothing_taken(self, context, self.owner, self.mouse)
                return {"CANCELLED"}
            place = pixels.hit(context, self.owner, mesh_surface.surface_tree(context, self.owner), self.mouse)
            met = set()
            made = done(self, pins.pin_dropped, context, self.owner, tuple(self.point), tuple(target), place, met)
            if made == {"FINISHED"}:
                selection.choose_ids(self.owner, met)
            return made
        if event.type in {"ESC", "RIGHTMOUSE"}:
            self.stop(context)
            return {"CANCELLED"}
        return {"RUNNING_MODAL"}

    def stop(self, context):
        self.remove_drag(context)
        selection.choose(self.owner, {})
        loops.redraw_views()

    def remove_drag(self, context):
        bpy.types.SpaceView3D.draw_handler_remove(self.handler, "WINDOW")
        if context.area is not None:
            context.area.header_text_set(None)

    def cancel(self, context):
        self.remove_drag(context)

    @errors.guarded
    def draw_drag(self):
        context = bpy.context
        k, n = self.point
        items = loops.layer(self.owner.data).items
        if k >= len(items) or n >= len(items[k].controls):
            return
        start = pixels.to_screen(context, self.owner, items[k].controls[n].co)
        if start is None:
            return
        region = context.region
        shader = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
        gpu.state.blend_set("ALPHA")
        shader.bind()
        shader.uniform_float("viewportSize", (region.width, region.height))
        shader.uniform_float("lineWidth", 1.5)
        shader.uniform_float("color", (1.0, 1.0, 1.0, 0.8))
        batch_for_shader(shader, "LINES", {"pos": [(start.x, start.y, 0.0), (*self.mouse, 0.0)]}).draw(shader)
        gpu.state.blend_set("NONE")
        if self.target is not None:
            overlay.draw_brush(context, self.mouse, pixels.PICK, overlay.PINNED, "Pin point")


class OPENCLARE_TL_loop_pin(tool_state.LoopTool):
    """Pin: a point dragged and dropped on a point or a curve; elsewhere, a
    lasso pins what it takes."""

    bl_idname = tool_state.PIN
    bl_label = "Pin"
    bl_description = "Drag a point onto a point or a curve to pin them together"
    bl_keymap = ((OPENCLARE_OT_loop_pin_drag.bl_idname, {"type": "LEFTMOUSE", "value": "PRESS"}, None),)


class OPENCLARE_OT_loop_extrude_click(bpy.types.Operator):
    """Tap a point to extrude from it; tap elsewhere: a new point there, from the point chosen (Ctrl+click)"""

    bl_idname = "object.openclare_loop_extrude_click"
    bl_label = "Extrude by Clicking"
    bl_options = {"REGISTER", "UNDO"}

    def invoke(self, context, event):
        if tool_state.other_mode(context, event, {tool_state.EXTRUDE}):
            return {"PASS_THROUGH"}
        owner = tool_state.target(context)
        if owner is None:
            return {"PASS_THROUGH"}
        found = picking.take(context, owner, (event.mouse_region_x, event.mouse_region_y), ("POINT",))
        if found is not None and not selection.is_chosen(owner, found[1], found[2]):
            # The point to extrude from, chosen alone.
            OPENCLARE_OT_loops_add.show(owner, found[1:])
            return {"FINISHED"}
        return bpy.ops.object.openclare_loops_add("INVOKE_DEFAULT")


def extrude_word(owner, mouse_in_region, context):
    """What a tap of Extrude does there: "Select point", "Extrude point" or "New point"."""
    found = picking.pick(context, owner, mouse_in_region, ("POINT",))
    if found is not None and not selection.is_chosen(owner, found[1], found[2]):
        return "Select point"
    place = pixels.hit(context, owner, mesh_surface.surface_tree(context, owner), mouse_in_region)
    if place is not None and mirror.on_image(owner, tuple(place)):
        return f"Mirror: draw on {mirror.side_name(owner)}"
    return "Extrude point" if selection.chosen(owner) else "New point"


class OPENCLARE_TL_loop_extrude(tool_state.LoopTool):
    """Extrude: each tap puts a point after the one chosen, as Blender's Extrude to Cursor."""

    bl_idname = tool_state.EXTRUDE
    bl_label = "Extrude Point"
    bl_description = "Click to add a point after the chosen one (Ctrl+click)"
    bl_keymap = ((OPENCLARE_OT_loop_extrude_click.bl_idname, {"type": "LEFTMOUSE", "value": "CLICK"}, None),)


class OPENCLARE_TL_loop_split(tool_state.LoopTool):
    """Split: a click on a point unpins it, or splits its curve there (Y)."""

    bl_idname = tool_state.SPLIT
    bl_label = "Split"
    bl_description = "Click a point to split its curve there, or to unpin it"
    bl_keymap = ((OPENCLARE_OT_loop_split_click.bl_idname, {"type": "LEFTMOUSE", "value": "CLICK"}, None),)


TOOLS = (OPENCLARE_TL_loop_pin, OPENCLARE_TL_loop_split)
# The Extrude Point mode goes with the points' modes (`tool_state.BLOCKS`).
POINT_TOOLS = (OPENCLARE_TL_loop_extrude,)


class OPENCLARE_MT_loops_select(bpy.types.Menu):
    """The Select menu of the header of the Draw on Mesh tool"""

    bl_label = "Select"
    bl_idname = "OPENCLARE_MT_loops_select"

    def draw(self, context):
        layout = self.layout
        layout.operator(OPENCLARE_OT_loops_select_all.bl_idname, text="All").action = "SELECT"
        layout.operator(OPENCLARE_OT_loops_select_all.bl_idname, text="None").action = "DESELECT"
        layout.operator(OPENCLARE_OT_loops_select_all.bl_idname, text="Invert").action = "INVERT"
        layout.separator()
        layout.operator(OPENCLARE_OT_loops_select_linked.bl_idname, text="Linked")


class OPENCLARE_MT_loops_curve(bpy.types.Menu):
    """The Curve menu of the header of the Draw on Mesh tool"""

    bl_label = "Curve"
    bl_idname = "OPENCLARE_MT_loops_curve"

    def draw(self, context):
        layout = self.layout
        layout.operator(OPENCLARE_OT_loops_join.bl_idname, text="Join")
        layout.operator(OPENCLARE_OT_loops_cyclic.bl_idname)
        layout.operator(OPENCLARE_OT_loops_split.bl_idname, text="Split")
        layout.operator(OPENCLARE_OT_loops_unpin.bl_idname, text="Unpin")
        layout.separator()
        layout.operator(OPENCLARE_OT_loops_dissolve.bl_idname, text="Dissolve Points")
        layout.operator(OPENCLARE_OT_loops_delete.bl_idname, text="Delete Points")
        layout.separator()
        layout.menu(OPENCLARE_MT_loops_mark.bl_idname)


def draw_header(context, layout):
    """The header of the keyboard mode: what a tap or a lasso does, the
    menus, and the transforms as buttons, for a pen."""
    tool = tool_state.active_tool(context)
    if tool is not None:
        layout.prop(tool.operator_properties(OPENCLARE_OT_loops_select.bl_idname), "pen_mode", expand=True,
                    icon_only=True)
    layout.menu(OPENCLARE_MT_loops_select.bl_idname)
    layout.menu(OPENCLARE_MT_loops_curve.bl_idname)
    row = layout.row(align=True)
    for kind, icon in (("MOVE", "ORIENTATION_VIEW"), ("ROTATE", "DRIVER_ROTATIONAL_DIFFERENCE"), ("SCALE", "FULLSCREEN_ENTER")):
        row.operator(OPENCLARE_OT_loops_transform_button.bl_idname, text=kind.title(), icon=icon).kind = kind


class OPENCLARE_TL_loops_keyboard(tool_state.LoopTool):
    """The keyboard mode, Select: that of the button of the toolbar, the
    first of the column, lit when the tool is taken."""

    bl_idname = tool_state.LOOPS
    bl_label = "Select"
    bl_description = "Click to choose points or curves, then use Blender's keys: G, R, S, X, Ctrl+X, E"
    bl_keymap = (
        (edit.OPENCLARE_OT_loop_edit.bl_idname, {"type": "LEFTMOUSE", "value": "PRESS"}, None),
        (OPENCLARE_OT_loops_select.bl_idname, {"type": "LEFTMOUSE", "value": "CLICK"}, None),
        (OPENCLARE_OT_loops_select.bl_idname, {"type": "LEFTMOUSE", "value": "CLICK", "shift": True},
         {"properties": [("extend", True)]}),
        (OPENCLARE_OT_loops_add.bl_idname, {"type": "LEFTMOUSE", "value": "CLICK", "ctrl": True}, None),
        (OPENCLARE_OT_loops_middle_click.bl_idname, {"type": "MIDDLEMOUSE", "value": "PRESS"}, None),
        (OPENCLARE_OT_loops_add.bl_idname, {"type": "LEFTMOUSE", "value": "CLICK", "alt": True},
         {"properties": [("on_line", True)]}),
        (OPENCLARE_OT_loops_select_all.bl_idname, {"type": "A", "value": "PRESS"}, {"properties": [("action", "SELECT")]}),
        (OPENCLARE_OT_loops_select_all.bl_idname, {"type": "A", "value": "PRESS", "alt": True},
         {"properties": [("action", "DESELECT")]}),
        (OPENCLARE_OT_loops_select_all.bl_idname, {"type": "I", "value": "PRESS", "ctrl": True},
         {"properties": [("action", "INVERT")]}),
        (OPENCLARE_OT_loops_select_linked.bl_idname, {"type": "L", "value": "PRESS"}, {"properties": [("pick", True)]}),
        (OPENCLARE_OT_loops_select_linked.bl_idname, {"type": "L", "value": "PRESS", "shift": True},
         {"properties": [("pick", True), ("deselect", True)]}),
        (OPENCLARE_OT_loops_select_linked.bl_idname, {"type": "L", "value": "PRESS", "ctrl": True}, None),
        (OPENCLARE_OT_loops_transform.bl_idname, {"type": "G", "value": "PRESS"}, {"properties": [("kind", "MOVE")]}),
        (OPENCLARE_OT_loops_transform.bl_idname, {"type": "R", "value": "PRESS"}, {"properties": [("kind", "ROTATE")]}),
        (OPENCLARE_OT_loops_transform.bl_idname, {"type": "S", "value": "PRESS"}, {"properties": [("kind", "SCALE")]}),
        (OPENCLARE_OT_loops_delete.bl_idname, {"type": "X", "value": "PRESS"}, None),
        (OPENCLARE_OT_loops_delete.bl_idname, {"type": "DEL", "value": "PRESS"}, None),
        (OPENCLARE_OT_loops_dissolve.bl_idname, {"type": "X", "value": "PRESS", "ctrl": True}, None),
        (OPENCLARE_OT_loops_add.bl_idname, {"type": "E", "value": "PRESS"}, {"properties": [("extrude", True)]}),
        ("wm.call_menu", {"type": "V", "value": "PRESS"}, {"properties": [("name", "OPENCLARE_MT_handle_type")]}),
        (OPENCLARE_OT_loops_lasso.bl_idname, {"type": "LEFTMOUSE", "value": "CLICK_DRAG"}, None),
        (OPENCLARE_OT_loops_lasso.bl_idname, {"type": "LEFTMOUSE", "value": "CLICK_DRAG", "shift": True},
         {"properties": [("mode", "ADD")]}),
        (OPENCLARE_OT_loops_lasso.bl_idname, {"type": "LEFTMOUSE", "value": "CLICK_DRAG", "ctrl": True},
         {"properties": [("mode", "SUB")]}),
        (OPENCLARE_OT_loops_lasso.bl_idname, {"type": "P", "value": "PRESS"},
         {"properties": [("mode", "PIN"), ("wait", True)]}),
        (OPENCLARE_OT_loops_unpin.bl_idname, {"type": "P", "value": "PRESS", "alt": True}, None),
        (OPENCLARE_OT_loops_split.bl_idname, {"type": "Y", "value": "PRESS"}, None),
        (OPENCLARE_OT_loops_cyclic.bl_idname, {"type": "C", "value": "PRESS", "alt": True}, None),
        ("object.openclare_loops_filter", {"type": "ONE", "value": "PRESS"}, {"properties": [("filter", "POINTS")]}),
        ("object.openclare_loops_filter", {"type": "TWO", "value": "PRESS"}, {"properties": [("filter", "CURVES")]}),
        ("object.openclare_loops_filter", {"type": "THREE", "value": "PRESS"}, {"properties": [("filter", "PINS")]}),
        ("wm.call_menu", {"type": "SPACE", "value": "PRESS", "shift": True},
         {"properties": [("name", "OPENCLARE_MT_loops_modes")]}),
        (OPENCLARE_OT_loops_join.bl_idname, {"type": "F", "value": "PRESS"}, None),
        (OPENCLARE_OT_loops_join.bl_idname, {"type": "P", "value": "PRESS", "ctrl": True}, None),
        ("wm.call_menu", {"type": "E", "value": "PRESS", "ctrl": True}, {"properties": [("name", "OPENCLARE_MT_loops_mark")]}),
    )

    def draw_settings(context, layout, tool):
        draw_header(context, layout)
        layout.menu(edit.OPENCLARE_MT_handle_type.bl_idname)
        properties = tool.operator_properties(edit.OPENCLARE_OT_loop_edit.bl_idname)
        layout.prop(properties, "edge_snap")


CLASSES = (OPENCLARE_OT_loops_middle_click, OPENCLARE_OT_loops_select, OPENCLARE_OT_loops_select_all, OPENCLARE_OT_loops_transform,
           OPENCLARE_OT_loops_delete, OPENCLARE_OT_loops_dissolve, OPENCLARE_OT_loops_add, OPENCLARE_OT_loops_unpin,
           OPENCLARE_OT_loops_lasso, OPENCLARE_OT_loop_pin_drag, OPENCLARE_OT_loops_join, OPENCLARE_OT_loops_split,
           OPENCLARE_OT_loop_split_click, OPENCLARE_OT_loops_select_linked, OPENCLARE_OT_loops_cyclic,
           OPENCLARE_OT_loops_transform_button, OPENCLARE_OT_loop_extrude_click, OPENCLARE_MT_loops_select,
           OPENCLARE_OT_loops_mark, OPENCLARE_MT_loops_mark, OPENCLARE_MT_loops_curve)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
    selection.CHOSEN.clear()


class OPENCLARE_OT_loops_key(bpy.types.Operator):
    """A key of the Draw on Mesh tool: a key of the curves, whatever mode is lit"""

    bl_idname = "object.openclare_loops_key"
    bl_label = "Draw on Mesh Key"
    bl_options = {"INTERNAL"}

    key: bpy.props.StringProperty(options={"HIDDEN", "SKIP_SAVE"})

    def invoke(self, context, event):
        # The keys of the curves work whatever mode is lit (docs/MESH_OVERLAY.md GES-03):
        # a mode has no key of its own, only its plain press or click. F
        # is the one exception: in a mode drawn with a circle round the
        # mouse, it sets the radius of the circle, as in Sculpt Mode.
        if self.key == radius.KEY and radius.sized(context) is not None:
            return bpy.ops.object.openclare_loops_radius("INVOKE_DEFAULT")
        found = [entry for entry in OPENCLARE_TL_loops_keyboard.bl_keymap if tool_state.signature(entry[1]) == self.key]
        if not found:
            return {"PASS_THROUGH"}
        idname, _, extra = found[0]
        given = dict(extra["properties"]) if extra else {}
        group, name = idname.split(".")
        # True: the step of undo of the operator called. One called from
        # another pushes none otherwise, and this one has none of its own.
        done = getattr(getattr(bpy.ops, group), name)("INVOKE_DEFAULT", True, **given)
        if "PASS_THROUGH" in done:
            # Not for the curves (a middle drag, an Alt+drag with the
            # emulation): on to Blender, which turns the view.
            return {"PASS_THROUGH"}
        return {"FINISHED"} if done & {"FINISHED", "RUNNING_MODAL"} else {"CANCELLED"}
