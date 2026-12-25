"""The modes of the Loops tool that edit a loop as a Bezier curve
(docs/MESH_OVERLAY.md, column.py), one for each action, in Object Mode, no
modifier key: Edit Loop drags a control
point, a handle, or the line between two points, which bends; Slide Loop
drags the whole loop along the surface; Add Point and Delete Point take a
click, Simplify Loop too.

With Snap to Hard Edges on in the header of Edit Curve (Ctrl held while
dragging turns it the other way, as Blender's snapping), a control point
dragged lands on the hard edge of the mesh near the mouse, on a corner of
them before an edge (`edge_snap`, the edges `hooks.hard_edges_of` gives): a
curve is set on the edge of a cube point by point.

What a press would take is ringed before it. The line is laid on the surface
at each move of the mouse; where it cannot be laid whole, the loop stays as
it was the last time it could, and the header says so. Esc or the right button
puts the loop back. A loop with no curve yet shows its ends as points, and is
fitted when it is pressed (`picking.take`).
"""

import math

import bpy
import gpu
from gpu_extras.batch import batch_for_shader

from ..base import bezier, errors, mesh_surface, pixels
from . import edit_session, hooks, loops, mirror, moving, overlay, picking, pins, point_edits, rollback, selection, tool_state

CLICK = 3.0
# The size of the ends of the handles drawn, in pixels.
HANDLE_SIZE = 6.0
# The control points chosen: in the orange of what Blender selects.
CHOSEN = (1.0, 0.55, 0.0, 1.0)
# The ring of a soft pin, a crossing that holds nothing yet, in pale blue.
SOFT = (0.55, 0.75, 1.0, 0.7)
TORN = "The curve cannot be laid there: it stays where it was"
SNAPPED = "Snap to Hard Edges: the point is on the edge"


# What each action takes, and the word said by the mouse.
TAKES = {
    "EDIT": ("POINT", "HANDLE", "LINE"),
    "SLIDE": ("POINT", "LINE"),
    "ADD": ("LINE",),
    "REMOVE": ("POINT",),
    "DISSOLVE": ("POINT",),
    "SIMPLIFY": ("POINT", "LINE"),
    "SELECT": ("POINT", "HANDLE", "LINE"),
}
# The Pin mode (`keyboard`), its points drawn as the keyboard mode's.
PIN = "openclare.loop_pin"
# The modes whose points are drawn, beside those of `IDS`.
CHOOSING = (tool_state.LOOPS, PIN, "openclare.loop_split", "openclare.loop_extrude")


def shows_points(tool):
    """Whether the control points of the loops are drawn in the mode `tool`:
    every mode that acts on points."""
    return tool in IDS or tool in CHOOSING


WORDS = {"SELECT": "Select", "EDIT": "Edit", "SLIDE": "Slide", "ADD": "Add Point", "REMOVE": "Delete Point", "DISSOLVE": "Dissolve Point", "SIMPLIFY": "Simplify"}


# The label by the mouse over what a press would take: a verb and a noun,
# "Move point", "Bend segment".
HOVER_VERBS = {"SELECT": "Select", "EDIT": "Move", "SLIDE": "Slide", "ADD": "Add", "REMOVE": "Delete", "DISSOLVE": "Dissolve", "SIMPLIFY": "Simplify"}
HOVER_NOUNS = {"POINT": "point", "LEFT": "handle", "RIGHT": "handle", "LINE": "segment"}


