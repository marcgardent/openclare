"""The loops of a retopo project (docs/LOOP_EDITING.md): lines on the surface
of the source along which the quad mesh is to have a line of edges, kept as
data of its mesh, as the poles are (`poles`), and not as curve objects.

A loop is a list of points in the space of the object, laid on its surface,
whether it closes on itself, and the marks of the edges of the result along
it: sharp, seam, as a curve drawn on the mesh has them. The engine
takes it as it takes a curve (`engine.remesh`, `curves`) and lays each point
on the nearest point of the surface, so that a loop the artist sculpted
away from is laid on the surface again at the next remesh. Each point also
keeps where it lies on the mesh (`anchor`), so that a loop follows a sculpt
that keeps the faces.

Before the loops, the lines were curve objects, children of the mesh, drawn
by Draw Curve and Cut Volume. They are no longer read by a remesh; Convert
Curves to Loops makes those of a file of before loops, one per stretch, and
takes the curve objects away.

Each loop is drawn with the quads along it (`loop_quads`): a row either
side, of the size the project asks for, `h` (`SizeField`): one size for the
whole surface. The quads are worked out away from the
draw, by a timer, and kept while the loops, the shape and the sizes stay
the same.
"""

import itertools
import math

import bpy

from . import errors, loop_quads

# How wide the lines of the loops are drawn, in pixels, and the rows of
# quads along them.
LINE_WIDTH = 3.0
ROW_WIDTH = 1.5
# Red, for quads that cannot be laid and the ends that need a pole.
RED = (0.9, 0.15, 0.15, 1.0)
RED_FILL = (0.9, 0.15, 0.15, 0.3)
END_SIZE = 10.0
# Grey, for a loop the remesh does without.
UNUSED = (0.5, 0.5, 0.5, 0.6)
# The colour a loop takes in the viewport, by the marks it gives the edges
# along it: a seam, else sharp, else none (a line of edges and nothing
# more).
CURVE_COLOURS = {"seam": (1.0, 0.35, 0.2, 1.0), "hard": (0.6, 0.25, 1.0, 1.0), "line": (0.0, 0.85, 1.0, 1.0)}
# A loop chosen whole (docs/DOM.md R12), drawn under its line, wider, in
# the colours Blender gives edges selected and the active one.
SELECTED = (1.0, 0.55, 0.1, 1.0)
ACTIVE = (1.0, 0.85, 0.5, 1.0)
SELECTED_WIDTH = 4.0 * LINE_WIDTH
# How many times the loops of each mesh were written (`set_points`), by the
# address of the mesh: a tool still writing them is not interrupted.
WRITES = {}


def curve_colour(sharp, seam):
    return CURVE_COLOURS["seam" if seam else "hard" if sharp else "line"]


def redraw_views(_settings=None, _context=None):
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas if window.screen else ():
            if area.type == "VIEW_3D":
                area.tag_redraw()


def written(owner, _context=None):
    """The update of a property of the loops set as an attribute (the
    panel, an operator): Blender tags the geometry of the mesh for it, which
    is told as no change of shape (`preview.loops_written`); the views
    redrawn. The tools write them with nothing tagged (`put`)."""
    from . import preview

    preview.loops_written(owner.id_data)
    redraw_views()


class OpenclareLoopPoint(bpy.types.PropertyGroup):
    """A point of a loop, in the space of the object."""

    co: bpy.props.FloatVectorProperty(options=set(), name="Position", size=3, subtype="XYZ")
    # Where it lies on the mesh as seen (`anchor`): the three vertices of its
    # triangle, and its weights on the second and third.
    anchor_vertices: bpy.props.IntVectorProperty(options={"HIDDEN"}, size=3)
    anchor_weights: bpy.props.FloatVectorProperty(options={"HIDDEN"}, size=2)
    # The number of its face (`anchor.FACE`), which it goes with if the face
    # is deleted; 0 for none known.
    anchor_face: bpy.props.IntProperty(options={"HIDDEN"})


class OpenclareLoopControl(bpy.types.PropertyGroup):
    """A control point of a loop, in the space of the object (`bezier`)."""

    co: bpy.props.FloatVectorProperty(options=set(), name="Position", size=3, subtype="XYZ")
    left: bpy.props.FloatVectorProperty(options=set(), name="Left Handle", size=3, subtype="XYZ")
    right: bpy.props.FloatVectorProperty(options=set(), name="Right Handle", size=3, subtype="XYZ")
    corner: bpy.props.BoolProperty(options=set(), name="Corner", description="The loop turns sharply there")
    # As a point's, and each handle read in the frame of that triangle, so
    # that it turns with it (`anchor`).
    anchor_vertices: bpy.props.IntVectorProperty(options={"HIDDEN"}, size=3)
    anchor_weights: bpy.props.FloatVectorProperty(options={"HIDDEN"}, size=2)
    # The number of its face (`anchor.FACE`), which it goes with if the face
    # is deleted; 0 for none known.
    anchor_face: bpy.props.IntProperty(options={"HIDDEN"})
    left_frame: bpy.props.FloatVectorProperty(options={"HIDDEN"}, size=3)
    right_frame: bpy.props.FloatVectorProperty(options={"HIDDEN"}, size=3)
    # A number of its own in the mesh, never given again, that a pin names it
    # by (`pins`, docs/DOM.md); 0 for none yet.
    id: bpy.props.IntProperty(options={"HIDDEN"})
    # Its pin (`pins`): none (0), or pinned (2): one place with the control
    # point `pin_target`, the points pinned together naming each other round
    # a cycle.
    pin_kind: bpy.props.IntProperty(options={"HIDDEN"})
    pin_target: bpy.props.IntProperty(options={"HIDDEN"})
    # Held on the cut of the mirror (`mirror`, docs/DOM.md M3): 0 none; 1, 2,
    # 3 the plane across X, Y, Z.
    mirror_axis: bpy.props.IntProperty(options={"HIDDEN"})


