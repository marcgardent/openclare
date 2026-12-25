"""The tools of the loops, one for each action, in the toolbar of the 3D
viewport (T) in Object Mode (docs/MESH_OVERLAY.md): Draw Loop, Ring Loop and
Delete Loop; those that edit a loop are in `edit`. Their strokes make loops
of the mesh (`loops`), kept as Bezier curves (`bezier`): lines drawn with
the mouse straight on a mesh, for the result to have a line of edges along
each. The mesh drawn on is the active object, selected; when the active
object is not a selected mesh, the tools show the cursor of a thing that
cannot be done, and a click does nothing.

The left button held down draws a stroke on the surface, as `trace` keeps
it: forward, back along the stroke to undo it, closed if let go with the
mouse at its start (a ring round the start fills to show it); pressed near an end of a loop drawn
before, it takes that loop up again from there. A ribbon is drawn over the
surface while the stroke goes on; on release the stroke becomes a loop with
the marks chosen in the header of the tool, one step of undo. Esc or the right
button drops the stroke under way.

The point that draws is pulled by the mouse on a rope (`trace.pulled`), as
the stabilizer of the annotation: the shake of the hand is left out and the
turns are rounded; the rope is drawn. With Snap to Hard Edges on in the
header, the point keeps to the hard edges of the mesh near it, as those of
a cube, as far as a radius drawn as a circle, and turns at their corners
(`edge_snap`); the hard edges are those openclare finds on the forms of the
object when it has some (`hooks.hard_edges_of`), else the folds of its
mesh, and the edges marked sharp and the borders. The snap is set in the
header only: the keys stay those of the curves (docs/MESH_OVERLAY.md GES-04).
While the tool is active the circle of the snap is drawn round the mouse,
in the colour of the marks, named beside it, dashed when the snap is off:
what the next stroke does is seen before it is drawn.

Delete Loop shows the loop under the mouse in red, and a click deletes it. The
tools that edit a loop are in `edit`.

Ring Loop draws a straight line across a limb, as a knife would, from one
side of it to the other: the plane of the view through the line cuts the
object, and the loop of that cut under the line is the loop made, all round the
limb, the hidden side too. The loop is shown while the line is drawn, so
that what is let go is what was seen; a cut that does not go round (through
a hole, off a border) or that finds nothing under the line makes no loop,
and says why.

The surface is the object as it is seen, modifiers applied, found by a ray
from the mouse into a BVH tree of it. The tree is built at the first stroke
on a shape and kept while the shape stays the same, so the strokes after
the first start at once; Ring Loop reads the triangles too, at its first
cut. The cut of the line is made away from the mouse, by a thread of its
own: on a big mesh the line follows the mouse at full speed and the loop
follows it as fast as it is cut.

With OPENCLARE_TIMINGS=1 in the environment, each stroke prints to the
console how long it took to start, how long the tool took for each event
of the mouse, how far apart the frames of the viewport were, and for Cut
Volume how long each cut took.
"""

import math
import os
import threading
import time

import blf
import bpy
import gpu
import mathutils
import numpy
from bpy_extras import view3d_utils
from gpu_extras.batch import batch_for_shader

from ..base import cut, edge_snap, errors, mesh_surface, pixels, trace
from ..base.viewport import END_SIZE, OFFSET, RIBBON_WIDTH, distance_2d, draw_stroke
from . import attributes, hooks, loops, mirror, overlay, pin_cycles, pins, selection, tool_state
from .overlay import curve_colour

# How far from the stroke the mouse may be and still take it back.
BACK_PIXELS = 30.0
# How long a way off the hard edges, in radii of the snap, the snap takes
# back to turn at the corner of the edge it left and the one it comes to.
CORNER_CUT = 6.0
# How far a loop drawn may stray from the stroke it is fitted on, in steps
# of the stroke (a few pixels of the viewport each, where it was drawn): the
# loop keeps as few control points as that allows.
FIT_STEPS = 1.0


TIMINGS = bool(os.environ.get("OPENCLARE_TIMINGS"))


class Timings:
    """How long a stroke took, where: kept always, printed with TIMINGS."""

    def __init__(self, tool):
        self.tool, self.began, self.prepared = tool, time.perf_counter(), 0.0
        self.events, self.frames = [], []

    def ready(self):
        self.prepared = time.perf_counter() - self.began

    def event(self, began):
        self.events.append(time.perf_counter() - began)

    def frame(self):
        self.frames.append(time.perf_counter())

    def report(self, cuts=()):
        if not TIMINGS:
            return
        apart = [b - a for a, b in zip(self.frames, self.frames[1:])]
        parts = [f"started in {1000 * self.prepared:.0f} ms", spread("events", self.events),
                 spread("frames apart", apart)]
        if cuts:
            parts.append(spread("cuts", cuts))
        print(f"openclare timings, {self.tool}: " + "; ".join(parts))


def spread(name, values):
    if not values:
        return f"no {name}"
    return f"{len(values)} {name}, {1000 * sum(values) / len(values):.1f} ms mean, {1000 * max(values):.1f} ms max"


def kept(context, owner, points, closed, marks, taken, tolerance):
    """What a stroke let go makes: a loop of `owner`, or the loop of that
    index `taken` up again, fitted within `tolerance`."""
    if taken is not None:
        loop = loops.layer(owner.data).items[taken]
    else:
        loop = loops.add(owner.data, points, closed, marks)
    loops.made_curve(context, owner, loop, points, closed, tolerance)
    return taken if taken is not None else len(loops.layer(owner.data).items) - 1


def stroke_made(context, owner, points, closed, marks, taken, tolerance, reach):
    """What a stroke let go makes (Draw, docs/MESH_OVERLAY.md DES-04): clipped at the
    cut of the mirror, each part on the side it starts on a loop, the first
    the loop `taken` up (MIR-20); their ends on the cut, or within `reach` of it,
    held there (MIR-16); pinned where they cross the other loops and where an end
    stops on one (`pins.pin_drawn`). Returns what was done, in words, or None
    if nothing was made. Where a pin cannot be laid, the loop stays as
    drawn. Raises `pins.Refused` in a hidden overlay (CAL-11)."""
    pins.refuse_hidden(owner)
    pieces = mirror.clipped_stroke(context, owner, points, closed)
    if not pieces:
        return None
    project = loops.layer_to_write(owner.data)
    made_ids = []
    for number, (points, closed) in enumerate(pieces):
        index = kept(context, owner, points, closed, marks, taken if number == 0 else None, tolerance)
        loops.give_ids(project, (project.items[index],))
        made_ids.append([control.id for control in project.items[index].controls])
    said = []
    for ids in made_ids:
        found = pin_cycles.by_id(project)
        where = next((found[one][0] for one in ids if one in found), None)
        if where is None:
            continue
        try:
            held = pins.snap_ends(context, owner, where, reach)
        except pins.Refused:
            # The curve cannot be laid with its end on the cut: it stays as
            # drawn, its end near the cut.
            held = 0
        if held:
            said.append(f"{held} end{'s' if held != 1 else ''} pinned on the mirror")
        found = pin_cycles.by_id(project)
        where = next((found[one][0] for one in ids if one in found), None)
        if where is None:
            continue
        try:
            words = pins.pin_drawn(context, owner, where, reach)
        except pins.Refused:
            # Not pinned where it cannot be laid: the curve stays as drawn.
            words = None
        if words:
            said.append(words)
    selection.choose_ids(owner, {one for ids in made_ids for one in ids})
    return "; ".join(said)


