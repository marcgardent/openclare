"""The tools of the loops, one for each action, in the toolbar of the 3D
viewport (T) in Object Mode (docs/LOOP_EDITING.md): Draw Loop and Ring Loop
(the Draw Curve and Cut Volume they are made of), Move Loop, Push Loop,
Smooth Loop and Delete Loop. Their strokes make loops of the mesh (`loops`); called alone,
as before the loops, Draw Curve and Cut Volume make curve objects. What follows is said of a
curve and holds for a loop: a curve drawn with the mouse straight on a
mesh, for the result to have a line of edges along it, instead of a curve
object held on it by a Shrinkwrap by hand. The mesh drawn on is the active
object, selected; when the active object is not a selected mesh, the tools
show the cursor of a thing that cannot be done, and a click does nothing. A
curve is a child of the mesh it was drawn on: its children that are curves
are what a mesh is remeshed with.

The left button held down draws a stroke on the surface, as `trace` keeps
it: forward, back along the stroke to undo it, closed if let go with the
mouse at its start (a ring round the start fills to show it); pressed near an end of a curve drawn
before, it takes that curve up again from there. A ribbon is drawn over the
surface while the stroke goes on; on release the stroke becomes a curve with
the marks chosen in the header of the tool (`drawn_curve`), one step of undo. Esc or the right
button drops the stroke under way.

The point that draws is pulled by the mouse on a rope (`trace.pulled`), as
the stabilizer of the annotation: the shake of the hand is left out and the
turns are rounded; the rope is drawn. With a snap chosen in the header, the
point keeps to the ridge or the valley that a few rays
across the stroke find near it (`trace.crease`), as far as a radius drawn
as a circle; F sets the radius with the mouse, as it does that of a brush.
S opens the menu of the snaps, V and R switch Valley and Ridge on and off,
in the middle of a stroke too. While the tool is active the circle of the
snap is drawn round the mouse, in the colour of the marks, with the name of
the snap beside it, dashed when there is none: what the next stroke does
is seen before it is drawn.

Move Loop drags a loop by the point pressed (`trace.moved`): it follows the
mouse on the surface, the points within a radius along the loop follow it
the less the farther, and the loop is laid on the surface and every step
again. Push Loop pushes the loops ahead of its brush (`trace.pushed`): what
it covers goes toward its edge, sideways to the loop. Smooth Loop rubs the
loops under its brush (`trace.smoothed`): their
bends as wide as the brush and smaller go, by its strength at each pass. The radius of both is a circle round the
mouse, with the name of the tool (Push's too); F sets it and the wheel changes it while
dragging. Esc or the right button puts the loops back. Delete Loop shows the
loop under the mouse in red, and a click deletes it.

Cut Volume draws a straight line across a limb, as a knife would, from one
side of it to the other: the plane of the view through the line cuts the
object, and the loop of that cut under the line is the curve, all round the
limb, the hidden side too. The loop is shown while the line is drawn, so
that what is let go is what was seen; a cut that does not go round (through
a hole, off a border) or that finds nothing under the line makes no curve,
and says why.

The surface is the object as it is seen, modifiers applied, found by a ray
from the mouse into a BVH tree of it. The tree is built at the first stroke
on a shape and kept while the shape stays the same, so the strokes after
the first start at once; Cut Volume reads the triangles too, at its first
cut. The cut of the line is made away from the mouse, by a thread of its
own: on a big mesh the line follows the mouse at full speed and the loop
follows it as fast as it is cut.

With OPENCLARE_TIMINGS=1 in the environment, each stroke prints to the
console how long it took to start, how long the tool took for each event
of the mouse, how far apart the frames of the viewport were, and for Cut
Volume how long each cut took.
"""

import os
import threading
import time

import bpy
import mathutils
from bpy_extras import view3d_utils
from mathutils.bvhtree import BVHTree

from . import bezier, cut, preview, trace

# The spacing of the points of a stroke, in pixels of the viewport where it
# starts, so that the ribbon follows the mouse however near the eye is; the
# brush (how near the stroke a point must be to touch it, and the mouse to
# its start to close it) is so many pixels wide.
STEP_PIXELS = 5.0
BRUSH_PIXELS = 15.0
# How far from the stroke the mouse may be and still take it back.
BACK_PIXELS = 30.0
# In how many rays a side the snap looks across the stroke, as far as its
# radius, and how sharp a crease must be for the stroke to keep to it.
SNAP_RAYS = 5
SNAP_HALVINGS = 8
SNAP_ANGLE = 0.14  # 8 degrees
# How far a loop of Cut Volume may pass from the surface under the line, as
# a share of the diagonal of the box of the object.
STEP_SHARE = 0.01
# The width of the ribbon, in pixels, and of the dots at its ends.
RIBBON_WIDTH = 8.0
END_SIZE = 10.0
# How far the ribbon is brought towards the eye, not to sink into the
# surface: as the preview of the hard edges does.
OFFSET = 4.0

# What was read of the surface last: the key it was read for, its tree, and
# for Cut Volume its `CutSurface`.
SURFACE = {"key": None, "tree": None, "cut": None}
# How many positions the key of the shape samples.
KEY_SAMPLES = 64


