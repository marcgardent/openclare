"""The loops of a retopo project (docs/CURVE_EDITING.md): lines on the surface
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
side, of the size the project asks for, `h(p)` (`SizeField`): the sizes the
shape calls for as the engine reads it, one size for the whole surface until
they are ready. The quads are worked out away from the
draw, by a timer, and kept while the loops, the shape and the sizes stay
the same.
"""

import itertools
import math

import bpy
import numpy

from ..base import bezier, generations, mesh_surface, old_properties
from ..base.objects import object_to_remesh
from . import attributes, hooks, pin_cycles

# How many times the loops of each mesh were written (`set_points`), by the
# address of the mesh: a tool still writing them is not interrupted.
WRITES = {}


def redraw_views(_settings=None, _context=None):
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas if window.screen else ():
            if area.type == "VIEW_3D":
                area.tag_redraw()


def written(owner, _context=None):
    """The update of a property of the loops set as an attribute (the
    panel, an operator): Blender tags the geometry of the mesh for it, which
    is told as no change of shape (`generations.loops_written`); the views
    redrawn. The tools write them with nothing tagged (`put`)."""
    generations.loops_written(owner.id_data)
    redraw_views()


class OpenclareLoopPoint(bpy.types.PropertyGroup):
    """A point of a curve, in the space of the object."""

    co: bpy.props.FloatVectorProperty(options=set(), name="Position", size=3, subtype="XYZ")
    # Where it lies on the mesh as seen (`anchor`): the three vertices of its
    # triangle, and its weights on the second and third.
    anchor_vertices: bpy.props.IntVectorProperty(options={"HIDDEN"}, size=3)
    anchor_weights: bpy.props.FloatVectorProperty(options={"HIDDEN"}, size=2)
    # The number of its face (`anchor.FACE`), which it goes with if the face
    # is deleted; 0 for none known.
    anchor_face: bpy.props.IntProperty(options={"HIDDEN"})


class OpenclareLoopControl(bpy.types.PropertyGroup):
    """A control point of a curve, in the space of the object (`bezier`)."""

    co: bpy.props.FloatVectorProperty(options=set(), name="Position", size=3, subtype="XYZ")
    left: bpy.props.FloatVectorProperty(options=set(), name="Left Handle", size=3, subtype="XYZ")
    right: bpy.props.FloatVectorProperty(options=set(), name="Right Handle", size=3, subtype="XYZ")
    corner: bpy.props.BoolProperty(options=set(), name="Corner", description="The curve turns sharply there")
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
    # by (`pins`, docs/MESH_OVERLAY.md); 0 for none yet.
    id: bpy.props.IntProperty(options={"HIDDEN"})
    # Its pin (`pins`): none (0), or pinned (2): one place with the control
    # point `pin_target`, the points pinned together naming each other round
    # a cycle.
    pin_kind: bpy.props.IntProperty(options={"HIDDEN"})
    pin_target: bpy.props.IntProperty(options={"HIDDEN"})
    # Held on the cut of the mirror (`mirror`, docs/MESH_OVERLAY.md MIR-10): 0 none; 1, 2,
    # 3 the plane across X, Y, Z.
    mirror_axis: bpy.props.IntProperty(options={"HIDDEN"})


