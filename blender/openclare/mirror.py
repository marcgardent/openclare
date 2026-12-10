"""The mirror of the loops (docs/DOM.md, DOM-24, rules M1 to M4).

The mirror is the plane through the origin of the object across one of its
axes: the plane of the remesh's Symmetry (`OpenclareSettings.symmetry`), one
setting for both. With it on, its cut, the line where the plane cuts the
mesh, is drawn on the mesh, and each loop's image across the plane is drawn
and followed by the remesh (`loops.mirrors`).

No loop crosses the cut. A loop stays on its side: the side most of it lies
on, or for a loop being made, the side it starts on. The one function that
writes a loop's curve (`edit.Session.take`) clips it here (`clipped`): a
control point taken beyond the cut lands on it, at its nearest place, and is
held there, a mirror pin (`OpenclareLoopControl.mirror_axis`); a point held
there slides along the cut; an end held there leaves the plane square to
it, so that the loop and its image meet without a kink. A stroke is cut at
the cut before it is made a loop (`clipped_stroke`), its parts beyond
dropped.

A pin holding a point on the cut is held there as a whole (`pins`), and the
points held there are put back on it after the mesh changed (`strays`, from
`pins.impose`). Turned off, the mirror pins are kept, not imposed.
"""

import math

import bpy

from . import bezier, loops

# The colours of the cut, by axis: those of Blender's axes.
COLOURS = ((1.0, 0.2, 0.32, 0.9), (0.55, 0.86, 0.0, 0.9), (0.16, 0.56, 1.0, 0.9))
# A point nearer the plane than this share of the step is on it.
HAIR = 1e-3
# The word of the connection with the cut, lit before a release.
WORD = "Mirror"


def axis_of(owner):
    """The axis of the mirror of `owner`: 0, 1 or 2, or None when it is off."""
    settings = getattr(owner, "openclare", None)
    symmetry = getattr(settings, "symmetry", "NONE") if settings is not None else "NONE"
    return "XYZ".index(symmetry) if symmetry in ("X", "Y", "Z") else None


def hair_of(owner):
    from . import draw

    return HAIR * draw.step_of(owner)


def is_held(control, axis):
    """Whether `control` is held on the cut of the mirror across `axis`."""
    return axis is not None and control.mirror_axis == axis + 1


def cut_lines(context, owner, axis):
    """The polylines where the plane of the mirror cuts the mesh of `owner`
    as it is seen: [(points, closed)], read once per shape."""
    import numpy

    from . import draw

    surface = draw.cut_surface(context, owner)
    found = draw.SURFACE.setdefault("mirror", {})
    if found.get("surface") is not surface:
        found.clear()
        found["surface"] = surface
    if axis not in found:
        normal = numpy.zeros(3)
        normal[axis] = 1.0
        found[axis] = draw.cut_loops(surface, numpy.zeros(3), normal)
    return found[axis]


def segments(lines):
    """The segments of the cut, as two arrays of starts and ends."""
    import numpy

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
    import numpy

    from . import draw

    level = numpy.array(point, numpy.float64)
    level[axis] = 0.0
    found = segments(cut_lines(context, owner, axis))
    if found is None:
        place = list(draw.surface_of(draw.surface_tree(context, owner))(tuple(level))[0])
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
        is_held(control, axis) for loop in owner.data.openclare_loops.items for control in loop.controls)


