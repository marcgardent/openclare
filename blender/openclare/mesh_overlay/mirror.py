"""The mirror of the loops (docs/MESH_OVERLAY.md, MIR-01 to MIR-25).

The mirror is the plane through the origin of the object across one of its
axes, a setting of each overlay (`MeshOverlay.mirror`); set to none, it
follows the remesh's Symmetry or a Mirror modifier of the object
(`followed_axis`), unless it was turned off (`MeshOverlay.mirror_follow`).
With it on, its cut, the line where the plane cuts the mesh, is drawn on
the mesh, and each loop's image across the plane is drawn (`loops.mirrors`).

The curves are drawn on one side of the plane, the side drawn on
(`drawn_side`): set (`MeshOverlay.mirror_side`), or by itself the side
holding most of the curves, else most of the mesh as modelled (the half a
Mirror modifier mirrors), else +. That side is tinted in the colour of the
axis while the tool is (`draw_tint`); the other side holds only the images
of the curves, and no gesture starts there (`on_image`).

No loop crosses the cut. A loop stays on its side: the side most of it lies
on (a loop made before the side was set may lie on the other one), or for
a loop being made, the side drawn on. The one function that
writes a loop's curve (`edit_session.Session.take`) clips it here (`clipped`): a
control point taken beyond the cut lands on it, at its nearest place, and is
held there, a mirror pin (`OpenclareLoopControl.mirror_axis`); a point held
there slides along the cut; an end held there leaves the plane square to
it, so that the loop and its image meet without a kink. A stroke is cut at
the cut before it is made a loop (`clipped_stroke`), its parts beyond
dropped.

A pin holding a point on the cut is held there as a whole (`pins`), and the
points held there are put back on it after the mesh changed (`strays`, from
`edit_session.impose`). Turned off, the mirror pins are kept, not imposed.
"""

import math
from dataclasses import dataclass

import bpy
import gpu
import numpy
from gpu_extras.batch import batch_for_shader

from ..base import bezier, mesh_surface, pixels, viewport
from . import hooks, loops, tool_state

# The colours of the cut, by axis: those of Blender's axes.
COLOURS = ((1.0, 0.2, 0.32, 0.9), (0.55, 0.86, 0.0, 0.9), (0.16, 0.56, 1.0, 0.9))
# A point nearer the plane than this share of the step is on it.
HAIR = 1e-3
# A line that goes beyond the plane by less than this share of the step does
# not cross it.
CROSSES = 0.25
# The word of the connection with the cut, lit before a release.
WORD = "Mirror"
# How opaque the tint of the side drawn on is.
TINT_ALPHA = 0.14
# How far the tint is drawn towards the eye, so that the surface it lies on
# does not hide it (as `viewport.draw_stroke` draws a stroke).
TINT_OFFSET = 2.0


def followed_axis(owner):
    """The axis a mirror set to none follows: the remesh's Symmetry
    (`hooks.mirror_followed`), else the first Mirror modifier of `owner`
    shown in the viewport that mirrors across its own origin, by its first
    axis; None for none."""
    axis = hooks.mirror_followed(owner)
    if axis is not None:
        return axis
    for modifier in getattr(owner, "modifiers", ()):
        if modifier.type == "MIRROR" and modifier.show_viewport and modifier.mirror_object is None:
            for k in range(3):
                if modifier.use_axis[k]:
                    return k
    return None


def axis_of(owner, overlay=None):
    """The axis of the mirror of the active overlay of `owner` (or of
    `overlay`): 0, 1 or 2, or None when it is off. Set to none, the axis it
    follows (`followed_axis`), unless it was turned off."""
    overlay = overlay if overlay is not None else loops.layer(owner.data)
    mirror = overlay.mirror
    if mirror in ("X", "Y", "Z"):
        return "XYZ".index(mirror)
    return followed_axis(owner) if overlay.mirror_follow else None


# The side of the mesh as modelled, by the name of its object and its number
# of vertices: read once, not at each frame.
MODELLED = {}