def drawn_loops(owner):
    """The loops of `owner` that can be taken up again: (index, points,
    closed)."""
    return [
        (index, [tuple(point) for point in loops.points_of(loop)], loop.closed)
        for index, loop in enumerate(loops.layer(owner.data).items)
        if len(loop.points) >= 2 and loops.visible(loop)
    ]


class OPENCLARE_OT_draw_loop(bpy.types.Operator):
    """Draw a curve on the object: forward to draw, back along it to undo, let go at its start to close
    it; from an end of a curve to take it up again"""

    bl_idname = "object.openclare_draw_loop"
    bl_label = "Draw Curve"
    bl_options = {"REGISTER", "UNDO"}

    # The marks declared (`attributes`) are put here as the class is
    # registered: those of the loops to come.
    rope: bpy.props.FloatProperty(
        name="Rope",
        description=(
            "The point that draws is pulled by the mouse on a rope this long, in pixels: the shake of the hand "
            "is left out and the turns are rounded. 0 draws under the mouse"
        ),
        subtype="PIXEL",
        default=30.0,
        min=0.0,
        soft_max=100.0,
    )
    edge_snap: bpy.props.BoolProperty(
        name="Snap to Hard Edges",
        description=(
            "The stroke keeps to the hard edges of the mesh near it, as those of a cube, and turns at their corners: "
            "those found on the Forms when the object has some, else where its faces fold, and the edges marked sharp"
        ),
        default=False,
    )
    width: bpy.props.FloatProperty(
        name="Width",
        description="How wide the ribbon of the stroke is drawn, in pixels",
        subtype="PIXEL",
        default=RIBBON_WIDTH,
        min=1.0,
        soft_max=30.0,
    )
    spacing: bpy.props.FloatProperty(
        name="Spacing",
        description="How far apart the points of the stroke are laid, in pixels where it starts",
        subtype="PIXEL",
        default=pixels.STEP_PIXELS,
        min=1.0,
        soft_max=30.0,
    )
    back_band: bpy.props.FloatProperty(
        name="Back",
        description="How far from the stroke the point that draws may be and still take it back, in pixels",
        subtype="PIXEL",
        default=BACK_PIXELS,
        min=1.0,
        soft_max=100.0,
    )
    close: bpy.props.FloatProperty(
        name="Close",
        description=(
            "How near its start the stroke must be let go to close it, and how near an end of a curve a press "
            "takes the curve up again, in pixels"
        ),
        subtype="PIXEL",
        default=pixels.PICK,
        min=1.0,
        soft_max=100.0,
    )
    fit: bpy.props.FloatProperty(
        name="Fit",
        description=(
            "How far the curve made may stray from the stroke, in pixels where it starts: more, and the curve "
            "has fewer control points"
        ),
        subtype="PIXEL",
        default=pixels.STEP_PIXELS,
        min=0.5,
        soft_max=30.0,
    )
    snap_radius: bpy.props.FloatProperty(
        name="Radius",
        description="How far from the stroke the snap looks for a hard edge, in pixels: drawn as a circle",
        subtype="PIXEL",
        default=15.0,
        min=3.0,
        soft_max=100.0,
    )

    @classmethod
    def poll(cls, context):
        # Always there in the viewport, so that no click of the tool falls
        # through to Blender's own, which would move the object dragged.
        return context.area is not None and context.area.type == "VIEW_3D"

    def invoke(self, context, event):
        if tool_state.other_mode(context, event, STROKE_TOOLS):
            return {"PASS_THROUGH"}
        self.timings = Timings("Draw Curve")
        mouse = (event.mouse_region_x, event.mouse_region_y)
        self.owner = tool_state.target(context)
        if self.owner is None:
            return tool_state.nothing_to_draw_on(mouse)
        if tool_state.hidden(self, self.owner):
            return {"CANCELLED"}
        self.tree = mesh_surface.surface_tree(context, self.owner)
        start = pixels.hit(context, self.owner, self.tree, mouse)
        if start is None:
            # Off the object: the click is the tool's, and does nothing but say why.
            self.report({"WARNING"}, "Draw on the model")
            return {"CANCELLED"}
        self.handles = ()
        if mirror.on_image(self.owner, tuple(start)):
            # Pressed on the side of the mirror's images: the stroke starts
            # where the mouse comes onto the side drawn on, at the cut
            # (`wait`, docs/MESH_OVERLAY.md MIR-18).
            self.waiting = tuple(start)
            # In only once the stroke runs: a press off the mesh, cancelled
            # above, would stay in for good (`tool_state.drawing`).
            tool_state.DRAWING.add(self)
            context.window_manager.modal_handler_add(self)
            self.timings.ready()
            return {"RUNNING_MODAL"}
        self.waiting = None
        self.begin(context, mouse, start, on_edge=hooks.edge_snap(self))
        tool_state.DRAWING.add(self)
        context.window_manager.modal_handler_add(self)
        context.region.tag_redraw()
        self.timings.ready()
        return {"RUNNING_MODAL"}

    def begin(self, context, mouse, start, on_edge=False):
        """The stroke started at `start`, under `mouse`: taken up from the
        end of a loop there, or a new one."""
        pixel = pixels.pixel_at(context, self.owner, start)
        self.pixel = pixel
        step, near, back = self.spacing * pixel, self.close * pixel, self.back_band * pixel
        self.taken = None
        self.from_cut = None
        # Where the mirror drops what is drawn beyond its cut, if it does.
        self.dropped = None
        # The hard edge the stroke is on, for the snap to turn at the
        # corner when it goes on to the next one.
        self.edge, self.edge_at = None, 1
        if on_edge:
            start, self.edge = pixels.on_edge(context, self.owner, self.tree, mouse, self.snap_radius, hooks.hard_edges_of)
        curves = drawn_loops(self.owner)
        end = trace.end_near([(points, closed) for _, points, closed in curves], start, near)
        if end is not None:
            index, at_start = end
            self.taken, points, closed = curves[index]
            self.stroke = trace.taken_up(points, closed, at_start, step, near, back=back)
            # An end on the cut of the mirror: the stroke goes on with the
            # loop on its side, or makes a new loop from the cut on the
            # other side (`across`), as Extrude does (docs/MESH_OVERLAY.md MIR-23).
            end = points[0] if at_start else points[-1]
            if not closed and mirror.on_cut(self.owner, end):
                self.from_cut = (tuple(end), points, len(self.stroke.points))
        else:
            self.stroke = trace.Trace(start, step, near, back=back)
        self.colour = curve_colour(attributes.marks_of(self))
        if self.taken is not None:
            told = loops.layer(self.owner.data).items[self.taken]
            self.colour = curve_colour(loops.marks_of(told))
        # The point that draws, on the screen, and the mouse that pulls it.
        self.head = self.mouse = mouse
        self.handles = (
            bpy.types.SpaceView3D.draw_handler_add(self.draw, (context,), "WINDOW", "POST_VIEW"),
            bpy.types.SpaceView3D.draw_handler_add(self.draw_pull, (context,), "WINDOW", "POST_PIXEL"),
        )

    def wait(self, context, event):
        """Pressed on the side of the mirror's images: the mouse followed
        until it comes onto the side drawn on, and the stroke started there,
        on the cut where the mouse crossed it; let go before, nothing."""
        if event.type == "MOUSEMOVE":
            mouse = (event.mouse_region_x, event.mouse_region_y)
            place = pixels.hit(context, self.owner, self.tree, mouse)
            if place is None:
                return {"RUNNING_MODAL"}
            place = tuple(place)
            if mirror.on_image(self.owner, place):
                self.waiting = place
                return {"RUNNING_MODAL"}
            axis = mirror.axis_of(self.owner)
            crossed = mirror.crossing(self.waiting, place, axis) if self.waiting[axis] != place[axis] else place
            start = mirror.onto_cut(context, self.owner, axis, crossed)
            self.waiting = None
            at = pixels.to_screen(context, self.owner, start)
            # The stroke's head on the cut, pulled to the mouse at once.
            self.begin(context, (at.x, at.y) if at is not None else mouse, start)
            return self.step(context, event)
        if event.type == "LEFTMOUSE" and event.value == "RELEASE" or event.type in {"ESC", "RIGHTMOUSE"}:
            self.stop(context)
            return {"CANCELLED"}
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        began = time.perf_counter()
        try:
            return self.step(context, event)
        finally:
            self.timings.event(began)

    def step(self, context, event):
        if self.waiting is not None:
            return self.wait(context, event)
        if event.type == "MOUSEMOVE":
            self.mouse = (event.mouse_region_x, event.mouse_region_y)
            head = trace.pulled(self.head, self.mouse, self.rope)
            pull = (head[0] - self.head[0], head[1] - self.head[1])
            self.head = head
            changed = False
            if pull != (0.0, 0.0):
                if not hooks.edge_snap(self):
                    point = pixels.hit(context, self.owner, self.tree, head)
                else:
                    point, edge = pixels.on_edge(context, self.owner, self.tree, head, self.snap_radius,
                                                 hooks.hard_edges_of)
                    changed = self.edge_step(context, point, edge)
                    point = None
                changed = (point is not None and self.stroke.move(point) != "still") or changed
            changed = self.across(self.stroke.head) or changed
            # Closing is judged under the mouse, not at the head that lags
            # it on the rope.
            was = self.stroke.closed
            if self.rope > 0.0:
                under = pixels.hit(context, self.owner, self.tree, self.mouse)
                if under is not None:
                    self.stroke.aim(under)
            changed = changed or self.stroke.closed != was
            # Only the region of the viewport is drawn again, and only when
            # the ribbon, the rope, the circle of the snap or the cue of
            # closing changed.
            # Where the stroke would connect, judged under the mouse, not at
            # the head that lags it on the rope: the stroke as if it went on
            # to the mouse (docs/MESH_OVERLAY.md DES-07).
            self.under = pixels.hit(context, self.owner, self.tree, self.mouse)
            reaching = list(self.stroke.points) + ([tuple(self.under)] if self.under is not None else [])
            self.ahead = pins.drawn_pins(self.owner, reaching, self.stroke.closed, self.close * self.pixel, self.taken)
            # Where it meets the cut of the mirror, and what of it is kept.
            self.ahead += mirror.drawn(context, self.owner, reaching, self.stroke.closed, self.close * self.pixel)
            self.shown = mirror.clipped_stroke(context, self.owner, self.stroke.points, self.stroke.closed, project=False)
            # What the mirror drops of the stroke as if it went on to the
            # mouse: the place it stops at on the cut, shown with the mouse
            # tied to it (`draw_dropped`), so that a stroke drawn beyond the
            # cut is never lost unseen.
            kept = mirror.clipped_stroke(context, self.owner, reaching, self.stroke.closed, project=False)
            was = self.dropped
            self.dropped = None
            if len(kept) != 1 or len(kept[0][0]) != len(reaching):
                self.dropped = kept[0][0][-1] if kept else reaching[0]
            changed = changed or (was is None) != (self.dropped is None)
            if self.ahead or changed or self.rope > 0.0 or (hooks.edge_snap(self) and pull != (0.0, 0.0)):
                context.region.tag_redraw()
            return {"RUNNING_MODAL"}
        if event.type == "LEFTMOUSE" and event.value == "RELEASE":
            return self.finish(context)
        if event.type in {"ESC", "RIGHTMOUSE"}:
            self.stop(context)
            return {"CANCELLED"}
        return {"RUNNING_MODAL"}

    def across(self, point):
        """The stroke taken up from an end of a loop on the cut of the
        mirror made a new loop from there once its head, at `point`, is
        across the cut from that loop (docs/MESH_OVERLAY.md MIR-08): the stroke
        does not go on with a loop it could only stop on the cut. Whether it
        was."""
        if self.from_cut is None or self.taken is None or point is None:
            return False
        end, points, count = self.from_cut
        if not mirror.across_from(self.owner, points, point):
            return False
        old = self.stroke
        self.stroke = trace.Trace(end, old.step, old.near, old.reach, old.closing_length, old.back)
        self.stroke.points += [tuple(p) for p in old.points[count:]]
        self.stroke.mouse = old.mouse
        self.taken, self.from_cut = None, None
        self.colour = curve_colour(attributes.marks_of(self))
        return True

    def edge_step(self, context, point, edge):
        """The stroke goes on to `point` with the snap on, `edge` the hard
        edge it is on (None off the edges): whether the stroke changed. From
        one edge to the next one, it goes through their corner; where it
        left the edges a short way to cut the corner (the rope rounds it),
        that way is taken back and the corner put in its place."""
        if point is None:
            return False
        changed = False
        turn = edge_snap.corner(self.edge, edge)
        if turn is not None:
            off = self.stroke.points[self.edge_at:]
            way = sum(trace.distance(a, b) for a, b in zip(off, off[1:]))
            if self.edge_at < len(self.stroke.points) and way <= CORNER_CUT * self.snap_radius * self.pixel:
                del self.stroke.points[max(self.edge_at, 1):]
                changed = True
            changed = self.stroke.move(tuple(mesh_surface.hard_edges(context, self.owner, hooks.hard_edges_of).positions[turn])) != "still" or changed
        changed = self.stroke.move(point) != "still" or changed
        if edge is not None:
            self.edge, self.edge_at = edge, len(self.stroke.points)
        return changed

    def finish(self, context):
        self.stop(context)
        under = getattr(self, "under", None)
        if under is not None and not self.stroke.closed and any(
                math.dist(place, under) <= self.close * self.pixel for place, _ in getattr(self, "ahead", ())):
            # Let go with the mouse on what was lit: the stroke goes on to it.
            self.stroke.move(tuple(under))
        made = self.stroke.curve()
        if made is None:
            return {"CANCELLED"}
        points, closed = made
        said = stroke_made(context, self.owner, points, closed, attributes.marks_of(self), self.taken,
                           self.fit * self.pixel, self.close * self.pixel)
        if said is None:
            return {"CANCELLED"}
        if said:
            self.report({"INFO"}, said)
        return {"FINISHED"}

    def stop(self, context):
        """The stroke ended: once only, though an error after the release
        ends it again (`errors.guarded`)."""
        tool_state.DRAWING.discard(self)
        handles, self.handles = self.handles, ()
        if not handles:
            return
        for handle in handles:
            bpy.types.SpaceView3D.draw_handler_remove(handle, "WINDOW")
        if context.region is not None:
            context.region.tag_redraw()
        self.timings.report()

    def cancel(self, context):
        """Ended by Blender: the stroke under way is dropped."""
        self.stop(context)

    def draw(self, context):
        self.timings.frame()
        # Only what the mirror keeps of it (`mirror.clipped_stroke`); what
        # it drops, thin and faded in the colour of its axis.
        axis = mirror.axis_of(self.owner)
        if getattr(self, "dropped", None) is not None and axis is not None:
            draw_stroke(context, self.owner.matrix_world, self.stroke.points, self.stroke.closed,
                        mirror.COLOURS[axis][:3] + (0.45,), max(1.0, self.width * 0.5))
        for points, closed in getattr(self, "shown", None) or [(self.stroke.points, self.stroke.closed)]:
            draw_stroke(context, self.owner.matrix_world, points, closed, self.colour, self.width)

    @errors.guarded
    def draw_pull(self, context):
        """The rope, from the point that draws to the mouse, and the point;
        the circle of the snap round the point."""
        draw_snap(context, self.head, self.snap_radius, hooks.edge_snap(self), self.colour)
        draw_close(context, self.owner.matrix_world, self.stroke, self.close, self.colour)
        draw_ahead(context, self.owner, getattr(self, "ahead", ()))
        draw_dropped(context, self.owner, getattr(self, "dropped", None), self.mouse)
        if self.rope <= 0.0:
            return
        colour = self.colour[:3] + (0.6,)
        line = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
        gpu.state.blend_set("ALPHA")
        line.bind()
        line.uniform_float("viewportSize", (context.region.width, context.region.height))
        line.uniform_float("lineWidth", 1.5)
        line.uniform_float("color", colour)
        batch_for_shader(line, "LINES", {"pos": [(*self.head, 0.0), (*self.mouse, 0.0)]}).draw(line)
        dot = gpu.shader.from_builtin("POINT_UNIFORM_COLOR")
        point = batch_for_shader(dot, "POINTS", {"pos": [(*self.head, 0.0)]})
        gpu.state.point_size_set(6.0)
        dot.bind()
        dot.uniform_float("color", colour)
        point.draw(dot)
        gpu.state.point_size_set(1.0)
        gpu.state.blend_set("NONE")


