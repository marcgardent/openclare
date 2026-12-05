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
- Ctrl+click puts a point on the loop where it is clicked; off the loops, it
  takes the chosen end of an open loop on to the mouse. E does the same from
  the chosen end, and the new point follows the mouse until a click.
- V sets the type of the handles, as in Edit Loop.
- A drag from nothing draws a lasso: the points inside are chosen, Shift
  adds them, Ctrl takes them away.
- P then a lasso pins what it takes (`pins`): two points are made one place
  (X); a point and a loop running through it, the point rests on the loop
  and slides along it (T); two loops crossing in it, an X at the crossings.
  P then Enter pins what is chosen (a point and a whole loop, two whole
  loops: at each crossing). Alt+P unpins the points chosen.

The points chosen are kept while Blender runs, not in the file.
"""

import math

import bpy

from . import bezier, draw, edit, loops, pins

# The points chosen, for each mesh: {index of the loop: indices of points}.
CHOSEN = {}
# The Pin mode of the column (`OPENCLARE_TL_loop_pin`).
PIN = "openclare.loop_pin"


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
    """Whether a press or a key is for the keyboard mode: not another mode,
    not the column."""
    tool = draw.active_tool(context)
    if tool is None or tool.idname != draw.LOOPS:
        return True
    return not draw.other_mode(context, event, {draw.LOOPS})


class OPENCLARE_OT_loops_select(bpy.types.Operator):
    """Choose the control point clicked, or the whole loop if its line is clicked, or none"""

    bl_idname = "object.openclare_loops_select"
    bl_label = "Select Loop Points"
    bl_options = {"REGISTER"}

    extend: bpy.props.BoolProperty(name="Extend", description="Add to the points chosen, or take away", default=False,
                                   options={"SKIP_SAVE"})

    def invoke(self, context, event):
        if not in_keyboard_mode(context, event):
            return {"PASS_THROUGH"}
        owner = draw.target(context)
        mouse = (event.mouse_region_x, event.mouse_region_y)
        if owner is None:
            return draw.nothing_to_draw_on(mouse)
        found = edit.pick(context, owner, mouse, ("POINT", "LINE"))
        now = chosen(owner) if self.extend else {}
        if found is None:
            choose(owner, now)
            return {"FINISHED"}
        kind, k, n = found
        project = owner.data.openclare_loops
        project.active = k
        if kind == "POINT":
            points = now.setdefault(k, set())
            if self.extend and n in points:
                points.discard(n)
            else:
                points.add(n)
                project.control = n
        else:
            whole = set(range(len(project.items[k].controls)))
            if self.extend and now.get(k) == whole:
                now.pop(k)
            else:
                now[k] = whole
        choose(owner, now)
        return {"FINISHED"}


class OPENCLARE_OT_loops_select_all(bpy.types.Operator):
    """Choose every control point of the loops shown, or none"""

    bl_idname = "object.openclare_loops_select_all"
    bl_label = "Select All Loop Points"
    bl_options = {"REGISTER"}

    action: bpy.props.EnumProperty(items=[("SELECT", "Select", ""), ("DESELECT", "Deselect", "")], default="SELECT")

    def execute(self, context):
        owner = draw.target(context)
        if owner is None:
            return {"CANCELLED"}
        items = owner.data.openclare_loops.items
        if self.action == "SELECT":
            choose(owner, {k: set(range(len(loop.controls))) for k, loop in enumerate(items) if loops.visible(loop)})
        else:
            choose(owner, {})
        return {"FINISHED"}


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
            done = self.apply(context, mouse)
            words = {"MOVE": "Move", "ROTATE": "Rotate", "SCALE": "Scale"}[self.kind]
            context.area.header_text_set(edit.TORN if not done else f"{words}: click or Enter to keep, Esc to put back")
            loops.redraw_views()
            return {"RUNNING_MODAL"}
        if event.value == "PRESS" and event.type in {"LEFTMOUSE", "RET", "NUMPAD_ENTER", "SPACE"}:
            self.stop(context)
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
    from . import preview

    project = owner.data.openclare_loops
    for index in sorted(indices, reverse=True):
        pins.forget_loop(project, index)
        project.items.remove(index)
        if project.active > index or project.active >= len(project.items):
            project.active -= 1
    preview.loops_written(owner.data)


class OPENCLARE_OT_loops_delete(bpy.types.Operator):
    """Delete the control points chosen; a loop left with fewer than two, or all chosen, goes"""

    bl_idname = "object.openclare_loops_delete"
    bl_label = "Delete Loop Points"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        owner = draw.target(context)
        if owner is None:
            return {"CANCELLED"}
        found = chosen(owner)
        if not found:
            return {"CANCELLED"}
        gone = []
        for k, points in found.items():
            session = edit.Session(context, owner, k)
            curve = session.curve
            for n in sorted(points, reverse=True):
                curve = bezier.removed(curve, session.closed, n) if curve else None
            if not curve or len(curve) < 2 or not session.take(curve):
                gone.append(k)
        if gone:
            delete_loops(owner, gone)
        owner.data.openclare_loops.control = -1
        choose(owner, {})
        return {"FINISHED"}


def end_chosen(owner):
    """The open loop and its end (0 or the last) chosen alone, or None."""
    found = chosen(owner)
    if len(found) != 1:
        return None
    (k, points), = found.items()
    loop = owner.data.openclare_loops.items[k]
    last = len(loop.controls) - 1
    if loop.closed or len(points) != 1 or next(iter(points)) not in (0, last):
        return None
    return k, next(iter(points))


def extended(curve, end, place):
    """The curve with a control point at `place` after its end `end` (0 or
    the last), the handles of both ends made smooth again."""
    point = (tuple(place), tuple(place), tuple(place), False)
    curve = [point] + list(curve) if end == 0 else list(curve) + [point]
    new, old = (0, 1) if end == 0 else (len(curve) - 1, len(curve) - 2)
    for index in (old, new):
        curve = bezier.typed(curve, False, index, "AUTOMATIC")
    return curve, new


class OPENCLARE_OT_loops_add(bpy.types.Operator):
    """Put a control point on the loop clicked; off the loops, take the chosen end of an open loop on to the mouse"""

    bl_idname = "object.openclare_loops_add"
    bl_label = "Add Loop Point"
    bl_options = {"REGISTER", "UNDO"}

    # E: from the chosen end, the new point then following the mouse.
    extrude: bpy.props.BoolProperty(default=False, options={"SKIP_SAVE", "HIDDEN"})

    def invoke(self, context, event):
        if not in_keyboard_mode(context, event):
            return {"PASS_THROUGH"}
        mouse = (event.mouse_region_x, event.mouse_region_y)
        owner = draw.target(context)
        if owner is None:
            return {"CANCELLED"}
        tree = draw.surface_tree(context, owner)
        place = draw.hit(context, owner, tree, mouse)
        if not self.extrude:
            found = edit.pick(context, owner, mouse, ("LINE",))
            if found is not None and place is not None:
                k = found[1]
                session = edit.Session(context, owner, k)
                if session.curve:
                    index, _, _ = bezier.nearest_on(session.curve, session.closed, tuple(place), session.surface)
                    if edit.clicked(session, "ADD", -1, place):
                        project = owner.data.openclare_loops
                        project.active, project.control = k, index + 1
                        choose(owner, {k: {index + 1}})
                        return {"FINISHED"}
        end = end_chosen(owner)
        if end is None:
            self.report({"WARNING"}, "Choose the end of an open loop first, or click on a loop")
            return {"CANCELLED"}
        k, n = end
        session = edit.Session(context, owner, k)
        if not session.curve:
            return {"CANCELLED"}
        if self.extrude or place is None:
            # From the end itself, a little out: the mouse takes it from there.
            point, left, right, _ = session.curve[n]
            away = bezier.sub(left, point) if n == 0 else bezier.sub(right, point)
            out = bezier.scale(away, 0.5) if bezier.norm(away) > 1e-12 else (session.step, 0.0, 0.0)
            place = session.surface(bezier.add(point, out))[0]
        curve, new = extended(session.curve, n, place)
        if not session.take(curve):
            self.report({"WARNING"}, edit.TORN)
            return {"CANCELLED"}
        project = owner.data.openclare_loops
        project.active, project.control = k, new
        choose(owner, {k: {new}})
        if self.extrude:
            bpy.ops.object.openclare_loops_transform("INVOKE_DEFAULT", kind="MOVE", follow=True)
        return {"FINISHED"}


class OPENCLARE_OT_loops_pin(bpy.types.Operator):
    """Pin what is chosen: two points become one place (X), a point and a loop: the point rests on the loop and slides
