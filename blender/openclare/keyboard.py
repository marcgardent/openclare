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
  chosen, the new point following the mouse until a click (docs/PINS.md).
- V sets the type of the handles, as in Edit Loop.
- A drag from nothing draws a lasso: the points inside are chosen, Shift
  adds them, Ctrl takes them away.
- P then a lasso pins what it takes (`pins`): only points are pinned, made
  one place. Two points; a point and a loop running through it, a point put
  on the loop there; two loops crossing in it, a point put in each at the
  crossing. Alt+P unpins the points chosen.
- F joins two points chosen (docs/PINS.md UC3): the two ends of a loop
  close it; of two loops, the loop of one is completed by a new point at
  the other, pinned with it.

The points chosen are kept while Blender runs, not in the file.
"""

import math

import bpy

from . import bezier, draw, edit, errors, loops, mirror, pins

# The points chosen, for each mesh: {index of the loop: indices of points}.
CHOSEN = {}
# The Pin mode of the column (`OPENCLARE_TL_loop_pin`).
PIN = "openclare.loop_pin"
SPLIT = "openclare.loop_split"
EXTRUDE = "openclare.loop_extrude"


def pen_mode(context):
    """What a plain click or lasso of the keyboard mode does to the choice,
    as the header says (docs/DOM.md DOM-06): SET, EXTEND or SUBTRACT, the
    buttons of Blender's select tools, for a pen that holds no key."""
    tool = draw.active_tool(context)
    if tool is None or tool.idname != draw.LOOPS:
        return "SET"
    return tool.operator_properties(OPENCLARE_OT_loops_select.bl_idname).pen_mode


def chosen(owner):
    """The points chosen of `owner`, those that still are."""
    items = owner.data.openclare_loops.items
    found = CHOSEN.get(owner.data.as_pointer(), {})
    kept = {k: {n for n in points if n < len(items[k].controls)} for k, points in found.items() if k < len(items)}
    kept = {k: points for k, points in kept.items() if points}
    CHOSEN[owner.data.as_pointer()] = kept
    return kept


def choose(owner, found):
    CHOSEN[owner.data.as_pointer()] = {k: set(points) for k, points in found.items() if points}
    loops.redraw_views()


def is_chosen(owner, k, n):
    return n in CHOSEN.get(owner.data.as_pointer(), {}).get(k, ())


def in_keyboard_mode(context, event):
    """Whether a press or a key is for the keys of the curves: not on the
    column; a plain left press or click only in the keyboard mode, every
    other key and click in any mode (docs/DOM.md R2), as the tool hands
    them on (`column.OPENCLARE_OT_loops_key`)."""
    tool = draw.active_tool(context)
    if tool is None or tool.idname != draw.LOOPS:
        return True
    plain = event.type == "LEFTMOUSE" and not (event.shift or event.ctrl or event.alt or event.oskey)
    return not draw.other_mode(context, event, {draw.LOOPS} if plain else set(draw.MODES.values()))


def alt_click_emulated(context):
    """Whether Blender turns Alt+click into a middle click before the tool
    sees it: Emulate 3 Button Mouse on, with Alt (Preferences > Input). With
    the OS key, Alt+click comes through as it is."""
    inputs = context.preferences.inputs
    return inputs.use_mouse_emulate_3_button and inputs.mouse_emulate_3_button_modifier == "ALT"