# The name of the snap, beside its circle.
SNAP_NAME = "Hard Edges"


def draw_ahead(context, owner, places):
    """Where a stroke would connect if let go now (`pins.drawn_pins`): a dot
    and a ring in the colour of a pin at each, with the word of the
    connection rule, "Pin" or "Fuse"."""
    spots = []
    for place, word in places:
        at = pixels.to_screen(context, owner, place)
        if at is not None:
            spots.append((at.x, at.y, 0.0))
            overlay.draw_brush(context, (at.x, at.y), pixels.PICK, overlay.PINNED, f"{word} point")
    if spots:
        # A dot of the pin to come, as a pinned point is ringed.
        dot = gpu.shader.from_builtin("POINT_UNIFORM_COLOR")
        gpu.state.blend_set("ALPHA")
        gpu.state.point_size_set(overlay.PIN_SIZE)
        dot.bind()
        dot.uniform_float("color", overlay.PINNED)
        batch_for_shader(dot, "POINTS", {"pos": spots}).draw(dot)
        gpu.state.point_size_set(1.0)
        gpu.state.blend_set("NONE")


# The words by the mouse while the mirror drops what is drawn beyond its cut.
DROPPED = "Mirror: stops here"


def draw_dropped(context, owner, place, mouse):
    """Where the mirror stops a stroke drawn beyond its cut (`place`, on the
    cut): a ring there in the colour of the axis, a dashed line from it to
    the mouse and words beside the mouse, so that what is drawn beyond the
    cut and dropped is seen at once. Nothing when the mirror drops
    nothing."""
    axis = mirror.axis_of(owner)
    if place is None or axis is None:
        return
    at = pixels.to_screen(context, owner, place)
    if at is None:
        return
    colour = mirror.COLOURS[axis][:3] + (1.0,)
    overlay.draw_brush(context, (at.x, at.y), pixels.PICK, colour, "")
    gap = math.hypot(mouse[0] - at.x, mouse[1] - at.y)
    line = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
    gpu.state.blend_set("ALPHA")
    line.bind()
    line.uniform_float("viewportSize", (context.region.width, context.region.height))
    line.uniform_float("lineWidth", 2.0)
    line.uniform_float("color", colour[:3] + (0.9,))
    if gap > pixels.PICK:
        dashes, count = [], max(2, int(gap / 6.0))
        for k in range(0, count - 1, 2):
            for t in (k / count, (k + 1) / count):
                dashes.append((at.x + t * (mouse[0] - at.x), at.y + t * (mouse[1] - at.y), 0.0))
        batch_for_shader(line, "LINES", {"pos": dashes}).draw(line)
    font = 0
    blf.size(font, 14.0)
    blf.color(font, *colour[:3], 1.0)
    blf.position(font, mouse[0] + 14.0, mouse[1] - 20.0, 0.0)
    blf.draw(font, DROPPED)
    gpu.state.blend_set("NONE")


