"""The tools of the loops, one for each action, in the toolbar of the 3D
viewport (T) in Object Mode (docs/LOOP_EDITING.md): Draw Loop, Ring Loop and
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
turns are rounded; the rope is drawn. With a snap chosen in the header, the
point keeps to the ridge or the valley that a few rays
across the stroke find near it (`trace.crease`), as far as a radius drawn
as a circle, its radius set in the header. With the Edge snap, the point
keeps to the hard edges of the mesh, as those of a cube, and turns at their
corners (`edge_snap`). The snap is chosen in the header only: the keys stay
those of the curves (docs/DOM.md R2). While the tool is active the circle of the
snap is drawn round the mouse, in the colour of the marks, with the name of
the snap beside it, dashed when there is none: what the next stroke does
is seen before it is drawn.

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

import bpy
import mathutils
from bpy_extras import view3d_utils
from mathutils.bvhtree import BVHTree

from . import bezier, cut, edge_snap, errors, preview, shown, trace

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
# How long a way off the hard edges, in radii of the snap, the Edge snap takes
# back to turn at the corner of the edge it left and the one it comes to.
CORNER_CUT = 6.0
# How far a loop of Ring Loop may pass from the surface under the line, as
# a share of the diagonal of the box of the object.
STEP_SHARE = 0.01
# How far a loop drawn may stray from the stroke it is fitted on, in steps
# of the stroke (a few pixels of the viewport each, where it was drawn): the
# loop keeps as few control points as that allows.
FIT_STEPS = 1.0
# The width of the ribbon, in pixels, and of the dots at its ends.
RIBBON_WIDTH = 8.0
END_SIZE = 10.0
# How far the ribbon is brought towards the eye, not to sink into the
# surface: as the preview of the hard edges does.
OFFSET = 4.0

# What was read of the surface last: the key it was read for, its tree, for
# Ring Loop its `CutSurface`, for the Edge snap its `HardEdges`, and the
# engine's surface the loops are laid on (`paper_of`).
SURFACE = {"key": None, "tree": None, "cut": None, "edges": None, "paper": None}
# How many positions the key of the shape samples.
KEY_SAMPLES = 64


def shape_key(owner, mesh):
    """What tells the shape of `owner` changed, its evaluated mesh being
    `mesh`, at no cost on a big mesh: the changes of shape counted by the
    preview, the sizes of the mesh, and a few of its positions."""
    count = len(mesh.vertices)
    sample = tuple(tuple(mesh.vertices[index].co) for index in range(0, count, max(1, count // KEY_SAMPLES)))
    return owner.name, count, len(mesh.polygons), preview.generation_of(owner.name), sample


def seen_of(owner, depsgraph):
    """What the loops of `owner` lie on: in Edit Mode its own mesh, brought
    up to date from the edit mesh by whoever reads it then (`anchor.seen`),
    for the evaluated one keeps the shape from before the edit; otherwise
    its shape as it is seen (`shown.evaluated`)."""
    if owner.mode == "EDIT":
        return owner
    return shown.evaluated(owner, depsgraph)


def surface_tree(context, owner):
    """The BVH tree of `owner` as it is seen, in its own space; built again
    only when its shape changed."""
    depsgraph = context.evaluated_depsgraph_get()
    seen = seen_of(owner, depsgraph)
    key = shape_key(owner, seen.data)
    if SURFACE["key"] != key or SURFACE["tree"] is None:
        # While a model of its remesh is shown, the object's own mesh.
        tree = BVHTree.FromObject(owner, depsgraph) if seen is not owner else tree_of(owner.data)
        SURFACE.update(key=key, tree=tree, cut=None, edges=None, paper=None)
    return SURFACE["tree"]


def tree_of(mesh):
    """The BVH tree of `mesh`, its faces indexed as in it."""
    import numpy

    positions = numpy.empty(3 * len(mesh.vertices), numpy.float64)
    mesh.vertices.foreach_get("co", positions)
    corners = numpy.empty(len(mesh.loops), numpy.int64)
    mesh.loops.foreach_get("vertex_index", corners)
    starts = numpy.empty(len(mesh.polygons), numpy.int64)
    mesh.polygons.foreach_get("loop_start", starts)
    faces = numpy.split(corners, starts[1:]) if len(starts) else []
    return BVHTree.FromPolygons(positions.reshape(-1, 3).tolist(), [face.tolist() for face in faces])


class CutSurface:
    """What Ring Loop cuts: positions (64-bit floats) and triangles, and the
    spheres round the triangles (`cut.bounds`), made the first time they are
    needed, in whichever thread needs them first: on a big mesh, the thread
    of the cut, while the mouse moves on."""

    def __init__(self, positions, triangles, polygons=None):
        self.positions, self.triangles = positions, triangles
        # The face of the mesh each triangle is of, in order (`anchor`).
        self.polygons = polygons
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
        mesh = seen_of(owner, context.evaluated_depsgraph_get()).data
        positions = numpy.empty(3 * len(mesh.vertices), numpy.float32)
        mesh.vertices.foreach_get("co", positions)
        mesh.calc_loop_triangles()
        triangles = numpy.empty(3 * len(mesh.loop_triangles), numpy.int32)
        mesh.loop_triangles.foreach_get("vertices", triangles)
        polygons = numpy.empty(len(mesh.loop_triangles), numpy.int32)
        mesh.loop_triangles.foreach_get("polygon_index", polygons)
        SURFACE["cut"] = CutSurface(positions.reshape(-1, 3).astype(numpy.float64), triangles.reshape(-1, 3), polygons)
    return SURFACE["cut"]


def paper_of(context, owner):
    """The engine's surface of `owner` as it is seen (`engine.Surface`), on
    which a loop is laid as on a sheet of paper: taken in once per shape,
    with the tree."""
    import numpy

    from . import engine

    surface = cut_surface(context, owner)
    if SURFACE["paper"] is None:
        positions = numpy.ascontiguousarray(surface.positions, numpy.float32).reshape(-1)
        triangles = numpy.ascontiguousarray(surface.triangles, numpy.uint32).reshape(-1)
        SURFACE["paper"] = engine.Surface(positions.ctypes.data, len(positions) // 3, triangles.ctypes.data, len(triangles) // 3)
    return SURFACE["paper"]


def laying(context, owner, step, tolerance):
    """How a curve is laid on `owner`: lay(curve, closed) gives (line, torn).
    Rolled on the surface by the engine, as on a sheet of paper; where that
    cannot be done (across a hole of the mesh or between two of its pieces,
    which no walk on it crosses), the curve in space laid on the nearest
    places, as before (`bezier.lay`), so that no loop is lost."""
    paper = paper_of(context, owner)
    surface = surface_of(surface_tree(context, owner))
    bridge = bridge_of(context, owner)

    def lay(curve, closed):
        line, torn = paper.lay(curve, closed, step)
        if torn or len(line) < 2:
            line, torn = bezier.lay(curve, closed, surface, step, tolerance, bridge)
        return line, torn

    return lay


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


class HardEdges:
    """The edges of `owner` as it is seen, modifiers applied, that the Edge
    snap keeps to (`edge_snap.feature_edges`): the positions of the mesh,
    in the space of `owner`, and the pairs of vertices of those edges."""

    def __init__(self, context, owner):
        import numpy

        depsgraph = context.evaluated_depsgraph_get()
        evaluated = shown.evaluated(owner, depsgraph)
        mesh = evaluated.to_mesh()
        try:
            positions = numpy.empty(3 * len(mesh.vertices))
            mesh.vertices.foreach_get("co", positions)
            edges = numpy.empty(2 * len(mesh.edges), dtype=numpy.int32)
            mesh.edges.foreach_get("vertices", edges)
            loop_edges = numpy.empty(len(mesh.loops), dtype=numpy.int32)
            mesh.loops.foreach_get("edge_index", loop_edges)
            totals = numpy.empty(len(mesh.polygons), dtype=numpy.int32)
            mesh.polygons.foreach_get("loop_total", totals)
            starts = numpy.empty(len(mesh.polygons), dtype=numpy.int32)
            mesh.polygons.foreach_get("loop_start", starts)
            # The face of each corner: the corners of a face follow its start.
            loop_faces = numpy.zeros(len(mesh.loops), dtype=numpy.int64)
            loop_faces[numpy.repeat(starts, totals) + _within(totals)] = numpy.repeat(
                numpy.arange(len(mesh.polygons)), totals)
            normals = numpy.empty(3 * len(mesh.polygons))
            mesh.polygons.foreach_get("normal", normals)
            sharp = None
            attribute = mesh.attributes.get("sharp_edge")
            if attribute is not None and attribute.domain == "EDGE" and attribute.data_type == "BOOLEAN":
                sharp = numpy.zeros(len(mesh.edges), dtype=bool)
                attribute.data.foreach_get("value", sharp)
            edges = edges.reshape(-1, 2)
            mask = edge_snap.feature_edges(edges, loop_edges, loop_faces, normals.reshape(-1, 3), sharp)
            self.positions = positions.reshape(-1, 3)
            self.edges = edges[mask]
            self.corners = edge_snap.corners(self.edges)
        finally:
            evaluated.to_mesh_clear()


def _within(totals):
    """For each corner of the faces of `totals` corners, its place in its face."""
    import numpy

    starts = numpy.repeat(numpy.cumsum(totals) - totals, totals)
    return numpy.arange(int(totals.sum())) - starts


def hard_edges(context, owner):
    """The `HardEdges` of `owner`, read again only when its shape changed."""
    surface_tree(context, owner)
    if SURFACE["edges"] is None:
        SURFACE["edges"] = HardEdges(context, owner)
    return SURFACE["edges"]


def on_edge(context, owner, tree, mouse, radius):
    """The point of the hard edge of `owner` seen nearest `mouse`, within
    `radius` pixels, that the eye sees (not behind the object), and that
    edge as its pair of vertices: (point, edge) in the space of `owner`; a
    corner of the edges near is taken first, its edge (vertex, vertex). The
    point of the surface under `mouse` and None if no edge is near."""
    region, view = context.region, context.region_data
    found = hard_edges(context, owner)
    matrix = view.perspective_matrix @ owner.matrix_world
    size = (region.width, region.height)
    for vertex, _ in edge_snap.nearest_corner(found.positions, found.corners, matrix, size, mouse, radius):
        point = tuple(float(x) for x in found.positions[vertex])
        if seen(context, owner, tree, point):
            return point, (vertex, vertex)
    for index, point, _ in edge_snap.nearest_edges(found.positions, found.edges, matrix,
                                                    size, mouse, radius):
        if seen(context, owner, tree, point):
            return point, tuple(int(vertex) for vertex in found.edges[index])
    return hit(context, owner, tree, mouse), None


def seen(context, owner, tree, point):
    """Whether the eye sees `point` of the surface of `owner`: the ray from
    the eye through it meets the surface there first."""
    region, view = context.region, context.region_data
    world = owner.matrix_world @ mathutils.Vector(point)
    at = view3d_utils.location_3d_to_region_2d(region, view, world)
    if at is None:
        return False
    found, _ = surface_at(context, owner, tree, at)
    return found is not None and trace.distance(found, point) <= 3.0 * pixel_at(context, owner, point)


def drawable(owner):
    """Whether `owner` is a mesh the tools can draw on: a mesh with faces (a
    mesh of points or edges only has no surface to lay a loop on)."""
    return owner is not None and owner.type == "MESH" and len(owner.data.polygons) > 0


def target(context):
    """The mesh the tools draw on: the active object, if it is a mesh with
    faces and selected; None otherwise."""
    owner = context.active_object
    return owner if drawable(owner) and owner.select_get() else None


# The cursor of the tools when there is nothing to draw on, and the cursor
# last given to the tool of each window: (idname of the tool, disabled).
DISABLED = "STOP"
CURSORS = {}
LOOK_FOR_CURSOR = 0.2


def disabled_in(view_layer):
    """Whether the tools have nothing to draw on in `view_layer`."""
    owner = view_layer.objects.active
    return not drawable(owner) or not owner.select_get(view_layer=view_layer)


@errors.guarded(fallback=LOOK_FOR_CURSOR)
def follow_cursor():
    """The timer that gives the tools of each window the cursor of a thing
    that cannot be done while the active object is not a selected mesh, and
    theirs again once it is. Blender gives a tool one cursor, set when it
    is made active: the tool is made active again with the other one."""
    from bl_ui.space_toolsystem_common import ToolSelectPanelHelper, _activate_by_item

    window_manager = getattr(bpy.context, "window_manager", None)
    for window in window_manager.windows if window_manager is not None else ():
        tool = window.workspace.tools.from_space_view3d_mode("OBJECT", create=False)
        if tool is None or tool.idname != LOOPS or window.view_layer is None:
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


def kept(context, owner, points, closed, marks, taken, tolerance):
    """What a stroke let go makes: a loop of `owner`, or the loop of that
    index `taken` up again, fitted within `tolerance`."""
    from . import loops

    if taken is not None:
        loop = owner.data.openclare_loops.items[taken]
    else:
        loop = loops.add(owner.data, points, closed, marks)
    loops.made_curve(context, owner, loop, points, closed, tolerance)
    return taken if taken is not None else len(owner.data.openclare_loops.items) - 1


def stroke_made(context, owner, points, closed, marks, taken, tolerance, reach):
    """What a stroke let go makes (Draw, docs/DOM.md DOM-03): clipped at the
    cut of the mirror, each part on the side it starts on a loop, the first
    the loop `taken` up (M2); their ends on the cut, or within `reach` of it,
    held there (M4); pinned where they cross the other loops and where an end
    stops on one (`pins.pin_drawn`). Returns what was done, in words, or None
    if nothing was made."""
    from . import loops, mirror, pins

    pieces = mirror.clipped_stroke(context, owner, points, closed)
    if not pieces:
        return None
    project = owner.data.openclare_loops
    made_ids = []
    for number, (points, closed) in enumerate(pieces):
        index = kept(context, owner, points, closed, marks, taken if number == 0 else None, tolerance)
        loops.give_ids(project, (project.items[index],))
        made_ids.append([control.id for control in project.items[index].controls])
    said = []
    for ids in made_ids:
        found = pins.by_id(project)
        where = next((found[one][0] for one in ids if one in found), None)
        if where is None:
            continue
        held = mirror.snap_ends(context, owner, where, reach)
        if held:
            said.append(f"{held} end{'s' if held != 1 else ''} pinned on the mirror")
        found = pins.by_id(project)
        where = next((found[one][0] for one in ids if one in found), None)
        if where is None:
            continue
        words = pins.pin_drawn(context, owner, where, reach)
        if words:
            said.append(words)
    return "; ".join(said)


def drawn_loops(owner):
    """The loops of `owner` that can be taken up again: (index, points,
    closed)."""
    from . import loops

    return [
        (index, [tuple(point) for point in loops.points_of(loop)], loop.closed)
        for index, loop in enumerate(owner.data.openclare_loops.items)
        if len(loop.points) >= 2 and loops.visible(loop)
    ]


def nothing_to_draw_on(mouse):
    """A click of the tools with no selected mesh to draw on: it selects what
    is under the mouse, as a click does, so that a mesh can be chosen, and
    is the tool's: a drag moves nothing."""
    bpy.ops.view3d.select(location=(int(mouse[0]), int(mouse[1])))
    return {"CANCELLED"}