class Drag:
    """What is dragged of one loop, from where: `to` takes it to a place under
    the mouse."""

    def __init__(self, session, kind, control, start, action):
        self.session, self.kind, self.control, self.action = session, kind, control, action
        self.start, self.last = tuple(start), tuple(start)
        self.at = None
        # Whether the loop was cut at the mirror by the drag (`find_again`).
        self.cut = False
        self.axis = bezier.axis_of(session.curve, session.closed, session.surface) if action == "SLIDE" else None
        if kind == "LINE" and action == "EDIT":
            self.at = bezier.nearest_on(session.curve, session.closed, self.start, session.surface)

    def find_again(self):
        """What is dragged found again on its loop, which the first move cut
        at the mirror (docs/MESH_OVERLAY.md MIR-24): whether it is still
        there."""
        session = self.session
        if self.action == "SLIDE":
            self.cut = True
        elif self.kind != "LINE":
            now = session.where(self.control)
            if now is not None:
                self.control, self.cut = now, True
        elif self.start[mirror.axis_of(session.owner)] * session.uncut.side > 0.0:
            self.at = bezier.nearest_on(session.start, session.closed, self.start, session.surface)
            self.cut = True
        return self.cut

    def to(self, target, exact=False, free=False):
        """The loop after the mouse has gone to `target`, a place of the
        surface; False if it could not be laid, and stays. `exact`: a control
        point is put at `target` itself (snapped), not moved as the mouse.
        `free` (Alt held): a handle goes alone, the other one left where it
        was."""
        session, target = self.session, tuple(target)
        if session.went is not None and not self.cut and not self.find_again():
            return False
        curve, closed, surface = session.start, session.closed, session.surface
        if self.action == "SLIDE":
            offset = bezier.sub(target, self.last)
            if self.axis is not None:
                # Round a limb: only along it, or the far side would tilt.
                offset = bezier.scale(self.axis, bezier.dot(offset, self.axis))
            after = bezier.slid(session.curve, closed, offset, surface, 100.0 * session.step)
            done = session.take(after, hurried=True)
            if done:
                self.last = target
            return done
        if self.kind == "POINT":
            moved = target if exact else bezier.add(curve[self.control][0], bezier.sub(target, self.start))
            after = bezier.moved(curve, closed, self.control, moved, surface)
        elif self.kind in ("LEFT", "RIGHT"):
            # The end of the handle goes where the mouse is on the model: the
            # handle is the tangent that walks there along the surface.
            side = 1 if self.kind == "LEFT" else 2
            point = curve[self.control][0]
            arm = session.paper.log(point, target)
            if arm is None or bezier.norm(arm) < 1e-12:
                return False
            after = bezier.handle_moved(curve, closed, self.control, side, bezier.add(point, arm), surface, free)
        else:
            after = bezier.bent(curve, closed, self.at[0], self.at[1], target, surface)
        return session.take(after, hurried=True)


class DragChosen:
    """The points chosen dragged by one of them, that of index `control` of
    the loop `index`: each moves on the screen as the mouse does, as G moves
    them (docs/MESH_OVERLAY.md EDI-01)."""

    kind = "POINT"

    def __init__(self, context, owner, found, index, control, mouse):
        self.mouse = mouse
        # The point pressed, and those pinned with it.
        self.pressed = [(k, n) for k, points in moving.with_pins(owner, {index: {control}}).items() for n in points]
        self.moving = moving.Moving(context, owner, moving.with_pins(owner, found))
        self.at = next((ats.get(control) for session, ats in self.moving.sessions if session.index == index), None)

    def to(self, context, mouse, snapped=None):
        """The points after the mouse has gone to `mouse`; `snapped`, the
        place the one pressed lands on, the others going as far as it does."""
        start, exact = self.mouse, None
        if snapped is not None and self.at is not None:
            at = moving.screen(context, self.moving.owner, snapped)
            if at is not None:
                start, mouse, exact = self.at, at, dict.fromkeys(self.pressed, snapped)
        return self.moving.to(context, lambda at: (at[0] + mouse[0] - start[0], at[1] + mouse[1] - start[1]), exact)

    def put_back(self):
        self.moving.put_back()


def clicked(session, action, control, place):
    """A click of Add Point or Simplify Loop on the loop: whether it
    changed it."""
    curve, closed, surface = session.curve, session.closed, session.surface
    if action == "ADD":
        index, t, _ = bezier.nearest_on(curve, closed, place, surface)
        if not (0.02 < t < 0.98 and session.take(bezier.added(curve, closed, index, t, surface))):
            return False
        n = bezier.nearest_control(session.curve, place)
        selection.choose_ids(session.owner, {session.loop.controls[n].id})
        return True
    controls = session.loop.controls
    # The points pinned stay, where they are (docs/MESH_OVERLAY.md PIN-05).
    pinned = [n for n, c in enumerate(controls) if selection.is_pinned(c)] if len(controls) == len(curve) else ()
    fewer = bezier.simplified(curve, closed, surface, session.tolerance, 20.0 * session.step, session.lay, pinned)
    return session.take(fewer)


