"""The computed curves drawn over the active object in the 3D viewport:
dashed and without points, in the colour of their marks, with their mirror
images (docs/MESH_OVERLAY.md CPT-13); and which one is under the mouse, for
a click to say that it is to be applied (CPT-14). Nothing here changes
them."""

import math

import bpy
import gpu
import numpy
from gpu_extras.batch import batch_for_shader
from mathutils import Vector

from ..base import errors, inspect, mesh_surface, pixels
from ..base.viewport import lifted_projection
from . import computed, curves, shown
from .marked_drawn import watched_object
from .rows_drawn import RED

WIDTH = 3.0
# How far the curves are drawn before the surface, as a share of their distance:
# enough for the width of a line on a steep face, too little for an edge that
# goes behind a face to show past its corner.
LIFT = 0.01
# Under a curve the last remesh let go of.
BAND_WIDTH = 4.0 * WIDTH
# A dash and the gap after it, in pixels, to within a factor of the square
# root of two: the dashes are made again as the view comes near by half.
PERIOD_PIXELS = 14.0
# The share of the period that is drawn.
DASH = 0.6
# The most dashes made: over that they are longer.
MOST = 50_000
SAID = "Computed curve: Apply to edit it"

HANDLES = []
# The batches of the curves drawn last, by what they were made of: those of a
# few objects and distances.
BATCHES = {}
BATCHES_KEPT = 8


def owner_drawn(context):
    """The object whose computed curves are drawn: the active one."""
    owner = watched_object(context)
    if not computed.has(owner) or not len(computed.of(owner).curves):
        return None
    return owner if owner.visible_get() and not shown.applied(owner) else None


def lines_of(owner):
    """Each computed curve of `owner` with its lines, its mirror images
    among them: (curve, points of a line, the first again at the end of a
    closed one)."""
    mirror = curves.drawn_side(owner)
    axis = None if mirror is None else mirror[0]
    return [(curve, numpy.concatenate([points, points[:1]]) if closed else points)
            for curve in computed.curves_of(owner) for points, _, closed, _ in curves.lines_of(curve, axis)]


def dashes(points, period):
    """The line through `points` cut in dashes of about `period` with their
    gap, one at each of its ends: the ends of the segments drawn, two by
    two."""
    points = points.astype(numpy.float64)
    along = numpy.concatenate([[0.0], numpy.cumsum(numpy.linalg.norm(numpy.diff(points, axis=0), axis=1))])
    length = along[-1]
    gaps = int(round((length / period) - DASH))
    if length <= 0.0 or gaps < 1:
        return numpy.repeat(points, 2, axis=0)[1:-1]
    step = length / (gaps + DASH)
    starts = step * numpy.arange(gaps + 1)
    ends = numpy.minimum(starts + DASH * step, length)
    # Every place where the line turns, or a dash starts or ends; what lies
    # between two is drawn when it is within a dash.
    places = numpy.unique(numpy.concatenate([along, starts, ends]))
    middles = 0.5 * (places[1:] + places[:-1])
    drawn = middles % step < DASH * step
    pairs = numpy.stack([places[:-1][drawn], places[1:][drawn]], axis=1).ravel()
    return numpy.stack([numpy.interp(pairs, along, points[:, k]) for k in range(3)], axis=1)


def period_of(context, owner, length):
    """The period of the dashes on `owner` in this view, by powers of two,
    for lines of `length` in all."""
    centre = sum((Vector(corner) for corner in owner.bound_box), Vector()) / 8.0
    wanted = max(PERIOD_PIXELS * pixels.pixel_at(context, owner, centre), length / MOST, 1e-9)
    return 2.0 ** round(math.log2(wanted))