class OpenclareLoop(bpy.types.PropertyGroup):
    """A loop of the project: a line the quad mesh is to have edges along."""

    points: bpy.props.CollectionProperty(type=OpenclareLoopPoint, options=set())
    # The Bezier curve the points are the line of; none for a loop that was
    # drawn before, or whose points a brush moved: it is fitted when needed.
    controls: bpy.props.CollectionProperty(type=OpenclareLoopControl, options=set())
    closed: bpy.props.BoolProperty(
        options=set(), name="Closed", description="The last point joins the first", update=written
    )
    sharp: bpy.props.BoolProperty(
        options=set(), name="Sharp", description="Mark the edges of the result along this loop sharp",
        update=written,
    )
    seam: bpy.props.BoolProperty(
        options=set(), name="Seam", description="Mark the edges of the result along this loop as seams",
        update=written,
    )
    locked: bpy.props.BoolProperty(
        options=set(),
        name="Locked",
        description=(
            "The quads keep to this loop: hard edges found by their angle give way to it, and if it still cannot "
            "be followed nothing is made. Off, the quads may let go of it where they cannot follow it"
        ),
        default=True,
    )
    # As a collection of the outliner has them: the checkbox that takes it out
    # of the remesh, and the eye that hides it in the viewport.
    use: bpy.props.BoolProperty(
        options=set(),
        name="Remesh With",
        description="The remesh follows this loop. Off, it is kept and drawn grey, and the remesh does without it",
        default=True,
        update=written,
    )
    mirror: bpy.props.BoolVectorProperty(
        options=set(),
        name="Mirror",
        description=(
            "Mirror the loop across these planes of the object, through its origin, as the Mirror modifier does: "
            "the remesh follows the copies too. Not across a plane the loop crosses, which it is its own mirror on"
        ),
        size=3,
        subtype="XYZ",
        default=(False, False, False),
        update=written,
    )
    # The faces of the mesh as seen when its points were anchored
    # (`anchor.topology_key`); empty while they are not.
    anchored: bpy.props.StringProperty(options={"HIDDEN"})
    hide: bpy.props.BoolProperty(
        options=set(),
        name="Hide in Viewport",
        description="Hide this loop in the viewport: the tools no longer take it, and the remesh still follows it",
        default=False,
        update=written,
    )


class OpenclareLoops(bpy.types.PropertyGroup):
    """The loops of the retopo project of a mesh."""

    items: bpy.props.CollectionProperty(type=OpenclareLoop, options=set())
    active: bpy.props.IntProperty(
        options={"HIDDEN"},
        name="Loop Edited",
        description="The loop edited last, or chosen in the list: its handles are shown",
        default=-1,
        update=written,
    )
    control: bpy.props.IntProperty(
        options={"HIDDEN"},
        name="Control Point",
        description="The control point of the loop edited last that was pressed last: the type of its handles is set "
        "with V",
        default=-1,
        update=written,
    )
    # The id the next control point is given (`OpenclareLoopControl.id`).
    next_id: bpy.props.IntProperty(options={"HIDDEN"}, default=1)
    show: bpy.props.BoolProperty(
        options=set(),
        name="Show Loops",
        description="Draw the loops on the object and on its results, in the colour of their marks",
        default=True,
        update=written,
    )


def marks_of(loop):
    return (loop.sharp, loop.seam)


def points_of(loop):
    """The points of `loop`, a numpy array of three 32-bit floats each."""
    import numpy

    flat = numpy.empty(3 * len(loop.points), numpy.float32)
    loop.points.foreach_get("co", flat)
    return flat.reshape(-1, 3)


def plain(value):
    """`value` as an ID property takes it: Python numbers, lists of them."""
    if isinstance(value, (bool, int, float, str)):
        return value
    if hasattr(value, "__len__"):
        return [plain(one) for one in value]
    if hasattr(value, "dtype"):
        return value.item()
    return value