def modelled_side(owner, axis, hair):
    """The side of the plane most of the mesh of `owner` lies on as modelled,
    before its modifiers: 1, -1, or 0 when it is even."""
    mesh = owner.data
    key = (owner.name, mesh.name, len(mesh.vertices), axis)
    if key not in MODELLED:
        positions = numpy.empty(3 * len(mesh.vertices), numpy.float64)
        mesh.vertices.foreach_get("co", positions)
        along = positions.reshape(-1, 3)[:, axis]
        ahead, behind = int((along > hair).sum()), int((along < -hair).sum())
        # Even within a tenth: a symmetric mesh, which says nothing.
        MODELLED.clear()
        MODELLED[key] = 0 if abs(ahead - behind) <= 0.1 * max(ahead + behind, 1) else (1 if ahead > behind else -1)
    return MODELLED[key]


def drawn_side(owner, overlay=None):
    """The side of the plane of the mirror the curves of the active overlay
    of `owner` (or of `overlay`) are drawn on: 1 or -1; None when the mirror
    is off. Set (`MeshOverlay.mirror_side`), or by itself: the side holding
    most of the curves, else most of the mesh as modelled, else +."""
    overlay = overlay if overlay is not None else loops.layer(owner.data)
    axis = axis_of(owner, overlay)
    if axis is None:
        return None
    if overlay.mirror_side != "AUTO":
        return 1 if overlay.mirror_side == "POSITIVE" else -1
    hair = hair_of(owner)
    points = [tuple(control.co) for loop in overlay.items for control in loop.controls]
    return side_of(points, axis, hair) or modelled_side(owner, axis, hair) or 1


def side_name(owner, overlay=None):
    """The name of the side drawn on, "+X" or "-X"; None when the mirror is
    off."""
    side = drawn_side(owner, overlay)
    return None if side is None else ("+" if side > 0 else "-") + "XYZ"[axis_of(owner, overlay)]


def on_image(owner, point):
    """Whether `point` lies on the side of the mirror that holds only the
    images of the curves, beyond the cut: no gesture starts there."""
    side = drawn_side(owner)
    return side is not None and point[axis_of(owner)] * side < -hair_of(owner)


def refusal(owner):
    """What a gesture on the side of the images is told."""
    return f"Draw on the {side_name(owner)} side: the other side is its mirror image"


def hair_of(owner):
    return HAIR * mesh_surface.step_of(owner)


def is_held(control, axis):
    """Whether `control` is held on the cut of the mirror across `axis`."""
    return axis is not None and control.mirror_axis == axis + 1


def cut_lines(context, owner, axis):
    """The polylines where the plane of the mirror cuts the mesh of `owner`
    as it is seen: [(points, closed)], read once per shape."""
    surface = mesh_surface.cut_surface(context, owner)
    found = mesh_surface.SURFACE.setdefault("mirror", {})
    if found.get("surface") is not surface:
        found.clear()
        found["surface"] = surface
    if axis not in found:
        normal = numpy.zeros(3)
        normal[axis] = 1.0
        found[axis] = mesh_surface.cut_loops(surface, numpy.zeros(3), normal)
    return found[axis]


def segments(lines):
    """The segments of the cut, as two arrays of starts and ends."""
    starts, ends = [], []
    for points, closed in lines:
        if len(points) < 2:
            continue
        starts.append(points if closed else points[:-1])
        ends.append(numpy.roll(points, -1, axis=0) if closed else points[1:])
    if not starts:
        return None
    return numpy.concatenate(starts), numpy.concatenate(ends)


def onto_cut(context, owner, axis, point):
    """The place of the cut nearest `point` taken to the plane: a point of
    the surface on the plane. Without a cut (the mesh is all on one side),
    the point taken to the plane and laid on the surface."""
    level = numpy.array(point, numpy.float64)
    level[axis] = 0.0
    found = segments(cut_lines(context, owner, axis))
    if found is None:
        place = list(mesh_surface.surface_of(mesh_surface.surface_tree(context, owner))(tuple(level))[0])
    else:
        starts, ends = found
        way = ends - starts
        length = (way * way).sum(axis=1)
        t = numpy.clip(((level - starts) * way).sum(axis=1) / numpy.maximum(length, 1e-30), 0.0, 1.0)
        near = starts + t[:, None] * way
        place = list(near[int(numpy.linalg.norm(near - level, axis=1).argmin())])
    place[axis] = 0.0
    return tuple(float(x) for x in place)


def side_of(points, axis, hair):
    """The side of the plane `points` lie on, most of them by their distance
    to it: 1, -1, or 0 when all are on it."""
    total = sum(point[axis] for point in points if abs(point[axis]) > hair)
    return 0 if total == 0 else (1 if total > 0 else -1)