def draw_snap(context, centre, radius, snap, colour, size=None):
    """The circle of the snap round `centre`, in pixels of the region:
    dashed when the snap is off, whole with its name beside it when `snap`
    is on. `size` is that of the region, read from `context` if not
    given."""
    width, height = size or (context.region.width, context.region.height)
    ring = [(centre[0] + radius * math.cos(a), centre[1] + radius * math.sin(a), 0.0)
            for a in (2.0 * math.pi * k / 48 for k in range(48))]
    line = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
    gpu.state.blend_set("ALPHA")
    line.bind()
    line.uniform_float("viewportSize", (width, height))
    line.uniform_float("lineWidth", 1.5)
    line.uniform_float("color", colour[:3] + (0.8 if snap else 0.5,))
    if not snap:
        dashes = [point for k in range(0, 48, 2) for point in (ring[k], ring[k + 1])]
        batch_for_shader(line, "LINES", {"pos": dashes}).draw(line)
    else:
        batch_for_shader(line, "LINE_LOOP", {"pos": ring}).draw(line)
        font = 0
        blf.size(font, 13.0)
        blf.color(font, *colour[:3], 1.0)
        blf.position(font, centre[0] + radius + 6.0, centre[1] - 5.0, 0.0)
        blf.draw(font, SNAP_NAME)
    gpu.state.blend_set("NONE")