def put(struct, name, value):
    """`struct.name = value`, for a property of the loops (or of the
    project) that tools write while the mouse moves, without Blender taking
    it for a change of the mesh. Set as an attribute, a property with an
    update function tags the geometry of the mesh, and so does foreach_set
    on a collection: Blender evaluates the object again and draws it anew at
    the next frame, a quarter of a second for a Multires of 700,000 faces,
    at each move of the mouse. Written as the ID property it is stored in,
    nothing is tagged; the caller redraws the views."""
    struct[name] = plain(value)


def put_points(loop, columns):
    """The points of `loop` replaced by as many as the rows of the arrays of
    `columns` ({property: array of n rows}), as `put` writes: in one go,
    nothing tagged."""
    import numpy

    names = list(columns)
    arrays = [numpy.ascontiguousarray(columns[name]) for name in names]
    # A column of one number a point (its face) given as numbers, not rows.
    arrays = [array.tolist() if array.ndim == 1 else array for array in arrays]
    loop["points"] = [dict(zip(names, rows)) for rows in zip(*arrays)] if names else []


def add(mesh, points, closed, marks, name=None):
    """A new loop of `mesh` through `points` (in the space of the object),
    with the marks (sharp, seam). Returns it."""
    loop = mesh.openclare_loops.items.add()
    loop.name = name or f"Loop {len(mesh.openclare_loops.items)}"
    put(loop, "sharp", bool(marks[0]))
    put(loop, "seam", bool(marks[1]))
    set_points(loop, points, closed)
    return loop


def set_points(loop, points, closed):
    """`loop` made to go through `points` (in the space of the object)."""
    import numpy

    put_points(loop, {"co": numpy.asarray(points, numpy.float32).reshape(-1, 3)})
    loop.controls.clear()
    put(loop, "closed", bool(closed))
    # Anchored by the timer of `anchor`, once the tool that writes it stops.
    loop.anchored = ""
    WRITES[loop.id_data.as_pointer()] = WRITES.get(loop.id_data.as_pointer(), 0) + 1
    redraw_views()


# What a control point keeps from one curve of its loop to the next.
KEPT = ("id", "pin_kind", "pin_target", "mirror_axis")


def same_place(a, b):
    return math.dist(a, b) <= 1e-6 * (1.0 + max(map(abs, a)))


def kept_controls(before, curve):
    """For each control point of `curve`, the index of the one of `before`
    (their positions) it is, or None for a new one: the same count, one for
    one; otherwise those at the same place, in order (a point put in or taken
    out leaves the others where they were)."""
    if len(before) == len(curve):
        return list(range(len(curve)))
    found, start = [], 0
    for control in curve:
        index = next((k for k in range(start, len(before)) if same_place(before[k], control[0])), None)
        found.append(index)
        if index is not None:
            start = index + 1
    return found


def set_curve(loop, curve, line, closed, kept=None):
    """`loop` made the Bezier curve `curve` (control points of `bezier`), and
    `line`, the points of it laid on the surface. Each control point keeps
    its id and its pin from the curve before (`kept_controls`), or `kept`
    says which it was (an index, or None for a new one)."""
    before = [(tuple(control.co), tuple(getattr(control, name) for name in KEPT)) for control in loop.controls]
    if kept is None:
        kept = kept_controls([co for co, _ in before], curve)
    set_points(loop, line, closed)
    for (point, left, right, corner), was in zip(curve, kept):
        control = loop.controls.add()
        control.co, control.left, control.right, control.corner = point, left, right, corner
        if was is not None and was < len(before):
            for name, value in zip(KEPT, before[was][1]):
                setattr(control, name, value)
    project = loop.id_data.openclare_loops
    give_ids(project, (loop,))
    left = {before[was][1][0] for was in kept if was is not None and was < len(before)}
    gone = {one: (kind, target) for _, (one, kind, target, *_) in before if one > 0 and one not in left}
    if gone:
        # The pins on the points taken away mended (`pins`).
        from . import pins

        pins.mend(project, [one for _, (one, *_) in before], gone)


def give_ids(project, items=None):
    """An id to each control point of `items` (all the loops) that has none
    yet."""
    for loop in project.items if items is None else items:
        for control in loop.controls:
            if control.id <= 0:
                control.id = project.next_id
                project.next_id += 1


def curve_of(loop):
    """The control points of `loop`, as `bezier` takes them; empty if it has
    no curve."""
    return [(tuple(c.co), tuple(c.left), tuple(c.right), c.corner) for c in loop.controls]


def fitted(context, owner, points, closed, tolerance):
    """The Bezier curve of a stroke on the surface of `owner`, within
    `tolerance`, and its line laid there: (curve, line); None if it cannot be
    laid whole, or within twice the tolerance."""
    from . import bezier, draw

    surface = draw.surface_of(draw.surface_tree(context, owner))
    step = 2.0 * tolerance
    bridge = draw.bridge_of(context, owner)
    lay = draw.laying(context, owner, step, 0.25 * tolerance)
    curve, gap = bezier.fit_on([tuple(map(float, point)) for point in points], closed, surface, step, tolerance, bridge,
                               laid=lay)
    if not curve or gap > 2.0 * tolerance:
        return None
    line, torn = lay(curve, closed)
    return None if torn or len(line) < 2 else (curve, line)


