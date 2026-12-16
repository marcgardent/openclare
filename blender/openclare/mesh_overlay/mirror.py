"""The mirror of the loops (docs/MESH_OVERLAY.md, DOM-24, rules M1 to M4).

The mirror is the plane through the origin of the object across one of its
axes, a setting of each overlay (`MeshOverlay.mirror`). With it on, its cut,
the line where the plane cuts the mesh, is drawn on the mesh, and each
loop's image across the plane is drawn (`loops.mirrors`). The remesh has a
Symmetry of its own, which mirrors the curves it reads.

No loop crosses the cut. A loop stays on its side: the side most of it lies
on, or for a loop being made, the side it starts on. The one function that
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

import bpy
import numpy

from ..base import bezier, mesh_surface, pixels
from . import loops, tool_state

# The colours of the cut, by axis: those of Blender's axes.
COLOURS = ((1.0, 0.2, 0.32, 0.9), (0.55, 0.86, 0.0, 0.9), (0.16, 0.56, 1.0, 0.9))
# A point nearer the plane than this share of the step is on it.
HAIR = 1e-3
# The word of the connection with the cut, lit before a release.
WORD = "Mirror"


def axis_of(owner, overlay=None):
    """The axis of the mirror of the active overlay of `owner` (or of
    `overlay`): 0, 1 or 2, or None when it is off."""
    mirror = (overlay if overlay is not None else loops.layer(owner.data)).mirror
    return "XYZ".index(mirror) if mirror in ("X", "Y", "Z") else None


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
    one, which would stop on the cut (M2, M3)."""
    axis = axis_of(owner)
    if axis is None:
        return False
    hair = hair_of(owner)
    side = side_of(points, axis, hair)
    return side != 0 and point[axis] * side < -hair


def on_cut(owner, point):
    """Whether `point` lies on the plane of the mirror, which is on."""
    axis = axis_of(owner)
    return axis is not None and abs(point[axis]) <= hair_of(owner)


def squared(curve, closed, index, axis, side, surface):
    """The curve with the handle of its end `index` square to the plane,
    towards `side`, along the surface: the loop and its image meet there
    without a kink."""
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
    handle = bezier.add(point, bezier.scale(bezier.unit(across), length))
    after = list(curve)
    after[index] = (point, handle, right, corner) if index == len(curve) - 1 else (point, left, handle, corner)
    return after


def clipped(session, curve):
    """`curve` for the loop of `session` with the mirror's rules (M2, M3):
    each control point beyond the cut, or held on it, put on the cut, held
    there. Returns (curve, the indices held, the axis); the curve as it was
    when the mirror is off."""
    owner = session.owner
    axis = axis_of(owner)
    if axis is None or not curve:
        return curve, set(), axis
    hair = hair_of(owner)
    loop = session.loop
    was = [tuple(control.co) for control in loop.controls]
    kept = loops.kept_controls(was, curve) if was else [None] * len(curve)
    held = {n for n, k in enumerate(kept) if k is not None and k < len(loop.controls)
            and is_held(loop.controls[k], axis)}
    side = side_of(was, axis, hair) or side_of([point for point, *_ in curve], axis, hair)
    if side == 0:
        return curve, held, axis
    context = bpy.context
    for n, (point, *_) in enumerate(curve):
        beyond = point[axis] * side < -hair
        if beyond:
            held.add(n)
        if n in held and (beyond or abs(point[axis]) > 1e-9):
            curve = bezier.moved(curve, session.closed, n, onto_cut(context, owner, axis, point), session.surface)
    for n in held:
        curve = squared(curve, session.closed, n, axis, side, session.surface)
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
    nearest it when one of them is held there (M3)."""
    axis = axis_of(owner)
    if axis is not None and any(is_held(control, axis) for control in controls):
        return onto_cut(context, owner, axis, place)
    return place


def crossing(a, b, axis):
    """Where the segment from `a` to `b` meets the plane."""
    t = a[axis] / (a[axis] - b[axis])
    return tuple(a[i] + t * (b[i] - a[i]) for i in range(3))


def clipped_stroke(context, owner, points, closed, side=0, project=True):
    """A stroke clipped at the cut (M2): the parts of `points` on the side it
    starts on (or `side`), each [(points, closed)], each end made at the cut
    put on it (`project`) or where the stroke meets the plane. The stroke as
    it is when the mirror is off or it crosses nothing."""
    axis = axis_of(owner)
    points = [tuple(map(float, point)) for point in points]
    if axis is None or len(points) < 2:
        return [(points, closed)]
    hair = hair_of(owner)
    side = side or next((1 if point[axis] > 0 else -1 for point in points if abs(point[axis]) > hair), 0)
    if side == 0 or all(point[axis] * side >= -hair for point in points):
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
    """The side of the plane that holds most of a ring: 1 or -1 (0 off)."""
    axis = axis_of(owner)
    if axis is None:
        return 0
    ahead = sum(1 for point in points if point[axis] > 0)
    return 1 if 2 * ahead >= len(points) else -1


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
    or "Z") turned on, or off if it is on."""
    overlay = loops.layer_to_write(owner.data)
    overlay.mirror = "NONE" if overlay.mirror == axis else axis
    loops.redraw_views()


class OPENCLARE_OT_loops_mirror(bpy.types.Operator):
    """Mirror the curves of the active overlay across the plane through the origin of the object across this axis.
Its cut is drawn on the mesh; no curve crosses it, a point taken beyond it is pinned on it"""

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


def draw_header(context, layout):
    """The buttons X, Y, Z of the mirror, in the header of the Loops tool."""
    owner = tool_state.target(context)
    if owner is None:
        return
    row = layout.row(align=True)
    row.label(text="Mirror", icon="MOD_MIRROR")
    current = axis_of(owner)
    for index, axis in enumerate("XYZ"):
        row.operator(OPENCLARE_OT_loops_mirror.bl_idname, text=axis, depress=current == index).axis = axis


def register():
    bpy.utils.register_class(OPENCLARE_OT_loops_mirror)


def unregister():
    bpy.utils.unregister_class(OPENCLARE_OT_loops_mirror)