def draw_close(context, matrix_world, stroke, radius, colour):
    """The cue of closing, round the start of a stroke long enough to close:
    a dashed ring of the radius that closes it, whole and filled when
    letting go now would close it, with "Close" beside it."""
    if len(stroke.points) < 3 or stroke.length() < stroke.closing_length:
        return
    at = view3d_utils.location_3d_to_region_2d(context.region, context.region_data,
                                               matrix_world @ mathutils.Vector(stroke.points[0]))
    if at is None:
        return
    shut = stroke.closed
    ring = [(at.x + radius * math.cos(a), at.y + radius * math.sin(a), 0.0)
            for a in (2.0 * math.pi * k / 32 for k in range(32))]
    gpu.state.blend_set("ALPHA")
    if shut:
        fill = gpu.shader.from_builtin("UNIFORM_COLOR")
        fill.bind()
        fill.uniform_float("color", colour[:3] + (0.35,))
        batch_for_shader(fill, "TRI_FAN", {"pos": [(at.x, at.y, 0.0)] + ring + ring[:1]}).draw(fill)
    line = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
    line.bind()
    line.uniform_float("viewportSize", (context.region.width, context.region.height))
    line.uniform_float("lineWidth", 2.5 if shut else 1.5)
    line.uniform_float("color", colour[:3] + (1.0 if shut else 0.6,))
    if shut:
        batch_for_shader(line, "LINE_LOOP", {"pos": ring}).draw(line)
        font = 0
        blf.size(font, 13.0)
        blf.color(font, *colour[:3], 1.0)
        blf.position(font, at.x + radius + 6.0, at.y - 5.0, 0.0)
        blf.draw(font, "Close")
    else:
        dashes = [point for k in range(0, 32, 2) for point in (ring[k], ring[k + 1])]
        batch_for_shader(line, "LINES", {"pos": dashes}).draw(line)
    gpu.state.blend_set("NONE")


def loop_pressed(context, owner, mouse, near):
    """The loop a click at `mouse` is on, judged on the screen within `near`
    pixels, where the object does not hide it: (index of the loop, its points
    on the screen), or (None, None)."""
    if owner is None or loops.hidden_said(owner.data):
        return None, None
    region = context.region
    # The view of this region: in a quad view, context.region_data may be
    # that of another.
    view = getattr(region, "data", None) or context.region_data
    matrix = numpy.array(view.perspective_matrix @ owner.matrix_world)
    tree = mesh_surface.surface_tree(context, owner)
    best = None
    for index, loop in enumerate(loops.layer(owner.data).items):
        points = loops.points_of(loop)
        if not len(points) or not loops.visible(loop):
            continue
        clip = numpy.hstack([points, numpy.ones((len(points), 1))]) @ matrix.T
        seen = clip[:, 3] > 1e-9
        screen = numpy.full((len(points), 2), numpy.inf)
        screen[seen] = (clip[seen, :2] / clip[seen, 3:4] + 1.0) * 0.5 * numpy.array((region.width, region.height))
        gaps = numpy.hypot(screen[:, 0] - mouse[0], screen[:, 1] - mouse[1])
        close = numpy.flatnonzero(gaps <= (near if best is None else min(near, best[0])))
        for i in close[numpy.argsort(gaps[close], kind="stable")]:
            if pixels.seen(context, owner, tree, tuple(map(float, points[i]))):
                best = (float(gaps[i]), index, screen)
                break
    return (None, None) if best is None else best[1:]


def draw_doomed(context, screen, closed, mouse):
    """The loop a click of Delete Loop would delete, over it in red on the
    screen, with "Delete" by the mouse."""
    seen = [(x, y, 0.0) for x, y in screen if x != float("inf")]
    if len(seen) < 2:
        return
    line = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
    gpu.state.blend_set("ALPHA")
    line.bind()
    line.uniform_float("viewportSize", (context.region.width, context.region.height))
    line.uniform_float("lineWidth", 4.0)
    line.uniform_float("color", DOOMED)
    batch_for_shader(line, "LINE_LOOP" if closed else "LINE_STRIP", {"pos": seen}).draw(line)
    font = 0
    blf.size(font, 13.0)
    blf.color(font, *DOOMED)
    blf.position(font, mouse[0] + 12.0, mouse[1] + 12.0, 0.0)
    blf.draw(font, "Delete")
    gpu.state.blend_set("NONE")


# The colour of a loop about to be deleted.
DOOMED = (1.0, 0.25, 0.2, 1.0)