def take_pressed(context, owner, kind, index, control, whole):
    """Select what a drag presses, unless it is selected already (then the
    choice stays, as a tweak in Blender): its point, or its curve whole for
    the line or if `whole`; set alone or added as the header's pen says
    (Set, Extend), left alone with Subtract (`keyboard`)."""
    pen = tool_state.pen_mode(context)
    if pen == "SUBTRACT":
        return
    controls = loops.layer(owner.data).items[index].controls
    taken = set(range(len(controls))) if kind == "LINE" or whole else {control}
    now = selection.chosen(owner)
    if taken <= now.get(index, set()):
        return
    found = {} if pen == "SET" else now
    found.setdefault(index, set()).update(taken)
    selection.choose(owner, found)


class OPENCLARE_OT_loop_edit(bpy.types.Operator):
    """Edit the curve pressed (the tools of the curves)"""

    bl_idname = "object.openclare_loop_edit"
    bl_label = "Edit Curve"
    bl_options = {"REGISTER", "UNDO"}

    action: bpy.props.EnumProperty(
        items=[(key, word, word) for key, word in WORDS.items()], default="EDIT", options={"SKIP_SAVE", "HIDDEN"}
    )
    edge_snap: bpy.props.BoolProperty(
        name="Snap to Hard Edges",
        description=(
            "A control point dragged lands on the hard edge of the mesh near the mouse, on a corner of them first "
            "(Ctrl held while dragging turns it the other way): those found on the Forms when the object has some, "
            "else where its faces fold, and the edges marked sharp"
        ),
        default=False,
    )
    snap_radius: bpy.props.FloatProperty(
        name="Radius",
        description="How far from the mouse the snap looks for a hard edge, in pixels",
        subtype="PIXEL",
        default=15.0,
        min=3.0,
        soft_max=100.0,
    )

    @classmethod
    def poll(cls, context):
        return context.area is not None and context.area.type == "VIEW_3D"

    def invoke(self, context, event):
        if tool_state.other_mode(context, event, set(IDS) | {tool_state.LOOPS}):
            return {"PASS_THROUGH"}
        mode = tool_state.loop_tool(context)
        if mode in set(IDS) | {tool_state.LOOPS} and tool_state.active_tool(context).idname == tool_state.LOOPS:
            # The Loops tool has one press for these modes: its mode says what it
            # does; its keyboard mode drags as Edit Loop.
            self.action = IDS.get(mode, "EDIT")
        mouse = (event.mouse_region_x, event.mouse_region_y)
        owner = tool_state.target(context)
        if owner is None:
            return tool_state.nothing_to_draw_on(mouse)
        if mode != tool_state.LOOPS and tool_state.hidden(self, owner):
            # In the keyboard mode, the press takes none and goes on, as below.
            return {"CANCELLED"}
        found = picking.take(context, owner, mouse, TAKES[self.action])
        if found is None:
            # In the keyboard mode, a press on nothing goes on: a click
            # chooses none, a drag draws a lasso (`keyboard`).
            if mode == tool_state.LOOPS:
                return {"PASS_THROUGH"}
            tool_state.nothing_taken(self, context, owner, mouse)
            return {"CANCELLED"}
        kind, index, control = found
        self.tree = mesh_surface.surface_tree(context, owner)
        session = edit_session.Session(context, owner, index)
        if not session.curve:
            self.report({"WARNING"}, "This curve has no control points: draw it again")
            return {"CANCELLED"}
        loops.put(loops.layer(owner.data), "active", index)
        if self.action == "EDIT" and kind != "LINE":
            # The control point pressed is the one V sets the handles of.
            loops.put(loops.layer(owner.data), "control", control)
        kind_of = tool_state.select_filter(context)
        if mode == tool_state.LOOPS and kind_of == "PINS" and kind == "POINT" and \
                not selection.is_pinned(loops.layer(owner.data).items[index].controls[control]):
            # Pins (docs/MESH_OVERLAY.md OUT-05): a free point is not taken; a click
            # chooses none, a drag draws a lasso.
            return {"PASS_THROUGH"}
        if mode == tool_state.LOOPS and kind_of == "PINS" and kind == "LINE":
            # Pins: a line holds no pin; a click chooses none, a drag draws a
            # lasso, as the click of Select does (`keyboard`).
            return {"PASS_THROUGH"}
        if self.action in ("EDIT", "SLIDE") and kind not in ("LEFT", "RIGHT"):
            # What is dragged is what is selected, as Blender's tweak: the
            # point, or the whole curve for a line, for Slide (it moves the
            # curve whole) or in Curves with Select; Edit Loop stays on the
            # point it presses (SEL-03).
            whole = self.action == "SLIDE" or kind_of == "CURVES" and mode == tool_state.LOOPS
            take_pressed(context, owner, kind, index, control, whole)
        self.owner, self.mouse = owner, mouse
        before = rollback.Kept(owner) if self.action in ("REMOVE", "DISSOLVE", "ADD", "SIMPLIFY") else None
        if self.action in ("REMOVE", "DISSOLVE", "ADD", "SIMPLIFY") and session.side:
            # The loop crosses the cut of the mirror: cut there first.
            left = edit_session.settled_sides(context, owner, {index: {control} if kind == "POINT" else set()})[index]
            session = edit_session.Session(context, owner, index)
            if self.action in ("REMOVE", "DISSOLVE") and not left:
                return {"FINISHED"}
            control = next(iter(left), -1)
        if self.action in ("REMOVE", "DISSOLVE"):
            # Delete Point and Dissolve Point: the point clicked, as X and
            # Ctrl X would (`keyboard`).
            remove = point_edits.delete_points if self.action == "REMOVE" else point_edits.dissolve_points
            try:
                if not remove(context, owner, index, {control}, session):
                    point_edits.delete_loops(owner, [index])
            except pins.Refused as why:
                before.put_back()
                self.report({"WARNING"}, str(why))
                return {"CANCELLED"}
            loops.put(loops.layer(owner.data), "control", -1)
            selection.choose(owner, {})
            return {"FINISHED"}
        if self.action in ("ADD", "SIMPLIFY"):
            place = pixels.hit(context, owner, self.tree, mouse)
            if place is None and self.action == "ADD":
                before.put_back()
                return {"CANCELLED"}
            if not clicked(session, self.action, control, place):
                before.put_back()
                self.report({"WARNING"}, f"{WORDS[self.action]}: nothing to do there, or the curve could not be laid")
                return {"CANCELLED"}
            return {"FINISHED"}
        start = pixels.hit(context, owner, self.tree, mouse)
        if start is None and kind == "POINT":
            # A point on the outline of the object, pressed a little off it.
            start = session.curve[control][0]
        if start is None:
            return {"CANCELLED"}
        self.drag, self.together = Drag(session, kind, control, start, self.action), None
        if self.action == "EDIT" and kind == "POINT":
            found = selection.chosen(owner)
            if control in found.get(index, ()) and sum(map(len, found.values())) > 1:
                # One of several points chosen: they all move (EDI-01).
                self.together = DragChosen(context, owner, found, index, control, mouse)
        # In the keyboard mode, a press let go where it was is a click: on
        # the line, it chooses the whole loop.
        self.press, self.moved, self.keyboard = mouse, False, mode == tool_state.LOOPS
        tool_state.DRAWING.add(self)
        context.window_manager.modal_handler_add(self)
        loops.redraw_views()
        return {"RUNNING_MODAL"}

    def under(self, context):
        """Where the mouse is on the surface: a control point and the end of
        a handle are both dragged on the model."""
        return pixels.hit(context, self.owner, self.tree, self.mouse)

    def modal(self, context, event):
        if event.type in {"MOUSEMOVE", "LEFT_CTRL", "RIGHT_CTRL", "LEFT_ALT", "RIGHT_ALT"}:
            self.mouse = (event.mouse_region_x, event.mouse_region_y)
            if not self.moved and math.dist(self.mouse, self.press) < CLICK:
                return {"RUNNING_MODAL"}
            self.moved = True
            place, exact = self.under(context), False
            if self.drag.kind == "POINT" and self.action == "EDIT" and self.edge_snap != event.ctrl:
                snapped, edge = pixels.on_edge(context, self.owner, self.tree, self.mouse, self.snap_radius,
                                               hooks.hard_edges_of)
                if edge is not None:
                    place, exact = snapped, True
            if self.together is not None:
                done = self.together.to(context, self.mouse, place if exact else None)
                context.area.header_text_set(TORN if not done else SNAPPED if exact else None)
            elif place is not None:
                done = self.drag.to(place, exact, free=event.alt)
                context.area.header_text_set(TORN if not done else SNAPPED if exact else None)
            return {"RUNNING_MODAL"}
        if event.type == "LEFTMOUSE" and event.value == "RELEASE":
            if self.keyboard and not self.moved and self.drag.kind in ("POINT", "LINE"):
                # A click: the point, or the whole loop for its line, as the
                # header's mode says (Set, Extend, Subtract: a pen).
                found = (self.drag.kind, self.drag.session.index, self.drag.control)
                if tool_state.select_filter(context) == "CURVES" and tool_state.loop_tool(context) == tool_state.LOOPS:
                    # Curves (docs/MESH_OVERLAY.md OUT-05): Select takes the curve whole;
                    # the other tools' clicks stay on the point they press.
                    found = ("LINE",) + found[1:]
                selection.click_choose(self.owner, found, tool_state.pen_mode(context))
            self.stop(context)
            return {"FINISHED"}
        if event.type in {"ESC", "RIGHTMOUSE"}:
            (self.together or self.drag.session).put_back()
            self.stop(context)
            return {"CANCELLED"}
        return {"RUNNING_MODAL"}

    def stop(self, context):
        tool_state.DRAWING.discard(self)
        context.area.header_text_set(None)
        loops.redraw_views()