def strays(context, owner):
    """The points held on the cut that are no longer on it (the mesh or a
    pin moved them): {(loop, index): their place on the cut}."""
    axis = axis_of(owner)
    if axis is None:
        return {}
    hair = hair_of(owner)
    return {(k, n): onto_cut(context, owner, axis, tuple(control.co))
            for k, loop in enumerate(owner.data.openclare_loops.items)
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


def snap_ends(context, owner, k, reach):
    """Each end of loop `k` within `reach` of the cut (or on it) put on the
    cut and held there (M4): how many."""
    axis = axis_of(owner)
    loop = owner.data.openclare_loops.items[k]
    if axis is None or loop.closed or not len(loop.controls):
        return 0
    ends = sorted({0, len(loop.controls) - 1})
    near = [n for n in ends if not is_held(loop.controls[n], axis)
            and math.dist(tuple(loop.controls[n].co), onto_cut(context, owner, axis, tuple(loop.controls[n].co))) <= reach]
    return hold_points(context, owner, {k: set(near)}) if near else 0


def hold_points(context, owner, points):
    """The control points `points` ({loop: indices}) put on the cut, each at
    its nearest place, and held there: how many."""
    from . import edit, pins

    axis = axis_of(owner)
    if axis is None:
        raise pins.Refused("Turn a mirror on first: X, Y or Z in the header")
    count = 0
    for k, indices in points.items():
        loop = owner.data.openclare_loops.items[k]
        hold(loop, indices, axis)
        session = edit.Session(context, owner, k)
        if session.curve and session.take(session.curve):
            count += len(indices)
        elif len(loop.controls) == 1:
            # A point alone: put there as it is.
            place = onto_cut(context, owner, axis, tuple(loop.controls[0].co))
            control = loop.controls[0]
            control.co = control.left = control.right = place
            if len(loop.points):
                loop.points[0].co = place
            count += 1
        else:
            for n in indices:
                loop.controls[n].mirror_axis = 0
            raise pins.Refused("The loop cannot be laid with that point on the mirror")
    return count


def land(context, owner, point, reach):
    """A point just made (Ctrl+click, E) within `reach` of the cut put on
    it and held there (M4): the words, or None."""
    axis = axis_of(owner)
    if axis is None:
        return None
    k, n = point
    loop = owner.data.openclare_loops.items[k]
    control = loop.controls[n]
    if is_held(control, axis):
        return "On the mirror"
    co = tuple(control.co)
    if math.dist(co, onto_cut(context, owner, axis, co)) > reach:
        return None
    hold_points(context, owner, {k: {n}})
    return "Pinned on the mirror"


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


def near_cut(context, owner, mouse, pixels):
    """Whether the cut of the mirror passes within `pixels` of `mouse` on the
    screen, where it is seen."""
    import numpy

    from . import draw, edit

    axis = axis_of(owner)
    if axis is None:
        return False
    tree = draw.surface_tree(context, owner)
    for points, _ in cut_lines(context, owner, axis):
        at = edit.screen_of(context, owner, points)
        gap = numpy.hypot(at[:, 0] - mouse[0], at[:, 1] - mouse[1])
        for index in numpy.flatnonzero(gap <= pixels):
            if edit.seen(context, owner, tree, tuple(map(float, points[index]))):
                return True
    return False


def lasso(context, owner, points, lines, keep, seen):
    """A lasso of the Pin mode that takes a stretch of the cut (M4): the
    points inside (or a point put on each loop running through it, where it
    comes nearest the cut) put on the cut and held there; then, with two
    points or more, pinned together there. Returns the words, or None when
    the lasso holds no stretch of the cut."""
    from . import pins

    axis = axis_of(owner)
    if axis is None or not any(keep(tuple(map(float, point))) and seen(tuple(map(float, point)))
                               for points_of_cut, _ in cut_lines(context, owner, axis) for point in points_of_cut):
        return None
    taken = {k: set(found) for k, found in points.items()}
    for k in lines:
        line = [tuple(map(float, point)) for point in loops.points_of(owner.data.openclare_loops.items[k])]
        inside = [point for point in line if keep(point)] or line
        nearest = min(inside, key=lambda point: abs(point[axis]))
        taken.setdefault(k, set()).add(pins.put_on(context, owner, k, nearest))
    if not taken:
        raise pins.Refused("Lasso a point and the mirror's cut")
    count = hold_points(context, owner, taken)
    ends = sorted((k, n) for k, found in taken.items() for n in found)
    if len(ends) >= 2:
        return pins.pin_inside(context, owner, {k: set(found) for k, found in taken.items()}, [], None)
    return f"Pinned {count} point{'s' if count != 1 else ''} on the mirror"


def toggle(owner, axis):
    """The mirror of `owner` across `axis` ("X", "Y" or "Z") turned on, or
    off if it is on."""
    settings = owner.openclare
    settings.symmetry = "NONE" if settings.symmetry == axis else axis
    loops.redraw_views()


class OPENCLARE_OT_loops_mirror(bpy.types.Operator):
    """Mirror the loops across the plane through the origin of the object across this axis: the plane of the remesh's
Symmetry. Its cut is drawn on the mesh; no loop crosses it, a point taken beyond it is pinned on it"""

    bl_idname = "object.openclare_loops_mirror"
    bl_label = "Mirror"
    bl_options = {"REGISTER", "UNDO"}

    axis: bpy.props.EnumProperty(items=[(a, a, a) for a in "XYZ"], options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        from . import draw

        return draw.target(context) is not None

    def execute(self, context):
        from . import draw

        toggle(draw.target(context), self.axis)
        return {"FINISHED"}


def draw_header(context, layout):
    """The buttons X, Y, Z of the mirror, in the header of the Loops tool."""
    from . import draw

    owner = draw.target(context)
    if owner is None or not hasattr(owner, "openclare"):
        return
    row = layout.row(align=True)
    row.label(text="Mirror", icon="MOD_MIRROR")
    for axis in "XYZ":
        row.operator(OPENCLARE_OT_loops_mirror.bl_idname, text=axis, depress=owner.openclare.symmetry == axis).axis = axis


def draw_cut(owner, places, eye, backwards, perspective, lift, shader):
    """The cut of the mirror on the mesh, in the colour of its axis."""
    import numpy
    from gpu_extras.batch import batch_for_shader

    axis = axis_of(owner)
    if axis is None:
        return
    shader.uniform_float("color", COLOURS[axis])
    for points, closed in cut_lines(bpy.context, owner, axis):
        if len(points) < 2:
            continue
        line = numpy.concatenate([points, points[:1]]) if closed else points
        for matrix in places:
            lifted = loops.lifted_towards(line, matrix, eye, backwards, perspective, lift)
            batch_for_shader(shader, "LINE_STRIP", {"pos": lifted.tolist()}).draw(shader)


def draw_cut_alone(context):
    """The cut of the mirror of the mesh drawn on, while the Loops tool is
    the active tool and the mesh has no loop yet (`loops.draw_loops` draws it
    with the loops)."""
    import gpu
    from mathutils import Vector

    from . import draw

    view = context.region_data
    tool = draw.active_tool(context)
    if view is None or tool is None or tool.idname != draw.LOOPS:
        return
    owner = draw.target(context)
    if owner is None or axis_of(owner) is None or not owner.visible_get():
        return
    shader = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
    shader.uniform_float("viewportSize", (context.region.width, context.region.height))
    shader.uniform_float("lineWidth", loops.LINE_WIDTH)
    gpu.state.depth_test_set("LESS_EQUAL")
    gpu.state.blend_set("ALPHA")
    eye = view.view_matrix.inverted().translation
    backwards = view.view_rotation @ Vector((0.0, 0.0, 1.0))
    draw_cut(owner, [owner.matrix_world], eye, backwards, view.is_perspective, 0.002 * max(owner.dimensions), shader)
    gpu.state.blend_set("NONE")
    gpu.state.depth_test_set("NONE")


def register():
    bpy.utils.register_class(OPENCLARE_OT_loops_mirror)


def unregister():
    bpy.utils.unregister_class(OPENCLARE_OT_loops_mirror)