def made_curve(context, owner, loop, points, closed, tolerance):
    """`loop` made the curve of a stroke; where the stroke has none that
    holds it, it is kept as it was drawn, so that no stroke is lost."""
    found = fitted(context, owner, points, closed, tolerance)
    if found is None:
        set_points(loop, points, closed)
    else:
        set_curve(loop, found[0], found[1], closed)


def sent(loop):
    """Whether the remesh follows `loop`: it has a line, and is not taken
    out of the remesh."""
    return loop.use and len(loop.points) >= 2


def visible(loop):
    """Whether `loop` is drawn in the viewport and the tools take it."""
    return not loop.hide


def crossed(points):
    """The planes of the object, x = 0, y = 0, z = 0, that `points` cross:
    some on either side, beyond a hair of their size."""
    if not len(points):
        return (False, False, False)
    hair = 1e-4 * float(((points.max(axis=0) - points.min(axis=0)) ** 2).sum()) ** 0.5
    return tuple(bool(points[:, k].min() < -hair and points[:, k].max() > hair) for k in range(3))


def mirrors(loop, axis=None):
    """The mirrors of `loop` asked for and made: for each, the axes it flips
    (one, two or three of 0, 1, 2), every combination of the axes of Mirror,
    and of the mirror of the object `axis` (`mirror.axis_of`), that the loop
    does not cross, as the Mirror modifier makes them."""
    import itertools

    axes = [k for k in range(3) if loop.mirror[k] or k == axis]
    if not axes:
        return []
    across = crossed(points_of(loop))
    axes = [k for k in axes if not across[k]]
    return [flip for n in range(1, len(axes) + 1) for flip in itertools.combinations(axes, n)]


def flipped(points, flip):
    """`points` mirrored across the planes of the axes `flip`."""
    out = points.copy()
    for k in flip:
        out[:, k] = -out[:, k]
    return out


def lines_of(loop, axis=None):
    """The lines of `loop` the remesh follows: its own, then its mirrors,
    each (points, the axes flipped, closed, joined); `axis` the mirror of the
    object. A loop with an end on the plane of that mirror, mirrored across
    it alone, is one line with its image, joined there (`joined`): closed
    when both ends are on the plane (docs/DOM.md M3)."""
    import numpy

    points = points_of(loop)
    closed = loop.closed and len(points) > 2
    flips = mirrors(loop, axis)
    if axis is not None and flips == [(axis,)] and not closed and len(points) >= 2:
        hair = 1e-4 * float(((points.max(axis=0) - points.min(axis=0)) ** 2).sum()) ** 0.5
        first, last = abs(points[0, axis]) <= hair, abs(points[-1, axis]) <= hair
        image = flipped(points, (axis,))[::-1]
        if first and last and len(points) > 2:
            return [(numpy.concatenate([points, image[1:-1]]), (axis,), True, True)]
        if last:
            return [(numpy.concatenate([points, image[1:]]), (axis,), False, True)]
        if first:
            return [(numpy.concatenate([image, points[1:]]), (axis,), False, True)]
    return [(points, (), closed, False)] + [(flipped(points, flip), flip, closed, False) for flip in flips]


def loops_of(mesh, axis=None):
    """The loops of `mesh` as the engine takes the curves, and their marks:
    for each loop its
    points in the space of the object, whether it closes, whether it is
    sharp and whether the quads may let go of it (not locked); alongside, its
    marks (sharp, seam). Each mirror of a loop follows it, as one
    more, and across the mirror of the object `axis`. Loops of fewer than
    two points, and those taken out of the remesh, are left out."""
    curves, marks = [], []
    for loop in mesh.openclare_loops.items:
        if not sent(loop):
            continue
        for points, _, closed, _ in lines_of(loop, axis):
            curves.append((points, closed, loop.sharp, not loop.locked))
            marks.append(marks_of(loop))
    return curves, marks


class SizeField:
    """The size the project asks for, `h`, on the surface of `owner` as it
    is seen, in the units of its mesh: one size everywhere, the Largest
    asked for with Sizes, or the edge of as many equal squares as the quads
    asked for. Also the borders of the
    surface, which crowd the rows of quads as other loops do."""

    def __init__(self, context, owner):
        import math

        import numpy

        from .objects import scale_of

        settings = owner.openclare
        from . import shown

        mesh = shown.evaluated(owner, context.evaluated_depsgraph_get()).data
        scale = scale_of(owner)
        area = numpy.empty(len(mesh.polygons), numpy.float64)
        mesh.polygons.foreach_get("area", area)
        by_size = settings.target == "SIZE" and settings.largest_quad > 0.0
        self.uniform = settings.largest_quad / scale if by_size else math.sqrt(float(area.sum()) / max(settings.quads, 1))
        self.scale = scale
        positions = numpy.empty(3 * len(mesh.vertices), numpy.float64)
        mesh.vertices.foreach_get("co", positions)
        positions = positions.reshape(-1, 3)
        # The borders: the edges of one face, as their middles and directions.
        edges = numpy.empty(len(mesh.loops), numpy.int64)
        mesh.loops.foreach_get("edge_index", edges)
        faces = numpy.bincount(edges, minlength=len(mesh.edges))
        ends = numpy.empty(2 * len(mesh.edges), numpy.int64)
        mesh.edges.foreach_get("vertices", ends)
        ends = ends.reshape(-1, 2)[faces == 1]
        a, b = positions[ends[:, 0]], positions[ends[:, 1]]
        self.borders = (0.5 * (a + b), b - a)

    def at(self, polygon, point):
        """The size at `point`, on the polygon of that index: the same
        everywhere."""
        return self.uniform

    def said(self):
        """The size, in words, in the units of the scene."""
        return f"Quad size {self.uniform * self.scale:.4g} everywhere"