def shown_tool(context):
    return tool_state.loop_tool(context)


@errors.guarded
def draw_controls():
    """The control points of the loops, and the handles of those chosen,
    while a tool that edits them is the active one."""
    context = bpy.context
    tool = shown_tool(context)
    if not shows_points(tool):
        return
    owner = tool_state.target(context)
    # Show Loops off hides the points and the pins with the loops.
    if owner is None or not loops.layer(owner.data).show:
        return
    tree = mesh_surface.surface_tree(context, owner)
    items = loops.layer(owner.data).items
    points, ends, lines, chosen = [], [], [], []
    pinned, held = [], []
    axis = mirror.axis_of(owner)
    for k, loop in enumerate(items):
        if not loops.visible(loop):
            continue
        count = len(loop.controls)
        shown = [n for n in range(count) if selection.is_chosen(owner, k, n)]
        handles = picking.handle_ends(context, owner, loop, shown)
        ways = picking.handle_lines(context, owner, loop, handles)
        if not count:
            # No control points yet: its ends, which a press takes.
            for place in picking.points_shown(loop):
                if pixels.seen(context, owner, tree, place):
                    at = pixels.to_screen(context, owner, place)
                    points.append((at.x, at.y, 0.0))
        for n, control in enumerate(loop.controls):
            if not pixels.seen(context, owner, tree, control.co):
                continue
            at = pixels.to_screen(context, owner, control.co)
            lit = selection.is_chosen(owner, k, n)
            (chosen if lit else points).append((at.x, at.y, 0.0))
            if control.pin_kind:
                pinned.append((at.x, at.y, 0.0))
            if mirror.is_held(control, axis):
                held.append((at.x, at.y, 0.0))
            for side, kind in enumerate(("left", "right")) if n in handles else ():
                if not loop.closed and (n, kind) in ((0, "left"), (count - 1, "right")):
                    continue
                if handles[n][side] is None:
                    continue
                end = pixels.to_screen(context, owner, handles[n][side])
                if end is not None:
                    ends.append((end.x, end.y, 0.0))
                # The handle drawn along the surface, as it lies on it.
                way = [pixels.to_screen(context, owner, place) for place in ways[n][side] or ()]
                for a, b in zip(way, way[1:]):
                    if a is not None and b is not None:
                        lines += [(a.x, a.y, 0.0), (b.x, b.y, 0.0)]
    # The soft pins: where loops cross with no hard pin, a pale dot.
    soft = []
    for place in pins.soft_pins(owner):
        at = pixels.to_screen(context, owner, place) if pixels.seen(context, owner, tree, place) else None
        if at is not None:
            soft.append((at.x, at.y, 0.0))
    gpu.state.blend_set("ALPHA")
    if lines:
        shader = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
        shader.bind()
        shader.uniform_float("viewportSize", (context.region.width, context.region.height))
        shader.uniform_float("lineWidth", 1.5)
        shader.uniform_float("color", (1.0, 1.0, 1.0, 0.6))
        batch_for_shader(shader, "LINES", {"pos": lines}).draw(shader)
    dot = gpu.shader.from_builtin("POINT_UNIFORM_COLOR")
    # A pinned point ringed in the colour of its pin, under its dot; a point
    # held on the cut of the mirror, in the colour of its axis, round that.
    held_colour = mirror.COLOURS[axis] if axis is not None else overlay.PINNED
    for places, size, colour in ((held, overlay.PIN_SIZE + 6.0, held_colour), (soft, overlay.POINT_SIZE, SOFT),
                                 (pinned, overlay.PIN_SIZE, overlay.PINNED),
                                 (points, overlay.POINT_SIZE, (1.0, 1.0, 1.0, 1.0)),
                                 (chosen, overlay.POINT_SIZE + 2.0, CHOSEN),
                                 (ends, HANDLE_SIZE, (1.0, 0.8, 0.2, 1.0))):
        if places:
            gpu.state.point_size_set(size)
            dot.bind()
            dot.uniform_float("color", colour)
            batch_for_shader(dot, "POINTS", {"pos": places}).draw(dot)
    gpu.state.point_size_set(1.0)
    gpu.state.blend_set("NONE")