# How near the cut of the mirror, in pixels, the cursor of Draw shows the
# side a stroke pressed there keeps to.
SIDE_PIXELS = 60.0


def mirror_side(context, owner, in_region):
    """What the cursor of Draw shows of the mirror at `in_region`: (place
    under the mouse, 1 or -1 the side drawn on, which a stroke pressed near
    the cut keeps to; or 0 on the side of the images, where a stroke waits
    to come onto that side), or None when the mirror is off, the mouse is off the mesh, or
    far from the cut on the side drawn on."""
    axis = mirror.axis_of(owner)
    if axis is None:
        return None
    tree = mesh_surface.surface_tree(context, owner)
    place = pixels.hit(context, owner, tree, in_region)
    if place is None:
        return None
    if mirror.on_image(owner, tuple(place)):
        return place, 0
    if abs(place[axis]) > SIDE_PIXELS * pixels.pixel_at(context, owner, place):
        return None
    return place, mirror.drawn_side(owner)


def draw_mirror_side(context, owner, mouse, corner, properties):
    """The mirror at the cursor of Draw (docs/MESH_OVERLAY.md AFF-15 to AFF-17): an
    arrow from the mouse towards the side drawn on, in the colour of the
    axis, with its name, "+X" or "-X", near the cut; on the side of the
    images, "starts on +X": a stroke pressed there starts where the mouse
    comes onto that side."""
    in_region = (mouse[0] - corner[0], mouse[1] - corner[1])
    found = mirror_side(context, owner, in_region)
    if found is None:
        return
    place, side = found
    axis = mirror.axis_of(owner)
    colour = mirror.COLOURS[axis][:3] + (1.0,)
    start = properties.snap_radius + 4.0
    at = pixels.to_screen(context, owner, tuple(place))
    ahead = list(place)
    ahead[axis] += 20.0 * pixels.pixel_at(context, owner, place)
    to = pixels.to_screen(context, owner, tuple(ahead))
    if at is None or to is None:
        return
    way = (to.x - at.x, to.y - at.y)
    length = math.hypot(*way)
    if length < 1e-6:
        return
    towards = mirror.drawn_side(owner)
    d = (towards * way[0] / length, towards * way[1] / length)
    a = (mouse[0] + start * d[0], mouse[1] + start * d[1])
    b = (mouse[0] + (start + 28.0) * d[0], mouse[1] + (start + 28.0) * d[1])
    across = (-d[1], d[0])
    lines = [a, b]
    for turn in (1, -1):
        lines += [b, (b[0] - 9.0 * d[0] + turn * 6.0 * across[0], b[1] - 9.0 * d[1] + turn * 6.0 * across[1])]
    word = mirror.side_name(owner) if side else f"starts on {mirror.side_name(owner)}"
    line = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
    gpu.state.blend_set("ALPHA")
    line.bind()
    line.uniform_float("viewportSize", (context.region.width, context.region.height))
    line.uniform_float("lineWidth", 2.5)
    line.uniform_float("color", colour)
    batch_for_shader(line, "LINES", {"pos": [(x, y, 0.0) for x, y in lines]}).draw(line)
    font = 0
    blf.size(font, 14.0)
    blf.color(font, *colour[:3], 1.0)
    blf.position(font, mouse[0] + 12.0, mouse[1] - properties.snap_radius - 22.0, 0.0)
    blf.draw(font, f"Mirror: {word}")
    gpu.state.blend_set("NONE")


def draw_tool_properties(context):
    """The settings of Draw Loop in the header of the active tool, when it
    is Draw Loop; None otherwise."""
    if tool_state.loop_tool(context) not in STROKE_TOOLS:
        return None
    return tool_state.active_tool(context).operator_properties(OPENCLARE_OT_draw_loop.bl_idname)


def draw_marks(layout, properties):
    """The marks of the loops to come, in the header of a tool."""
    attributes.draw_marks(layout, properties)


# How many points along the line drawn are looked under for the surface the
# loop must pass by; the most a loop may pass from it, in steps; how far the
# mouse moves, in pixels, before the line is cut again; and how often the
# tool looks for a cut made, in seconds.
LINE_SAMPLES = 32
UNDER_STEPS = 3.0
MOVE_PIXELS = 2.0
LOOK_EVERY = 0.02


def cut_plane(context, owner, tree, start, end):
    """The plane of the view through the line from `start` to `end` (region
    pixels) and the point of the surface under the line nearest its middle,
    in the space of `owner`: (plane, under, None), or (None, None, why there
    is none)."""
    region, view = context.region, context.region_data
    into = owner.matrix_world.inverted()
    rays = []
    for mouse in (start, end):
        origin = view3d_utils.region_2d_to_origin_3d(region, view, mouse)
        direction = view3d_utils.region_2d_to_vector_3d(region, view, mouse)
        rays += [tuple(into @ origin), tuple((into.to_3x3() @ direction).normalized())]
    plane = cut.plane_through_rays(*rays)
    if plane is None:
        return None, None, "draw a line across the limb"
    for k in sorted(range(LINE_SAMPLES + 1), key=lambda k: abs(k - LINE_SAMPLES / 2)):
        t = k / LINE_SAMPLES
        under = pixels.hit(context, owner, tree, (start[0] + t * (end[0] - start[0]), start[1] + t * (end[1] - start[1])))
        if under is not None:
            return plane, under, None
    return None, None, "the line does not cross the object"


def loop_under(surface, plane, under, farthest):
    """The loop of the cut of `surface` (`cut_surface`) by `plane` that
    passes by `under`, no farther than `farthest`: (points, None), or (None,
    why there is none). Nothing of Blender: it runs in the thread of the
    cut."""
    loop, gap = cut.nearest_loop(mesh_surface.cut_loops(surface, *plane), under)
    if loop is None or gap > farthest:
        return None, "the cut finds no surface under the line"
    if not loop[1]:
        return None, "the cut does not go round: it runs into a hole or a border"
    return [tuple(point) for point in loop[0]], None


class Cutter:
    """Cuts the latest line asked for, in a thread of its own: numpy only,
    nothing of Blender. A line asked for while one is cut waits, and only
    the latest waits."""

    def __init__(self, surface, farthest):
        self.surface, self.farthest = surface, farthest
        self.lock, self.wake = threading.Lock(), threading.Event()
        self.asked = self.done = None
        self.open, self.times = True, []
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def ask(self, serial, plane, under):
        with self.lock:
            self.asked = (serial, plane, under)
        self.wake.set()

    def take(self):
        """The latest cut made since the last taken: (serial, (points, why)),
        or None."""
        with self.lock:
            done, self.done = self.done, None
        return done

    def close(self):
        self.open = False
        self.wake.set()

    def run(self):
        try:
            self.surface.spheres()
        except Exception:  # noqa: BLE001 - made again, and said, at the first cut
            pass
        while True:
            self.wake.wait()
            self.wake.clear()
            if not self.open:
                return
            with self.lock:
                asked, self.asked = self.asked, None
            if asked is None:
                continue
            serial, plane, under = asked
            began = time.perf_counter()
            try:
                made = loop_under(self.surface, plane, under, self.farthest)
            except Exception as error:  # noqa: BLE001 - said in the header, not lost in a thread
                made = None, f"the cut failed: {error}"
            self.times.append(time.perf_counter() - began)
            with self.lock:
                self.done = (serial, made)