def across_from(owner, points, point):
    """Whether `point` lies across the cut from the loop of `points`, on the
    other side of the plane: a gesture from an end of that loop held on the
    cut to `point` makes a new loop there, rather than going on with that
    one, which would stop on the cut (MIR-08, MIR-09)."""
    axis = axis_of(owner)
    if axis is None or on_image(owner, point):
        return False
    hair = hair_of(owner)
    side = side_of(points, axis, hair)
    return side != 0 and point[axis] * side < -hair


def on_cut(owner, point):
    """Whether `point` lies on the plane of the mirror, which is on."""
    axis = axis_of(owner)
    return axis is not None and abs(point[axis]) <= hair_of(owner)


# The shares of its length the handle of an end held on the cut is given,
# square to the plane, until the curve can be laid: a long handle turned
# square makes the curve bulge, across a hole of the mesh or off a thin
# part of it; at 0 the end keeps its handle as it was.
SQUARED_SHARES = (1.0, 0.5, 0.25, 0.1, 0.0)


def squared(curve, closed, index, axis, side, surface, share=1.0):
    """The curve with the handle of its end `index` square to the plane,
    towards `side`, along the surface, `share` of its length: the loop and
    its image meet there without a kink. The curve as it is at 0."""
    if share <= 0.0:
        return curve
    if closed or len(curve) < 2 or index not in (0, len(curve) - 1):
        return curve
    point, left, right, corner = curve[index]
    arm = bezier.sub(right if index == 0 else left, point)
    length = bezier.norm(arm)
    if length < 1e-12:
        return curve
    normal = surface(point)[1]
    across = [0.0, 0.0, 0.0]
    across[axis] = float(side)
    across = bezier.sub(tuple(across), bezier.scale(normal, bezier.dot(tuple(across), normal)))
    if bezier.norm(across) < 1e-9:
        return curve
    handle = bezier.add(point, bezier.scale(bezier.unit(across), share * length))
    after = list(curve)
    after[index] = (point, handle, right, corner) if index == len(curve) - 1 else (point, left, handle, corner)
    return after


def crossed_side(owner, loop):
    """The side of the mirror to keep of `loop`, where it lies most
    (docs/MESH_OVERLAY.md MIR-05, MIR-24), if it crosses the cut: made before
    the mirror was turned on, or the mesh changed since; else 0."""
    axis = axis_of(owner)
    if axis is None or len(loop.points) < 2:
        return 0
    along = loops.points_of(loop)[:, axis]
    # A line held on the cut may go a hair over it between two points.
    slack = CROSSES * mesh_surface.step_of(owner)
    if along.max() <= slack or along.min() >= -slack:
        return 0
    points = [tuple(control.co) for control in loop.controls] or loops.points_of(loop).tolist()
    return side_of(points, axis, hair_of(owner)) or drawn_side(owner)


@dataclass
class Part:
    """A part of a curve cut at the mirror: its control points, which each
    was in the curve (an index, or None for one put at the cut), and those
    held on the cut."""

    curve: list
    origin: list
    held: set


def parts(session, curve, side):
    """The parts of `curve`, of the loop of `session`, on the `side` of the
    mirror, the longest first: a control point put on the cut wherever its
    line crosses it, held there. None when it cannot be laid or does not
    cross the cut."""
    owner, closed = session.owner, session.closed
    axis = axis_of(owner)
    line, torn = session.lay(curve, closed)
    if torn or len(line) < 2:
        return []
    line = [tuple(map(float, point)) for point in line]
    after = line[1:] + line[:1] if closed else line[1:]
    places = [onto_cut(bpy.context, owner, axis, crossing(a, b, axis))
              for a, b in zip(line, after) if (a[axis] > 0.0) != (b[axis] > 0.0)]
    whole = curve
    for place in places:
        if min(math.dist(control[0], place) for control in whole) <= 0.5 * session.step:
            continue
        along = session.paper.along(whole, closed, place, session.step)
        if along is not None and 0.0 < along[1] < 1.0:
            whole = bezier.added(whole, closed, *along, session.surface)
    cuts = {bezier.nearest_control(whole, place) for place in places}
    if not cuts:
        return []
    origin = loops.kept_controls([control[0] for control in curve], whole)
    found = []
    for run in bezier.split_runs(len(whole), closed, cuts):
        piece = [whole[n] for n in run]
        way, torn = session.lay(piece, False) if len(piece) >= 2 else ([], True)
        if torn or side_of(way, axis, hair_of(owner)) != side:
            continue
        # A closed curve cut at one point only: that point is both ends.
        was = [None if n in run[:k] else origin[n] for k, n in enumerate(run)]
        length = sum(math.dist(a, b) for a, b in zip(way, way[1:]))
        found.append((length, Part(piece, was, {k for k in (0, len(run) - 1) if run[k] in cuts})))
    return [part for _, part in sorted(found, key=lambda one: -one[0])]