def draw_hover(context, owner, tool, mouse, corner):
    """What a press would take, ringed, with what it would do beside it;
    `mouse` in the window, `corner` that of the region in it."""
    action = IDS.get(tool, "SELECT")
    in_region = (mouse[0] - corner[0], mouse[1] - corner[1])
    found = picking.pick(context, owner, in_region, TAKES[action])
    if found is None:
        return
    verb = HOVER_VERBS[action]
    overlay.draw_brush(context, mouse, pixels.PICK, (1.0, 1.0, 1.0, 1.0), f"{verb} {HOVER_NOUNS[found[0]]}")


def edit_key(action):
    return (OPENCLARE_OT_loop_edit.bl_idname, {"type": "LEFTMOUSE", "value": "PRESS"}, {"properties": [("action", action)]})


class OPENCLARE_TL_loop_edit(tool_state.LoopTool):
    """Edit Curve: its control points, handles and segments dragged."""

    bl_idname = "openclare.loop_edit"
    bl_label = "Edit Curve"
    bl_description = "Drag a point, a handle or a segment to reshape a curve"
    bl_keymap = (
        edit_key("EDIT"),
    )

    def draw_settings(context, layout, tool):
        properties = tool.operator_properties(OPENCLARE_OT_loop_edit.bl_idname)
        layout.menu(OPENCLARE_MT_handle_type.bl_idname)
        hooks.draw_edge_snap(layout, properties)


