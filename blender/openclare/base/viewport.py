"""What the tools draw over the viewport with, whatever they draw: a stroke
as a ribbon over the surface (`draw_stroke`), points brought towards the eye
so that the surface does not hide them (`lifted_towards`), a distance on the
screen (`distance_2d`)."""

import gpu
import numpy
from gpu_extras.batch import batch_for_shader

# The radius of the brush of the tools, in pixels.
BRUSH_PIXELS = 15.0
# How wide a stroke is drawn, in pixels, and the dots at its ends.
RIBBON_WIDTH = 8.0
END_SIZE = 10.0
# How far a stroke is drawn towards the eye, so that the surface it lies on
# does not hide it.
OFFSET = 4.0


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


def nudged_projection(context, offset):
    """The projection of the view, everything drawn with it brought towards
    the eye by `offset`, so that the surface what is drawn lies on does
    not hide it."""
    view = context.region_data
    projection = gpu.matrix.get_projection_matrix().copy()
    if projection[3][3] > 0.5:
        projection[2][3] -= 0.00001 * offset * view.view_distance
    else:
        projection[2][3] -= 0.0005 * offset
    return projection


def lifted_projection(context, share):
    """The projection of the view, everything drawn with it brought towards
    the eye by `share` of its distance, whatever the clipping of the view:
    a line on an edge is drawn whole over its faces, and one behind them
    stays hidden up to its ends."""
    projection = gpu.matrix.get_projection_matrix().copy()
    if projection[3][3] > 0.5:
        projection[2][3] += projection[2][2] * share * context.region_data.view_distance
    else:
        projection[2][3] *= 1.0 + share
    return projection


def draw_stroke(context, matrix_world, points, closed, colour, width=RIBBON_WIDTH):
    """The ribbon of a stroke over the surface, hidden behind it, and a dot
    at each end of a stroke that is not closed."""
    if len(points) < 2:
        return
    projection = nudged_projection(context, OFFSET)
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


def distance_2d(a, b):
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5
