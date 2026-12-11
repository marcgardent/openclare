"""What the tools of the loops draw over the viewport: the loops of the
object shown with the rows of quads along them and the cut of the mirror
(`draw_loops`, a handler of the viewport), and what the modes share: the
colour of a loop, the circle of the brush (`draw_brush`), the size and
colour of the points and pins."""

import itertools
import math

import blf
import bpy
import gpu
import numpy
from gpu_extras.batch import batch_for_shader
from mathutils import Vector

from . import errors, loop_rows, loops, mirror, selection, tool_state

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
# The size of the control points drawn, in pixels; the ring of a hard pin
# (`pins`), in blue.
POINT_SIZE = 9.0
PIN_SIZE = POINT_SIZE + 7.0
PINNED = (0.25, 0.6, 1.0, 1.0)


def curve_colour(sharp, seam):
    return CURVE_COLOURS["seam" if seam else "hard" if sharp else "line"]


def lifted_towards(points, matrix, eye, backwards, perspective, lift):
    """`points` (of the object, n by 3) in the world by `matrix`, each brought
    `lift` towards the eye at `eye` (along `backwards` in an orthographic
    view), so that the surface does not hide them: an array of n by 3, all
    at once, the points of a loop being many."""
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
    context = bpy.context
    owner = loops.owner_shown(context)
    if owner is None:
        # No loop yet: the cut of the mirror alone, while the Loops tool is.
        draw_cut_alone(context)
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
    project = owner.data.openclare_loops
    whole = {k for k, points in selection.chosen(owner).items() if len(points) == len(project.items[k].controls)}
    for k, loop in enumerate(project.items):
        if len(loop.points) < 2 or not loops.visible(loop):
            continue
        if k in whole:
            # Chosen whole: a wide band of the colour of the selection under
            # the line, lighter for the active loop.
            shader.uniform_float("lineWidth", SELECTED_WIDTH)
            shader.uniform_float("color", ACTIVE if k == project.active else SELECTED)
            for (line, _, closed, _), matrix in itertools.product(loops.lines_of(loop, axis), places):
                if closed:
                    line = numpy.concatenate([line, line[:1]])
                lifted = lifted_towards(line, matrix, eye, backwards, view.is_perspective, lift)
                batch_for_shader(shader, "LINE_STRIP", {"pos": lifted.tolist()}).draw(shader)
            shader.uniform_float("lineWidth", LINE_WIDTH)
        shader.uniform_float("color", curve_colour(*loops.marks_of(loop)) if loop.use else UNUSED)
        for (line, _, closed, _), matrix in itertools.product(loops.lines_of(loop, axis), places):
            if closed:
                line = numpy.concatenate([line, line[:1]])
            lifted = lifted_towards(line, matrix, eye, backwards, view.is_perspective, lift)
            batch_for_shader(shader, "LINE_STRIP", {"pos": lifted.tolist()}).draw(shader)
    if owner.visible_get():
        draw_cut(owner, [owner.matrix_world], eye, backwards, view.is_perspective, lift, shader)
    rows = loop_rows.quads_shown(owner)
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
        if row is not None and loops.visible(loop):
            for one in [row] + row["mirrors"]:
                yield loop, one


def draw_rows(rows, owner, places, eye, backwards, perspective, lift, shader):
    """The rows of quads along the loops: their edges in the colour of the
    loop, the quads that cannot be laid filled in red, a red dot at each
    open end."""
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
            colour = curve_colour(*loops.marks_of(loop))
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


def draw_cut(owner, places, eye, backwards, perspective, lift, shader):
    """The cut of the mirror on the mesh, in the colour of its axis."""
    axis = mirror.axis_of(owner)
    if axis is None:
        return
    shader.uniform_float("color", mirror.COLOURS[axis])
    for points, closed in mirror.cut_lines(bpy.context, owner, axis):
        if len(points) < 2:
            continue
        line = numpy.concatenate([points, points[:1]]) if closed else points
        for matrix in places:
            lifted = lifted_towards(line, matrix, eye, backwards, perspective, lift)
            batch_for_shader(shader, "LINE_STRIP", {"pos": lifted.tolist()}).draw(shader)


def draw_cut_alone(context):
    """The cut of the mirror of the mesh drawn on, while the Loops tool is
    the active tool and the mesh has no loop yet (`overlay.draw_loops` draws it
    with the loops)."""
    view = context.region_data
    tool = tool_state.active_tool(context)
    if view is None or tool is None or tool.idname != tool_state.LOOPS:
        return
    owner = tool_state.target(context)
    if owner is None or mirror.axis_of(owner) is None or not owner.visible_get():
        return
    shader = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
    shader.uniform_float("viewportSize", (context.region.width, context.region.height))
    shader.uniform_float("lineWidth", LINE_WIDTH)
    gpu.state.depth_test_set("LESS_EQUAL")
    gpu.state.blend_set("ALPHA")
    eye = view.view_matrix.inverted().translation
    backwards = view.view_rotation @ Vector((0.0, 0.0, 1.0))
    draw_cut(owner, [owner.matrix_world], eye, backwards, view.is_perspective, 0.002 * max(owner.dimensions), shader)
    gpu.state.blend_set("NONE")
    gpu.state.depth_test_set("NONE")


def draw_brush(context, centre, radius, colour, label, size=None):
    """The circle of Move or Smooth round `centre`, in pixels of the region:
    whole, with `label` beside it."""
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


HANDLES = []


def register():
    HANDLES.append(bpy.types.SpaceView3D.draw_handler_add(draw_loops, (), "WINDOW", "POST_VIEW"))


def unregister():
    while HANDLES:
        bpy.types.SpaceView3D.draw_handler_remove(HANDLES.pop(), "WINDOW")
