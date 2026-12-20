"""The rows of quads the remesh lays along the curves, drawn over the
viewport on the object worked on: drawn after the curves themselves, by the
hook the curves give for it (`bridge`)."""

import gpu
from gpu_extras.batch import batch_for_shader

from ..base.viewport import lifted_towards
from . import curves, loop_rows

# How wide the edges of the rows are drawn, in pixels, and the lines of the
# curves they go back to.
ROW_WIDTH = 1.5
LINE_WIDTH = 3.0
# Red, for quads that cannot be laid and the ends that need a pole.
RED = (0.9, 0.15, 0.15, 1.0)
RED_FILL = (0.9, 0.15, 0.15, 0.3)
END_SIZE = 10.0


def draw_along_curves(owner, places, eye, backwards, perspective, lift, shader, kept=None):
    """The rows of quads along the curves of `owner`, as last laid; along
    those `kept` says (a function of a curve), when it is given."""
    rows = loop_rows.quads_shown(owner)
    if rows:
        draw_rows(rows, owner, places, eye, backwards, perspective, lift, shader, kept)


def each_row(owner, rows, kept=None):
    """The rows of quads drawn, with the loop of each: along the loops
    shown, and their mirrors; of those, the ones `kept` says if given."""
    for loop, row in zip(curves.items(owner), rows):
        if row is not None and curves.visible(loop) and (kept is None or kept(loop)):
            for one in [row] + row["mirrors"]:
                yield loop, one


def draw_rows(rows, owner, places, eye, backwards, perspective, lift, shader, kept=None):
    """The rows of quads along the loops: their edges in the colour of the
    loop, the quads that cannot be laid filled in red, a red dot at each
    open end."""
    flat = gpu.shader.from_builtin("UNIFORM_COLOR")
    dots = gpu.shader.from_builtin("POINT_UNIFORM_COLOR")
    shader.uniform_float("lineWidth", ROW_WIDTH)
    for loop, row in each_row(owner, rows, kept):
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
            colour = curves.colour_of(loop)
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