# The quads along the loops of the object shown, and the size field they were
# laid with: each kept with what it was made from.
QUADS = {"key": None, "made": None, "pending": False, "field_key": None, "field": None, "owner": None,
         "kept_for": None, "placed_kept": {}, "rows_kept": {}}


def field_key(owner):
    from . import preview

    settings = owner.openclare
    return (
        owner.name, settings.target, settings.quads, round(settings.largest_quad, 9),
        preview.generation_of(owner.name), len(owner.data.vertices), tuple(round(x, 6) for x in owner.matrix_world.to_scale()),
    )


def quads_key(owner):
    from . import mirror

    loops_seen = (mirror.axis_of(owner),) + tuple(
        (len(loop.points), loop.closed, loop.use, tuple(loop.mirror), round(float(points_of(loop).sum()), 6) if len(loop.points) else 0.0)
        for loop in owner.data.openclare_loops.items
    )
    return field_key(owner), loops_seen


def size_field(context, owner):
    """The size field of `owner`, made again only when what it depends on
    changed."""
    key = field_key(owner)
    if QUADS["field_key"] != key or QUADS["field"] is None:
        QUADS["field"], QUADS["field_key"] = SizeField(context, owner), key
    return QUADS["field"]


def quads_along(context, owner):
    """The quads along each loop of `owner` (`loop_quads.row`), in the order
    of its loops, laid on its surface, those along its mirrors in the list
    "mirrors" of its row; None for a loop the remesh does not follow
    (`sent`). What each line gives is kept with what it was made from, so
    that while one loop is dragged only it, and the rows of the lines it
    comes near, are worked out again."""
    import numpy
    from mathutils import Vector

    from . import draw, mirror

    axis = mirror.axis_of(owner)
    field = size_field(context, owner)
    tree = draw.surface_tree(context, owner)
    # Kept for this field and this surface only.
    kept_for = QUADS.get("kept_for")
    if kept_for is None or kept_for[0] is not field or kept_for[1] is not tree:
        QUADS["kept_for"], QUADS["placed_kept"], QUADS["rows_kept"] = (field, tree), {}, {}
    placed_kept, rows_kept = {}, {}

    def laid(points):
        found = [tree.find_nearest(Vector(point)) for point in points]
        at = numpy.array([tuple(hit[0]) if hit[0] is not None else tuple(p) for hit, p in zip(found, points)])
        normals = numpy.array([tuple(hit[1]) if hit[1] is not None else (0.0, 0.0, 1.0) for hit in found])
        return at, normals, [hit[2] for hit in found]

    # Each line: the loop it is of, and where its quads go. A loop the
    # remesh does without has no quads along it, and crowds none of the
    # others.
    placed, of, keys = [], [], []
    for index, loop in enumerate(owner.data.openclare_loops.items):
        if not sent(loop):
            continue
        for points, _, closed, _ in lines_of(loop, axis):
            points = points.astype(numpy.float64)
            key = (points.tobytes(), closed)
            here = QUADS["placed_kept"].get(key)
            if here is None:
                on, _, polygons = laid(points)
                sizes = numpy.array([field.at(polygon, point) for polygon, point in zip(polygons, on)])
                stations, at, _ = loop_quads.stations(on, sizes, closed)
                stations, normals, _ = laid(stations)
                here = (stations, normals, at, closed, loop_quads.tangents(stations, closed))
            placed_kept[key] = here
            placed.append(here)
            of.append(index)
            keys.append(key)
    made = [None] * len(owner.data.openclare_loops.items)
    for index, here in enumerate(placed):
        stations, normals, at, closed, _ = here
        reach = float(at.max())
        low, high = stations.min(axis=0) - reach, stations.max(axis=0) + reach
        # What lies beyond the box of the stations, grown by the largest
        # size, is farther than any size from them, and crowds none: the
        # others are only their points within it.
        others, near = [], []
        for other, there in enumerate(placed):
            if other != index:
                inside = ((there[0] >= low) & (there[0] <= high)).all(axis=1)
                others.append((there[0][inside], there[4][inside]))
                if inside.any():
                    near.append((keys[other], inside.tobytes()))
        middles, directions = field.borders
        inside = ((middles >= low) & (middles <= high)).all(axis=1)
        if inside.any():
            others.append((middles[inside], directions[inside]))
        key = (keys[index], tuple(near), inside.tobytes())
        row = QUADS["rows_kept"].get(key)
        if row is None:
            row = loop_quads.row(stations, normals, at, closed, others)
            row["left"] = laid(row["left"])[0]
            row["right"] = laid(row["right"])[0]
        rows_kept[key] = row
        row = dict(row, mirrors=[])
        if made[of[index]] is None:
            made[of[index]] = row
        else:
            made[of[index]]["mirrors"].append(row)
    QUADS["placed_kept"], QUADS["rows_kept"] = placed_kept, rows_kept
    return made