def clipped(session, curve, share=1.0, kept=None, on_cut=(), whole=False):
    """`curve` for the loop of `session` with the mirror's rules (MIR-08 to MIR-11):
    each control point beyond the cut, or held on it, put on the cut, held
    there, an end there leaving it square by `share` of its handle
    (`squared`). `kept` says which control point of the loop each was, as for
    `loops.set_curve`; `on_cut` are more to hold there; `whole`, the points
    beyond the cut stay there but those held on it (MIR-24). Returns (curve,
    the indices held, the axis); the curve as it was when the mirror is off."""
    owner = session.owner
    axis = axis_of(owner)
    if axis is None or not curve:
        return curve, set(), axis
    hair = hair_of(owner)
    loop = session.loop
    was = [tuple(control.co) for control in loop.controls]
    if kept is None:
        kept = loops.kept_controls(was, curve) if was else [None] * len(curve)
    held = set(on_cut) | {n for n, k in enumerate(kept) if k is not None and k < len(loop.controls)
                          and is_held(loop.controls[k], axis)}
    side = side_of(was, axis, hair) or drawn_side(owner)
    if side == 0:
        return curve, held, axis
    context = bpy.context
    for n, (point, *_) in enumerate(curve):
        beyond = point[axis] * side < -hair and not whole
        if beyond:
            held.add(n)
        if n in held and (beyond or abs(point[axis]) > 1e-9):
            curve = bezier.moved(curve, session.closed, n, onto_cut(context, owner, axis, point), session.surface)
    for n in held:
        curve = squared(curve, session.closed, n, axis, side, session.surface, share)
    return curve, held, axis


def hold(loop, indices, axis):
    """The control points `indices` of `loop` held on the cut of `axis`."""
    for n in indices:
        if n < len(loop.controls):
            loop.controls[n].mirror_axis = axis + 1


def any_held(owner):
    """Whether a point of `owner` is held on the cut of its mirror, which is
    on."""
    axis = axis_of(owner)
    return axis is not None and any(
        is_held(control, axis) for loop in loops.layer(owner.data).items for control in loop.controls)


def strays(context, owner):
    """The points held on the cut that are no longer on it (the mesh or a
    pin moved them): {(loop, index): their place on the cut}."""
    axis = axis_of(owner)
    if axis is None:
        return {}
    hair = hair_of(owner)
    return {(k, n): onto_cut(context, owner, axis, tuple(control.co))
            for k, loop in enumerate(loops.layer(owner.data).items)
            for n, control in enumerate(loop.controls)
            if is_held(control, axis) and abs(control.co[axis]) > hair}


def held_place(context, owner, controls, place):
    """Where a pin of the points `controls` goes: `place`, or on the cut
    nearest it when one of them is held there (MIR-12)."""
    axis = axis_of(owner)
    if axis is not None and any(is_held(control, axis) for control in controls):
        return onto_cut(context, owner, axis, place)
    return place


def crossing(a, b, axis):
    """Where the segment from `a` to `b` meets the plane."""
    t = a[axis] / (a[axis] - b[axis])
    return tuple(a[i] + t * (b[i] - a[i]) for i in range(3))