class OPENCLARE_OT_draw_loop(bpy.types.Operator):
    """Draw a loop on the object: forward to draw, back along it to undo, let go at its start to close
    it; from an end of a loop to take it up again"""

    bl_idname = "object.openclare_draw_loop"
    bl_label = "Draw Loop"
    bl_options = {"REGISTER", "UNDO"}

    sharp: bpy.props.BoolProperty(
        name="Sharp", description="The edges of the result along the loop are marked sharp", default=False
    )
    seam: bpy.props.BoolProperty(
        name="Seam", description="The edges of the result along the loop are marked as seams", default=False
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
            ("EDGE", "Edge", "The stroke keeps to the hard edges of the mesh near it, as those of a cube, and turns at "
             "their corners"),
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
            "How near its start the stroke must be let go to close it, and how near an end of a loop a press "
            "takes the loop up again, in pixels"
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

    @classmethod
    def poll(cls, context):
        # Always there in the viewport, so that no click of the tool falls
        # through to Blender's own, which would move the object dragged.
        return context.area is not None and context.area.type == "VIEW_3D"

    def invoke(self, context, event):
        from . import mirror
        from .loops import curve_colour

        if other_mode(context, event, STROKE_TOOLS):
            return {"PASS_THROUGH"}
        self.timings = Timings("Draw Loop")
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
        self.from_cut = None
        # Where the mirror drops what is drawn beyond its cut, if it does.
        self.dropped = None
        # The hard edge the stroke is on, for the Edge snap to turn at the
        # corner when it goes on to the next one.
        self.edge, self.edge_at = None, 1
        if self.snap == "EDGE":
            start, self.edge = on_edge(context, self.owner, self.tree, mouse, self.snap_radius)
        curves = drawn_loops(self.owner)
        end = trace.end_near([(points, closed) for _, points, closed in curves], start, near)
        if end is not None:
            index, at_start = end
            self.taken, points, closed = curves[index]
            self.stroke = trace.taken_up(points, closed, at_start, step, near, back=back)
            # An end on the cut of the mirror: the stroke goes on with the
            # loop on its side, or makes a new loop from the cut on the
            # other side (`across`), as Extrude does (docs/DOM.md DOM-24).
            end = points[0] if at_start else points[-1]
            if not closed and mirror.on_cut(self.owner, end):
                self.from_cut = (tuple(end), points, len(self.stroke.points))
        else:
            self.stroke = trace.Trace(start, step, near, back=back)
        self.colour = curve_colour(self.sharp, self.seam)
        if self.taken is not None:
            told = self.owner.data.openclare_loops.items[self.taken]
            self.colour = curve_colour(told.sharp, told.seam)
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

    def step(self, context, event):
        if event.type == "MOUSEMOVE":
            self.mouse = (event.mouse_region_x, event.mouse_region_y)
            head = trace.pulled(self.head, self.mouse, self.rope)
            pull = (head[0] - self.head[0], head[1] - self.head[1])
            self.head = head
            changed = False
            if pull != (0.0, 0.0):
                if self.snap == "NONE":
                    point = hit(context, self.owner, self.tree, head)
                elif self.snap == "EDGE":
                    point, edge = on_edge(context, self.owner, self.tree, head, self.snap_radius)
                    changed = self.edge_step(context, point, edge)
                    point = None
                else:
                    length = (pull[0] ** 2 + pull[1] ** 2) ** 0.5
                    point = snapped(context, self.owner, self.tree, head, (-pull[1] / length, pull[0] / length), self.snap,
                                    self.snap_radius)
                changed = (point is not None and self.stroke.move(point) != "still") or changed
            changed = self.across(self.stroke.head) or changed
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
            # Where the stroke would connect, judged under the mouse, not at
            # the head that lags it on the rope: the stroke as if it went on
            # to the mouse (docs/DOM.md DOM-03).
            from . import pins

            self.under = hit(context, self.owner, self.tree, self.mouse)
            reaching = list(self.stroke.points) + ([tuple(self.under)] if self.under is not None else [])
            self.ahead = pins.drawn_pins(self.owner, reaching, self.stroke.closed, self.close * self.pixel, self.taken)
            # Where it meets the cut of the mirror, and what of it is kept.
            from . import mirror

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
            if self.ahead or changed or self.rope > 0.0 or (self.snap != "NONE" and pull != (0.0, 0.0)):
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
        across the cut from that loop (docs/DOM.md DOM-24): the stroke
        does not go on with a loop it could only stop on the cut. Whether it
        was."""
        from . import mirror
        from .loops import curve_colour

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
        self.colour = curve_colour(self.sharp, self.seam)
        return True

    def edge_step(self, context, point, edge):
        """The stroke goes on to `point` with the Edge snap, `edge` the hard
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
            changed = self.stroke.move(tuple(hard_edges(context, self.owner).positions[turn])) != "still" or changed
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
        said = stroke_made(context, self.owner, points, closed, (self.sharp, self.seam), self.taken,
                           self.fit * self.pixel, self.close * self.pixel)
        if said is None:
            return {"CANCELLED"}
        if said:
            self.report({"INFO"}, said)
        return {"FINISHED"}

    def stop(self, context):
        DRAWING.discard(self)
        for handle in self.handles:
            bpy.types.SpaceView3D.draw_handler_remove(handle, "WINDOW")
        context.region.tag_redraw()
        self.timings.report()

    def draw(self, context):
        self.timings.frame()
        # Only what the mirror keeps of it (`mirror.clipped_stroke`); what
        # it drops, thin and faded in the colour of its axis.
        from . import mirror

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
        import gpu
        from gpu_extras.batch import batch_for_shader

        draw_snap(context, self.head, self.snap_radius, self.snap, self.colour)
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


# The names of the snaps.
SNAP_NAMES = {"NONE": "", "RIDGE": "Ridge", "VALLEY": "Valley", "EDGE": "Edge"}
# A stroke under way draws its own circle: the cursor waits.
DRAWING = set()
# The handle of the cursor drawn while a tool of the loops is the active one.
CURSOR = []


def draw_ahead(context, owner, places):
    """Where a stroke would connect if let go now (`pins.drawn_pins`): a dot
    and a ring in the colour of a pin at each, with the word of the
    connection rule, "Pin" or "Fuse"."""
    import gpu
    from gpu_extras.batch import batch_for_shader

    from . import edit

    spots = []
    for place, word in places:
        at = edit.to_screen(context, owner, place)
        if at is not None:
            spots.append((at.x, at.y, 0.0))
            draw_brush(context, (at.x, at.y), edit.PICK, edit.PINNED, f"{word} point")
    if spots:
        # A dot of the pin to come, as a pinned point is ringed.
        dot = gpu.shader.from_builtin("POINT_UNIFORM_COLOR")
        gpu.state.blend_set("ALPHA")
        gpu.state.point_size_set(edit.PIN_SIZE)
        dot.bind()
        dot.uniform_float("color", edit.PINNED)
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
    import blf
    import gpu
    from gpu_extras.batch import batch_for_shader

    from . import edit, mirror

    axis = mirror.axis_of(owner)
    if place is None or axis is None:
        return
    at = edit.to_screen(context, owner, place)
    if at is None:
        return
    colour = mirror.COLOURS[axis][:3] + (1.0,)
    draw_brush(context, (at.x, at.y), edit.PICK, colour, "")
    gap = math.hypot(mouse[0] - at.x, mouse[1] - at.y)
    line = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
    gpu.state.blend_set("ALPHA")
    line.bind()
    line.uniform_float("viewportSize", (context.region.width, context.region.height))
    line.uniform_float("lineWidth", 2.0)
    line.uniform_float("color", colour[:3] + (0.9,))
    if gap > edit.PICK:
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
        if not len(points) or not loops.visible(loop):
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


@errors.guarded
def draw_cursor(mouse):
    """The cursor of the tools (`draw_cursor_hover`), which never raises: it
    is drawn at every move of the mouse, and a mesh the engine takes for no
    surface (its shown shape has no triangle) is nothing to hover."""
    from . import engine

    try:
        draw_cursor_hover(mouse)
    except engine.EngineError:
        pass


def draw_cursor_hover(mouse):
    """While a tool of the loops is active and there is a
    mesh to draw on, what a press would do, round the mouse: the circle of
    the snap for Draw (see `draw_snap`), in the colour of the marks to come;
    the circle of the brush for Move, Push and Smooth; the loop that would go, in
    red, for Delete."""
    from . import edit
    from .loops import curve_colour

    from . import column

    context = bpy.context
    if not DRAWING and column.draw_hover(context, mouse):
        return
    owner = target(context)
    tool = loop_tool(context)
    if DRAWING or owner is None or tool is None:
        return
    # The cursor is drawn in the coordinates of the window, the loops are
    # found in those of the region.
    corner = (context.region.x, context.region.y)
    in_region = (mouse[0] - corner[0], mouse[1] - corner[1])
    if tool == OPENCLARE_TL_loop_delete.bl_idname:
        index, screen = loop_pressed(context, owner, in_region, BRUSH_PIXELS)
        if index is not None:
            draw_doomed(context, screen + corner, owner.data.openclare_loops.items[index].closed, mouse)
        return
    if (tool in edit.IDS or tool == LOOPS) and owner.data.openclare_loops.show:
        edit.draw_hover(context, owner, tool, mouse, corner)
        return
    from . import keyboard

    if tool == keyboard.SPLIT and owner.data.openclare_loops.show:
        keyboard.draw_split_hover(context, owner, mouse, corner)
        return
    if tool == keyboard.EXTRUDE:
        draw_brush(context, mouse, edit.PICK, (1.0, 1.0, 1.0, 1.0), keyboard.extrude_word(owner, in_region, context))
        return
    properties = draw_tool_properties(context)
    if properties is None:
        return
    colour = curve_colour(properties.sharp, properties.seam)
    draw_snap(context, mouse, properties.snap_radius, properties.snap, colour)
    draw_mirror_side(context, owner, mouse, corner, properties)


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


# The one tool of the loops in the toolbar, and its modes, picked in the
# column beside the toolbar (column.py): what a press does. A mode is kept on
# the tool, in the settings of OPENCLARE_OT_loops_mode.
LOOPS = "openclare.loops"
MODE_OPERATOR = "object.openclare_loops_mode"
MODES = {
    "KEYBOARD": LOOPS, "DRAW": "openclare.loop_draw", "RING": "openclare.loop_ring", "DELETE": "openclare.loop_delete",
    "EDIT": "openclare.loop_edit", "SLIDE": "openclare.loop_slide", "ADD": "openclare.loop_add",
    "REMOVE": "openclare.loop_remove", "SIMPLIFY": "openclare.loop_simplify", "EXTRUDE": "openclare.loop_extrude",
    "PIN": "openclare.loop_pin", "SPLIT": "openclare.loop_split",
}


# What the Loops tool works on, as Vertex, Edge, Face in Blender's Edit Mode
# (docs/DOM.md R12): its points, whole curves, or its pins; kept on the tool
# with its mode.
FILTERS = ("POINTS", "CURVES", "PINS")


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
        return MODES[tool.operator_properties(MODE_OPERATOR).mode]
    # A mode given as the tool itself (bench/tools_profile.py).
    return tool.idname if tool.idname in MODES.values() else None


def other_mode(context, event, modes):
    """Whether a press on the Loops tool is not for `modes`: for another of
    its modes, or for its column. The operator lets it pass to the next."""
    from . import column

    tool = active_tool(context)
    area, region = context.area, context.region
    if tool is None or tool.idname != LOOPS or area is None or area.type != "VIEW_3D":
        return False
    if region is None or region.type != "WINDOW":
        return False
    if column.hit(context, (event.mouse_region_x, event.mouse_region_y)) is not None:
        return True
    return loop_tool(context) not in modes


# How near the cut of the mirror, in pixels, the cursor of Draw shows the
# side a stroke pressed there starts on.
SIDE_PIXELS = 60.0


def mirror_side(context, owner, in_region, close):
    """The side of the mirror's plane a stroke pressed at `in_region` starts
    on, for the cursor of Draw: (place under the mouse, side 1 or -1, or 0
    when the direction of the stroke chooses it: pressed on the cut or on an
    end of a loop held there), or None when the mirror is off or the mouse
    is not near its cut."""
    from . import mirror

    axis = mirror.axis_of(owner)
    if axis is None:
        return None
    tree = surface_tree(context, owner)
    place = hit(context, owner, tree, in_region)
    if place is None:
        return None
    pixel = pixel_at(context, owner, place)
    if abs(place[axis]) > SIDE_PIXELS * pixel:
        return None
    if mirror.on_cut(owner, tuple(place)):
        return place, 0
    curves = drawn_loops(owner)
    end = trace.end_near([(points, closed) for _, points, closed in curves], place, close * pixel)
    if end is not None:
        index, at_start = end
        points = curves[index][1]
        if mirror.on_cut(owner, tuple(points[0] if at_start else points[-1])):
            return place, 0
        # The loop taken up: its side.
        return place, mirror.side_of(points, axis, mirror.hair_of(owner)) or (1 if place[axis] > 0 else -1)
    return place, 1 if place[axis] > 0 else -1


def draw_mirror_side(context, owner, mouse, corner, properties):
    """Near the cut of the mirror, with Draw, the side a stroke pressed here
    starts on, and so keeps to (docs/DOM.md M2): an arrow from the mouse
    towards that side, in the colour of the axis, with its name, "+X" or
    "-X"; two arrows, "+X or -X", where the way the stroke goes chooses."""
    import blf
    import gpu
    from gpu_extras.batch import batch_for_shader

    from . import edit, mirror

    in_region = (mouse[0] - corner[0], mouse[1] - corner[1])
    found = mirror_side(context, owner, in_region, properties.close)
    if found is None:
        return
    place, side = found
    axis = mirror.axis_of(owner)
    at = edit.to_screen(context, owner, tuple(place))
    ahead = list(place)
    ahead[axis] += 20.0 * pixel_at(context, owner, place)
    to = edit.to_screen(context, owner, tuple(ahead))
    if at is None or to is None:
        return
    way = (to.x - at.x, to.y - at.y)
    length = math.hypot(*way)
    if length < 1e-6:
        return
    way = (way[0] / length, way[1] / length)
    colour = mirror.COLOURS[axis][:3] + (1.0,)
    start = properties.snap_radius + 4.0
    lines = []
    for sign in ((1, -1) if side == 0 else (side,)):
        d = (sign * way[0], sign * way[1])
        a = (mouse[0] + start * d[0], mouse[1] + start * d[1])
        b = (mouse[0] + (start + 28.0) * d[0], mouse[1] + (start + 28.0) * d[1])
        across = (-d[1], d[0])
        lines += [a, b]
        for turn in (1, -1):
            lines += [b, (b[0] - 9.0 * d[0] + turn * 6.0 * across[0], b[1] - 9.0 * d[1] + turn * 6.0 * across[1])]
    line = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
    gpu.state.blend_set("ALPHA")
    line.bind()
    line.uniform_float("viewportSize", (context.region.width, context.region.height))
    line.uniform_float("lineWidth", 2.5)
    line.uniform_float("color", colour)
    batch_for_shader(line, "LINES", {"pos": [(x, y, 0.0) for x, y in lines]}).draw(line)
    name = "XYZ"[axis]
    word = f"+{name} or -{name}" if side == 0 else f"{'+' if side > 0 else '-'}{name}"
    font = 0
    blf.size(font, 14.0)
    blf.color(font, *colour[:3], 1.0)
    blf.position(font, mouse[0] + 12.0, mouse[1] - properties.snap_radius - 22.0, 0.0)
    blf.draw(font, f"Mirror: {word}")
    gpu.state.blend_set("NONE")


def draw_tool_properties(context):
    """The settings of Draw Loop in the header of the active tool, when it
    is Draw Loop; None otherwise."""
    if loop_tool(context) not in STROKE_TOOLS:
        return None
    return active_tool(context).operator_properties(OPENCLARE_OT_draw_loop.bl_idname)


def draw_marks(layout, properties):
    """The marks of the loops to come, in the header of a tool."""
    layout.prop(properties, "sharp", icon="EDGE_SHARP")
    layout.prop(properties, "seam", icon="EDGE_SEAM")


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


def ring_made(context, owner, points, marks, tolerance, step):
    """The loop a ring makes (Ring, DOM-05): closed; cut by the mirror, the
    side holding most of it, an open loop, its ends held on the cut
    (docs/DOM.md DOM-24). Returns its index."""
    from . import loops, mirror

    pieces = mirror.clipped_stroke(context, owner, points, True, mirror.ring_side(owner, points))
    points, closed = max(pieces, key=lambda piece: len(piece[0]))
    loop = loops.add(owner.data, points, closed, marks)
    loops.made_curve(context, owner, loop, points, closed, tolerance)
    index = len(owner.data.openclare_loops.items) - 1
    if not closed:
        mirror.snap_ends(context, owner, index, step)
    return index


class OPENCLARE_OT_ring_loop(bpy.types.Operator):
    """Draw a line across a limb, from one side to the other: the loop goes all round it, where the line cut
    it, the hidden side too"""

    bl_idname = "object.openclare_ring_loop"
    bl_label = "Ring Loop"
    bl_options = {"REGISTER", "UNDO"}

    sharp: bpy.props.BoolProperty(
        name="Sharp", description="The edges of the result along the loop are marked sharp", default=False
    )
    seam: bpy.props.BoolProperty(
        name="Seam", description="The edges of the result along the loop are marked as seams", default=False
    )

    @classmethod
    def poll(cls, context):
        return OPENCLARE_OT_draw_loop.poll(context)

    def invoke(self, context, event):
        from .loops import curve_colour

        if other_mode(context, event, {OPENCLARE_TL_loop_ring.bl_idname}):
            return {"PASS_THROUGH"}
        self.timings = Timings("Ring Loop")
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
        self.colour = curve_colour(self.sharp, self.seam)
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
                self.report({"WARNING"}, f"openclare: no loop made: {self.why or 'draw a line across the limb'}")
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
        header = f"Ring Loop: {why}" if why else "Ring Loop"
        if header != self.header:
            self.header = header
            context.area.header_text_set(header)
        context.region.tag_redraw()

    def make(self, context):
        middle = tuple(sum(point[k] for point in self.ring) / len(self.ring) for k in range(3))
        step = STEP_PIXELS * pixel_at(context, self.owner, middle)
        points = trace.resampled(self.ring, step, closed=True)
        ring_made(context, self.owner, points, (self.sharp, self.seam), FIT_STEPS * step, step)
        return {"FINISHED"}

    def stop(self, context):
        self.cutter.close()
        context.window_manager.event_timer_remove(self.timer)
        bpy.types.SpaceView3D.draw_handler_remove(self.handles[0], "WINDOW")
        bpy.types.SpaceView3D.draw_handler_remove(self.handles[1], "WINDOW")
        context.area.header_text_set(None)
        context.region.tag_redraw()
        self.timings.report(self.cutter.times)

    @errors.guarded
    def draw_loop(self, context):
        self.timings.frame()
        if self.ring is not None:
            draw_stroke(context, self.owner.matrix_world, self.ring, True, self.colour)

    @errors.guarded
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
        if other_mode(context, event, {OPENCLARE_TL_loop_delete.bl_idname}):
            return {"PASS_THROUGH"}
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
        project = owner.data.openclare_loops
        from . import pins

        pins.forget_loop(project, self.index)
        project.items.remove(self.index)
        # The list keeps its place: on the loop after, or the last one.
        if project.active > self.index or project.active >= len(project.items):
            loops.put(project, "active", project.active - 1)
        loops.redraw_views()
        return {"FINISHED"}


class LoopTool:
    """A mode of the Loops tool (column.py): its name and help in the column,
    its press and keys, the settings of the header. Its icon is drawn by
    glyphs.py."""


def loop_key():
    return (OPENCLARE_OT_draw_loop.bl_idname, {"type": "LEFTMOUSE", "value": "PRESS"}, None)


class OPENCLARE_TL_loop_draw(LoopTool):
    """Draw Loop (docs/LOOP_EDITING.md): the left button draws with
    `OPENCLARE_OT_draw_loop`, the marks of the loops to come set in the
    header of the tool."""

    bl_idname = "openclare.loop_draw"
    bl_label = "Draw Loop"
    bl_description = (
        "Draw the loops of the selected mesh, for its result to have edges along them: forward to draw, "
        "back along the stroke to undo, let go with the mouse on its start to close it, from an end of a loop to take "
        "it up again. The quads along each loop are drawn"
    )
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
        layout.prop(properties, "snap", expand=True)
        if properties.snap != "NONE":
            layout.prop(properties, "snap_radius")
        layout.popover("TOPBAR_PT_tool_settings_extra", text="...")


class OPENCLARE_TL_loop_ring(LoopTool):
    """Ring Loop: a line across a limb makes the loop all round it."""

    bl_idname = "openclare.loop_ring"
    bl_label = "Ring Loop"
    bl_description = (
        "Draw a line across a limb, from one side to the other: a loop goes all round it where the line "
        "cut it. The loop is shown while the line is drawn"
    )
    bl_keymap = (
        (OPENCLARE_OT_ring_loop.bl_idname, {"type": "LEFTMOUSE", "value": "PRESS"}, None),
    )

    def draw_settings(context, layout, tool):
        draw_marks(layout, tool.operator_properties(OPENCLARE_OT_ring_loop.bl_idname))


class OPENCLARE_TL_loop_delete(LoopTool):
    """Delete Loop: the loop clicked on goes."""

    bl_idname = "openclare.loop_delete"
    bl_label = "Delete Loop"
    bl_description = "Click on a loop to delete it: the loop under the mouse is shown in red first"
    bl_keymap = ((OPENCLARE_OT_loop_delete.bl_idname, {"type": "LEFTMOUSE", "value": "CLICK"}, None),)


# The modes of the Loops tool drawn here, in the order of its column.
LOOP_TOOLS = (OPENCLARE_TL_loop_draw, OPENCLARE_TL_loop_ring, OPENCLARE_TL_loop_delete)
# The modes whose press runs Draw Loop, and so whose header holds its settings.
STROKE_TOOLS = {OPENCLARE_TL_loop_draw.bl_idname}


def tools(shown):
    """The Loops tool put in the toolbar, or taken out (when the add-on
    is)."""
    from . import column

    if shown:
        bpy.utils.register_tool(column.OPENCLARE_TL_loops, separator=True)
    else:
        bpy.utils.unregister_tool(column.OPENCLARE_TL_loops)


def register():
    bpy.utils.register_class(OPENCLARE_OT_draw_loop)
    bpy.utils.register_class(OPENCLARE_OT_ring_loop)
    bpy.utils.register_class(OPENCLARE_OT_loop_delete)
    from . import column

    column.register()
    CURSOR.append(bpy.types.WindowManager.draw_cursor_add(draw_cursor, (), "VIEW_3D", "WINDOW"))
    if not bpy.app.timers.is_registered(follow_cursor):
        bpy.app.timers.register(follow_cursor, first_interval=LOOK_FOR_CURSOR, persistent=True)


def unregister():
    if bpy.app.timers.is_registered(follow_cursor):
        bpy.app.timers.unregister(follow_cursor)
    CURSORS.clear()
    while CURSOR:
        bpy.types.WindowManager.draw_cursor_remove(CURSOR.pop())
    from . import column

    column.unregister()
    bpy.utils.unregister_class(OPENCLARE_OT_loop_delete)
    bpy.utils.unregister_class(OPENCLARE_OT_ring_loop)
    bpy.utils.unregister_class(OPENCLARE_OT_draw_loop)
    SURFACE.update(key=None, tree=None, cut=None)