@errors.guarded
def refresh():
    """The timer: the quads along the loops of the object shown worked out
    again if what they were made from changed, and the views redrawn."""
    QUADS["pending"] = False
    owner = owner_shown(bpy.context)
    if owner is None:
        return None
    key = quads_key(owner)
    if key != QUADS["key"]:
        try:
            QUADS["made"] = quads_along(bpy.context, owner)
        except Exception as error:  # noqa: BLE001 - said once, and not tried again until the loops change
            print(f"openclare: the quads along the loops could not be laid: {type(error).__name__}: {error}")
            QUADS["made"] = None
        QUADS["key"], QUADS["owner"] = key, owner.name
        redraw_views()
    return None


def quads_shown(owner):
    """The quads along the loops of `owner` as they were last worked out,
    and the timer asked to work them out again if they no longer hold.
    Until it has, those of before are shown, so that the quads do not blink
    while a brush moves the loops; None if they were of another object."""
    if QUADS["key"] == quads_key(owner):
        return QUADS["made"]
    if not QUADS["pending"]:
        QUADS["pending"] = True
        bpy.app.timers.register(refresh, first_interval=0.0)
    return QUADS["made"] if QUADS["owner"] == owner.name else None


def owner_shown(context):
    """The object whose loops are drawn: the active one, or the object the
    active result was made from."""
    active = context.active_object
    if active is None:
        return None
    source = getattr(active, "openclare_source", None)
    owner = source if source is not None else active
    if owner.type != "MESH" or not owner.data.openclare_loops.items:
        return None
    return owner


def lifted_towards(points, matrix, eye, backwards, perspective, lift):
    """`points` (of the object, n by 3) in the world by `matrix`, each brought
    `lift` towards the eye at `eye` (along `backwards` in an orthographic
    view), so that the surface does not hide them: an array of n by 3, all
    at once, the points of a loop being many."""
    import numpy

    matrix = numpy.array(matrix)
    points = numpy.asarray(points, numpy.float64).reshape(-1, 3) @ matrix[:3, :3].T + matrix[:3, 3]
    if not perspective:
        return points + lift * numpy.array(backwards)
    towards = numpy.array(eye) - points
    size = numpy.linalg.norm(towards, axis=1)[:, None]
    # As Vector.normalized: a point at the eye is not moved.
    towards = numpy.divide(towards, size, out=numpy.zeros_like(towards), where=size > 0.0)
    return points + lift * towards


@errors.guarded
def draw_loops():
    """Draws the loops of the object shown, in the 3D view, on it and on the
    active result made from it when that is elsewhere, a little towards the
    viewer so that the surface does not hide them; the quads along them
    while the source is the active object only."""
    import gpu
    import numpy
    from gpu_extras.batch import batch_for_shader
    from mathutils import Vector

    from . import mirror

    context = bpy.context
    owner = owner_shown(context)
    if owner is None:
        # No loop yet: the cut of the mirror alone, while the Loops tool is.
        mirror.draw_cut_alone(context)
        return
    if not owner.data.openclare_loops.show:
        return
    axis = mirror.axis_of(owner)
    view = context.region_data
    if view is None:
        return
    places = [owner.matrix_world] if owner.visible_get() else []
    active = context.active_object
    if active is not owner and active.visible_get() and active.matrix_world not in places:
        places.append(active.matrix_world)
    if not places:
        return
    eye = view.view_matrix.inverted().translation
    backwards = view.view_rotation @ Vector((0.0, 0.0, 1.0))
    lift = 0.002 * max(owner.dimensions)

    shader = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
    shader.uniform_float("viewportSize", (context.region.width, context.region.height))
    shader.uniform_float("lineWidth", LINE_WIDTH)
    gpu.state.depth_test_set("LESS_EQUAL")
    gpu.state.blend_set("ALPHA")
    from . import keyboard

    project = owner.data.openclare_loops
    whole = {k for k, points in keyboard.chosen(owner).items() if len(points) == len(project.items[k].controls)}
    for k, loop in enumerate(project.items):
        if len(loop.points) < 2 or not visible(loop):
            continue
        if k in whole:
            # Chosen whole: a wide band of the colour of the selection under
            # the line, lighter for the active loop.
            shader.uniform_float("lineWidth", SELECTED_WIDTH)
            shader.uniform_float("color", ACTIVE if k == project.active else SELECTED)
            for (line, _, closed, _), matrix in itertools.product(lines_of(loop, axis), places):
                if closed:
                    line = numpy.concatenate([line, line[:1]])
                lifted = lifted_towards(line, matrix, eye, backwards, view.is_perspective, lift)
                batch_for_shader(shader, "LINE_STRIP", {"pos": lifted.tolist()}).draw(shader)
            shader.uniform_float("lineWidth", LINE_WIDTH)
        shader.uniform_float("color", curve_colour(*marks_of(loop)) if loop.use else UNUSED)
        for (line, _, closed, _), matrix in itertools.product(lines_of(loop, axis), places):
            if closed:
                line = numpy.concatenate([line, line[:1]])
            lifted = lifted_towards(line, matrix, eye, backwards, view.is_perspective, lift)
            batch_for_shader(shader, "LINE_STRIP", {"pos": lifted.tolist()}).draw(shader)
    if owner.visible_get():
        mirror.draw_cut(owner, [owner.matrix_world], eye, backwards, view.is_perspective, lift, shader)
    rows = quads_shown(owner)
    if rows and active is owner:
        # The quads along the loops while the source is worked on only: a
        # result lies over it, its quads may be of another size, and on it
        # the loops are lines alone.
        draw_rows(rows, owner, places, eye, backwards, view.is_perspective, lift, shader)
    gpu.state.blend_set("NONE")
    gpu.state.depth_test_set("NONE")