along it (T), two loops: an X at each of their crossings"""

    bl_idname = "object.openclare_loops_pin"
    bl_label = "Pin Loop Points"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        owner = draw.target(context)
        if owner is None:
            return {"CANCELLED"}
        found = chosen(owner)
        try:
            said = pins.pin_chosen(context, owner, found)
        except pins.Refused as why:
            self.report({"WARNING"}, str(why))
            return {"CANCELLED"}
        self.report({"INFO"}, said)
        loops.redraw_views()
        return {"FINISHED"}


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


PIN_WAITING = "Pin: drag a lasso round two points, a point and a loop, or a crossing; Enter pins what is chosen, Esc gives up"


class OPENCLARE_OT_loops_lasso(bpy.types.Operator):
    """Choose the control points inside a lasso drawn from nothing: Shift adds them, Ctrl takes them away. P, or a drag
in the Pin mode: pin what the lasso takes"""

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
        if draw.loop_tool(context) == PIN:
            # The keymap gives a plain drag no settings: the mode says it.
            self.mode = "PIN"
        if self.wait:
            self.path = []
            context.area.header_text_set(PIN_WAITING)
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
            if event.type in {"RET", "NUMPAD_ENTER"} and event.value == "PRESS":
                self.stop(context)
                return self.pin(context, chosen(self.owner), [], None)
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
        try:
            said = pins.pin_inside(context, self.owner, points, lines, keep)
        except pins.Refused as why:
            choose(self.owner, points)
            self.report({"WARNING"}, str(why))
            return {"CANCELLED"}
        choose(self.owner, {})
        self.report({"INFO"}, said)
        return {"FINISHED"}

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
        tree = draw.surface_tree(context, owner)
        for k, loop in enumerate(owner.data.openclare_loops.items):
            if not loops.visible(loop):
                continue
            for n, control in enumerate(loop.controls):
                at = edit.to_screen(context, owner, control.co)
                if at is None or not inside((at.x, at.y), self.path) or not edit.seen(context, owner, tree, control.co):
                    continue
                if self.mode == "SUB":
                    found.get(k, set()).discard(n)
                else:
                    found.setdefault(k, set()).add(n)
        choose(owner, found)

    def stop(self, context):
        bpy.types.SpaceView3D.draw_handler_remove(self.handler, "WINDOW")
        if context.area is not None:
            context.area.header_text_set(None)
        loops.redraw_views()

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


# The first click of the Pin mode, waiting for the second: (address of the
# mesh, kind, loop, control point), kind POINT or LINE.
FIRST = {}


def pinned_as(owner, kind, k, n):
    """What a click of the Pin mode takes, as the points chosen are kept: a
    point, or the whole loop for its line."""
    if kind == "POINT":
        return {k: {n}}
    return {k: set(range(len(owner.data.openclare_loops.items[k].controls)))}


class OPENCLARE_OT_loop_pin(bpy.types.Operator):
    """Pin by two clicks: a point then a point (one place, X), a point then a loop or a loop then a point (the point
rests on the loop, T), a loop then a loop (an X at each crossing); the same pinned point twice unpins it"""

    bl_idname = "object.openclare_loop_pin"
    bl_label = "Pin Loops"
    bl_options = {"REGISTER", "UNDO"}

    def invoke(self, context, event):
        if draw.other_mode(context, event, {PIN}):
            return {"PASS_THROUGH"}
        mouse = (event.mouse_region_x, event.mouse_region_y)
        owner = draw.target(context)
        if owner is None:
            return draw.nothing_to_draw_on(mouse)
        found = edit.pick(context, owner, mouse, ("POINT", "LINE"))
        first = FIRST.pop("pick", None)
        if first is not None and first[0] != owner.data.as_pointer():
            first = None
        if found is None:
            # A click on nothing gives up; a drag draws a lasso that pins.
            choose(owner, {})
            context.area.header_text_set(None)
            return {"PASS_THROUGH"}
        if first is None:
            # The first click: kept, and lit, until the second.
            FIRST["pick"] = (owner.data.as_pointer(),) + tuple(found)
            choose(owner, pinned_as(owner, *found))
            what = "point" if found[0] == "POINT" else "loop"
            context.area.header_text_set(f"Pin: this {what} with which point or loop? A click on nothing gives up")
            return {"FINISHED"}
        context.area.header_text_set(None)
        _, kind, k, n = first
        if (kind, k, n) == tuple(found) and kind == "POINT":
            count = pins.unpin_chosen(owner, {k: {n}})
            choose(owner, {})
            self.report({"INFO"} if count else {"WARNING"}, "Unpinned the point" if count else "The point is not pinned")
            return {"FINISHED"} if count else {"CANCELLED"}
        both = pinned_as(owner, kind, k, n)
        for j, points in pinned_as(owner, *found).items():
            both.setdefault(j, set()).update(points)
        try:
            said = pins.pin_chosen(context, owner, both)
        except pins.Refused as why:
            choose(owner, {})
            self.report({"WARNING"}, str(why))
            return {"CANCELLED"}
        choose(owner, {})
        self.report({"INFO"}, said)
        return {"FINISHED"}


class OPENCLARE_TL_loop_pin(draw.LoopTool):
    """Pin: two clicks pin two points, a point on a loop, or two loops."""

    bl_idname = PIN
    bl_label = "Pin"
    bl_description = (
        "Click two things to pin them, or drag a lasso round them: two points become one place, a point and a loop "
        "make the point rest on the loop and slide along it, two loops are pinned at each crossing. Click a pinned "
        "point twice to unpin it"
    )
    bl_keymap = (
        (OPENCLARE_OT_loop_pin.bl_idname, {"type": "LEFTMOUSE", "value": "PRESS"}, None),
        (OPENCLARE_OT_loops_lasso.bl_idname, {"type": "LEFTMOUSE", "value": "CLICK_DRAG"},
         {"properties": [("mode", "PIN")]}),
    )


TOOLS = (OPENCLARE_TL_loop_pin,)


class OPENCLARE_TL_loops_keyboard(draw.LoopTool):
    """The keyboard mode: that of the button of the toolbar."""

    bl_idname = draw.LOOPS
    bl_label = "Loops"
    bl_description = (
        "The keys of Blender's curves: click to choose a point (Shift to add), the line for the whole loop, A "
        "for all; G moves, R turns, S scales on the surface; X deletes; Ctrl+click adds a point, E extrudes "
        "from an end; V sets the handles. A drag moves what it presses, from nothing it draws a lasso. P pins: two "
        "points together, a point on a loop, two loops at their crossings, by a lasso (Enter: what is chosen); Alt+P "
        "unpins"
    )
    bl_keymap = (
        (edit.OPENCLARE_OT_loop_edit.bl_idname, {"type": "LEFTMOUSE", "value": "PRESS"}, None),
        (OPENCLARE_OT_loops_select.bl_idname, {"type": "LEFTMOUSE", "value": "CLICK"}, None),
        (OPENCLARE_OT_loops_select.bl_idname, {"type": "LEFTMOUSE", "value": "CLICK", "shift": True},
         {"properties": [("extend", True)]}),
        (OPENCLARE_OT_loops_add.bl_idname, {"type": "LEFTMOUSE", "value": "CLICK", "ctrl": True}, None),
        (OPENCLARE_OT_loops_select_all.bl_idname, {"type": "A", "value": "PRESS"}, {"properties": [("action", "SELECT")]}),
        (OPENCLARE_OT_loops_select_all.bl_idname, {"type": "A", "value": "PRESS", "alt": True},
         {"properties": [("action", "DESELECT")]}),
        (OPENCLARE_OT_loops_transform.bl_idname, {"type": "G", "value": "PRESS"}, {"properties": [("kind", "MOVE")]}),
        (OPENCLARE_OT_loops_transform.bl_idname, {"type": "R", "value": "PRESS"}, {"properties": [("kind", "ROTATE")]}),
        (OPENCLARE_OT_loops_transform.bl_idname, {"type": "S", "value": "PRESS"}, {"properties": [("kind", "SCALE")]}),
        (OPENCLARE_OT_loops_delete.bl_idname, {"type": "X", "value": "PRESS"}, None),
        (OPENCLARE_OT_loops_delete.bl_idname, {"type": "DEL", "value": "PRESS"}, None),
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
    )

    def draw_settings(context, layout, tool):
        layout.menu(edit.OPENCLARE_MT_handle_type.bl_idname)
        layout.prop(tool.operator_properties(edit.OPENCLARE_OT_loop_edit.bl_idname), "edge_snap")


CLASSES = (OPENCLARE_OT_loops_select, OPENCLARE_OT_loops_select_all, OPENCLARE_OT_loops_transform,
           OPENCLARE_OT_loops_delete, OPENCLARE_OT_loops_add, OPENCLARE_OT_loops_pin, OPENCLARE_OT_loops_unpin,
           OPENCLARE_OT_loops_lasso, OPENCLARE_OT_loop_pin)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
    CHOSEN.clear()
    FIRST.clear()