def clipped_stroke(context, owner, points, closed, side=0, project=True):
    """A stroke clipped at the cut (MIR-20): the parts of `points` on the side
    drawn on (or `side`), each [(points, closed)], each end made at the cut
    put on it (`project`) or where the stroke meets the plane. The stroke as
    it is when the mirror is off or it crosses nothing; nothing when it all
    lies on the other side."""
    axis = axis_of(owner)
    points = [tuple(map(float, point)) for point in points]
    if axis is None or len(points) < 2:
        return [(points, closed)]
    hair = hair_of(owner)
    side = side or drawn_side(owner)
    if all(point[axis] * side >= -hair for point in points):
        return [(points, closed)]

    def inside(point):
        return point[axis] * side >= -hair

    def meet(a, b):
        at = crossing(a, b, axis)
        return onto_cut(context, owner, axis, at) if project else at

    way = points + points[:1] if closed else points
    pieces, piece = [], []
    for a, b in zip([None] + way[:-1], way):
        if a is None:
            piece = [b] if inside(b) else []
            continue
        if inside(a) and inside(b):
            piece.append(b)
        elif inside(a):
            piece.append(meet(a, b))
            pieces.append(piece)
            piece = []
        elif inside(b):
            piece = [meet(a, b), b]
    if piece:
        pieces.append(piece)
    if closed and len(pieces) > 1 and inside(points[0]):
        # Round the start: the last part goes on into the first.
        last = pieces.pop()
        pieces[0] = last[:-1] + pieces[0]
    return [(piece, False) for piece in pieces if len(piece) >= 2]


def ring_side(owner, points):
    """The side of the plane a ring keeps: the side drawn on (0 off)."""
    return drawn_side(owner) or 0


def drawn(context, owner, points, closed, reach):
    """Where a stroke under way would meet the cut once let go: where it
    crosses the plane, and an end within `reach` of the cut; [(place,
    word)], lit before the release as the pins are (`pins.drawn_pins`)."""
    axis = axis_of(owner)
    if axis is None or len(points) < 2:
        return []
    points = [tuple(map(float, point)) for point in points]
    found = []
    pieces = clipped_stroke(context, owner, points, closed, project=False)
    if len(pieces) != 1 or len(pieces[0][0]) != len(points):
        # It crosses: lit where it first does, at the end of what is kept.
        first = pieces[0][0] if pieces else points
        found.append((first[-1], WORD))
    elif not closed:
        for end in (points[0], points[-1]):
            if abs(end[axis]) <= reach and math.dist(end, onto_cut(context, owner, axis, end)) <= reach:
                found.append((onto_cut(context, owner, axis, end), WORD))
    return found


def near_cut(context, owner, mouse, radius):
    """Whether the cut of the mirror passes within `radius` pixels of `mouse` on the
    screen, where it is seen."""
    axis = axis_of(owner)
    if axis is None:
        return False
    tree = mesh_surface.surface_tree(context, owner)
    for points, _ in cut_lines(context, owner, axis):
        at = pixels.screen_of(context, owner, points)
        gap = numpy.hypot(at[:, 0] - mouse[0], at[:, 1] - mouse[1])
        for index in numpy.flatnonzero(gap <= radius):
            if pixels.seen(context, owner, tree, tuple(map(float, points[index]))):
                return True
    return False


def toggle(owner, axis):
    """The mirror of the active overlay of `owner` across `axis` ("X", "Y"
    or "Z") turned on, or off if it is on (set or followed): off, it no
    longer follows the Symmetry or a Mirror modifier."""
    overlay = loops.layer_to_write(owner.data)
    if axis_of(owner, overlay) == "XYZ".index(axis):
        overlay.mirror, overlay.mirror_follow = "NONE", False
    else:
        overlay.mirror, overlay.mirror_follow = axis, True
    loops.redraw_views()


def flip(owner):
    """The curves of the active overlay of `owner` drawn on the other side
    of its mirror from now on."""
    overlay = loops.layer_to_write(owner.data)
    side = drawn_side(owner, overlay)
    if side is not None:
        overlay.mirror_side = "NEGATIVE" if side > 0 else "POSITIVE"
    loops.redraw_views()


def clipped_triangle(corners, along):
    """The part of the triangle `corners` (3 by 3) where `along` (each
    corner's signed distance to the plane, + on the side kept) is not
    below 0: its corners, a polygon of 3 or 4, in order."""
    kept = []
    for k in range(3):
        a, b = k, (k + 1) % 3
        if along[a] >= 0.0:
            kept.append(corners[a])
        if (along[a] >= 0.0) != (along[b] >= 0.0):
            t = along[a] / (along[a] - along[b])
            kept.append(corners[a] + t * (corners[b] - corners[a]))
    return kept