def ring_made(context, owner, points, marks, tolerance, step):
    """The loop a ring makes (Ring, DES-14): closed; cut by the mirror, the
    part on the side drawn on, an open loop, its ends held on the cut; all on
    the side of the images, its image is made, on the side drawn on
    (docs/MESH_OVERLAY.md MIR-21, MIR-22). Returns its index; None for none.
    Raises `pins.Refused` in a hidden overlay (CAL-11)."""
    pins.refuse_hidden(owner)
    pieces = mirror.clipped_stroke(context, owner, points, True, mirror.ring_side(owner, points))
    if not pieces:
        axis = mirror.axis_of(owner)
        points = [tuple(-c if k == axis else c for k, c in enumerate(point)) for point in points]
        pieces = mirror.clipped_stroke(context, owner, points, True, mirror.ring_side(owner, points))
    if not pieces:
        return None
    points, closed = max(pieces, key=lambda piece: len(piece[0]))
    loop = loops.add(owner.data, points, closed, marks)
    loops.made_curve(context, owner, loop, points, closed, tolerance)
    index = len(loops.layer(owner.data).items) - 1
    if not closed:
        try:
            pins.snap_ends(context, owner, index, step)
        except pins.Refused:
            # Its ends not held on the cut: the loop stays as it was made.
            pass
    return index


class OPENCLARE_OT_ring_loop(bpy.types.Operator):
    """Draw a line across a limb, from one side to the other: the curve goes all round it, where the line cut
    it, the hidden side too"""

    bl_idname = "object.openclare_ring_loop"
    bl_label = "Ring Curve"
    bl_options = {"REGISTER", "UNDO"}

    # The marks declared (`attributes`) are put here as the class is
    # registered: those of the loops to come.

    @classmethod
    def poll(cls, context):
        return OPENCLARE_OT_draw_loop.poll(context)

    def invoke(self, context, event):
        if tool_state.other_mode(context, event, {OPENCLARE_TL_loop_ring.bl_idname}):
            return {"PASS_THROUGH"}
        self.timings = Timings("Ring Curve")
        self.start = self.end = self.asked_end = (event.mouse_region_x, event.mouse_region_y)
        self.owner = tool_state.target(context)
        if self.owner is None:
            return tool_state.nothing_to_draw_on(self.start)
        if tool_state.hidden(self, self.owner):
            return {"CANCELLED"}
        self.tree = mesh_surface.surface_tree(context, self.owner)
        self.surface = mesh_surface.cut_surface(context, self.owner)
        self.farthest = UNDER_STEPS * mesh_surface.step_of(self.owner)
        self.cutter = Cutter(self.surface, self.farthest)
        # Each line asked for has a number: the loop shown is that of the
        # line `shown`, the latest asked for is `serial`.
        self.serial = self.shown = 0
        self.ring, self.why, self.header = None, None, None
        self.colour = curve_colour(attributes.marks_of(self))
        self.handles = (
            bpy.types.SpaceView3D.draw_handler_add(self.draw_loop, (context,), "WINDOW", "POST_VIEW"),
            bpy.types.SpaceView3D.draw_handler_add(self.draw_line, (context,), "WINDOW", "POST_PIXEL"),
        )
        self.timer = context.window_manager.event_timer_add(LOOK_EVERY, window=context.window)
        context.window_manager.modal_handler_add(self)
        self.timings.ready()
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        began = time.perf_counter()
        try:
            return self.step(context, event)
        finally:
            if event.type != "TIMER":
                self.timings.event(began)

    def step(self, context, event):
        if event.type == "MOUSEMOVE":
            self.end = (event.mouse_region_x, event.mouse_region_y)
            if distance_2d(self.end, self.asked_end) >= MOVE_PIXELS:
                self.ask(context)
            context.region.tag_redraw()
            return {"RUNNING_MODAL"}
        if event.type == "TIMER":
            done = self.cutter.take()
            if done is not None and done[0] > self.shown:
                self.show(context, done[0], *done[1])
            return {"RUNNING_MODAL"}
        if event.type == "LEFTMOUSE" and event.value == "RELEASE":
            if self.shown != self.serial or self.asked_end != self.end:
                # The loop shown is not yet that of the line let go: cut now.
                plane, under, why = cut_plane(context, self.owner, self.tree, self.start, self.end)
                self.ring, self.why = (None, why) if plane is None else loop_under(self.surface, plane, under, self.farthest)
            self.stop(context)
            if self.ring is None:
                self.report({"WARNING"}, f"openclare: no curve made: {self.why or 'draw a line across the limb'}")
                return {"CANCELLED"}
            return self.make(context)
        if event.type in {"ESC", "RIGHTMOUSE"}:
            self.stop(context)
            return {"CANCELLED"}
        return {"RUNNING_MODAL"}

    def ask(self, context):
        """The line as it is now, to be cut: what can be said at once (no
        plane, nothing under the line) is shown at once, the cut is asked
        of the thread."""
        self.serial += 1
        self.asked_end = self.end
        plane, under, why = cut_plane(context, self.owner, self.tree, self.start, self.end)
        if plane is None:
            self.show(context, self.serial, None, why)
        else:
            self.cutter.ask(self.serial, plane, under)

    def show(self, context, serial, loop, why):
        self.shown, self.ring, self.why = serial, loop, why
        header = f"Ring Curve: {why}" if why else "Ring Curve"
        if header != self.header:
            self.header = header
            context.area.header_text_set(header)
        context.region.tag_redraw()

    def make(self, context):
        middle = tuple(sum(point[k] for point in self.ring) / len(self.ring) for k in range(3))
        step = pixels.STEP_PIXELS * pixels.pixel_at(context, self.owner, middle)
        points = trace.resampled(self.ring, step, closed=True)
        index = ring_made(context, self.owner, points, attributes.marks_of(self), FIT_STEPS * step, step)
        if index is None:
            self.report({"WARNING"}, mirror.refusal(self.owner))
            return {"CANCELLED"}
        project = loops.layer(self.owner.data)
        loops.give_ids(project, (project.items[index],))
        selection.choose_ids(self.owner, {control.id for control in project.items[index].controls})
        return {"FINISHED"}

    def stop(self, context):
        """The ring ended: once only, though an error after the release ends
        it again (`errors.guarded`)."""
        handles, self.handles = self.handles, ()
        if not handles:
            return
        self.cutter.close()
        context.window_manager.event_timer_remove(self.timer)
        for handle in handles:
            bpy.types.SpaceView3D.draw_handler_remove(handle, "WINDOW")
        if context.area is not None:
            context.area.header_text_set(None)
        if context.region is not None:
            context.region.tag_redraw()
        self.timings.report(self.cutter.times)

    def cancel(self, context):
        """Ended by Blender: the line under way is dropped."""
        self.stop(context)

    @errors.guarded
    def draw_loop(self, context):
        self.timings.frame()
        if self.ring is not None:
            draw_stroke(context, self.owner.matrix_world, self.ring, True, self.colour)

    @errors.guarded
    def draw_line(self, context):
        line = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
        batch = batch_for_shader(line, "LINES", {"pos": [(*self.start, 0.0), (*self.end, 0.0)]})
        gpu.state.blend_set("ALPHA")
        line.bind()
        line.uniform_float("viewportSize", (context.region.width, context.region.height))
        line.uniform_float("lineWidth", 2.0)
        line.uniform_float("color", self.colour[:3] + (0.6 if self.ring is None else 1.0,))
        batch.draw(line)
        gpu.state.blend_set("NONE")