def each_row(owner, rows):
    """The rows of quads drawn, with the loop of each: along the loops
    shown, and their mirrors."""
    for loop, row in zip(owner.data.openclare_loops.items, rows):
        if row is not None and visible(loop):
            for one in [row] + row["mirrors"]:
                yield loop, one


def draw_rows(rows, owner, places, eye, backwards, perspective, lift, shader):
    """The rows of quads along the loops: their edges in the colour of the
    loop, the quads that cannot be laid filled in red, a red dot at each
    open end."""
    import gpu
    from gpu_extras.batch import batch_for_shader

    flat = gpu.shader.from_builtin("UNIFORM_COLOR")
    dots = gpu.shader.from_builtin("POINT_UNIFORM_COLOR")
    shader.uniform_float("lineWidth", ROW_WIDTH)
    for loop, row in each_row(owner, rows):
        for matrix in places:

            def seen(points):
                return lifted_towards(points, matrix, eye, backwards, perspective, lift).tolist()

            stations, left, right = seen(row["stations"]), seen(row["left"]), seen(row["right"])
            count = len(stations)
            following = [(k + 1) % count for k in range(len(row["red_left"]))]
            lines = []
            for k in range(count):
                lines += [left[k], stations[k], stations[k], right[k]]
            for k, n in enumerate(following):
                lines += [left[k], left[n], right[k], right[n]]
            colour = curve_colour(*marks_of(loop))
            shader.uniform_float("color", (colour[0], colour[1], colour[2], 0.7))
            batch_for_shader(shader, "LINES", {"pos": lines}).draw(shader)
            red, edges = [], []
            for side, flags in ((left, row["red_left"]), (right, row["red_right"])):
                for k, n in enumerate(following):
                    if flags[k]:
                        red += [stations[k], stations[n], side[n], stations[k], side[n], side[k]]
                        edges += [stations[k], side[k], side[k], side[n], side[n], stations[n]]
            if red:
                flat.uniform_float("color", RED_FILL)
                batch_for_shader(flat, "TRIS", {"pos": red}).draw(flat)
                shader.uniform_float("color", RED)
                batch_for_shader(shader, "LINES", {"pos": edges}).draw(shader)
            if row["ends"]:
                gpu.state.point_size_set(END_SIZE)
                dots.uniform_float("color", RED)
                batch_for_shader(dots, "POINTS", {"pos": seen(row["ends"])}).draw(dots)
                gpu.state.point_size_set(1.0)
    shader.uniform_float("lineWidth", LINE_WIDTH)


def chosen(mesh):
    """The loop chosen in the list of the loops of `mesh`; None if none is."""
    project = mesh.openclare_loops
    return project.items[project.active] if 0 <= project.active < len(project.items) else None


def red(row):
    """Whether quads along a loop, or along one of its mirrors, cannot be
    laid."""
    return row is not None and any(
        one["red_left"].any() or one["red_right"].any() for one in [row] + row["mirrors"])


def row_text(row):
    """What the panel says of the quads along one loop."""
    if row is None:
        return ""
    said = f"{row['edges']} round" if row["closed"] else f"{row['edges']} along"
    red = int(row["red_left"].sum() + row["red_right"].sum())
    if red:
        said += f", {red} red"
    if row["ends"]:
        said += ", 2 ends"
    return said


def old_curves(owner):
    """The curve objects an openclare of before the loops drew on `owner`:
    its children that are curves and carry their marks (`openclare_curve`,
    kept by the file as it was, whose properties are no longer registered)."""
    return [drawn for drawn in owner.children if drawn.type == "CURVE" and "openclare_curve" in drawn]