def chosen_points(context):
    """(owner, {loop: indices}) of the control points V sets the handles of:
    those chosen; None if none."""
    owner = tool_state.target(context)
    if owner is None:
        return None
    found = selection.chosen(owner)
    return (owner, found) if found else None


class OPENCLARE_OT_handle_type(bpy.types.Operator):
    """Set the type of the handles of the control points chosen, as V does in Blender's Edit Mode"""

    bl_idname = "object.openclare_handle_type"
    bl_label = "Set Handle Type"
    bl_options = {"REGISTER", "UNDO"}

    type: bpy.props.EnumProperty(
        name="Type",
        items=[
            ("AUTOMATIC", "Automatic", "Smooth: the handles in line, along the way from the point before to the one after"),
            ("VECTOR", "Vector", "Each handle straight at its neighbour: a corner"),
            ("ALIGNED", "Aligned", "The handles in line, each keeping its length"),
            ("FREE", "Free", "Each handle its own way: a corner"),
        ],
        default="AUTOMATIC",
    )

    @classmethod
    def poll(cls, context):
        return chosen_points(context) is not None

    def execute(self, context):
        owner, found = chosen_points(context)
        before = rollback.Kept(owner)
        found = edit_session.settled_sides(context, owner, found)
        done, torn = False, False
        for index, points in sorted(found.items()):
            session = edit_session.Session(context, owner, index)
            curve = session.curve
            if not curve:
                continue
            for control in sorted(points):
                if control < len(curve):
                    curve = bezier.typed(curve, session.closed, control, self.type)
            if session.take(curve):
                done = True
            else:
                torn = True
        if torn:
            self.report({"WARNING"}, TORN)
        if not done:
            before.put_back()
            return {"CANCELLED"}
        loops.redraw_views()
        return {"FINISHED"}