def half_of(positions, triangles, axis, side):
    """The triangles of the mesh on the `side` of the plane across `axis`,
    those the plane cuts clipped there: n by 3 corners, three by three."""
    along = positions[:, axis] * side
    inside = along[triangles] >= 0.0
    whole = positions[triangles[inside.all(axis=1)]].reshape(-1, 3)
    cut = []
    for triangle in triangles[inside.any(axis=1) & ~inside.all(axis=1)]:
        polygon = clipped_triangle(positions[triangle], along[triangle])
        for k in range(1, len(polygon) - 1):
            cut += [polygon[0], polygon[k], polygon[k + 1]]
    return numpy.concatenate([whole, numpy.array(cut).reshape(-1, 3)]).astype(numpy.float32)


def tint_batch(context, owner, axis, side, shader):
    """The batch of the side drawn on of the mesh of `owner` as it is seen:
    made once per shape, axis and side."""
    surface = mesh_surface.cut_surface(context, owner)
    found = mesh_surface.SURFACE.setdefault("mirror tint", {})
    if found.get("surface") is not surface:
        found.clear()
        found["surface"] = surface
    if (axis, side) not in found:
        found[(axis, side)] = batch_for_shader(
            shader, "TRIS", {"pos": half_of(surface.positions, surface.triangles, axis, side)})
    return found[(axis, side)]


def draw_tint(context, owner):
    """The side drawn on of the mesh of `owner` tinted in the colour of the
    axis of its mirror, which is on, over the surface, behind what hides
    it (docs/MESH_OVERLAY.md AFF-14)."""
    axis, side = axis_of(owner), drawn_side(owner)
    if axis is None or not owner.visible_get():
        return
    shader = gpu.shader.from_builtin("UNIFORM_COLOR")
    batch = tint_batch(context, owner, axis, side, shader)
    gpu.state.depth_test_set("LESS_EQUAL")
    gpu.state.depth_mask_set(False)
    gpu.state.blend_set("ALPHA")
    with gpu.matrix.push_pop_projection():
        gpu.matrix.load_projection_matrix(viewport.nudged_projection(context, TINT_OFFSET))
        with gpu.matrix.push_pop():
            gpu.matrix.multiply_matrix(owner.matrix_world)
            shader.bind()
            shader.uniform_float("color", COLOURS[axis][:3] + (TINT_ALPHA,))
            batch.draw(shader)
    gpu.state.depth_mask_set(True)


class OPENCLARE_OT_loops_mirror(bpy.types.Operator):
    """Mirror the curves of the active overlay across the plane through the origin of the object across this axis.
Its cut is drawn on the mesh and the side drawn on tinted; the other side holds the images of the curves"""

    bl_idname = "object.openclare_loops_mirror"
    bl_label = "Mirror"
    bl_options = {"REGISTER", "UNDO"}

    axis: bpy.props.EnumProperty(items=[(a, a, a) for a in "XYZ"], options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return tool_state.target(context) is not None

    def execute(self, context):
        toggle(tool_state.target(context), self.axis)
        return {"FINISHED"}


class OPENCLARE_OT_loops_mirror_side(bpy.types.Operator):
    """The side of the mirror the curves are drawn on, tinted: click to draw on the other side.
The other side holds the images of the curves, and no curve is drawn there"""

    bl_idname = "object.openclare_loops_mirror_side"
    bl_label = "Side Drawn On"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        owner = tool_state.target(context)
        return owner is not None and axis_of(owner) is not None

    def execute(self, context):
        flip(tool_state.target(context))
        return {"FINISHED"}


def draw_buttons(owner, layout):
    """The buttons X, Y, Z of the mirror, lit for the axis it has (set or
    followed), and the side drawn on."""
    row = layout.row(align=True)
    row.label(text="Mirror", icon="MOD_MIRROR")
    current = axis_of(owner)
    for index, axis in enumerate("XYZ"):
        row.operator(OPENCLARE_OT_loops_mirror.bl_idname, text=axis, depress=current == index).axis = axis
    if current is not None:
        row.operator(OPENCLARE_OT_loops_mirror_side.bl_idname, text=f"Draw {side_name(owner)}", icon="ARROW_LEFTRIGHT")


def draw_header(context, layout):
    """The buttons of the mirror in the header of the Loops tool."""
    owner = tool_state.target(context)
    if owner is not None:
        draw_buttons(owner, layout)


CLASSES = (OPENCLARE_OT_loops_mirror, OPENCLARE_OT_loops_mirror_side)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