def old_curves_of(owner):
    """The lines of the curves of `old_curves`, in the space of `owner`, and
    the marks of each: for each stretch of each curve, its points and
    whether it closes on itself; alongside, its marks (sharp, seam).
    Curves are taken as they are seen, modifiers applied: a Shrinkwrap is
    what kept a curve on a model."""
    import numpy

    depsgraph = bpy.context.evaluated_depsgraph_get()
    into_owner = owner.matrix_world.inverted()
    curves, marks = [], []
    for drawn in old_curves(owner):
        told = drawn["openclare_curve"]
        marked = (bool(told.get("sharp", False)), bool(told.get("seam", False)))
        evaluated = drawn.evaluated_get(depsgraph)
        mesh = evaluated.to_mesh()
        if mesh is None:
            continue
        matrix = into_owner @ evaluated.matrix_world
        points = [matrix @ vertex.co for vertex in mesh.vertices]
        # A curve comes out as chains of edges, one per stretch.
        joined = [[] for _ in points]
        for edge in mesh.edges:
            a, b = edge.vertices
            joined[a].append(b)
            joined[b].append(a)
        evaluated.to_mesh_clear()
        taken = [False] * len(points)
        ends = [v for v in range(len(points)) if len(joined[v]) == 1]
        for start in ends + list(range(len(points))):
            if taken[start] or not joined[start]:
                continue
            chain, previous, current = [start], None, start
            taken[start] = True
            while True:
                onward = [v for v in joined[current] if v != previous and not taken[v]]
                if not onward:
                    break
                previous, current = current, onward[0]
                taken[current] = True
                chain.append(current)
            closed = len(chain) > 2 and chain[0] in joined[chain[-1]]
            curves.append((numpy.array([tuple(points[v]) for v in chain], numpy.float32), closed))
            marks.append(marked)
    return curves, marks


class OPENCLARE_OT_curves_to_loops(bpy.types.Operator):
    """Make the curve objects an openclare of before the loops drew on this object loops of it, one per
    stretch, their marks kept, and take the curve objects away"""

    bl_idname = "object.openclare_curves_to_loops"
    bl_label = "Convert Curves to Loops"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        from .objects import object_to_remesh

        owner = object_to_remesh(context)
        return owner is not None and owner.type == "MESH" and bool(old_curves(owner))

    def execute(self, context):
        from .objects import object_to_remesh

        owner = object_to_remesh(context)
        curves, marks = old_curves_of(owner)
        for (points, closed), marked in zip(curves, marks):
            add(owner.data, points, closed, marked)
        drawn = old_curves(owner)
        for curve in drawn:
            bpy.data.objects.remove(curve)
        self.report({"INFO"}, f"openclare: {len(curves)} loops made of {len(drawn)} curves")
        return {"FINISHED"}


class OPENCLARE_OT_loops_clear(bpy.types.Operator):
    """Forget the loops of this object"""

    bl_idname = "object.openclare_loops_clear"
    bl_label = "Clear"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return owner_shown(context) is not None

    def execute(self, context):
        owner_shown(context).data.openclare_loops.items.clear()
        redraw_views()
        return {"FINISHED"}


def names_of(mesh, axis=None):
    """The names of the loops of `mesh` that `loops_of` gives, in order:
    a mirror is named after its loop and the axes it flips."""
    return [
        loop.name + (f" (with its mirror {''.join('XYZ'[k] for k in flip)})" if joined
                     else f" (mirror {''.join('XYZ'[k] for k in flip)})" if flip else "")
        for loop in mesh.openclare_loops.items
        if sent(loop)
        for _, flip, _, joined in lines_of(loop, axis)
    ]


def summary(loops):
    """What the panel says of the loops of a project."""
    items = loops.items
    closed = sum(loop.closed for loop in items)
    said = f"{len(items)} loops: {closed} closed, {len(items) - closed} open"
    left_out, hidden = sum(not loop.use for loop in items), sum(loop.hide for loop in items)
    if left_out:
        said += f", {left_out} left out"
    if hidden:
        said += f", {hidden} hidden"
    return said


CLASSES = (
    OpenclareLoopPoint,
    OpenclareLoopControl,
    OpenclareLoop,
    OpenclareLoops,
    OPENCLARE_OT_curves_to_loops,
    OPENCLARE_OT_loops_clear,
)

handles = []


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Mesh.openclare_loops = bpy.props.PointerProperty(type=OpenclareLoops)
    handles.append(bpy.types.SpaceView3D.draw_handler_add(draw_loops, (), "WINDOW", "POST_VIEW"))


def unregister():
    for handle in handles:
        bpy.types.SpaceView3D.draw_handler_remove(handle, "WINDOW")
    handles.clear()
    if bpy.app.timers.is_registered(refresh):
        bpy.app.timers.unregister(refresh)
    QUADS.update(key=None, made=None, pending=False, field_key=None, field=None, kept_for=None, placed_kept={}, rows_kept={})
    del bpy.types.Mesh.openclare_loops
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