class OPENCLARE_MT_handle_type(bpy.types.Menu):
    """The types of the handles of the control points chosen, on V"""

    bl_label = "Handle Type"
    bl_idname = "OPENCLARE_MT_handle_type"

    def draw(self, context):
        for value, label in (("AUTOMATIC", "Automatic"), ("VECTOR", "Vector"), ("ALIGNED", "Aligned"), ("FREE", "Free")):
            self.layout.operator(OPENCLARE_OT_handle_type.bl_idname, text=label).type = value


def edit_tool_properties(context):
    """The settings of Edit Loop, if it is the active tool."""
    if tool_state.loop_tool(context) not in (OPENCLARE_TL_loop_edit.bl_idname, tool_state.LOOPS):
        return None
    return tool_state.active_tool(context).operator_properties(OPENCLARE_OT_loop_edit.bl_idname)


class OPENCLARE_TL_loop_slide(tool_state.LoopTool):
    """Slide Curve: the whole curve dragged along the surface."""

    bl_idname = "openclare.loop_slide"
    bl_label = "Slide Curve"
    bl_description = "Drag a curve to slide it along the surface"
    bl_keymap = (edit_key("SLIDE"),)


class OPENCLARE_TL_loop_add(tool_state.LoopTool):
    """Add Point: a control point put where the curve is clicked."""

    bl_idname = "openclare.loop_add"
    bl_label = "Add Point"
    bl_description = "Click a curve to add a point there"
    bl_keymap = (edit_key("ADD"),)


class OPENCLARE_TL_loop_remove(tool_state.LoopTool):
    """Delete Point: the control point clicked on goes."""

    bl_idname = "openclare.loop_remove"
    bl_label = "Delete Point"
    bl_description = "Click a point to delete it and cut the curve there (X)"
    bl_keymap = (edit_key("REMOVE"),)


class OPENCLARE_TL_loop_dissolve(tool_state.LoopTool):
    """Dissolve Point: the control point clicked on goes, the curve keeps its line."""

    bl_idname = "openclare.loop_dissolve"
    bl_label = "Dissolve Point"
    bl_description = "Click a point to remove it and keep the line of the curve (Ctrl+X)"
    bl_keymap = (edit_key("DISSOLVE"),)


class OPENCLARE_TL_loop_simplify(tool_state.LoopTool):
    """Simplify Curve: fewer control points at each click."""

    bl_idname = "openclare.loop_simplify"
    bl_label = "Simplify Curve"
    bl_description = "Click a curve to give it fewer points"
    bl_keymap = (edit_key("SIMPLIFY"),)


TOOLS = (OPENCLARE_TL_loop_edit, OPENCLARE_TL_loop_slide, OPENCLARE_TL_loop_add, OPENCLARE_TL_loop_remove,
         OPENCLARE_TL_loop_dissolve, OPENCLARE_TL_loop_simplify)
IDS = dict(zip((tool.bl_idname for tool in TOOLS), ("EDIT", "SLIDE", "ADD", "REMOVE", "DISSOLVE", "SIMPLIFY")))
HANDLES = []


def register():
    bpy.utils.register_class(OPENCLARE_OT_loop_edit)
    bpy.utils.register_class(OPENCLARE_OT_handle_type)
    bpy.utils.register_class(OPENCLARE_MT_handle_type)
    HANDLES.append(bpy.types.SpaceView3D.draw_handler_add(draw_controls, (), "WINDOW", "POST_PIXEL"))


def unregister():
    while HANDLES:
        bpy.types.SpaceView3D.draw_handler_remove(HANDLES.pop(), "WINDOW")
    bpy.utils.unregister_class(OPENCLARE_MT_handle_type)
    bpy.utils.unregister_class(OPENCLARE_OT_handle_type)
    bpy.utils.unregister_class(OPENCLARE_OT_loop_edit)