class OpenclareLoop(bpy.types.PropertyGroup):
    """A curve of the project: a line the quad mesh is to have edges along."""

    points: bpy.props.CollectionProperty(type=OpenclareLoopPoint, options=set())
    # The Bezier curve the points are the line of; none for a loop that was
    # drawn before, or whose points a brush moved: it is fitted when needed.
    controls: bpy.props.CollectionProperty(type=OpenclareLoopControl, options=set())
    closed: bpy.props.BoolProperty(
        options=set(), name="Closed", description="The last point joins the first", update=written
    )
    # The attributes declared (`attributes`) are put here as the class is
    # registered (`register`).
    mirror: bpy.props.BoolVectorProperty(
        options=set(),
        name="Mirror",
        description=(
            "Mirror the curve across these planes of the object, through its origin, as the Mirror modifier does: "
            "the remesh follows the copies too. Not across a plane the curve crosses, which it is its own mirror on"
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
        description="Hide this curve in the viewport: the tools no longer take it, and the remesh still follows it",
        default=False,
        update=written,
    )


def name_changed(overlay, _context=None):
    """The update of the name of an overlay: told to who follows it by name
    (`hooks.overlay_renamed`)."""
    old, new = overlay.known_name, overlay.name
    put(overlay, "known_name", new)
    if old and old != new:
        hooks.overlay_renamed(overlay.id_data, old, new)


class MeshOverlay(bpy.types.PropertyGroup):
    """A mesh overlay: curves drawn on the surface of a mesh, kept as data of
    the mesh. A mesh has several (`MeshOverlays`); the tools draw in the
    active one."""

    name: bpy.props.StringProperty(
        name="Name",
        description="The name of the overlay: what follows it, the remesh of an object, follows it by this name",
        update=name_changed,
    )
    # The name as it was last told (`name_changed`).
    known_name: bpy.props.StringProperty(options={"HIDDEN"})
    items: bpy.props.CollectionProperty(type=OpenclareLoop, options=set())
    active: bpy.props.IntProperty(
        options={"HIDDEN"},
        name="Curve Edited",
        description="The curve edited last, or chosen in the list: its handles are shown",
        default=-1,
        update=written,
    )
    control: bpy.props.IntProperty(
        options={"HIDDEN"},
        name="Control Point",
        description="The control point of the curve edited last that was pressed last: the type of its handles is set "
        "with V",
        default=-1,
        update=written,
    )
    # The id the next control point is given (`OpenclareLoopControl.id`).
    next_id: bpy.props.IntProperty(options={"HIDDEN"}, default=1)
    show: bpy.props.BoolProperty(
        options=set(),
        name="Show",
        description="Draw the curves of this overlay on the object and on its results, in the colour of their marks",
        default=True,
        update=written,
    )
    mirror: bpy.props.EnumProperty(
        options=set(),
        name="Mirror",
        description="The plane through the origin of the object the curves of this overlay are mirrored across: its "
        "cut is drawn on the mesh, no curve crosses it",
        items=[("NONE", "None", "No mirror"), ("X", "X", "Across X"), ("Y", "Y", "Across Y"), ("Z", "Z", "Across Z")],
        default="NONE",
        update=written,
    )
    mirror_follow: bpy.props.BoolProperty(
        options=set(),
        name="Follow Symmetry",
        description="With no mirror set, mirror the curves as the remesh's Symmetry or the object's Mirror modifier "
        "does",
        default=True,
        update=written,
    )
    mirror_side: bpy.props.EnumProperty(
        options=set(),
        name="Side Drawn On",
        description="The side of the mirror the curves are drawn on; the other side holds their images",
        items=[
            ("AUTO", "Auto", "The side holding most of the curves, else most of the mesh as modelled, else +"),
            ("POSITIVE", "+", "The + side of the axis"),
            ("NEGATIVE", "-", "The - side of the axis"),
        ],
        default="AUTO",
        update=written,
    )


def overlay_chosen(overlays, _context=None):
    """The update of the active overlay: the views redrawn."""
    written(overlays)


class MeshOverlays(bpy.types.PropertyGroup):
    """The overlays of a mesh, and the active one."""

    items: bpy.props.CollectionProperty(type=MeshOverlay, options=set())
    active: bpy.props.IntProperty(
        options={"HIDDEN"},
        name="Active Overlay",
        description="The overlay the tools draw in",
        default=0,
        update=overlay_chosen,
    )


class NoOverlay:
    """What `layer` gives for a mesh with no overlay yet: an overlay with no
    curve, read only. A tool that writes asks `layer_to_write` instead."""

    __slots__ = ()
    items = ()
    active = -1
    control = -1
    next_id = 1
    show = True
    mirror = "NONE"
    mirror_follow = True
    mirror_side = "AUTO"
    name = ""

    def __setattr__(self, name, value):
        raise TypeError(f"no overlay to write {name} in: ask layer_to_write")

    def __setitem__(self, name, value):
        raise TypeError(f"no overlay to write {name} in: ask layer_to_write")


NO_OVERLAY = NoOverlay()
# The name of the overlay a mesh is given when it has none, and of the one
# the curves of a file of before the overlays go to (`migrate`).
FIRST = "Overlay"


# The overlay worked in for a while in place of the active one, by its index,
# for each mesh by its address (`working_in`).
WORKED = {}


class working_in:
    """The overlay `index` of `mesh` taken for the active one by all that asks
    `layer`, for the time of a `with`: how the curves of an overlay that is
    not active follow the mesh (docs/MESH_OVERLAY.md SUI-06). The choice of
    the artist, `MeshOverlays.active`, is not touched."""

    def __init__(self, mesh, index):
        self.key, self.index = mesh.as_pointer(), index

    def __enter__(self):
        self.was = WORKED.get(self.key)
        WORKED[self.key] = self.index

    def __exit__(self, *_):
        if self.was is None:
            del WORKED[self.key]
        else:
            WORKED[self.key] = self.was


def layer_index(mesh):
    """The index of the active overlay of `mesh`, or of the one worked in
    (`working_in`)."""
    return WORKED.get(mesh.as_pointer(), mesh.mesh_overlays.active) if WORKED else mesh.mesh_overlays.active


def layer(mesh):
    """The active overlay of `mesh`, the one the tools draw in, or the one
    worked in (`working_in`); `NO_OVERLAY` if it has none."""
    overlays = mesh.mesh_overlays
    index = layer_index(mesh)
    return overlays.items[index] if 0 <= index < len(overlays.items) else NO_OVERLAY


def overlay_of(curve):
    """The overlay `curve` is a curve of."""
    # Looked for by hand first: Blender finds the path of a property by going
    # over those of the mesh, its vertices and faces with them, half a second
    # for 100,000 faces in Edit Mode.
    for one in getattr(curve.id_data, "mesh_overlays", NO_OVERLAY).items:
        if any(other == curve for other in one.items):
            return one
    path = curve.path_from_id()
    return curve.id_data.path_resolve(path[: path.rindex(".items[")])


# Called with the mesh when an overlay of it is made: what was kept in memory
# for one of the same index and name is not its own (`selection.forget`).
NEW_OVERLAY = []


def add_layer(mesh, name=FIRST):
    """A new overlay of `mesh`, named after `name`, made the active one."""
    overlays = mesh.mesh_overlays
    taken = {one.name for one in overlays.items}
    unique, number = name, 1
    while unique in taken:
        unique, number = f"{name}.{number:03d}", number + 1
    made = overlays.items.add()
    made.name = unique
    # As the tools write: a new overlay is no change of the mesh.
    put(overlays, "active", len(overlays.items) - 1)
    for forget in NEW_OVERLAY:
        forget(mesh)
    hooks.overlay_added(mesh, made)
    return made


def layer_to_write(mesh):
    """The active overlay of `mesh`, made if it has none."""
    found = layer(mesh)
    return add_layer(mesh) if found is NO_OVERLAY else found


def hidden_said(mesh):
    """Why nothing is drawn nor taken in the active overlay of `mesh`, when it
    is hidden (docs/MESH_OVERLAY.md CAL-06, CAL-11); None when it is shown."""
    overlay = layer(mesh)
    return None if overlay.show else f"The overlay {overlay.name} is hidden: show it with its eye to work in it"


def shown_layers(mesh):
    """The overlays of `mesh` whose curves are drawn."""
    return [one for one in mesh.mesh_overlays.items if one.show]


def take_back_old():
    """The curves of the files of before saved by Blender 5 or later put where
    `migrate` and `old_curves` read them (`base.old_properties`). A mesh that
    has overlays is left as it is: its curves of before are in them already,
    or were drawn again."""
    old_properties.take_back(bpy.types.Mesh, "openclare_loops",
                             [mesh for mesh in bpy.data.meshes if not mesh.mesh_overlays.items])
    old_properties.take_back(bpy.types.Object, "openclare_curve",
                             [drawn for drawn in bpy.data.objects if drawn.type == "CURVE"])


def migrate(mesh):
    """The curves of a file of before the overlays (`Mesh.openclare_loops`,
    read as the ID property the file kept) moved to an overlay of their own,
    named `FIRST`. Returns it; None if `mesh` had none."""
    old = mesh.get("openclare_loops")
    if old is None or mesh.library is not None or not hasattr(old, "to_dict"):
        return None
    kept = old.to_dict()
    curves, made = kept.pop("items", []), None
    if not isinstance(curves, list) or not all(isinstance(curve, dict) for curve in curves):
        # Not curves an openclare wrote: left where they are.
        return None
    if curves:
        made = add_layer(mesh)
        made["items"] = curves
        for key, value in kept.items():
            # Its own name is the one it was just given.
            if key not in {"name", "known_name"}:
                made[key] = value
    del mesh["openclare_loops"]
    return made


def marks_of(loop):
    """The marks of `loop` (`attributes`), in their order of declaration."""
    return attributes.marks_of(loop)


def points_of(loop):
    """The points of `loop`, a numpy array of three 32-bit floats each: as it
    has them, for a curve that is not kept by an overlay."""
    if isinstance(loop.points, numpy.ndarray):
        return loop.points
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
    names = list(columns)
    arrays = [numpy.ascontiguousarray(columns[name]) for name in names]
    # A column of one number a point (its face) given as numbers, not rows.
    arrays = [array.tolist() if array.ndim == 1 else array for array in arrays]
    loop["points"] = [dict(zip(names, rows)) for rows in zip(*arrays)] if names else []


def add(mesh, points, closed, marks, name=None):
    """A new loop of `mesh` through `points` (in the space of the object),
    with the `marks` (`attributes.marks_of`). Returns it."""
    curves = layer_to_write(mesh).items
    loop = curves.add()
    loop.name = name or f"Curve {len(curves)}"
    for attribute, on in zip(attributes.marks(), marks):
        put(loop, attribute.name, bool(on))
    set_points(loop, points, closed)
    return loop


def set_points(loop, points, closed):
    """`loop` made to go through `points` (in the space of the object)."""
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
    project = overlay_of(loop)
    give_ids(project, (loop,))
    left = {before[was][1][0] for was in kept if was is not None and was < len(before)}
    gone = {one: (kind, target) for _, (one, kind, target, *_) in before if one > 0 and one not in left}
    if gone:
        # The pins on the points taken away mended (`pins`).
        pin_cycles.mend(project, [one for _, (one, *_) in before], gone)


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
    surface = mesh_surface.surface_of(mesh_surface.surface_tree(context, owner))
    step = 2.0 * tolerance
    lay = mesh_surface.laying(context, owner, step)
    curve, gap = bezier.fit_on([tuple(map(float, point)) for point in points], closed, surface, tolerance, lay)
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


def handed_on():
    """What a loop cut in pieces hands on to them: its mirror, its eye and
    its attributes (`attributes`)."""
    return ("mirror", "hide", *attributes.names())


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
    when both ends are on the plane (docs/MESH_OVERLAY.md MIR-11)."""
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


def owner_shown(context):
    """The object whose loops are drawn: the active one, or the object the
    active result was made from."""
    active = context.active_object
    if active is None:
        return None
    source = hooks.source_of(active)
    owner = source if source is not None else active
    if owner.type != "MESH" or not any(one.items for one in owner.data.mesh_overlays.items):
        return None
    return owner


def chosen(mesh):
    """The loop chosen in the list of the loops of `mesh`; None if none is."""
    project = layer(mesh)
    return project.items[project.active] if 0 <= project.active < len(project.items) else None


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
    depsgraph = bpy.context.evaluated_depsgraph_get()
    into_owner = owner.matrix_world.inverted()
    curves, marks = [], []
    for drawn in old_curves(owner):
        told = drawn["openclare_curve"]
        marked = attributes.marks_of(told)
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
    """Make the curve objects an older openclare drew on this object curves of its active Mesh Overlay, one per
    stretch, their marks kept, and take the curve objects away"""

    bl_idname = "object.openclare_curves_to_loops"
    bl_label = "Convert Old Curves"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        owner = object_to_remesh(context)
        return owner is not None and owner.type == "MESH" and bool(old_curves(owner))

    def execute(self, context):
        owner = object_to_remesh(context)
        curves, marks = old_curves_of(owner)
        for (points, closed), marked in zip(curves, marks):
            add(owner.data, points, closed, marked)
        drawn = old_curves(owner)
        for curve in drawn:
            bpy.data.objects.remove(curve)
        self.report({"INFO"}, f"openclare: {len(curves)} curves made of {len(drawn)} curve objects")
        return {"FINISHED"}


class OPENCLARE_OT_loops_clear(bpy.types.Operator):
    """Forget the curves of this object"""

    bl_idname = "object.openclare_loops_clear"
    bl_label = "Clear"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return owner_shown(context) is not None

    def execute(self, context):
        layer(owner_shown(context).data).items.clear()
        redraw_views()
        return {"FINISHED"}


class OPENCLARE_OT_mesh_overlay_add(bpy.types.Operator):
    """Add an overlay to this mesh, and draw in it"""

    bl_idname = "object.mesh_overlay_add"
    bl_label = "Add Overlay"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        owner = object_to_remesh(context)
        return owner is not None and owner.type == "MESH" and owner.data.library is None

    def execute(self, context):
        add_layer(object_to_remesh(context).data)
        redraw_views()
        return {"FINISHED"}


class OPENCLARE_OT_mesh_overlay_remove(bpy.types.Operator):
    """Remove the active overlay of this mesh, and its curves"""

    bl_idname = "object.mesh_overlay_remove"
    bl_label = "Remove Overlay"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        owner = object_to_remesh(context)
        return owner is not None and owner.type == "MESH" and layer(owner.data) is not NO_OVERLAY

    def execute(self, context):
        overlays = object_to_remesh(context).data.mesh_overlays
        overlays.items.remove(overlays.active)
        overlays.active = min(overlays.active, len(overlays.items) - 1)
        redraw_views()
        return {"FINISHED"}


def summary(loops):
    """What the panel says of the loops of a project."""
    items = loops.items
    closed = sum(loop.closed for loop in items)
    said = f"{len(items)} curves: {closed} closed, {len(items) - closed} open"
    left_out, hidden = sum(not attributes.in_use(loop) for loop in items), sum(loop.hide for loop in items)
    if left_out:
        said += f", {left_out} {', '.join(one.off_said for one in attributes.listed())}"
    if hidden:
        said += f", {hidden} hidden"
    return said


CLASSES = (
    OpenclareLoopPoint,
    OpenclareLoopControl,
    OpenclareLoop,
    MeshOverlay,
    MeshOverlays,
    OPENCLARE_OT_curves_to_loops,
    OPENCLARE_OT_loops_clear,
    OPENCLARE_OT_mesh_overlay_add,
    OPENCLARE_OT_mesh_overlay_remove,
)


def register():
    # The attributes declared by then (`attributes.declare`), each a
    # property of the loops.
    attributes.annotate(OpenclareLoop, update=written)
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Mesh.mesh_overlays = bpy.props.PointerProperty(type=MeshOverlays)


def unregister():
    del bpy.types.Mesh.mesh_overlays
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