def shape_key(owner, mesh):
    """What tells the shape of `owner` changed, its evaluated mesh being
    `mesh`, at no cost on a big mesh: the changes of shape counted by the
    preview, the sizes of the mesh, and a few of its positions."""
    count = len(mesh.vertices)
    sample = tuple(tuple(mesh.vertices[index].co) for index in range(0, count, max(1, count // KEY_SAMPLES)))
    return owner.name, count, len(mesh.polygons), preview.generation_of(owner.name), sample


def surface_tree(context, owner):
    """The BVH tree of `owner` as it is seen, in its own space; built again
    only when its shape changed."""
    depsgraph = context.evaluated_depsgraph_get()
    key = shape_key(owner, owner.evaluated_get(depsgraph).data)
    if SURFACE["key"] != key or SURFACE["tree"] is None:
        SURFACE.update(key=key, tree=BVHTree.FromObject(owner, depsgraph), cut=None)
    return SURFACE["tree"]


class CutSurface:
    """What Cut Volume cuts: positions (64-bit floats) and triangles, and the
    spheres round the triangles (`cut.bounds`), made the first time they are
    needed, in whichever thread needs them first: on a big mesh, the thread
    of the cut, while the mouse moves on."""

    def __init__(self, positions, triangles):
        self.positions, self.triangles = positions, triangles
        self.bounds, self.lock = None, threading.Lock()

    def spheres(self):
        with self.lock:
            if self.bounds is None:
                self.bounds = cut.bounds(self.positions, self.triangles)
        return self.bounds


def cut_surface(context, owner):
    """The `CutSurface` of `owner` as it is seen: read once per shape, with
    the tree."""
    import numpy

    surface_tree(context, owner)
    if SURFACE["cut"] is None:
        mesh = owner.evaluated_get(context.evaluated_depsgraph_get()).data
        positions = numpy.empty(3 * len(mesh.vertices), numpy.float32)
        mesh.vertices.foreach_get("co", positions)
        mesh.calc_loop_triangles()
        triangles = numpy.empty(3 * len(mesh.loop_triangles), numpy.int32)
        mesh.loop_triangles.foreach_get("vertices", triangles)
        SURFACE["cut"] = CutSurface(positions.reshape(-1, 3).astype(numpy.float64), triangles.reshape(-1, 3))
    return SURFACE["cut"]


def cut_loops(surface, point, normal):
    """The loops the plane cuts on `surface` (`cut_surface`), from the
    triangles it may cross only."""
    near = cut.crossed(surface.spheres(), point, normal)
    return cut.plane_loops(surface.positions, near, point, normal)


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


# How many times a point is raised toward the side asked for, farther each
# time, before the nearest place is taken whichever way it faces.
RAISES = 6


def surface_of(tree):
    """The surface of `bezier` from a BVH tree. A nearest place that faces
    away from the side asked for is looked for again from the point raised
    toward that side, so that only a few nearest places are asked of the
    tree, however dense it is."""

    def surface(point, facing=None):
        place, normal, _, gap = tree.find_nearest(mathutils.Vector(point))
        if place is None:
            return tuple(point), tuple(facing or (0.0, 0.0, 1.0))
        if facing is not None and normal.dot(mathutils.Vector(facing)) < -0.2:
            side = mathutils.Vector(facing)
            rise = max(gap, 1e-9)
            for _ in range(RAISES):
                other, way, _, _ = tree.find_nearest(mathutils.Vector(point) + side * rise)
                if way.dot(side) >= -0.2:
                    return tuple(other), tuple(way)
                rise *= 2.0
        return tuple(place), tuple(normal)

    return surface


def bridge_of(context, owner):
    """The `bezier.section` of `owner`; its surface is read only if a line
    needs one."""
    found = []

    def bridge(a, b):
        if not found:
            surface = cut_surface(context, owner)
            found.append(bezier.section(surface.positions, surface.spheres()))
        return found[0](a, b)

    return bridge


def pixel_at(context, owner, point):
    """How long a pixel of the viewport is at `point`, in the space of
    `owner`, where `point` is."""
    region, view = context.region, context.region_data
    world = owner.matrix_world @ mathutils.Vector(point)
    at = view3d_utils.location_3d_to_region_2d(region, view, world)
    if at is None:
        # Behind the eye: the size of the object says it.
        return step_of(owner) / STEP_PIXELS
    beside = view3d_utils.region_2d_to_location_3d(region, view, (at.x + 1.0, at.y), world)
    return max((owner.matrix_world.inverted() @ beside - mathutils.Vector(point)).length, 1e-9)


def step_of(owner):
    """A hundredth of the size of `owner`, in its space."""
    corners = [mathutils.Vector(corner) for corner in owner.bound_box]
    diagonal = max((a - b).length for a in corners for b in corners)
    return max(diagonal * STEP_SHARE, 1e-6)


def surface_at(context, owner, tree, mouse):
    """The point of the surface of `owner` under `mouse` (region pixels) and
    its normal, in the space of `owner`; (None, None) off the object."""
    region, view = context.region, context.region_data
    origin = view3d_utils.region_2d_to_origin_3d(region, view, mouse)
    direction = view3d_utils.region_2d_to_vector_3d(region, view, mouse)
    into = owner.matrix_world.inverted()
    start = into @ origin
    toward = (into.to_3x3() @ direction).normalized()
    location, normal, _, _ = tree.ray_cast(start, toward)
    return (None, None) if location is None else (tuple(location), tuple(normal))


def hit(context, owner, tree, mouse):
    """The point of the surface of `owner` under `mouse` (region pixels), in
    the space of `owner`, or None off the object."""
    return surface_at(context, owner, tree, mouse)[0]


def snapped(context, owner, tree, mouse, across, kind, radius):
    """The point of the surface under `mouse`, moved onto the ridge (`kind`
    "RIDGE") or into the valley ("VALLEY") that the rays either side of
    it, along `across` (a unit vector of the screen) as far as `radius`
    pixels, cross; the point under `mouse` if they cross none. The rays
    are as many whatever the radius: a wider one looks for wider creases."""
    samples = []
    for k in range(-SNAP_RAYS, SNAP_RAYS + 1):
        offset = k * radius / SNAP_RAYS
        samples.append(surface_at(context, owner, tree, (mouse[0] + offset * across[0], mouse[1] + offset * across[1])))
    index = trace.crease(samples, kind, SNAP_ANGLE)
    if index is None:
        return samples[SNAP_RAYS][0]
    # The crease is between the rays either side of the one found: looked
    # for by halves, so that on a sharp edge the point is on the edge.

    def sample_at(offset):
        return surface_at(context, owner, tree, (mouse[0] + offset * across[0], mouse[1] + offset * across[1]))

    spacing = radius / SNAP_RAYS
    offset = (index - SNAP_RAYS) * spacing
    edge = trace.edge_between(sample_at, offset - spacing, offset + spacing, SNAP_HALVINGS)
    return samples[index][0] if edge is None else edge


def target(context):
    """The mesh the tools draw on: the active object, if it is a mesh and
    selected; None otherwise."""
    owner = context.active_object
    return owner if owner is not None and owner.type == "MESH" and owner.select_get() else None


# The cursor of the tools when there is nothing to draw on, and the cursor
# last given to the tool of each window: (idname of the tool, disabled).
DISABLED = "STOP"
CURSORS = {}
LOOK_FOR_CURSOR = 0.2


def disabled_in(view_layer):
    """Whether the tools have nothing to draw on in `view_layer`."""
    owner = view_layer.objects.active
    return owner is None or owner.type != "MESH" or not owner.select_get(view_layer=view_layer)


def follow_cursor():
    """The timer that gives the tools of each window the cursor of a thing
    that cannot be done while the active object is not a selected mesh, and
    theirs again once it is. Blender gives a tool one cursor, set when it
    is made active: the tool is made active again with the other one."""
    from bl_ui.space_toolsystem_common import ToolSelectPanelHelper, _activate_by_item

    window_manager = getattr(bpy.context, "window_manager", None)
    for window in window_manager.windows if window_manager is not None else ():
        tool = window.workspace.tools.from_space_view3d_mode("OBJECT", create=False)
        if tool is None or tool.idname not in TOOL_IDS or window.view_layer is None:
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


def drawn_curves(context, owner):
    """The curves drawn on `owner` that can be taken up again: its children
    that are curves of one spline each. A list of (object, points as the
    curve is seen on the surface, in the space of `owner`, closed)."""
    found = []
    depsgraph = context.evaluated_depsgraph_get()
    for drawn in owner.children:
        if drawn.type != "CURVE" or len(drawn.data.splines) != 1:
            continue
        evaluated = drawn.evaluated_get(depsgraph)
        mesh = evaluated.to_mesh()
        if mesh is None:
            continue
        into = owner.matrix_world.inverted() @ evaluated.matrix_world
        points = [tuple(into @ vertex.co) for vertex in mesh.vertices]
        evaluated.to_mesh_clear()
        closed = drawn.data.splines[0].use_cyclic_u
        if closed and len(points) > 1 and trace.distance(points[0], points[-1]) < 1e-9:
            points.pop()
        found.append((drawn, points, closed))
    return found


def kept(context, owner, points, closed, marks, taken, as_loop, tolerance):
    """What a stroke let go makes: with `as_loop`, a loop of `owner`, or the
    loop of that index `taken` up again; else a curve object, or the curve
    `taken` up again, fitted within `tolerance`."""
    from . import bezier_spline, drawn_curve, loops

    if as_loop:
        if taken is not None:
            loop = owner.data.openclare_loops.items[taken]
        else:
            loop = loops.add(owner.data, points, closed, marks)
        loops.made_curve(context, owner, loop, points, closed, tolerance)
    elif taken is not None:
        bezier_spline(taken.data, points, closed, tolerance)
    else:
        drawn_curve(context, owner, points, closed, marks, tolerance)


def drawn_loops(owner):
    """The loops of `owner` that can be taken up again, as `drawn_curves`
    gives the curves: (index, points, closed)."""
    from . import loops

    return [
        (index, [tuple(point) for point in loops.points_of(loop)], loop.closed)
        for index, loop in enumerate(owner.data.openclare_loops.items)
        if len(loop.points) >= 2
    ]


def nothing_to_draw_on(mouse):
    """A click of the tools with no selected mesh to draw on: it selects what
    is under the mouse, as a click does, so that a mesh can be chosen, and
    is the tool's: a drag moves nothing."""
    bpy.ops.view3d.select(location=(int(mouse[0]), int(mouse[1])))
    return {"CANCELLED"}


class OPENCLARE_OT_draw_curve(bpy.types.Operator):
    """Draw a curve on the object: forward to draw, back along it to undo, let go at its start to close
    it; from an end of a curve to take it up again"""

    bl_idname = "object.openclare_draw_curve"
    bl_label = "Draw Curve"
    bl_options = {"REGISTER", "UNDO"}

    sharp: bpy.props.BoolProperty(
        name="Sharp", description="The edges of the result along the curve are marked sharp", default=False
    )
    crease: bpy.props.FloatProperty(
        name="Crease",
        description="Crease weight of the edges of the result along the curve: 1 keeps them sharp under subdivision",
        subtype="FACTOR",
        default=0.0,
        min=0.0,
        max=1.0,
    )
    seam: bpy.props.BoolProperty(
        name="Seam", description="The edges of the result along the curve are marked as seams", default=False
    )
    action: bpy.props.EnumProperty(
        name="Action",
        items=[
            ("DRAW", "Draw", "Draw a loop, or a curve"),
            ("MOVE", "Move", "Move the loop pressed (the Move Loop tool)"),
            ("PUSH", "Push", "Push the loops away from the brush (the Push Loop tool)"),
            ("SMOOTH", "Smooth", "Smooth the loops rubbed (the Smooth Loop tool)"),
        ],
        default="DRAW",
        options={"SKIP_SAVE", "HIDDEN"},
    )
    loop: bpy.props.BoolProperty(
        name="Loop",
        description="Make a loop of the mesh (the tools of the loops), not a curve object",
        default=False,
        options={"SKIP_SAVE", "HIDDEN"},
    )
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
    snap: bpy.props.EnumProperty(
        name="Snap",
        description="Keep the stroke to a crease near it",
        items=[
            ("NONE", "None", "The stroke goes where the mouse goes"),
            ("RIDGE", "Ridge", "The stroke keeps to the ridge near it: a crest, a bump, an edge that stands out (convex)"),
            ("VALLEY", "Valley", "The stroke keeps to the valley near it: a fold, a hollow, an edge that goes in (concave)"),
        ],
        default="NONE",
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
        default=STEP_PIXELS,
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
        default=BRUSH_PIXELS,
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
        default=STEP_PIXELS,
        min=0.5,
        soft_max=30.0,
    )
    snap_radius: bpy.props.FloatProperty(
        name="Radius",
        description="How far either side of the stroke the snap looks for a crease, in pixels: drawn as a circle",
        subtype="PIXEL",
        default=15.0,
        min=3.0,
        soft_max=100.0,
    )
    strength: bpy.props.FloatProperty(
        name="Strength",
        description=(
            "Smooth Loop: how far each pass of the brush takes the loop toward the mean of the loop round it; Push "
            "Loop: how far toward the edge of the brush"
        ),
        subtype="FACTOR",
        default=0.5,
        min=0.0,
        max=1.0,
    )
    move_radius: bpy.props.FloatProperty(
        name="Radius",
        description=(
            "Move, Push and Smooth Loop tools: how far round the mouse they reach, in pixels (for Move, along the "
            "loop, either side of the point dragged); drawn as a circle, set with F, changed with the wheel"
        ),
        subtype="PIXEL",
        default=80.0,
        min=5.0,
        soft_max=400.0,
    )

    @classmethod
    def poll(cls, context):
        # Always there in the viewport, so that no click of the tool falls
        # through to Blender's own, which would move the object dragged.
        return context.area is not None and context.area.type == "VIEW_3D"

    def invoke(self, context, event):
        from . import curve_colour

        self.timings = Timings("Draw Curve")
        DRAWING.add(self)
        mouse = (event.mouse_region_x, event.mouse_region_y)
        self.owner = target(context)
        if self.owner is None:
            return nothing_to_draw_on(mouse)
        self.tree = surface_tree(context, self.owner)
        start = hit(context, self.owner, self.tree, mouse)
        if start is None:
            # Off the object: the click is the tool's, and does nothing.
            return {"CANCELLED"}
        pixel = pixel_at(context, self.owner, start)
        self.pixel = pixel
        step, near, back = self.spacing * pixel, self.close * pixel, self.back_band * pixel
        self.taken = None
        curves = drawn_loops(self.owner) if self.loop else drawn_curves(context, self.owner)
        self.grab = self.rubbing = None
        if self.action in {"SMOOTH", "PUSH"}:
            return self.start_smooth(context, start, mouse)
        if self.action == "MOVE":
            grip = trace.grabbed([(points, closed) for _, points, closed in curves], start, near)
            if grip is None:
                # Not on a loop: nothing to move.
                return {"CANCELLED"}
            return self.start_move(context, curves, grip, start, mouse)
        end = trace.end_near([(points, closed) for _, points, closed in curves], start, near)
        if end is not None:
            index, at_start = end
            self.taken, points, closed = curves[index]
            self.stroke = trace.taken_up(points, closed, at_start, step, near, back=back)
        else:
            self.stroke = trace.Trace(start, step, near, back=back)
        self.colour = curve_colour(self.sharp, self.crease, self.seam)
        if self.taken is not None:
            told = self.owner.data.openclare_loops.items[self.taken] if self.loop else self.taken.openclare_curve
            self.colour = curve_colour(told.sharp, told.crease, told.seam)
        # The point that draws, on the screen, and the mouse that pulls it.
        self.head = self.mouse = mouse
        self.handles = (
            bpy.types.SpaceView3D.draw_handler_add(self.draw, (context,), "WINDOW", "POST_VIEW"),
            bpy.types.SpaceView3D.draw_handler_add(self.draw_pull, (context,), "WINDOW", "POST_PIXEL"),
        )
        context.window_manager.modal_handler_add(self)
        context.region.tag_redraw()
        self.timings.ready()
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        began = time.perf_counter()
        try:
            return self.step(context, event)
        finally:
            self.timings.event(began)

    def start_move(self, context, curves, grip, start, mouse):
        """A press on a loop, away from its ends: the loop is moved by the
        point pressed (`trace.moved`)."""
        from . import curve_colour

        index, at = grip
        taken, points, closed = curves[index]
        gaps = [trace.distance(a, b) for a, b in zip(points, points[1:])]
        told = self.owner.data.openclare_loops.items[taken]
        self.colour = curve_colour(told.sharp, told.crease, told.seam)
        self.grab = {"loop": taken, "points": points, "closed": closed, "at": at, "start": tuple(start),
                     "under": tuple(start), "spacing": sum(gaps) / max(len(gaps), 1)}
        self.head = self.mouse = mouse
        self.handles = (bpy.types.SpaceView3D.draw_handler_add(self.draw_pull, (context,), "WINDOW", "POST_PIXEL"),)
        context.window_manager.modal_handler_add(self)
        context.region.tag_redraw()
        self.timings.ready()
        return {"RUNNING_MODAL"}

    def place(self):
        """The loop moved with the mouse over `under`, laid on the surface
        where it moved, and laid again every step."""
        from . import loops

        grab = self.grab
        offset = tuple(u - s for u, s in zip(grab["under"], grab["start"]))
        shifted = trace.moved(grab["points"], grab["closed"], grab["at"], offset, self.move_radius * self.pixel)
        laid = []
        for before, after in zip(grab["points"], shifted):
            if after != tuple(before):
                found = self.tree.find_nearest(mathutils.Vector(after))[0]
                after = tuple(found) if found is not None else after
            laid.append(after)
        laid = trace.resampled(laid, grab["spacing"], grab["closed"]) if grab["spacing"] > 0.0 else laid
        laid = trace.laid(laid, grab["closed"], self.on_surface, self.pixel)
        loops.set_points(self.owner.data.openclare_loops.items[grab["loop"]], laid, grab["closed"])

    def start_smooth(self, context, start, mouse):
        """A press of Smooth Loop: the loops under the brush are rubbed
        smooth while the mouse moves (`trace.smoothed`)."""
        import numpy

        from . import loops

        self.rubbing = [(loops.points_of(loop).copy(), loop.closed) for loop in self.owner.data.openclare_loops.items]
        # The spacing of each loop, kept while it is rubbed: laid again at it
        # after each pass, so that its points do not pile up.
        self.spacings = []
        for points, _closed in self.rubbing:
            gaps = numpy.linalg.norm(numpy.diff(points, axis=0), axis=1) if len(points) > 1 else numpy.zeros(1)
            self.spacings.append(float(gaps.mean()) if len(gaps) else 0.0)
        self.colour = (1.0, 1.0, 1.0, 1.0)
        self.head = self.mouse = mouse
        # Where the brush was: the way it goes, for Push.
        self.last = tuple(start)
        self.rub(start)
        self.handles = (bpy.types.SpaceView3D.draw_handler_add(self.draw_pull, (context,), "WINDOW", "POST_PIXEL"),)
        context.window_manager.modal_handler_add(self)
        context.region.tag_redraw()
        self.timings.ready()
        return {"RUNNING_MODAL"}

    def rub(self, centre):
        """One pass of the brush round `centre` over every loop it reaches,
        smoothing or pushing; the points moved laid back on the surface."""
        from . import loops

        radius = self.move_radius * self.pixel
        heading = tuple(c - l for c, l in zip(centre, self.last))
        self.last = tuple(centre)
        for loop, spacing in zip(self.owner.data.openclare_loops.items, self.spacings):
            points = [tuple(point) for point in loops.points_of(loop)]
            weights = trace.brushed(points, centre, radius)
            if not any(weights):
                continue
            if self.action == "PUSH":
                moved_to = trace.pushed(points, loop.closed, centre, radius, self.strength, heading)
            else:
                moved_to = trace.smoothed(points, loop.closed, weights, radius, self.strength)
            laid = []
            for weight, point in zip(weights, moved_to):
                if weight > 0.0:
                    found = self.tree.find_nearest(mathutils.Vector(point))[0]
                    point = tuple(found) if found is not None else point
                laid.append(point)
            if spacing > 0.0:
                laid = trace.resampled(laid, spacing, loop.closed)
            loops.set_points(loop, trace.laid(laid, loop.closed, self.on_surface, self.pixel), loop.closed)

    def on_surface(self, point):
        """The point of the surface nearest `point`, or `point` if none."""
        found = self.tree.find_nearest(mathutils.Vector(point))[0]
        return tuple(found) if found is not None else tuple(point)

    def step_smooth(self, context, event):
        from . import loops

        if event.type == "MOUSEMOVE":
            self.head = self.mouse = (event.mouse_region_x, event.mouse_region_y)
            under = hit(context, self.owner, self.tree, self.mouse)
            if under is not None:
                self.rub(tuple(under))
            context.region.tag_redraw()
        elif event.type in {"WHEELUPMOUSE", "WHEELDOWNMOUSE", "PAGE_UP", "PAGE_DOWN"} and event.value == "PRESS":
            self.wheel(context, event)
        elif event.type == "LEFTMOUSE" and event.value == "RELEASE":
            self.stop(context)
            return {"FINISHED"}
        elif event.type in {"ESC", "RIGHTMOUSE"}:
            for loop, (points, closed) in zip(self.owner.data.openclare_loops.items, self.rubbing):
                loops.set_points(loop, points, closed)
            self.stop(context)
            return {"CANCELLED"}
        return {"RUNNING_MODAL"}

    def wheel(self, context, event):
        """The wheel makes the radius of Move, Push and Smooth wider or narrower,
        as the falloff of Blender's proportional editing; kept for the next
        stroke."""
        wider = event.type in {"WHEELUPMOUSE", "PAGE_UP"}
        self.move_radius = max(5.0, self.move_radius * (1.1 if wider else 1.0 / 1.1))
        properties = draw_tool_properties(context)
        if properties is not None:
            properties.move_radius = self.move_radius
        context.region.tag_redraw()

    def step_move(self, context, event):
        from . import loops

        if event.type == "MOUSEMOVE":
            self.head = self.mouse = (event.mouse_region_x, event.mouse_region_y)
            under = hit(context, self.owner, self.tree, self.mouse)
            if under is not None:
                self.grab["under"] = tuple(under)
                self.place()
            context.region.tag_redraw()
        elif event.type in {"WHEELUPMOUSE", "WHEELDOWNMOUSE", "PAGE_UP", "PAGE_DOWN"} and event.value == "PRESS":
            self.wheel(context, event)
            self.place()
        elif event.type == "LEFTMOUSE" and event.value == "RELEASE":
            self.stop(context)
            return {"FINISHED"}
        elif event.type in {"ESC", "RIGHTMOUSE"}:
            grab = self.grab
            loops.set_points(self.owner.data.openclare_loops.items[grab["loop"]], grab["points"], grab["closed"])
            self.stop(context)
            return {"CANCELLED"}
        return {"RUNNING_MODAL"}

    def step(self, context, event):
        if self.grab is not None:
            return self.step_move(context, event)
        if self.rubbing is not None:
            return self.step_smooth(context, event)
        if event.type == "MOUSEMOVE":
            self.mouse = (event.mouse_region_x, event.mouse_region_y)
            head = trace.pulled(self.head, self.mouse, self.rope)
            pull = (head[0] - self.head[0], head[1] - self.head[1])
            self.head = head
            changed = False
            if pull != (0.0, 0.0):
                if self.snap == "NONE":
                    point = hit(context, self.owner, self.tree, head)
                else:
                    length = (pull[0] ** 2 + pull[1] ** 2) ** 0.5
                    point = snapped(context, self.owner, self.tree, head, (-pull[1] / length, pull[0] / length), self.snap,
                                    self.snap_radius)
                changed = point is not None and self.stroke.move(point) != "still"
            # Closing is judged under the mouse, not at the head that lags
            # it on the rope.
            was = self.stroke.closed
            if self.rope > 0.0:
                under = hit(context, self.owner, self.tree, self.mouse)
                if under is not None:
                    self.stroke.aim(under)
            changed = changed or self.stroke.closed != was
            # Only the region of the viewport is drawn again, and only when
            # the ribbon, the rope, the circle of the snap or the cue of
            # closing changed.
            if changed or self.rope > 0.0 or (self.snap != "NONE" and pull != (0.0, 0.0)):
                context.region.tag_redraw()
            return {"RUNNING_MODAL"}
        if event.type == "LEFTMOUSE" and event.value == "RELEASE":
            return self.finish(context)
        if event.type in {"ESC", "RIGHTMOUSE"}:
            self.stop(context)
            return {"CANCELLED"}
        if event.type in SNAP_KEYS and event.value == "PRESS":
            # Switched in the middle of a stroke, and kept for the next.
            self.snap = toggled(self.snap, SNAP_KEYS[event.type])
            properties = draw_tool_properties(context)
            if properties is not None:
                properties.snap = self.snap
            context.region.tag_redraw()
        return {"RUNNING_MODAL"}

    def finish(self, context):
        self.stop(context)
        made = self.stroke.curve()
        if made is None:
            return {"CANCELLED"}
        points, closed = made
        kept(context, self.owner, points, closed, (self.sharp, self.crease, self.seam), self.taken, self.loop,
             self.fit * self.pixel)
        return {"FINISHED"}

    def stop(self, context):
        DRAWING.discard(self)
        for handle in self.handles:
            bpy.types.SpaceView3D.draw_handler_remove(handle, "WINDOW")
        context.region.tag_redraw()
        self.timings.report()

    def draw(self, context):
        self.timings.frame()
        draw_stroke(context, self.owner.matrix_world, self.stroke.points, self.stroke.closed, self.colour, self.width)

    def draw_pull(self, context):
        """The rope, from the point that draws to the mouse, and the point;
        the circle of the snap round the point."""
        import gpu
        from gpu_extras.batch import batch_for_shader

        if self.grab is not None or self.rubbing is not None:
            draw_brush(context, self.mouse, self.move_radius, self.colour, "Move" if self.grab is not None else self.action.title())
            return
        draw_snap(context, self.head, self.snap_radius, self.snap, self.colour)
        draw_close(context, self.owner.matrix_world, self.stroke, self.close, self.colour)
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


# The keys that switch a snap on and off, and the names of the snaps.
SNAP_KEYS = {"V": "VALLEY", "R": "RIDGE"}
SNAP_NAMES = {"NONE": "", "RIDGE": "Ridge", "VALLEY": "Valley"}
# A stroke under way draws its own circle: the cursor waits.
DRAWING = set()
# The handle of the cursor drawn while Draw Curve is the active tool.
CURSOR = []


def toggled(snap, asked):
    """The snap after the key of `asked` is pressed: on, or off if it was on."""
    return "NONE" if snap == asked else asked


def draw_snap(context, centre, radius, snap, colour, size=None):
    """The circle of the snap round `centre`, in pixels of the region:
    dashed when there is no snap, whole with the name of the snap beside it
    otherwise. `size` is that of the region, read from `context` if not
    given."""
    import math

    import blf
    import gpu
    from gpu_extras.batch import batch_for_shader

    width, height = size or (context.region.width, context.region.height)
    ring = [(centre[0] + radius * math.cos(a), centre[1] + radius * math.sin(a), 0.0)
            for a in (2.0 * math.pi * k / 48 for k in range(48))]
    line = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
    gpu.state.blend_set("ALPHA")
    line.bind()
    line.uniform_float("viewportSize", (width, height))
    line.uniform_float("lineWidth", 1.5)
    line.uniform_float("color", colour[:3] + (0.8 if snap != "NONE" else 0.5,))
    if snap == "NONE":
        dashes = [point for k in range(0, 48, 2) for point in (ring[k], ring[k + 1])]
        batch_for_shader(line, "LINES", {"pos": dashes}).draw(line)
    else:
        batch_for_shader(line, "LINE_LOOP", {"pos": ring}).draw(line)
        font = 0
        blf.size(font, 13.0)
        blf.color(font, *colour[:3], 1.0)
        blf.position(font, centre[0] + radius + 6.0, centre[1] - 5.0, 0.0)
        blf.draw(font, SNAP_NAMES[snap])
    gpu.state.blend_set("NONE")


def draw_close(context, matrix_world, stroke, radius, colour):
    """The cue of closing, round the start of a stroke long enough to close:
    a dashed ring of the radius that closes it, whole and filled when
    letting go now would close it, with "Close" beside it."""
    import math

    import blf
    import gpu
    from gpu_extras.batch import batch_for_shader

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


def draw_brush(context, centre, radius, colour, label, size=None):
    """The circle of Move or Smooth round `centre`, in pixels of the region:
    whole, with `label` beside it."""
    import math

    import blf
    import gpu
    from gpu_extras.batch import batch_for_shader

    width, height = size or (context.region.width, context.region.height)
    ring = [(centre[0] + radius * math.cos(a), centre[1] + radius * math.sin(a), 0.0)
            for a in (2.0 * math.pi * k / 64 for k in range(64))]
    line = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
    gpu.state.blend_set("ALPHA")
    line.bind()
    line.uniform_float("viewportSize", (width, height))
    line.uniform_float("lineWidth", 1.5)
    line.uniform_float("color", colour[:3] + (0.8,))
    batch_for_shader(line, "LINE_LOOP", {"pos": ring}).draw(line)
    font = 0
    blf.size(font, 13.0)
    blf.color(font, *colour[:3], 1.0)
    blf.position(font, centre[0] + 12.0, centre[1] + 12.0, 0.0)
    blf.draw(font, label)
    gpu.state.blend_set("NONE")


def loop_pressed(context, owner, mouse, near):
    """The loop a click at `mouse` is on, judged on the screen within `near`
    pixels: (index of the loop, its points on the screen), or (None, None)."""
    import numpy

    from . import loops

    if owner is None:
        return None, None
    region = context.region
    # The view of this region: in a quad view, context.region_data may be
    # that of another.
    view = getattr(region, "data", None) or context.region_data
    matrix = numpy.array(view.perspective_matrix @ owner.matrix_world)
    best = None
    for index, loop in enumerate(owner.data.openclare_loops.items):
        points = loops.points_of(loop)
        if not len(points):
            continue
        clip = numpy.hstack([points, numpy.ones((len(points), 1))]) @ matrix.T
        seen = clip[:, 3] > 1e-9
        screen = numpy.full((len(points), 2), numpy.inf)
        screen[seen] = (clip[seen, :2] / clip[seen, 3:4] + 1.0) * 0.5 * numpy.array((region.width, region.height))
        gap = float(numpy.hypot(screen[:, 0] - mouse[0], screen[:, 1] - mouse[1]).min())
        if gap <= near and (best is None or gap < best[0]):
            best = (gap, index, screen)
    return (None, None) if best is None else best[1:]


def draw_doomed(context, screen, closed, mouse):
    """The loop a click of Delete Loop would delete, over it in red on the
    screen, with "Delete" by the mouse."""
    import blf
    import gpu
    from gpu_extras.batch import batch_for_shader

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


def draw_cursor(mouse):
    """While a tool of the loops (or Draw Curve) is active and there is a
    mesh to draw on, what a press would do, round the mouse: the circle of
    the snap for Draw (see `draw_snap`), in the colour of the marks to come;
    the circle of the brush for Move, Push and Smooth; the loop that would go, in
    red, for Delete."""
    from . import curve_colour

    context = bpy.context
    owner = target(context)
    tool = active_tool(context)
    if DRAWING or owner is None or tool is None:
        return
    # The cursor is drawn in the coordinates of the window, the loops are
    # found in those of the region.
    corner = (context.region.x, context.region.y)
    in_region = (mouse[0] - corner[0], mouse[1] - corner[1])
    if tool.idname == OPENCLARE_TL_loop_delete.bl_idname:
        index, screen = loop_pressed(context, owner, in_region, BRUSH_PIXELS)
        if index is not None:
            draw_doomed(context, screen + corner, owner.data.openclare_loops.items[index].closed, mouse)
        return
    properties = draw_tool_properties(context)
    if properties is None:
        return
    if tool.idname in BRUSHES:
        index, _ = loop_pressed(context, owner, in_region, properties.move_radius)
        loop = owner.data.openclare_loops.items[index] if index is not None else None
        colour = curve_colour(loop.sharp, loop.crease, loop.seam) if loop is not None else (0.8, 0.8, 0.8, 0.6)
        draw_brush(context, mouse, properties.move_radius, colour, BRUSHES[tool.idname])
        return
    colour = curve_colour(properties.sharp, properties.crease, properties.seam)
    draw_snap(context, mouse, properties.snap_radius, properties.snap, colour)


def draw_stroke(context, matrix_world, points, closed, colour, width=RIBBON_WIDTH):
    """The ribbon of a stroke over the surface, hidden behind it, and a dot
    at each end of a stroke that is not closed."""
    import gpu
    from gpu_extras.batch import batch_for_shader

    if len(points) < 2:
        return
    view = context.region_data
    projection = gpu.matrix.get_projection_matrix().copy()
    if projection[3][3] > 0.5:
        projection[2][3] -= 0.00001 * OFFSET * view.view_distance
    else:
        projection[2][3] -= 0.0005 * OFFSET
    size = (context.region.width, context.region.height)
    line = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
    ribbon = batch_for_shader(line, "LINE_LOOP" if closed else "LINE_STRIP", {"pos": points})
    gpu.state.depth_test_set("LESS_EQUAL")
    gpu.state.depth_mask_set(False)
    gpu.state.blend_set("ALPHA")
    with gpu.matrix.push_pop_projection():
        gpu.matrix.load_projection_matrix(projection)
        with gpu.matrix.push_pop():
            gpu.matrix.multiply_matrix(matrix_world)
            line.bind()
            line.uniform_float("viewportSize", size)
            line.uniform_float("lineWidth", width)
            line.uniform_float("color", colour)
            ribbon.draw(line)
            if not closed:
                dot = gpu.shader.from_builtin("POINT_UNIFORM_COLOR")
                ends = batch_for_shader(dot, "POINTS", {"pos": [points[0], points[-1]]})
                gpu.state.point_size_set(END_SIZE)
                dot.bind()
                dot.uniform_float("color", colour)
                ends.draw(dot)
    gpu.state.point_size_set(1.0)
    gpu.state.blend_set("NONE")
    gpu.state.depth_mask_set(True)
    gpu.state.depth_test_set("NONE")


def active_tool(context):
    """The active tool of Object Mode, or None."""
    workspace = getattr(context, "workspace", None)
    return workspace.tools.from_space_view3d_mode("OBJECT", create=False) if workspace is not None else None


def draw_tool_properties(context):
    """The settings of Draw Curve in the header of the active tool, when it
    is one of those that run it (Draw Curve, Draw Loop, Move Loop, Smooth
    Loop); None otherwise."""
    tool = active_tool(context)
    if tool is None or tool.idname not in STROKE_TOOLS:
        return None
    return tool.operator_properties(OPENCLARE_OT_draw_curve.bl_idname)


class OPENCLARE_OT_snap(bpy.types.Operator):
    """Switch the snap of Draw Curve: on, or off if it is on already"""

    bl_idname = "object.openclare_snap"
    bl_label = "Snap"
    bl_options = {"INTERNAL"}

    snap: bpy.props.EnumProperty(
        items=[
            ("NONE", "None", "No snap"),
            ("RIDGE", "Ridge", "Keep the stroke to a ridge"),
            ("VALLEY", "Valley", "Keep the stroke to a valley"),
        ],
        default="NONE",
    )
    toggle: bpy.props.BoolProperty(default=True, options={"HIDDEN"})

    @classmethod
    def poll(cls, context):
        return draw_tool_properties(context) is not None

    def execute(self, context):
        properties = draw_tool_properties(context)
        properties.snap = toggled(properties.snap, self.snap) if self.toggle else self.snap
        if context.area is not None:
            context.area.tag_redraw()
        return {"FINISHED"}


class OPENCLARE_MT_snap(bpy.types.Menu):
    """The snaps of Draw Curve, on S"""

    bl_label = "Snap"
    bl_idname = "OPENCLARE_MT_snap"

    def draw(self, context):
        properties = draw_tool_properties(context)
        for value, label in (("NONE", "None"), ("RIDGE", "Ridge  (R)"), ("VALLEY", "Valley  (V)")):
            on = properties is not None and properties.snap == value
            item = self.layout.operator(OPENCLARE_OT_snap.bl_idname, text=label, icon="RADIOBUT_ON" if on else "RADIOBUT_OFF")
            item.snap, item.toggle = value, False


class OPENCLARE_OT_snap_radius(bpy.types.Operator):
    """Set the radius of the snap with the mouse, as F does the radius of a brush; in Move, Push and Smooth Loop,
    the radius of the brush"""

    bl_idname = "object.openclare_snap_radius"
    bl_label = "Snap Radius"
    # A setting of the tool, not of the scene: no step of undo.
    bl_options = {"REGISTER"}

    @classmethod
    def poll(cls, context):
        return context.area is not None and context.area.type == "VIEW_3D" and draw_tool_properties(context) is not None

    def invoke(self, context, event):
        self.properties_of_tool = draw_tool_properties(context)
        mouse = (event.mouse_region_x, event.mouse_region_y)
        # The radius of the circle under the mouse: that of the brush in
        # Move, Push and Smooth Loop.
        self.setting, self.label = "snap_radius", "Snap Radius"
        tool = active_tool(context)
        if tool is not None and tool.idname in BRUSHES:
            self.setting, self.label = "move_radius", "Radius"
        self.before = getattr(self.properties_of_tool, self.setting)
        # The circle is drawn with its edge under the mouse, as Blender's.
        self.centre = (mouse[0] - self.before, mouse[1])
        self.mouse = mouse
        self.handle = bpy.types.SpaceView3D.draw_handler_add(self.draw, (context,), "WINDOW", "POST_PIXEL")
        context.window_manager.modal_handler_add(self)
        self.say(context)
        return {"RUNNING_MODAL"}

    def radius(self):
        gap = ((self.mouse[0] - self.centre[0]) ** 2 + (self.mouse[1] - self.centre[1]) ** 2) ** 0.5
        properties = type(self.properties_of_tool).bl_rna.properties[self.setting]
        return min(max(gap, properties.hard_min), properties.hard_max)

    def say(self, context):
        context.area.header_text_set(f"{self.label}: {self.radius():.0f} px")
        context.region.tag_redraw()

    def modal(self, context, event):
        if event.type == "MOUSEMOVE":
            self.mouse = (event.mouse_region_x, event.mouse_region_y)
            setattr(self.properties_of_tool, self.setting, self.radius())
            self.say(context)
            return {"RUNNING_MODAL"}
        if event.type in {"LEFTMOUSE", "RET", "NUMPAD_ENTER", "SPACE"} and event.value == "PRESS":
            setattr(self.properties_of_tool, self.setting, self.radius())
            self.stop(context)
            return {"FINISHED"}
        if event.type in {"ESC", "RIGHTMOUSE"} and event.value == "PRESS":
            setattr(self.properties_of_tool, self.setting, self.before)
            self.stop(context)
            return {"CANCELLED"}
        return {"RUNNING_MODAL"}

    def stop(self, context):
        bpy.types.SpaceView3D.draw_handler_remove(self.handle, "WINDOW")
        context.area.header_text_set(None)
        context.region.tag_redraw()

    def draw(self, context):
        import math

        import gpu
        from gpu_extras.batch import batch_for_shader

        radius = self.radius()
        circle = [
            (self.centre[0] + radius * math.cos(a), self.centre[1] + radius * math.sin(a), 0.0)
            for a in (2.0 * math.pi * k / 64 for k in range(64))
        ]
        line = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
        gpu.state.blend_set("ALPHA")
        line.bind()
        line.uniform_float("viewportSize", (context.region.width, context.region.height))
        line.uniform_float("lineWidth", 1.5)
        line.uniform_float("color", (1.0, 1.0, 1.0, 0.8))
        batch_for_shader(line, "LINE_LOOP", {"pos": circle}).draw(line)
        gpu.state.blend_set("NONE")


def draw_marks(layout, properties):
    """The marks of the curves to come, in the header of a tool."""
    layout.prop(properties, "sharp")
    layout.prop(properties, "seam")
    layout.prop(properties, "crease", slider=True)


class OPENCLARE_TL_draw_curve(bpy.types.WorkSpaceTool):
    """The tool in the toolbar: the left button draws with the operator above,
    the marks of whose curves are set in the header of the tool."""

    bl_space_type = "VIEW_3D"
    bl_context_mode = "OBJECT"
    bl_idname = "openclare.draw_curve"
    bl_label = "Draw Curve (openclare)"
    bl_description = (
        "Experimental. Draw curves straight on the selected mesh, for its result to have edges along them: forward to "
        "draw, back along the stroke to undo, let go at its start to close it, from an end of a curve to "
        "take it up again"
    )
    bl_icon = "ops.curve.draw"
    bl_widget = None
    bl_keymap = (
        (OPENCLARE_OT_draw_curve.bl_idname, {"type": "LEFTMOUSE", "value": "PRESS"}, None),
        (OPENCLARE_OT_snap_radius.bl_idname, {"type": "F", "value": "PRESS"}, None),
        ("wm.call_menu", {"type": "S", "value": "PRESS"}, {"properties": [("name", "OPENCLARE_MT_snap")]}),
        ("object.openclare_snap", {"type": "V", "value": "PRESS"}, {"properties": [("snap", "VALLEY")]}),
        ("object.openclare_snap", {"type": "R", "value": "PRESS"}, {"properties": [("snap", "RIDGE")]}),
    )

    def draw_settings(context, layout, tool, *, extra=False):
        properties = tool.operator_properties(OPENCLARE_OT_draw_curve.bl_idname)
        if extra:
            # The popover "..." of the header, as Blender's own tools have.
            for name in ("width", "spacing", "back_band", "close", "fit"):
                layout.prop(properties, name)
            return
        draw_marks(layout, properties)
        layout.prop(properties, "rope")
        layout.prop(properties, "snap", expand=True)
        if properties.snap != "NONE":
            layout.prop(properties, "snap_radius")
        layout.popover("TOPBAR_PT_tool_settings_extra", text="...")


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
        under = hit(context, owner, tree, (start[0] + t * (end[0] - start[0]), start[1] + t * (end[1] - start[1])))
        if under is not None:
            return plane, under, None
    return None, None, "the line does not cross the object"


def loop_under(surface, plane, under, farthest):
    """The loop of the cut of `surface` (`cut_surface`) by `plane` that
    passes by `under`, no farther than `farthest`: (points, None), or (None,
    why there is none). Nothing of Blender: it runs in the thread of the
    cut."""
    loop, gap = cut.nearest_loop(cut_loops(surface, *plane), under)
    if loop is None or gap > farthest:
        return None, "the cut finds no surface under the line"
    if not loop[1]:
        return None, "the cut does not go round: it runs into a hole or a border"
    return [tuple(point) for point in loop[0]], None


def cut_loop(context, owner, start, end):
    """The loop round the volume under the line from `start` to `end`
    (region pixels): (points in the space of `owner`, None), or (None, why
    there is none). At once, in the thread of Blender."""
    plane, under, why = cut_plane(context, owner, surface_tree(context, owner), start, end)
    if plane is None:
        return None, why
    return loop_under(cut_surface(context, owner), plane, under, UNDER_STEPS * step_of(owner))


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


class OPENCLARE_OT_cut_volume(bpy.types.Operator):
    """Draw a line across a limb, from one side to the other: the curve goes all round it, where the line cut
    it, the hidden side too"""

    bl_idname = "object.openclare_cut_volume"
    bl_label = "Cut Volume"
    bl_options = {"REGISTER", "UNDO"}

    sharp: bpy.props.BoolProperty(
        name="Sharp", description="The edges of the result along the curve are marked sharp", default=False
    )
    crease: bpy.props.FloatProperty(
        name="Crease",
        description="Crease weight of the edges of the result along the curve: 1 keeps them sharp under subdivision",
        subtype="FACTOR",
        default=0.0,
        min=0.0,
        max=1.0,
    )
    seam: bpy.props.BoolProperty(
        name="Seam", description="The edges of the result along the curve are marked as seams", default=False
    )
    loop: bpy.props.BoolProperty(
        name="Loop",
        description="Make a loop of the mesh (the tools of the loops), not a curve object",
        default=False,
        options={"SKIP_SAVE", "HIDDEN"},
    )

    @classmethod
    def poll(cls, context):
        return OPENCLARE_OT_draw_curve.poll(context)

    def invoke(self, context, event):
        from . import curve_colour

        self.timings = Timings("Cut Volume")
        self.start = self.end = self.asked_end = (event.mouse_region_x, event.mouse_region_y)
        self.owner = target(context)
        if self.owner is None:
            return nothing_to_draw_on(self.start)
        self.tree = surface_tree(context, self.owner)
        self.surface = cut_surface(context, self.owner)
        self.farthest = UNDER_STEPS * step_of(self.owner)
        self.cutter = Cutter(self.surface, self.farthest)
        # Each line asked for has a number: the loop shown is that of the
        # line `shown`, the latest asked for is `serial`.
        self.serial = self.shown = 0
        self.ring, self.why, self.header = None, None, None
        self.colour = curve_colour(self.sharp, self.crease, self.seam)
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
        header = f"Cut Volume: {why}" if why else "Cut Volume"
        if header != self.header:
            self.header = header
            context.area.header_text_set(header)
        context.region.tag_redraw()

    def make(self, context):
        from . import FIT_STEPS, drawn_curve

        from . import loops

        middle = tuple(sum(point[k] for point in self.ring) / len(self.ring) for k in range(3))
        step = STEP_PIXELS * pixel_at(context, self.owner, middle)
        points = trace.resampled(self.ring, step, closed=True)
        if self.loop:
            loop = loops.add(self.owner.data, points, True, (self.sharp, self.crease, self.seam))
            loops.made_curve(context, self.owner, loop, points, True, FIT_STEPS * step)
        else:
            drawn_curve(context, self.owner, points, True, (self.sharp, self.crease, self.seam), FIT_STEPS * step)
        return {"FINISHED"}

    def stop(self, context):
        self.cutter.close()
        context.window_manager.event_timer_remove(self.timer)
        bpy.types.SpaceView3D.draw_handler_remove(self.handles[0], "WINDOW")
        bpy.types.SpaceView3D.draw_handler_remove(self.handles[1], "WINDOW")
        context.area.header_text_set(None)
        context.region.tag_redraw()
        self.timings.report(self.cutter.times)

    def draw_loop(self, context):
        self.timings.frame()
        if self.ring is not None:
            draw_stroke(context, self.owner.matrix_world, self.ring, True, self.colour)

    def draw_line(self, context):
        import gpu
        from gpu_extras.batch import batch_for_shader

        line = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
        batch = batch_for_shader(line, "LINES", {"pos": [(*self.start, 0.0), (*self.end, 0.0)]})
        gpu.state.blend_set("ALPHA")
        line.bind()
        line.uniform_float("viewportSize", (context.region.width, context.region.height))
        line.uniform_float("lineWidth", 2.0)
        line.uniform_float("color", self.colour[:3] + (0.6 if self.ring is None else 1.0,))
        batch.draw(line)
        gpu.state.blend_set("NONE")


def distance_2d(a, b):
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5


class OPENCLARE_TL_cut_volume(bpy.types.WorkSpaceTool):
    """The other tool of the same button: a line across a limb makes the curve
    all round it."""

    bl_space_type = "VIEW_3D"
    bl_context_mode = "OBJECT"
    bl_idname = "openclare.cut_volume"
    bl_label = "Cut Volume (openclare)"
    bl_description = (
        "Experimental. Draw a line across a limb, from one side to the other: a curve goes all round it where "
        "the line cut it. The loop is shown while the line is drawn"
    )
    bl_icon = "ops.mesh.knife_tool"
    bl_widget = None
    bl_keymap = (
        (OPENCLARE_OT_cut_volume.bl_idname, {"type": "LEFTMOUSE", "value": "PRESS"}, None),
    )

    def draw_settings(context, layout, tool):
        properties = tool.operator_properties(OPENCLARE_OT_cut_volume.bl_idname)
        draw_marks(layout, properties)


class OPENCLARE_OT_loop_delete(bpy.types.Operator):
    """Delete the loop clicked on (the Delete Loop tool), or the loop of the given index"""

    bl_idname = "object.openclare_loop_delete"
    bl_label = "Delete Loop"
    bl_options = {"REGISTER", "UNDO"}

    index: bpy.props.IntProperty(default=-1, options={"SKIP_SAVE", "HIDDEN"})

    @classmethod
    def poll(cls, context):
        return context.active_object is not None and context.active_object.type == "MESH"

    def invoke(self, context, event):
        if self.index >= 0:
            return self.execute(context)
        owner = target(context)
        if owner is None:
            return nothing_to_draw_on((event.mouse_region_x, event.mouse_region_y))
        index, _ = loop_pressed(context, owner, (event.mouse_region_x, event.mouse_region_y), BRUSH_PIXELS)
        if index is None:
            return {"CANCELLED"}
        self.index = index
        return self.delete(owner)

    def execute(self, context):
        from . import loops

        return self.delete(loops.owner_shown(context))

    def delete(self, owner):
        from . import loops

        if owner is None or not 0 <= self.index < len(owner.data.openclare_loops.items):
            return {"CANCELLED"}
        owner.data.openclare_loops.items.remove(self.index)
        loops.redraw_views()
        return {"FINISHED"}


class LoopTool:
    """What the tools of the loops share: Object Mode in the 3D viewport."""

    bl_space_type = "VIEW_3D"
    bl_context_mode = "OBJECT"
    bl_widget = None


def loop_key(action):
    return (OPENCLARE_OT_draw_curve.bl_idname, {"type": "LEFTMOUSE", "value": "PRESS"},
            {"properties": [("loop", True), ("action", action)]})


RADIUS_KEY = (OPENCLARE_OT_snap_radius.bl_idname, {"type": "F", "value": "PRESS"}, None)


class OPENCLARE_TL_loop_draw(LoopTool, bpy.types.WorkSpaceTool):
    """Draw Loop (docs/LOOP_EDITING.md): the strokes of Draw Curve made
    loops of the mesh, with the marks set in its header."""

    bl_idname = "openclare.loop_draw"
    bl_label = "Draw Loop (openclare)"
    bl_description = (
        "Experimental. Draw the loops of the selected mesh, for its result to have edges along them: forward to draw, "
        "back along the stroke to undo, let go with the mouse on its start to close it, from an end of a loop to take "
        "it up again. The quads along each loop are drawn"
    )
    bl_icon = "ops.curve.draw"
    bl_keymap = (
        loop_key("DRAW"),
        RADIUS_KEY,
        ("wm.call_menu", {"type": "S", "value": "PRESS"}, {"properties": [("name", "OPENCLARE_MT_snap")]}),
        ("object.openclare_snap", {"type": "V", "value": "PRESS"}, {"properties": [("snap", "VALLEY")]}),
        ("object.openclare_snap", {"type": "R", "value": "PRESS"}, {"properties": [("snap", "RIDGE")]}),
    )

    def draw_settings(context, layout, tool, *, extra=False):
        OPENCLARE_TL_draw_curve.draw_settings(context, layout, tool, extra=extra)


class OPENCLARE_TL_loop_ring(LoopTool, bpy.types.WorkSpaceTool):
    """Ring Loop: the cut of Cut Volume made a loop of the mesh."""

    bl_idname = "openclare.loop_ring"
    bl_label = "Ring Loop (openclare)"
    bl_description = (
        "Experimental. Draw a line across a limb, from one side to the other: a loop goes all round it where the line "
        "cut it. The loop is shown while the line is drawn"
    )
    bl_icon = "ops.mesh.knife_tool"
    bl_keymap = (
        (OPENCLARE_OT_cut_volume.bl_idname, {"type": "LEFTMOUSE", "value": "PRESS"}, {"properties": [("loop", True)]}),
    )

    def draw_settings(context, layout, tool):
        OPENCLARE_TL_cut_volume.draw_settings(context, layout, tool)


class OPENCLARE_TL_loop_move(LoopTool, bpy.types.WorkSpaceTool):
    """Move Loop: a loop dragged by a point, its neighbours along it the
    less the farther."""

    bl_idname = "openclare.loop_move"
    bl_label = "Move Loop (openclare)"
    bl_description = (
        "Experimental. Drag a loop by one of its points: the points within the radius along it follow, the less the "
        "farther, and the loop stays on the surface. F or the wheel sets the radius; Esc puts it back"
    )
    bl_icon = "ops.transform.translate"
    bl_keymap = (loop_key("MOVE"), RADIUS_KEY)

    def draw_settings(context, layout, tool):
        layout.prop(tool.operator_properties(OPENCLARE_OT_draw_curve.bl_idname), "move_radius")


class OPENCLARE_TL_loop_push(LoopTool, bpy.types.WorkSpaceTool):
    """Push Loop: the loops pushed ahead of the brush, as a brush pushes."""

    bl_idname = "openclare.loop_push"
    bl_label = "Push Loop (openclare)"
    bl_description = (
        "Experimental. Push the loops with the brush: what it covers goes away from its centre toward its edge, "
        "sideways to the loop, so the loop goes ahead of the brush. F or the wheel sets the radius; Esc puts them back"
    )
    bl_icon = "ops.transform.push_pull"
    bl_keymap = (loop_key("PUSH"), RADIUS_KEY)

    def draw_settings(context, layout, tool):
        properties = tool.operator_properties(OPENCLARE_OT_draw_curve.bl_idname)
        layout.prop(properties, "move_radius")
        layout.prop(properties, "strength", slider=True)


class OPENCLARE_TL_loop_smooth(LoopTool, bpy.types.WorkSpaceTool):
    """Smooth Loop: the loops rubbed lose their shake."""

    bl_idname = "openclare.loop_smooth"
    bl_label = "Smooth Loop (openclare)"
    bl_description = (
        "Experimental. Rub the loops to smooth them: their bends as wide as the brush and smaller go, as under "
        "Blender's Smooth brush. F or the wheel sets the radius; Esc puts them back"
    )
    bl_icon = "ops.sculpt.mesh_filter"
    bl_keymap = (loop_key("SMOOTH"), RADIUS_KEY)

    def draw_settings(context, layout, tool):
        properties = tool.operator_properties(OPENCLARE_OT_draw_curve.bl_idname)
        layout.prop(properties, "move_radius")
        layout.prop(properties, "strength", slider=True)


class OPENCLARE_TL_loop_delete(LoopTool, bpy.types.WorkSpaceTool):
    """Delete Loop: the loop clicked on goes."""

    bl_idname = "openclare.loop_delete"
    bl_label = "Delete Loop (openclare)"
    bl_description = "Experimental. Click on a loop to delete it: the loop under the mouse is shown in red first"
    bl_icon = "ops.generic.select_circle"
    bl_keymap = ((OPENCLARE_OT_loop_delete.bl_idname, {"type": "LEFTMOUSE", "value": "CLICK"}, None),)


# The tools of the loops, in the order of the toolbar.
LOOP_TOOLS = (OPENCLARE_TL_loop_draw, OPENCLARE_TL_loop_ring, OPENCLARE_TL_loop_move, OPENCLARE_TL_loop_push,
              OPENCLARE_TL_loop_smooth, OPENCLARE_TL_loop_delete)
# The tools whose press runs Draw Curve, and so whose header holds its settings.
STROKE_TOOLS = {OPENCLARE_TL_draw_curve.bl_idname, OPENCLARE_TL_loop_draw.bl_idname,
                OPENCLARE_TL_loop_move.bl_idname, OPENCLARE_TL_loop_push.bl_idname, OPENCLARE_TL_loop_smooth.bl_idname}
# The brushes, and the word drawn by their circle.
BRUSHES = {OPENCLARE_TL_loop_move.bl_idname: "Move", OPENCLARE_TL_loop_push.bl_idname: "Push",
           OPENCLARE_TL_loop_smooth.bl_idname: "Smooth"}
TOOL_IDS = {OPENCLARE_TL_draw_curve.bl_idname, OPENCLARE_TL_cut_volume.bl_idname} | {
    tool.bl_idname for tool in LOOP_TOOLS}


def tools(shown):
    """The tools of the loops put in the toolbar, or taken out: they are
    experimental (see `experimental`). They take the place of Draw Curve and
    Cut Volume."""
    for index, tool in enumerate(LOOP_TOOLS):
        if shown:
            bpy.utils.register_tool(tool, separator=index == 0)
        else:
            bpy.utils.unregister_tool(tool)


def register():
    bpy.utils.register_class(OPENCLARE_OT_draw_curve)
    bpy.utils.register_class(OPENCLARE_OT_cut_volume)
    bpy.utils.register_class(OPENCLARE_OT_snap_radius)
    bpy.utils.register_class(OPENCLARE_OT_loop_delete)
    bpy.utils.register_class(OPENCLARE_OT_snap)
    bpy.utils.register_class(OPENCLARE_MT_snap)
    CURSOR.append(bpy.types.WindowManager.draw_cursor_add(draw_cursor, (), "VIEW_3D", "WINDOW"))
    if not bpy.app.timers.is_registered(follow_cursor):
        bpy.app.timers.register(follow_cursor, first_interval=LOOK_FOR_CURSOR, persistent=True)


def unregister():
    if bpy.app.timers.is_registered(follow_cursor):
        bpy.app.timers.unregister(follow_cursor)
    CURSORS.clear()
    while CURSOR:
        bpy.types.WindowManager.draw_cursor_remove(CURSOR.pop())
    bpy.utils.unregister_class(OPENCLARE_MT_snap)
    bpy.utils.unregister_class(OPENCLARE_OT_snap)
    bpy.utils.unregister_class(OPENCLARE_OT_loop_delete)
    bpy.utils.unregister_class(OPENCLARE_OT_snap_radius)
    bpy.utils.unregister_class(OPENCLARE_OT_cut_volume)
    bpy.utils.unregister_class(OPENCLARE_OT_draw_curve)
    SURFACE.update(key=None, tree=None, cut=None)