def batches_of(context, owner, shader):
    """The dashes of the curves of `owner` for this view, a batch for each
    colour: [(colour, batch)]."""
    lines = None
    base = (owner.session_uid, computed.of(owner).stamp, str(curves.drawn_side(owner)))
    if ("length", base) not in BATCHES:
        lines = lines_of(owner)
        BATCHES["length", base] = sum(
            float(numpy.linalg.norm(numpy.diff(points, axis=0), axis=1).sum()) for _, points in lines)
    period = period_of(context, owner, BATCHES["length", base])
    if (period, base) not in BATCHES:
        while len(BATCHES) > BATCHES_KEPT:
            del BATCHES[next(iter(BATCHES))]
        by_colour = {}
        for curve, points in lines if lines is not None else lines_of(owner):
            by_colour.setdefault(tuple(curves.colour_of(curve)), []).append(dashes(points, period))
        BATCHES[period, base] = [
            (colour, batch_for_shader(shader, "LINES", {"pos": numpy.concatenate(parts).astype(numpy.float32)}))
            for colour, parts in by_colour.items()]
    return BATCHES[period, base]


@errors.guarded
def draw():
    context = bpy.context
    owner = owner_drawn(context)
    if owner is None or context.region_data is None:
        return
    shader = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
    batches = batches_of(context, owner, shader)
    gpu.state.depth_test_set("LESS_EQUAL")
    gpu.state.depth_mask_set(False)
    gpu.state.blend_set("ALPHA")
    with gpu.matrix.push_pop_projection():
        gpu.matrix.load_projection_matrix(lifted_projection(context, LIFT))
        with gpu.matrix.push_pop():
            gpu.matrix.multiply_matrix(owner.matrix_world)
            shader.bind()
            shader.uniform_float("viewportSize", (context.region.width, context.region.height))
            if inspect.of(context).let_go and any(curves.LET_GO in kept for kept in computed.of(owner).curves):
                shader.uniform_float("lineWidth", BAND_WIDTH)
                shader.uniform_float("color", RED)
                for curve, points in lines_of(owner):
                    if curves.LET_GO in curve:
                        batch_for_shader(shader, "LINE_STRIP", {"pos": points}).draw(shader)
            shader.uniform_float("lineWidth", WIDTH)
            for colour, batch in batches:
                shader.uniform_float("color", colour)
                batch.draw(shader)
    gpu.state.blend_set("NONE")
    gpu.state.depth_mask_set(True)
    gpu.state.depth_test_set("NONE")


def under(context, owner, mouse):
    """Whether a computed curve of `owner` is drawn within the reach of a
    press at `mouse`, in pixels of the region, and not hidden."""
    if owner_drawn(context) != owner:
        return False
    tree, mouse = mesh_surface.surface_tree(context, owner), numpy.array(mouse, numpy.float64)
    for _, points in lines_of(owner):
        points = points.astype(numpy.float64)
        at = pixels.screen_of(context, owner, points)
        start, way = at[:-1], at[1:] - at[:-1]
        ahead = numpy.isfinite(at[:-1]).all(axis=1) & numpy.isfinite(at[1:]).all(axis=1)
        for k in numpy.flatnonzero(ahead):
            share = float(numpy.clip(((mouse - start[k]) @ way[k]) / max(way[k] @ way[k], 1e-12), 0.0, 1.0))
            if numpy.linalg.norm(start[k] + share * way[k] - mouse) > pixels.PICK:
                continue
            # The place on the screen is that of the middle seen in
            # perspective, near enough for what hides it.
            place = points[k] + share * (points[k + 1] - points[k])
            if pixels.seen(context, owner, tree, tuple(map(float, place))):
                return True
    return False


def click_said(context, owner, mouse):
    """What a press at `mouse` that took nothing says: that the curve there
    is computed; None if there is none."""
    return SAID if under(context, owner, mouse) else None


def register():
    HANDLES.append(bpy.types.SpaceView3D.draw_handler_add(draw, (), "WINDOW", "POST_VIEW"))


def unregister():
    while HANDLES:
        bpy.types.SpaceView3D.draw_handler_remove(HANDLES.pop(), "WINDOW")
    BATCHES.clear()