class OPENCLARE_OT_loops_middle_click(bpy.types.Operator):
    """Alt+click when Emulate 3 Button Mouse makes it a middle click: on a loop or a soft pin, a click there does what
Alt+click does; a drag, or a press elsewhere, turns the view as before"""

    bl_idname = "object.openclare_loops_middle_click"
    bl_label = "Alt+Click (Emulated Middle Click)"
    bl_options = {"INTERNAL"}

    def invoke(self, context, event):
        if not alt_click_emulated(context) or not in_keyboard_mode(context, event):
            return {"PASS_THROUGH"}
        owner = draw.target(context)
        if owner is None:
            return {"PASS_THROUGH"}
        mouse = (event.mouse_region_x, event.mouse_region_y)
        on_line = edit.pick(context, owner, mouse, ("LINE",)) is not None
        near_pin = any(
            (at := edit.to_screen(context, owner, soft)) is not None and math.dist((at.x, at.y), mouse) <= edit.PICK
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
            done = bpy.ops.object.openclare_loops_add("INVOKE_DEFAULT", on_line=True)
            return {"FINISHED"} if "FINISHED" in done else {"CANCELLED"}
        if event.type in {"ESC", "RIGHTMOUSE"}:
            return {"CANCELLED"}
        return {"RUNNING_MODAL"}


def is_pinned(control):
    return bool(control.pin_kind or control.mirror_axis)


def filtered(owner, found, kind):
    """The points `found` ({loop: points}) as the filter `kind` takes them
    (docs/DOM.md R12): as they are (POINTS), each loop touched whole
    (CURVES), or the pinned ones only (PINS)."""
    items = owner.data.openclare_loops.items
    if kind == "CURVES":
        return {k: set(range(len(items[k].controls))) for k, points in found.items() if points}
    if kind == "PINS":
        return {k: {n for n in points if is_pinned(items[k].controls[n])} for k, points in found.items()}
    return found


def click_choose(owner, found, mode, now=None):
    """The choice after a click on `found` (kind, loop, point): the point,
    or the whole loop for its line, put alone (SET), added (EXTEND), taken
    away (SUBTRACT), or switched (TOGGLE, Shift)."""
    kind, k, n = found
    now = ({} if mode == "SET" else chosen(owner)) if now is None else now
    project = owner.data.openclare_loops
    loops.put(project, "active", k)
    taken = {n} if kind == "POINT" else set(range(len(project.items[k].controls)))
    points = now.setdefault(k, set())
    if mode == "SUBTRACT" or mode == "TOGGLE" and taken <= points:
        points -= taken
    else:
        points |= taken
        if kind == "POINT":
            loops.put(project, "control", n)
    choose(owner, now)


class OPENCLARE_OT_loops_select(bpy.types.Operator):
    """Choose the control point clicked, or the whole loop if its line is clicked, or none"""

    bl_idname = "object.openclare_loops_select"
    bl_label = "Select Loop Points"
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
        owner = draw.target(context)
        mouse = (event.mouse_region_x, event.mouse_region_y)
        if owner is None:
            return draw.nothing_to_draw_on(mouse)
        kind = draw.select_filter(context)
        found = edit.pick(context, owner, mouse, ("POINT",) if kind == "PINS" else ("POINT", "LINE"))
        if found is not None and kind == "CURVES":
            # A click on a point of a curve takes the curve whole.
            found = ("LINE",) + tuple(found[1:])
        elif found is not None and kind == "PINS" and not is_pinned(owner.data.openclare_loops.items[found[1]].controls[found[2]]):
            found = None
        # Shift toggles; with no key held, the header's mode (a pen).
        mode = "TOGGLE" if self.extend else pen_mode(context)
        now = {} if mode == "SET" else chosen(owner)
        if found is None:
            choose(owner, now)
            return {"FINISHED"}
        click_choose(owner, found, mode, now)
        return {"FINISHED"}


class OPENCLARE_OT_loops_select_all(bpy.types.Operator):
    """Choose every control point of the loops shown, or none"""

    bl_idname = "object.openclare_loops_select_all"
    bl_label = "Select All Loop Points"
    bl_options = {"REGISTER"}

    action: bpy.props.EnumProperty(items=[("SELECT", "Select", ""), ("DESELECT", "Deselect", ""),
                                          ("INVERT", "Invert", "")], default="SELECT")

    def execute(self, context):
        owner = draw.target(context)
        if owner is None:
            return {"CANCELLED"}
        items = owner.data.openclare_loops.items
        every = filtered(owner, {k: set(range(len(loop.controls))) for k, loop in enumerate(items) if loops.visible(loop)},
                         draw.select_filter(context))
        if self.action == "SELECT":
            choose(owner, every)
        elif self.action == "INVERT":
            now = chosen(owner)
            choose(owner, {k: points - now.get(k, set()) for k, points in every.items()})
        else:
            choose(owner, {})
        return {"FINISHED"}


class OPENCLARE_OT_loops_select_linked(bpy.types.Operator):
    """Choose every point of the loops that hold a point chosen (Ctrl L); or, L, of the loop under the mouse, Shift L
taking them away"""

    bl_idname = "object.openclare_loops_select_linked"
    bl_label = "Select Linked Loop Points"
    bl_options = {"REGISTER"}

    pick: bpy.props.BoolProperty(name="Under the Mouse", default=False, options={"SKIP_SAVE"})
    deselect: bpy.props.BoolProperty(name="Deselect", default=False, options={"SKIP_SAVE"})

    def invoke(self, context, event):
        self.mouse = (event.mouse_region_x, event.mouse_region_y)
        return self.execute(context)

    def execute(self, context):
        owner = draw.target(context)
        if owner is None:
            return {"CANCELLED"}
        items = owner.data.openclare_loops.items
        now = chosen(owner)
        if not self.pick:
            choose(owner, {k: set(range(len(items[k].controls))) for k in now})
            return {"FINISHED"}
        found = edit.pick(context, owner, getattr(self, "mouse", (0, 0)), ("POINT", "LINE"))
        if found is None:
            self.report({"WARNING"}, "Select Linked: point at a loop")
            return {"CANCELLED"}
        k = found[1]
        if self.deselect:
            now.pop(k, None)
        else:
            now[k] = set(range(len(items[k].controls)))
        choose(owner, now)
        return {"FINISHED"}


class OPENCLARE_OT_loops_cyclic(bpy.types.Operator):
    """Close the loops of the points chosen, or open those that are closed, as Blender's Toggle Cyclic (Alt C)"""

    bl_idname = "object.openclare_loops_cyclic"
    bl_label = "Toggle Cyclic"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        owner = draw.target(context)
        if owner is None or not chosen(owner):
            self.report({"WARNING"}, "Toggle Cyclic: choose a point of the loop")
            return {"CANCELLED"}
        done_any = False
        for k in sorted(chosen(owner)):
            session = edit.Session(context, owner, k)
            if not session.curve:
                continue
            if not session.closed and len(session.curve) < 3:
                self.report({"WARNING"}, "Toggle Cyclic: a loop of two points cannot close")
                continue
            session.closed = not session.closed
            done_any |= session.take(session.curve)
        loops.redraw_views()
        return {"FINISHED"} if done_any else {"CANCELLED"}


# The marks a loop gives the edges of the result along it, set on the loops
# of the points chosen: what each sets, on and off.
MARKS = {"SHARP": ("sharp", True, False), "SEAM": ("seam", True, False)}
# Blender's own icons of the marks, as in its Edge menu (Ctrl E).
MARK_ICONS = {"SHARP": "EDGE_SHARP", "SEAM": "EDGE_SEAM"}


class OPENCLARE_OT_loops_mark(bpy.types.Operator):
    """Mark the loops of the points chosen, or clear the mark, as Blender's Mark Sharp and Mark Seam"""

    bl_idname = "object.openclare_loops_mark"
    bl_label = "Mark Loops"
    bl_options = {"REGISTER", "UNDO"}

    mark: bpy.props.EnumProperty(
        name="Mark", items=[("SHARP", "Sharp", "The edges along the loop sharp"),
                            ("SEAM", "Seam", "The edges along the loop seams")])
    clear: bpy.props.BoolProperty(name="Clear", description="Take the mark away")

    def execute(self, context):
        owner = draw.target(context)
        found = chosen(owner) if owner is not None else {}
        if not found:
            self.report({"WARNING"}, "Mark: choose a point of each loop to mark")
            return {"CANCELLED"}
        name, on, off = MARKS[self.mark]
        items = owner.data.openclare_loops.items
        for k in found:
            setattr(items[k], name, off if self.clear else on)
        count = len(found)
        word = self.mark.title()
        self.report({"INFO"}, f"{'Cleared' if self.clear else 'Marked'} {word} on {count} loop{'s' if count != 1 else ''}")
        loops.redraw_views()
        return {"FINISHED"}


class OPENCLARE_MT_loops_mark(bpy.types.Menu):
    """The marks of the loops of the points chosen, as Blender's Edge menu (Ctrl E)"""

    bl_label = "Mark"
    bl_idname = "OPENCLARE_MT_loops_mark"

    def draw(self, context):
        layout = self.layout
        # In the order and with the icons of Blender's Edge menu: Seam, then Sharp, the icon on Mark alone.
        for k, mark in enumerate(("SEAM", "SHARP")):
            if k:
                layout.separator()
            for clear in (False, True):
                one = layout.operator(OPENCLARE_OT_loops_mark.bl_idname,
                                      text=f"{'Clear' if clear else 'Mark'} {mark.title()}",
                                      icon="NONE" if clear else MARK_ICONS[mark])
                one.mark, one.clear = mark, clear


class OPENCLARE_OT_loops_transform_button(bpy.types.Operator):
    """Move, turn or scale the points chosen from a button: the pen moves them, a tap keeps, the side button puts
back"""

    bl_idname = "object.openclare_loops_transform_button"
    bl_label = "Transform from the Header"
    bl_options = {"INTERNAL"}

    kind: bpy.props.EnumProperty(items=[("MOVE", "Move", ""), ("ROTATE", "Rotate", ""), ("SCALE", "Scale", "")],
                                 default="MOVE", options={"SKIP_SAVE"})

    def invoke(self, context, event):
        owner = draw.target(context)
        if owner is None or not chosen(owner):
            self.report({"WARNING"}, "Choose the points first")
            return {"CANCELLED"}
        area = context.area
        region = next((region for region in area.regions if region.type == "WINDOW"), None) if area else None
        if region is None:
            return {"CANCELLED"}
        # Run in the viewport, the mouse read there, not in the header.
        with context.temp_override(area=area, region=region):
            return bpy.ops.object.openclare_loops_transform("INVOKE_DEFAULT", kind=self.kind)


def screen(context, owner, point):
    at = edit.to_screen(context, owner, point)
    return None if at is None else (at.x, at.y)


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
    bl_label = "Transform Loop Points"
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
        owner = draw.target(context)
        if owner is None:
            return {"CANCELLED"}
        found = chosen(owner)
        if not found:
            pressed = edit.pick(context, owner, mouse, ("POINT",))
            if pressed is None:
                return {"CANCELLED"}
            found = {pressed[1]: {pressed[2]}}
            choose(owner, found)
        self.owner, self.tree, self.start = owner, draw.surface_tree(context, owner), mouse
        self.moving = []
        for k, points in sorted(found.items()):
            session = edit.Session(context, owner, k)
            if not session.curve:
                continue
            if not session.before[1] and not session.take(session.curve):
                continue
            session.start = session.curve
            ats = {n: screen(context, owner, session.curve[n][0]) for n in points if n < len(session.curve)}
            self.moving.append((session, {n: at for n, at in ats.items() if at is not None}))
        count = sum(len(ats) for _, ats in self.moving)
        if not count:
            return {"CANCELLED"}
        self.handles, self.last = None, {}
        if count == 1 and self.kind != "MOVE" and not self.follow:
            # One point alone: R and S turn and scale its handles.
            session, ats = self.moving[0]
            n = next(iter(ats))
            ends = edit.handle_ends(context, owner, session.loop)[n]
            self.handles = (n, [screen(context, owner, end) if end is not None else None for end in ends])
        every = [at for _, ats in self.moving for at in ats.values()]
        self.middle = (sum(at[0] for at in every) / len(every), sum(at[1] for at in every) / len(every))
        draw.DRAWING.add(self)
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def apply(self, context, mouse):
        torn = False
        for session, ats in self.moving:
            curve, closed = session.start, session.closed
            if self.handles is not None:
                n, ends = self.handles
                point = curve[n][0]
                middle = screen(context, self.owner, point) or self.middle
                for side, end in zip((1, 2), ends):
                    if end is None:
                        continue
                    place = draw.hit(context, self.owner, self.tree, placed(self.kind, end, middle, mouse, self.start))
                    arm = session.paper.log(point, tuple(place)) if place is not None else None
                    if arm is not None and bezier.norm(arm) > 1e-12:
                        curve = bezier.handle_moved(curve, closed, n, side, bezier.add(point, arm), session.surface)
            else:
                for n, at in ats.items():
                    place = draw.hit(context, self.owner, self.tree, placed(self.kind, at, self.middle, mouse, self.start))
                    # Off the object, a point stays where it was last on it.
                    place = self.last[id(session), n] = tuple(place) if place is not None else self.last.get((id(session), n))
                    if place is not None:
                        curve = bezier.moved(curve, closed, n, place, session.surface)
            torn |= not session.take(curve, hurried=True)
        return not torn

    def modal(self, context, event):
        if event.type == "MOUSEMOVE":
            mouse = (event.mouse_region_x, event.mouse_region_y)
            laid = self.apply(context, mouse)
            words = {"MOVE": "Move", "ROTATE": "Rotate", "SCALE": "Scale"}[self.kind]
            context.area.header_text_set(edit.TORN if not laid else f"{words}: click or Enter to keep, Esc to put back")
            loops.redraw_views()
            return {"RUNNING_MODAL"}
        if event.value == "PRESS" and event.type in {"LEFTMOUSE", "RET", "NUMPAD_ENTER", "SPACE"}:
            self.stop(context)
            if self.follow:
                # E: the new point landed on a point, the connection rule.
                k, ats = self.moving[0][0].index, self.moving[0][1]
                point = (k, next(iter(ats)))
                return done(self, pins.land, context, self.owner, point, landing(context, self.owner, point))
            return {"FINISHED"}
        if event.value == "PRESS" and event.type in {"ESC", "RIGHTMOUSE"}:
            for session, _ in self.moving:
                session.put_back()
            self.stop(context)
            return {"CANCELLED"}
        return {"RUNNING_MODAL"}

    def stop(self, context):
        draw.DRAWING.discard(self)
        context.area.header_text_set(None)
        loops.redraw_views()


def delete_loops(owner, indices):
    project = owner.data.openclare_loops
    for index in sorted(indices, reverse=True):
        pins.forget_loop(project, index)
        project.items.remove(index)
        if project.active > index or project.active >= len(project.items):
            loops.put(project, "active", project.active - 1)


def take_away(context, action):
    """The control points chosen taken away from their loops by
    `action(context, owner, k, points, session)`, which says whether loop `k`
    stays; a loop left with fewer than two, or all chosen, goes.
    {"FINISHED"} or {"CANCELLED"}."""
    owner = draw.target(context)
    if owner is None:
        return {"CANCELLED"}
    found = chosen(owner)
    if not found:
        return {"CANCELLED"}
    gone = []
    for k, points in found.items():
        session = edit.Session(context, owner, k)
        if not session.curve or not action(context, owner, k, points, session):
            gone.append(k)
    if gone:
        delete_loops(owner, gone)
    loops.put(owner.data.openclare_loops, "control", -1)
    choose(owner, {})
    return {"FINISHED"}


def dissolve_points(context, owner, k, points, session):
    """Loop `k` without its control points `points`, its line kept
    (`bezier.dissolved`): whether it stays."""
    curve = bezier.dissolved(session.curve, session.closed, points)
    return bool(curve) and len(curve) >= 2 and session.take(curve)


# What a loop split by Delete hands on to its pieces.
SETTINGS = ("sharp", "seam", "locked", "use", "mirror", "hide")


def rebuilt(context, owner, k, session, runs, origin=None):
    """Loop `k` made the pieces `runs` of its curve, lists of indices of
    its control points in order, each an open loop: the first stays loop
    `k`, the others are new loops after the last, with its settings. A point
    keeps its id and pins in the first piece it is in; one also in a later
    piece (where a loop is split) is a new point there. `origin`, if given,
    says which control point of the loop each point of the curve was (an
    index, or None for one put in since); by default, the same index.
    Whether loop `k` stays."""
    curve = session.curve
    origin = list(range(len(curve))) if origin is None else origin
    project = owner.data.openclare_loops
    claimed = {origin[n] for n in runs[0] if origin[n] is not None}
    for run in runs[1:]:
        piece = [curve[n] for n in run]
        # Adding to the collection moves its items: each looked up again.
        loops.add(owner.data, [control[0] for control in piece], False, loops.marks_of(project.items[k]))
        index = len(project.items) - 1
        new, old = project.items[index], project.items[k]
        for name in SETTINGS:
            loops.put(new, name, getattr(old, name))
        with pins.quiet():
            if not edit.Session(context, owner, index).take(piece):
                project.items.remove(index)
                continue
        made, old = project.items[index], project.items[k]
        for n, control in zip(run, made.controls):
            was = origin[n]
            if was is None or was in claimed:
                continue
            claimed.add(was)
            for name in loops.KEPT:
                setattr(control, name, getattr(old.controls[was], name))
            # The id and its pin are the new loop's now: not gone from `k`.
            old.controls[was].id = 0
            pins.unpin(old.controls[was])
    session.loop, session.closed = project.items[k], False
    first, seen = runs[0], set()
    kept = []
    for n in first:
        kept.append(None if n in seen else origin[n])
        seen.add(n)
    return session.take([curve[n] for n in first], kept=kept)


def delete_points(context, owner, k, points, session):
    """Loop `k` without its control points `points` and the segments on
    either side of them (docs/DOM.md DOM-15): an open loop cut in pieces, a
    closed one opened; a piece under two points goes, each point left
    keeping its pins (`rebuilt`). Whether loop `k` stays."""
    runs = bezier.pieces(len(session.curve), session.closed, points)
    return bool(runs) and rebuilt(context, owner, k, session, runs)


def split_points(context, owner, k, points, session):
    """Loop `k` split at its control points `points` (docs/DOM.md DOM-20):
    the pinned ones unpinned, the loop cut at the others that are not ends,
    the point in both pieces; a closed loop opened there. Nothing moves.
    (unpinned, cuts made)."""
    controls = owner.data.openclare_loops.items[k].controls
    pinned = {n for n in points if controls[n].pin_kind or controls[n].mirror_axis}
    unpinned = pins.unpin_chosen(owner, {k: pinned}) if pinned else 0
    count, closed = len(session.curve), session.closed
    cuts = {n for n in points - pinned if closed or 0 < n < count - 1}
    if not cuts:
        return unpinned, 0
    session = edit.Session(context, owner, k)
    if not rebuilt(context, owner, k, session, bezier.split_runs(count, closed, cuts)):
        return unpinned, 0
    return unpinned, len(cuts)


def split_said(unpinned, cuts):
    """The words of a split, or None for nothing done."""
    said = []
    if unpinned:
        said.append(f"unpinned {unpinned} point{'s' if unpinned != 1 else ''}")
    if cuts:
        said.append(f"split at {cuts} point{'s' if cuts != 1 else ''}")
    return "; ".join(said).capitalize() if said else None


def split_chosen(context, owner, found):
    """`split_points` on each loop of `found` ({loop: points}): the words of
    what was done, or None."""
    unpinned = cuts = 0
    for k, points in sorted(found.items()):
        session = edit.Session(context, owner, k)
        if not session.curve:
            continue
        one, two = split_points(context, owner, k, set(points), session)
        unpinned, cuts = unpinned + one, cuts + two
    loops.put(owner.data.openclare_loops, "control", -1)
    choose(owner, {})
    loops.redraw_views()
    return split_said(unpinned, cuts)


NOTHING_TO_SPLIT = "Split: no point chosen is pinned or inside a loop (an end cannot split it)"


class OPENCLARE_OT_loops_split(bpy.types.Operator):
    """Detach the points chosen, as Blender's Split: a pinned point unpinned, a loop cut in two at any other point
    that is not an end"""

    bl_idname = "object.openclare_loops_split"
    bl_label = "Split Loop Points"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        owner = draw.target(context)
        if owner is None or not chosen(owner):
            return {"CANCELLED"}
        said = split_chosen(context, owner, chosen(owner))
        if said is None:
            self.report({"WARNING"}, NOTHING_TO_SPLIT)
            return {"CANCELLED"}
        self.report({"INFO"}, said)
        return {"FINISHED"}


def split_word(owner, k, n):
    """What a click of Split does to point n of loop k: "Unpin point", "Split
    loop", or None for an end that is not pinned."""
    loop = owner.data.openclare_loops.items[k]
    control = loop.controls[n]
    if control.pin_kind or control.mirror_axis:
        return "Unpin point"
    if loop.closed and len(loop.points) > 2 or 0 < n < len(loop.controls) - 1:
        return "Split loop"
    return None


class OPENCLARE_OT_loop_split_click(bpy.types.Operator):
    """Click a point: unpinned if it is pinned, else the loop split there"""

    bl_idname = "object.openclare_loop_split_click"
    bl_label = "Split by Clicking"
    bl_options = {"REGISTER", "UNDO"}

    def invoke(self, context, event):
        if draw.other_mode(context, event, {SPLIT}):
            return {"PASS_THROUGH"}
        owner = draw.target(context)
        if owner is None:
            return {"PASS_THROUGH"}
        found = edit.pick(context, owner, (event.mouse_region_x, event.mouse_region_y), ("POINT",))
        if found is None:
            return {"CANCELLED"}
        _, k, n = found
        if split_word(owner, k, n) is None:
            self.report({"WARNING"}, "Split: an end that is not pinned cannot split its loop")
            return {"CANCELLED"}
        said = split_chosen(context, owner, {k: {n}})
        if said is None:
            self.report({"WARNING"}, NOTHING_TO_SPLIT)
            return {"CANCELLED"}
        self.report({"INFO"}, said)
        return {"FINISHED"}


def draw_split_hover(context, owner, mouse, corner):
    """In the Split mode, the point under the mouse ringed, with what a click
    would do to it."""
    found = edit.pick(context, owner, (mouse[0] - corner[0], mouse[1] - corner[1]), ("POINT",))
    if found is None:
        return
    word = split_word(owner, found[1], found[2])
    if word is not None:
        draw.draw_brush(context, mouse, edit.PICK, edit.PINNED if word == "Unpin point" else (1.0, 1.0, 1.0, 1.0), word)


class OPENCLARE_OT_loops_delete(bpy.types.Operator):
    """Delete the control points chosen and their segments: a loop is cut there, a closed one opened; a piece left
    with fewer than two points goes"""

    bl_idname = "object.openclare_loops_delete"
    bl_label = "Delete Loop Points"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        return take_away(context, delete_points)


class OPENCLARE_OT_loops_dissolve(bpy.types.Operator):
    """Dissolve the control points chosen, as Blender's Dissolve Vertices: the loop keeps its line, the handles of
    the points left fitted to it; their pins go with them"""

    bl_idname = "object.openclare_loops_dissolve"
    bl_label = "Dissolve Loop Points"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        return take_away(context, dissolve_points)


def one_chosen(owner):
    """The one control point chosen, (loop, index), or None."""
    found = chosen(owner)
    if len(found) != 1:
        return None
    (k, points), = found.items()
    return (k, next(iter(points))) if len(points) == 1 else None


def landing(context, owner, point):
    """How near a point must land on another to meet it: the pixels a press
    takes (`edit.PICK`), in the space of the object, where it is."""
    co = tuple(owner.data.openclare_loops.items[point[0]].controls[point[1]].co)
    return edit.PICK * draw.pixel_at(context, owner, co)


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
    """Ctrl+click: a new point where clicked if none is chosen, or an extrusion from the point chosen to the click;
Alt+click: a point on the loop clicked (docs/PINS.md)"""

    bl_idname = "object.openclare_loops_add"
    bl_label = "Add Loop Point"
    bl_options = {"REGISTER", "UNDO"}

    # E: from the point chosen, the new point then following the mouse.
    extrude: bpy.props.BoolProperty(default=False, options={"SKIP_SAVE", "HIDDEN"})
    # Alt+click: a point on the loop clicked, nothing else.
    on_line: bpy.props.BoolProperty(default=False, options={"SKIP_SAVE", "HIDDEN"})

    def invoke(self, context, event):
        if not in_keyboard_mode(context, event) and draw.loop_tool(context) != EXTRUDE:
            return {"PASS_THROUGH"}
        mouse = (event.mouse_region_x, event.mouse_region_y)
        owner = draw.target(context)
        if owner is None:
            return {"CANCELLED"}
        place = draw.hit(context, owner, draw.surface_tree(context, owner), mouse)
        if self.on_line:
            return done(self, self.on_loop, context, owner, mouse, place)
        one = one_chosen(owner)
        if one is None and not self.extrude:
            # Nothing chosen: a point alone, a new loop to extrude from.
            if place is None:
                return {"CANCELLED"}
            point = (lone_point(owner, place), 0)
            self.show(owner, point)
            # Near the cut of the mirror: on it (docs/DOM.md M4).
            return done(self, mirror.land, context, owner, point, landing(context, owner, point))
        if one is None:
            self.report({"WARNING"}, "Choose a point first")
            return {"CANCELLED"}
        # The one extrusion, for Ctrl+click and E (docs/PINS.md UC4).
        def extruded():
            point = pins.extrude(context, owner, *one, None if self.extrude else place)
            self.show(owner, point)
            # Landed on a point: the connection rule (docs/PINS.md).
            return None if self.extrude else pins.land(context, owner, point, landing(context, owner, point))

        made = done(self, extruded)
        if made == {"FINISHED"} and self.extrude:
            bpy.ops.object.openclare_loops_transform("INVOKE_DEFAULT", kind="MOVE", follow=True)
        return made

    @staticmethod
    def show(owner, point):
        project = owner.data.openclare_loops
        loops.put(project, "active", point[0])
        loops.put(project, "control", point[1])
        choose(owner, {point[0]: {point[1]}})

    def on_loop(self, context, owner, mouse, place):
        """Alt+click (docs/DOM.md DOM-12, DOM-18): a point on the loop
        clicked; on a soft pin, the curves pinned there. What is chosen does
        not count."""
        for soft in pins.soft_pins(owner):
            at = edit.to_screen(context, owner, soft)
            if at is not None and math.dist((at.x, at.y), mouse) <= edit.PICK:
                lines = [k for k, loop in enumerate(owner.data.openclare_loops.items)
                         if loops.visible(loop) and len(loop.points) >= 2
                         and min(math.dist(soft, tuple(point)) for point in loops.points_of(loop)) < 2.0 * draw.step_of(owner)]
                choose(owner, {})
                return pins.pin_inside(context, owner, {}, lines[:2], lambda at: math.dist(at, soft) < draw.step_of(owner))
        found = edit.pick(context, owner, mouse, ("LINE",))
        if found is None or place is None:
            raise pins.Refused("Alt+click on a loop, or on a soft pin")
        point, words = pins.alt_click(context, owner, found[1], place)
        self.show(owner, point)
        return words


def is_open_end(owner, k, n):
    loop = owner.data.openclare_loops.items[k]
    return not loop.closed and n in (0, len(loop.controls) - 1)


def lone_point(owner, place):
    """A new loop of one point at `place`: its index."""
    place = tuple(place)
    loop = loops.add(owner.data, [place], False, (False, False))
    control = loop.controls.add()
    control.co = control.left = control.right = place
    loops.give_ids(owner.data.openclare_loops, (loop,))
    return len(owner.data.openclare_loops.items) - 1


class OPENCLARE_OT_loops_join(bpy.types.Operator):
    """Join two points chosen (docs/PINS.md UC3): the two ends of a loop close it; of two loops, the loop of one is
completed by a new point at the other, pinned with it"""

    bl_idname = "object.openclare_loops_join"
    bl_label = "Join Loop Points"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        owner = draw.target(context)
        if owner is None:
            return {"CANCELLED"}
        taken = sorted((k, n) for k, points in chosen(owner).items() for n in points)
        project = owner.data.openclare_loops
        # The point of the loop edited last first: its loop is completed.
        taken.sort(key=lambda point: point[0] != project.active)
        if len(taken) == 2:
            made = done(self, pins.join, context, owner, *taken)
        else:
            made = done(self, pins.pin_inside, context, owner, chosen(owner), [], None)
        if made == {"FINISHED"}:
            choose(owner, {})
        return made


class OPENCLARE_OT_loops_unpin(bpy.types.Operator):
    """Take the pins of the points chosen away: they no longer hold on a point or a loop"""

    bl_idname = "object.openclare_loops_unpin"
    bl_label = "Unpin Loop Points"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        owner = draw.target(context)
        if owner is None:
            return {"CANCELLED"}
        count = pins.unpin_chosen(owner, chosen(owner))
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


PIN_WAITING = "Pin: drag a lasso round two points, a point and a loop, or a crossing; Esc gives up"


class OPENCLARE_OT_loops_lasso(bpy.types.Operator):
    """Choose the control points inside a lasso drawn from nothing: Shift adds them, Ctrl takes them away. P, or the
Pin mode: pin what the lasso takes"""

    bl_idname = "object.openclare_loops_lasso"
    bl_label = "Lasso Select Loop Points"
    bl_options = {"REGISTER", "UNDO"}

    mode: bpy.props.EnumProperty(
        items=[("SET", "Set", ""), ("ADD", "Add", ""), ("SUB", "Subtract", ""), ("PIN", "Pin", "")], default="SET",
        options={"SKIP_SAVE"})
    # P: the lasso begins at the next press, not at a drag already under way.
    wait: bpy.props.BoolProperty(default=False, options={"SKIP_SAVE", "HIDDEN"})

    def invoke(self, context, event):
        if draw.other_mode(context, event, {draw.LOOPS, PIN}):
            return {"PASS_THROUGH"}
        owner = draw.target(context)
        if owner is None:
            return {"PASS_THROUGH"}
        self.owner = owner
        if self.mode == "SET":
            # No key held: the header's mode (a pen).
            self.mode = {"EXTEND": "ADD", "SUBTRACT": "SUB"}.get(pen_mode(context), "SET")
        if draw.loop_tool(context) == PIN:
            # The keymap gives a plain press no settings: the mode says it.
            self.mode = "PIN"
        elif event.value == "PRESS" and not self.wait:
            return {"PASS_THROUGH"}
        if self.wait:
            self.path = []
            context.area.header_text_set(PIN_WAITING)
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
            self.choose_inside(context)
            return {"FINISHED"}
        if event.type in {"ESC", "RIGHTMOUSE"}:
            self.stop(context)
            return {"CANCELLED"}
        return {"RUNNING_MODAL"}

    def pin(self, context, points, lines, keep):
        # Refused, what the lasso took stays chosen, to be seen.
        choose(self.owner, points)
        tree = draw.surface_tree(context, self.owner)

        def pinned():
            # Round a stretch of the cut of the mirror: on it (docs/DOM.md M4).
            said = mirror.lasso(context, self.owner, points, lines, keep,
                                lambda place: edit.seen(context, self.owner, tree, place))
            return said if said is not None else pins.pin_inside(context, self.owner, points, lines, keep)

        made = done(self, pinned)
        if made == {"FINISHED"}:
            choose(self.owner, {})
        return made

    def keep(self, context):
        def inside_it(place):
            at = edit.to_screen(context, self.owner, place)
            return at is not None and inside((at.x, at.y), self.path)

        return inside_it

    def inside_lasso(self, context):
        """The control points inside the lasso, and the other loops whose
        line runs through it."""
        import numpy

        owner = self.owner
        tree = draw.surface_tree(context, owner)
        points, lines = {}, []
        xs, ys = [x for x, _ in self.path], [y for _, y in self.path]
        for k, loop in enumerate(owner.data.openclare_loops.items):
            if not loops.visible(loop):
                continue
            for n, control in enumerate(loop.controls):
                at = edit.to_screen(context, owner, control.co)
                if at is not None and inside((at.x, at.y), self.path) and edit.seen(context, owner, tree, control.co):
                    points.setdefault(k, set()).add(n)
            if k in points or not len(loop.points):
                continue
            line = loops.points_of(loop)
            screen = edit.screen_of(context, owner, line)
            near = numpy.flatnonzero((screen[:, 0] >= min(xs)) & (screen[:, 0] <= max(xs))
                                     & (screen[:, 1] >= min(ys)) & (screen[:, 1] <= max(ys)))
            if any(inside(tuple(screen[i]), self.path) and edit.seen(context, owner, tree, tuple(map(float, line[i])))
                   for i in near):
                lines.append(k)
        return points, lines

    def choose_inside(self, context):
        owner = self.owner
        found = {} if self.mode == "SET" else {k: set(points) for k, points in chosen(owner).items()}
        taken = {}
        tree = draw.surface_tree(context, owner)
        for k, loop in enumerate(owner.data.openclare_loops.items):
            if not loops.visible(loop):
                continue
            for n, control in enumerate(loop.controls):
                at = edit.to_screen(context, owner, control.co)
                if at is None or not inside((at.x, at.y), self.path) or not edit.seen(context, owner, tree, control.co):
                    continue
                taken.setdefault(k, set()).add(n)
        # What the filter takes of what the lasso went round (docs/DOM.md R12).
        for k, points in filtered(owner, taken, draw.select_filter(context)).items():
            if self.mode == "SUB":
                found.get(k, set()).difference_update(points)
            else:
                found.setdefault(k, set()).update(points)
        choose(owner, found)

    def stop(self, context):
        bpy.types.SpaceView3D.draw_handler_remove(self.handler, "WINDOW")
        if context.area is not None:
            context.area.header_text_set(None)
        loops.redraw_views()

    @errors.guarded
    def draw_path(self):
        import gpu
        from gpu_extras.batch import batch_for_shader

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
    """Drag a control point and drop it on another point, or on another loop (a point is put there): the two are pinned,
one place"""

    bl_idname = "object.openclare_loop_pin_drag"
    bl_label = "Pin by Dragging"
    bl_options = {"REGISTER", "UNDO"}

    def invoke(self, context, event):
        if draw.other_mode(context, event, {PIN}):
            return {"PASS_THROUGH"}
        owner = draw.target(context)
        if owner is None:
            return {"PASS_THROUGH"}
        mouse = (event.mouse_region_x, event.mouse_region_y)
        found = edit.pick(context, owner, mouse, ("POINT",))
        if found is None:
            # Not on a point: the press draws a lasso, which pins.
            return bpy.ops.object.openclare_loops_lasso("INVOKE_DEFAULT", mode="PIN")
        self.owner, self.point, self.mouse, self.target = owner, found[1:], mouse, None
        choose(owner, {found[1]: {found[2]}})
        self.handler = bpy.types.SpaceView3D.draw_handler_add(self.draw_drag, (), "WINDOW", "POST_PIXEL")
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def under(self, context):
        """What the point would be dropped on: ("POINT", loop, index), or
        ("LINE", loop) of another loop; None."""
        owner, mouse = self.owner, self.mouse
        found = edit.pick(context, owner, mouse, ("POINT",))
        if found is not None and tuple(found[1:]) != tuple(self.point) and (
                found[1] != self.point[0] or pins.is_end(owner, *self.point) and pins.is_end(owner, *found[1:])):
            # Not a point of its own loop, but its other end, to close it.
            return found
        found = edit.pick(context, owner, mouse, ("LINE",))
        if found is not None and found[1] != self.point[0]:
            return found
        if mirror.near_cut(context, owner, mouse, edit.PICK):
            return ("MIRROR",)
        return None

    def modal(self, context, event):
        if event.type == "MOUSEMOVE":
            self.mouse = (event.mouse_region_x, event.mouse_region_y)
            self.target = self.under(context)
            context.area.header_text_set(
                "Pin: drop on a point or on another loop" if self.target is None
                else "Drop: pinned on the mirror" if self.target[0] == "MIRROR"
                else "Drop: merged with this end" if self.target[0] == "POINT" and pins.is_end(self.owner, *self.point)
                and pins.is_end(self.owner, *self.target[1:])
                else "Drop: pinned with this point" if self.target[0] == "POINT"
                else "Drop: a point put on this loop, and pinned with it")
            context.area.tag_redraw()
            return {"RUNNING_MODAL"}
        if event.type == "LEFTMOUSE" and event.value == "RELEASE":
            self.stop(context)
            target = self.under(context)
            if target is None:
                return {"CANCELLED"}
            place = draw.hit(context, self.owner, draw.surface_tree(context, self.owner), self.mouse)
            return done(self, pins.pin_dropped, context, self.owner, tuple(self.point), tuple(target), place)
        if event.type in {"ESC", "RIGHTMOUSE"}:
            self.stop(context)
            return {"CANCELLED"}
        return {"RUNNING_MODAL"}

    def stop(self, context):
        bpy.types.SpaceView3D.draw_handler_remove(self.handler, "WINDOW")
        context.area.header_text_set(None)
        choose(self.owner, {})
        loops.redraw_views()

    @errors.guarded
    def draw_drag(self):
        import gpu
        from gpu_extras.batch import batch_for_shader

        context = bpy.context
        k, n = self.point
        items = self.owner.data.openclare_loops.items
        if k >= len(items) or n >= len(items[k].controls):
            return
        start = edit.to_screen(context, self.owner, items[k].controls[n].co)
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
            draw.draw_brush(context, self.mouse, edit.PICK, edit.PINNED, "Pin point")


class OPENCLARE_TL_loop_pin(draw.LoopTool):
    """Pin: a point dragged and dropped on a point or a loop; elsewhere, a
    lasso pins what it takes."""

    bl_idname = PIN
    bl_label = "Pin"
    bl_description = (
        "Drag a point and drop it on another point, or on another loop where a point is put: the two are pinned, one "
        "place. From elsewhere, a lasso pins what it takes: two points, a point and a loop, or two loops at their "
        "crossing"
    )
    bl_keymap = ((OPENCLARE_OT_loop_pin_drag.bl_idname, {"type": "LEFTMOUSE", "value": "PRESS"}, None),)


class OPENCLARE_OT_loop_extrude_click(bpy.types.Operator):
    """Tap a point to extrude from it; tap elsewhere: a new point there, from the point chosen (Ctrl+click)"""

    bl_idname = "object.openclare_loop_extrude_click"
    bl_label = "Extrude by Clicking"
    bl_options = {"REGISTER", "UNDO"}

    def invoke(self, context, event):
        if draw.other_mode(context, event, {EXTRUDE}):
            return {"PASS_THROUGH"}
        owner = draw.target(context)
        if owner is None:
            return {"PASS_THROUGH"}
        found = edit.pick(context, owner, (event.mouse_region_x, event.mouse_region_y), ("POINT",))
        if found is not None and not is_chosen(owner, found[1], found[2]):
            # The point to extrude from, chosen alone.
            OPENCLARE_OT_loops_add.show(owner, found[1:])
            return {"FINISHED"}
        return bpy.ops.object.openclare_loops_add("INVOKE_DEFAULT")


def extrude_word(owner, mouse_in_region, context):
    """What a tap of Extrude does there: "Select point", "Extrude point" or "New point"."""
    found = edit.pick(context, owner, mouse_in_region, ("POINT",))
    if found is not None and not is_chosen(owner, found[1], found[2]):
        return "Select point"
    return "Extrude point" if one_chosen(owner) is not None else "New point"


class OPENCLARE_TL_loop_extrude(draw.LoopTool):
    """Extrude: each tap puts a point after the one chosen, as Blender's Extrude to Cursor."""

    bl_idname = EXTRUDE
    bl_label = "Extrude Point"
    bl_description = (
        "Tap a point to extrude from it, then tap where the curve goes on: each tap puts a point there, joined to "
        "the last (Ctrl+click and E in the keyboard mode). With no point chosen, a tap makes a new curve's first point"
    )
    bl_keymap = ((OPENCLARE_OT_loop_extrude_click.bl_idname, {"type": "LEFTMOUSE", "value": "CLICK"}, None),)


class OPENCLARE_TL_loop_split(draw.LoopTool):
    """Split: a click on a point unpins it, or splits its loop there (Y)."""

    bl_idname = SPLIT
    bl_label = "Split"
    bl_description = (
        "Click a point: pinned, it is unpinned, where it is; otherwise its loop is split there in two, nothing "
        "moved. Y does the same to the points chosen, Alt+P only unpins"
    )
    bl_keymap = ((OPENCLARE_OT_loop_split_click.bl_idname, {"type": "LEFTMOUSE", "value": "CLICK"}, None),)


TOOLS = (OPENCLARE_TL_loop_pin, OPENCLARE_TL_loop_split)
# The Extrude Point mode goes with the points' modes (`column.BLOCKS`).
POINT_TOOLS = (OPENCLARE_TL_loop_extrude,)


class OPENCLARE_MT_loops_select(bpy.types.Menu):
    """The Select menu of the header of the Loops tool"""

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
    """The Curve menu of the header of the Loops tool"""

    bl_label = "Curve"
    bl_idname = "OPENCLARE_MT_loops_curve"

    def draw(self, context):
        layout = self.layout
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
    tool = draw.active_tool(context)
    if tool is not None:
        layout.prop(tool.operator_properties(OPENCLARE_OT_loops_select.bl_idname), "pen_mode", expand=True,
                    icon_only=True)
    layout.menu(OPENCLARE_MT_loops_select.bl_idname)
    layout.menu(OPENCLARE_MT_loops_curve.bl_idname)
    row = layout.row(align=True)
    for kind, icon in (("MOVE", "ORIENTATION_VIEW"), ("ROTATE", "DRIVER_ROTATIONAL_DIFFERENCE"), ("SCALE", "FULLSCREEN_ENTER")):
        row.operator(OPENCLARE_OT_loops_transform_button.bl_idname, text=kind.title(), icon=icon).kind = kind


class OPENCLARE_TL_loops_keyboard(draw.LoopTool):
    """The keyboard mode, Select: that of the button of the toolbar, the
    first of the column, lit when the tool is taken."""

    bl_idname = draw.LOOPS
    bl_label = "Select"
    bl_description = (
        "Select, with the keys of Blender's curves: click to choose a point (Shift to add), the line for the whole loop, A "
        "for all; G moves, R turns, S scales on the surface; X deletes, Ctrl+X dissolves; Ctrl+click makes a point, or extrudes "
        "from the point chosen; Alt+click puts a point on a loop; E extrudes; V sets the handles. A drag moves what it presses, from nothing it draws a lasso. P pins: two "
        "points together, a point on a loop, two loops at their crossing, by a lasso; Alt+P unpins; Y unpins or splits a loop at a point; F joins two "
        "points: closes a loop, or completes one to the other and pins"
    )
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
        layout.prop(tool.operator_properties(edit.OPENCLARE_OT_loop_edit.bl_idname), "edge_snap")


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
    CHOSEN.clear()