class OPENCLARE_OT_loop_delete(bpy.types.Operator):
    """Delete the curve clicked on (the Delete Curve tool), or the curve of the given index"""

    bl_idname = "object.openclare_loop_delete"
    bl_label = "Delete Curve"
    bl_options = {"REGISTER", "UNDO"}

    index: bpy.props.IntProperty(default=-1, options={"SKIP_SAVE", "HIDDEN"})

    @classmethod
    def poll(cls, context):
        return context.active_object is not None and context.active_object.type == "MESH"

    def invoke(self, context, event):
        if self.index >= 0:
            return self.execute(context)
        if tool_state.other_mode(context, event, {OPENCLARE_TL_loop_delete.bl_idname}):
            return {"PASS_THROUGH"}
        owner = tool_state.target(context)
        if owner is None:
            return tool_state.nothing_to_draw_on((event.mouse_region_x, event.mouse_region_y))
        if tool_state.hidden(self, owner):
            return {"CANCELLED"}
        mouse = (event.mouse_region_x, event.mouse_region_y)
        index, _ = loop_pressed(context, owner, mouse, pixels.PICK)
        if index is None:
            tool_state.nothing_taken(self, context, owner, mouse)
            return {"CANCELLED"}
        self.index = index
        return self.delete(owner)

    def execute(self, context):
        return self.delete(loops.owner_shown(context))

    def delete(self, owner):
        if owner is None or not 0 <= self.index < len(loops.layer(owner.data).items):
            return {"CANCELLED"}
        project = loops.layer(owner.data)
        pin_cycles.forget_loop(project, self.index)
        project.items.remove(self.index)
        # The list keeps its place: on the loop after, or the last one.
        if project.active > self.index or project.active >= len(project.items):
            loops.put(project, "active", project.active - 1)
        loops.redraw_views()
        return {"FINISHED"}


def loop_key():
    return (OPENCLARE_OT_draw_loop.bl_idname, {"type": "LEFTMOUSE", "value": "PRESS"}, None)


class OPENCLARE_TL_loop_draw(tool_state.LoopTool):
    """Draw Curve (docs/MESH_OVERLAY.md): the left button draws with
    `OPENCLARE_OT_draw_loop`, the marks of the curves to come set in the
    header of the tool."""

    bl_idname = "openclare.loop_draw"
    bl_label = "Draw Curve"
    bl_description = "Drag on the mesh to draw a curve"
    bl_keymap = (
        loop_key(),
    )

    def draw_settings(context, layout, tool, *, extra=False):
        properties = tool.operator_properties(OPENCLARE_OT_draw_loop.bl_idname)
        if extra:
            # The popover "..." of the header, as Blender's own tools have.
            for name in ("width", "spacing", "back_band", "close", "fit"):
                layout.prop(properties, name)
            return
        draw_marks(layout, properties)
        layout.prop(properties, "rope")
        hooks.draw_edge_snap(layout, properties)
        layout.popover("TOPBAR_PT_tool_settings_extra", text="...")


class OPENCLARE_TL_loop_ring(tool_state.LoopTool):
    """Ring Curve: a line across a limb makes the curve all round it."""

    bl_idname = "openclare.loop_ring"
    bl_label = "Ring Curve"
    bl_description = "Drag a line across a limb to draw a curve all round it"
    bl_keymap = (
        (OPENCLARE_OT_ring_loop.bl_idname, {"type": "LEFTMOUSE", "value": "PRESS"}, None),
    )

    def draw_settings(context, layout, tool):
        draw_marks(layout, tool.operator_properties(OPENCLARE_OT_ring_loop.bl_idname))


class OPENCLARE_TL_loop_delete(tool_state.LoopTool):
    """Delete Curve: the curve clicked on goes."""

    bl_idname = "openclare.loop_delete"
    bl_label = "Delete Curve"
    bl_description = "Click a curve to delete it"
    bl_keymap = ((OPENCLARE_OT_loop_delete.bl_idname, {"type": "LEFTMOUSE", "value": "CLICK"}, None),)


# The modes of the Loops tool drawn here, in the order of its column.
LOOP_TOOLS = (OPENCLARE_TL_loop_draw, OPENCLARE_TL_loop_ring, OPENCLARE_TL_loop_delete)
# The modes whose press runs Draw Loop, and so whose header holds its settings.
STROKE_TOOLS = {OPENCLARE_TL_loop_draw.bl_idname}


def register():
    for cls in (OPENCLARE_OT_draw_loop, OPENCLARE_OT_ring_loop):
        attributes.annotate(cls, marks_only=True)
        bpy.utils.register_class(cls)
    bpy.utils.register_class(OPENCLARE_OT_loop_delete)


def unregister():
    bpy.utils.unregister_class(OPENCLARE_OT_loop_delete)
    bpy.utils.unregister_class(OPENCLARE_OT_ring_loop)
    bpy.utils.unregister_class(OPENCLARE_OT_draw_loop)
    mesh_surface.SURFACE.update(key=None, tree=None, cut=None)
