"""What a run of the engine shows of its work while it goes, drawn over the
object being remeshed in the 3D viewport: the cross field and its poles,
the traces of the T-mesh as they grew, the rectangles of the T-mesh, then
each better grid the closing of the loops finds and, while it searches,
the grid of the lengths it stands at, a few times a second. In a corner of
the viewport, a diagram of where the run is (`progress`): its stages as
gauges, what passes from one to the next, and its loops. The shapes are
drawn, and go when the run ends; a run that made its mesh hands its T-mesh
on (`stop`), which `tmesh` keeps in the file.

The engine shows them from the thread the run goes on in (`View.receive`);
the main thread takes them in at each tick of the run's timer
(`View.take_in`), and the viewport draws, for each piece of the model, the
latest stage it has shown (`plan`).

The traces are shown once their race is over, at twelve instants of it,
played one after the other (`TRACING_FRAME` apart): the order is the one
they were laid down in. Every stage is drawn for a while at least, the
next one waiting its turn: the T-mesh is laid out in an instant, and the
first grid comes right after it.

After a draft, the run that closes the loops goes through the same stages
again, to the same field and the same T-mesh: its shapes take the place of
the draft's, and the play goes on where it was."""

import math
import queue
import time

import blf
import bpy
import gpu
import numpy
from gpu_extras.batch import batch_for_shader
from mathutils import Matrix

from ..base import engine, errors
from . import progress

#: The stages a run is asked to show, in the order they come.
STAGES = ("cross-field", "singularities", "tracing", "layout", "quantization")

#: Seconds each instant of the race of the traces is shown.
TRACING_FRAME = 0.12
TRACING_STEPS = 12
#: Seconds every other stage is drawn at least.
STAGE_DWELL = 0.6

# Colours: the crosses in a light grey, the poles as the engine colours
# them (blue for valence 3, red for 5), the traces and cuts in yellow, the
# grid in white, the one searched over it in a soft blue; the rectangles
# in six soft colours, partly transparent.
CROSSES = (0.85, 0.85, 0.85, 0.4)
CUTS = (1.0, 0.88, 0.3, 1.0)
GRID = (1.0, 1.0, 1.0, 0.9)
TRYING = (0.45, 0.75, 1.0, 0.9)
PATCHES = numpy.array([
    (0.95, 0.45, 0.35), (0.35, 0.65, 0.95), (0.55, 0.85, 0.4),
    (0.95, 0.8, 0.3), (0.75, 0.5, 0.9), (0.35, 0.85, 0.8),
], numpy.float32)
PATCH_OPACITY = 0.45
LINE_WIDTH, THIN_WIDTH, POLE_SIZE = 2.0, 1.0, 9.0
# How far the shapes are brought towards the eye not to sink into the
# surface, as `preview` does for its edges.
OFFSET = 2.0


def split_path(path):
    """`stage/layer` and the piece ("" for a model in one piece) of a path
    the engine shows a shape under."""
    parts = path.split("/")
    piece = parts[2] if len(parts) > 2 else ""
    return "/".join(parts[:2]), piece


class Piece:
    """What one piece of the model has shown: the latest shape of each
    layer, and when each stage first came. A stage is drawn for a while at
    least (`dwell`) before the next one, so that one that comes and goes in
    an instant is still seen; the next waits its turn."""

    def __init__(self):
        self.layers = {}
        self.arrived = {}

    def take(self, layer, shape, now):
        stage = layer.split("/")[0]
        if stage not in STAGES:
            return
        self.layers[layer] = shape
        self.arrived.setdefault(STAGES.index(stage), now)

    def shown_since(self):
        """When each stage that came is drawn from, by its index."""
        since, previous = {}, None
        for stage in sorted(self.arrived):
            start = self.arrived[stage]
            if previous is not None:
                start = max(start, since[previous] + dwell(previous))
            since[stage], previous = start, stage
        return since

    def shown_stage(self, now):
        """The stage drawn at `now`: -1 before any."""
        drawn = [stage for stage, start in self.shown_since().items() if start <= now]
        return max(drawn, default=-1)

    def frame(self, now):
        """The instant of the race of the traces shown, from 1."""
        start = self.shown_since().get(STAGES.index("tracing"))
        if start is None:
            return 0
        return max(1, min(TRACING_STEPS, 1 + int((now - start) / TRACING_FRAME)))

    def settled(self, now):
        """Whether what is drawn will stay as it is until something new
        comes."""
        since = self.shown_since()
        if not since:
            return True
        last = max(since)
        # The traces keep playing; the last of the other stages stays.
        playing = dwell(last) if STAGES[last] == "tracing" else 0.0
        return since[last] + playing <= now


def dwell(stage):
    """How long the stage of that index is drawn at least."""
    return TRACING_FRAME * TRACING_STEPS if STAGES[stage] == "tracing" else STAGE_DWELL


def poles_of(layers, stage):
    """The layers of poles drawn with a stage, by valence: the cross
    field's while it is shown, the singularities' after."""
    field = "cross-field" if stage == "cross-field" else "singularities"
    return [name for name in sorted(layers) if name.startswith(field + "/valence")]


def plan(piece, now):
    """What to draw of `piece`, in order: (how, shape) pairs, `how` being
    "fill", "lines", "thin", "grid", "trying" or "points"."""
    stage = piece.shown_stage(now)
    if stage < 0:
        return []
    name, layers = STAGES[stage], piece.layers
    drawn = []
    if name in ("cross-field", "singularities"):
        if f"{name}/crosses" in layers:
            drawn.append(("thin", layers[f"{name}/crosses"]))
    elif name == "tracing":
        grown = layers.get(f"tracing/grown-{piece.frame(now):02}")
        if grown is not None:
            drawn.append(("lines", grown))
    elif name == "layout":
        if "layout/patches" in layers:
            drawn.append(("fill", layers["layout/patches"]))
        drawn += [("lines", layers[f"layout/{kind}"]) for kind in ("cuts", "borders", "hard-edges")
                  if f"layout/{kind}" in layers]
    elif name == "quantization":
        if "quantization/best-grid" in layers:
            drawn.append(("grid", layers["quantization/best-grid"]))
        # The lengths searched, over the best so far: where they differ is
        # what the search is changing.
        if "quantization/trying" in layers:
            drawn.append(("trying", layers["quantization/trying"]))
    for layer in poles_of(layers, name):
        drawn.append(("points", layers[layer]))
    return drawn


def segments(positions, counts):
    """The points of polylines (`counts` points each, one after the other)
    as pairs, for a batch of lines."""
    if counts is None or len(positions) < 2:
        return numpy.zeros((0, 3), numpy.float32)
    ends = numpy.cumsum(counts.astype(numpy.int64)) - 1
    starts = numpy.arange(len(positions) - 1)
    starts = starts[~numpy.isin(starts, ends)]
    return positions[numpy.stack([starts, starts + 1], axis=1).ravel()]


def polygon_edges(positions, indices, counts):
    """The edges of polygons (`counts` corners each, their points in
    `indices`) as pairs of points, for a batch of lines."""
    if indices is None or counts is None or len(indices) == 0:
        return numpy.zeros((0, 3), numpy.float32)
    counts, indices = counts.astype(numpy.int64), indices.astype(numpy.int64)
    corners = numpy.arange(len(indices))
    firsts = numpy.repeat(numpy.cumsum(counts) - counts, counts)
    lasts = numpy.repeat(numpy.cumsum(counts) - 1, counts)
    following = numpy.where(corners == lasts, firsts, corners + 1)
    return positions[numpy.stack([indices, indices[following]], axis=1).ravel()]


def patch_colours(values, count):
    """The colour of each of `count` points of the rectangles, by the value
    the engine gave it (its colour among six)."""
    which = numpy.zeros(count, numpy.int64) if values is None else values.astype(numpy.int64) % len(PATCHES)
    colours = numpy.empty((count, 4), numpy.float32)
    colours[:, :3] = PATCHES[which]
    colours[:, 3] = PATCH_OPACITY
    return colours


class View:
    """The shapes of the run under way, for the object `owner_name`, whose
    mesh the engine was given multiplied by `stretch` (or None)."""

    def __init__(self, owner_name, stretch=None):
        self.owner_name, self.stretch = owner_name, stretch
        # Where the run is, as its stages and counts tell it.
        self.progress = progress.Progress(time.monotonic())
        self.inbox = queue.SimpleQueue()
        self.pieces = {}
        self.batches = {}

    def receive(self, shape):
        """Called by the engine, from the thread of the run."""
        self.inbox.put(shape)

    def take_in(self, now=None):
        """The shapes shown since last asked, taken in; whether anything is
        drawn otherwise than it was (a new shape, or the traces playing)."""
        now = time.monotonic() if now is None else now
        changed = False
        while True:
            try:
                shape = self.inbox.get_nowait()
            except queue.Empty:
                break
            changed = True
            layer, piece = split_path(shape.path)
            self.pieces.setdefault(piece, Piece()).take(layer, shape, now)
        if changed:
            # The batches of shapes replaced go with them.
            kept = {id(shape) for piece in self.pieces.values() for shape in piece.layers.values()}
            self.batches = {key: made for key, made in self.batches.items() if key[1] in kept}
        playing = not all(piece.settled(now) for piece in self.pieces.values())
        return changed or playing

    def batch(self, how, shape):
        """The batch and shader that draw `shape` as `how`, made once."""
        key = (how, id(shape))
        if key not in self.batches or self.batches[key][0] is not shape:
            positions = shape.positions
            if self.stretch is not None:
                positions = positions / self.stretch
            if how == "fill":
                shader = gpu.shader.from_builtin("SMOOTH_COLOR")
                colours = patch_colours(shape.values, len(positions))
                indices = shape.indices.reshape(-1, 3) if shape.indices is not None else numpy.zeros((0, 3))
                made = batch_for_shader(shader, "TRIS", {"pos": positions, "color": colours}, indices=indices)
            elif how == "points":
                shader = gpu.shader.from_builtin("POINT_UNIFORM_COLOR")
                made = batch_for_shader(shader, "POINTS", {"pos": positions})
            else:
                shader = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
                pairs = (polygon_edges(positions, shape.indices, shape.counts) if how in ("grid", "trying")
                         else segments(positions, shape.counts))
                made = batch_for_shader(shader, "LINES", {"pos": pairs})
            self.batches[key] = (shape, made, shader)
        return self.batches[key][1:]

    def draw(self, matrix_world, viewport_size, view_distance, now):
        self.draw_shapes([item for piece in self.pieces.values() for item in plan(piece, now)], matrix_world,
                         viewport_size, view_distance)

    def layout(self):
        """The shapes of the T-mesh each piece showed last, as `plan` has
        them: its rectangles filled, its borders and cuts in lines."""
        drawn = []
        for piece in self.pieces.values():
            if "layout/patches" in piece.layers:
                drawn.append(("fill", piece.layers["layout/patches"]))
            drawn += [("lines", piece.layers[f"layout/{kind}"]) for kind in ("cuts", "borders")
                      if f"layout/{kind}" in piece.layers]
        return drawn

    def draw_shapes(self, drawn, matrix_world, viewport_size, view_distance):
        """Draws the (how, shape) pairs `drawn` over the object whose world
        matrix is `matrix_world`."""
        if not drawn:
            return
        projection = gpu.matrix.get_projection_matrix().copy()
        if projection[3][3] > 0.5:
            projection[2][3] -= 0.00001 * OFFSET * view_distance
        else:
            projection[2][3] -= 0.0005 * OFFSET
        gpu.state.depth_test_set("LESS_EQUAL")
        gpu.state.depth_mask_set(False)
        gpu.state.blend_set("ALPHA")
        with gpu.matrix.push_pop_projection():
            gpu.matrix.load_projection_matrix(projection)
            with gpu.matrix.push_pop():
                gpu.matrix.multiply_matrix(matrix_world)
                for how, shape in drawn:
                    batch, shader = self.batch(how, shape)
                    shader.bind()
                    if how == "points":
                        gpu.state.point_size_set(POLE_SIZE)
                        shader.uniform_float("color", shape.colour + (1.0,))
                    elif how != "fill":
                        shader.uniform_float("viewportSize", viewport_size)
                        shader.uniform_float("lineWidth", LINE_WIDTH if how in ("lines", "grid") else THIN_WIDTH)
                        colour = {"thin": CROSSES, "grid": GRID, "trying": TRYING}.get(how, CUTS)
                        shader.uniform_float("color", colour)
                    batch.draw(shader)
        gpu.state.point_size_set(1.0)
        gpu.state.blend_set("NONE")
        gpu.state.depth_mask_set(True)
        gpu.state.depth_test_set("NONE")


# The view of the run under way, and the handlers that draw it.
current = None
_handle = None
_diagram_handle = None
# From the bottom left corner of the viewport, in pixels at a UI scale of 1.
DIAGRAM_MARGIN = 14
# How long the diagram stays once the run has made its mesh, in seconds.
DIAGRAM_LINGER = 4.0


def start(owner, stretch=None):
    """Shows what the run about to start on `owner` does; returns the view,
    whose `receive` the run is given."""
    global current, _handle, _diagram_handle
    stop()
    current = View(owner.name, stretch)
    if not bpy.app.background:
        _handle = bpy.types.SpaceView3D.draw_handler_add(draw, (), "WINDOW", "POST_VIEW")
        _diagram_handle = bpy.types.SpaceView3D.draw_handler_add(draw_diagram, (), "WINDOW", "POST_PIXEL")
    return current


def unstretched(shape, stretch):
    """`shape` with its positions in the space of the object, not multiplied
    by `stretch` as the engine was given them (`stretch` None: as it is)."""
    if stretch is None:
        return shape
    positions = (shape.positions / numpy.asarray(stretch, numpy.float32)).astype(numpy.float32)
    return engine.Shape(shape.path, shape.kind, positions, shape.indices, shape.counts, shape.values, shape.colour)


def stop(linger=0.0):
    """The run is over: nothing more is drawn; with `linger`, a run that
    made its mesh, the diagram stays that many seconds more, all done.
    Returns the T-mesh of a run that made its mesh, as (how, shape) pairs
    in the space of the object (`View.layout`), or None: the shapes of the
    other stages are dropped with the run."""
    global current, _handle, _diagram_handle
    laid = None
    if linger > 0 and current is not None:
        current.take_in(time.monotonic())
        laid = [(how, unstretched(shape, current.stretch)) for how, shape in current.layout()] or None
    if _handle is not None:
        bpy.types.SpaceView3D.draw_handler_remove(_handle, "WINDOW")
        _handle = None
    if linger > 0 and current is not None and _diagram_handle is not None:
        view = current
        view.progress.finish(time.monotonic())

        def gone():
            # Unless another run has started since.
            if current is view:
                stop()

        bpy.app.timers.register(gone, first_interval=linger)
        redraw_views()
        return laid
    if _diagram_handle is not None:
        bpy.types.SpaceView3D.draw_handler_remove(_diagram_handle, "WINDOW")
        _diagram_handle = None
    current = None
    redraw_views()
    return laid


def drawing():
    """Whether the shapes of a run under way are drawn."""
    return _handle is not None


def tick():
    """Takes in what the run showed, and has the viewports drawn again: the
    diagram moves while the run goes. Called at each tick of the run's
    timer."""
    if current is None:
        return
    current.take_in(time.monotonic())
    redraw_views()


def redraw_views():
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas if window.screen else ():
            if area.type == "VIEW_3D":
                area.tag_redraw()


@errors.guarded
def draw():
    view = current
    if view is None:
        return
    owner = bpy.data.objects.get(view.owner_name)
    if owner is None or not owner.visible_get():
        return
    region, space = bpy.context.region, bpy.context.region_data
    view.draw(Matrix(owner.matrix_world), (region.width, region.height), space.view_distance, time.monotonic())



@errors.guarded
def draw_diagram():
    view = current
    if view is None:
        return
    context = bpy.context
    scale = context.preferences.system.ui_scale
    left = DIAGRAM_MARGIN * scale
    # Over a toolbar that overlaps the viewport, the diagram moves right of it.
    if context.preferences.system.use_region_overlap:
        left += sum(region.width for region in context.area.regions if region.type == "TOOLS" and region.width > 1)
    run = view.progress
    paint(progress.diagram(run, time.monotonic()), left, DIAGRAM_MARGIN * scale, scale, progress.height(run))


def bezier(p0, p1, p2, p3, steps=16):
    points = []
    for step in range(steps + 1):
        t = step / steps
        u = 1 - t
        points.append(tuple(u ** 3 * a + 3 * u * u * t * b + 3 * u * t * t * c + t ** 3 * d
                            for a, b, c, d in zip(p0, p1, p2, p3)))
    return points


def paint(shapes, left, bottom, scale, height=progress.HEIGHT):
    """Draws the shapes of `progress.diagram`, its top left corner `height`
    above (`left`, `bottom`) in the region."""
    def at(x, y):
        return (left + x * scale, bottom + (height - y) * scale)

    flat = gpu.shader.from_builtin("UNIFORM_COLOR")
    line = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
    viewport = gpu.state.viewport_get()[2:]
    gpu.state.blend_set("ALPHA")

    # Text drawn turns blending off: it is turned on again for each shape.
    def fill(points, colour, kind="TRIS", indices=None):
        gpu.state.blend_set("ALPHA")
        flat.bind()
        flat.uniform_float("color", colour)
        batch_for_shader(flat, kind, {"pos": points}, indices=indices).draw(flat)

    def stroke(pairs, colour):
        gpu.state.blend_set("ALPHA")
        line.bind()
        line.uniform_float("viewportSize", viewport)
        line.uniform_float("lineWidth", 1.2 * scale)
        line.uniform_float("color", colour)
        batch_for_shader(line, "LINES", {"pos": pairs}).draw(line)

    def polyline(points):
        return [point for a, b in zip(points, points[1:]) for point in (a, b)]

    for shape in shapes:
        kind = shape[0]
        if kind in ("rect", "frame"):
            _, x, y, w, h, colour = shape
            corners = [at(x, y), at(x + w, y), at(x + w, y + h), at(x, y + h)]
            if kind == "rect":
                fill(corners, colour, indices=((0, 1, 2), (0, 2, 3)))
            else:
                # Inside its box, half a pixel in, as the mockup has it.
                inset = [at(x + .5, y + .5), at(x + w - .5, y + .5), at(x + w - .5, y + h - .5), at(x + .5, y + h - .5)]
                stroke(polyline(inset + inset[:1]), colour)
        elif kind == "lines":
            _, points, colour = shape
            stroke(polyline([at(*point) for point in points]), colour)
        elif kind == "curve":
            _, p0, p1, p2, p3, colour, dashed = shape
            points = [at(*point) for point in bezier(p0, p1, p2, p3)]
            pairs = polyline(points)
            if dashed:
                pairs = [point for index in range(0, len(pairs), 4) for point in pairs[index:index + 2]]
            stroke(pairs, colour)
        elif kind == "head":
            _, x, y, angle, colour = shape
            dx, dy = math.cos(angle), math.sin(angle)
            tip = (x, y)
            back = (x - 6.5 * dx, y - 6.5 * dy)
            fill([at(*tip), at(back[0] - 3 * dy, back[1] + 3 * dx), at(back[0] + 3 * dy, back[1] - 3 * dx)], colour)
        elif kind == "text":
            _, x, y, runs, anchor = shape
            widths = []
            for text, size, _ in runs:
                blf.size(0, size * scale)
                widths.append(blf.dimensions(0, text)[0])
            start = at(x, y)[0] - {"start": 0, "middle": sum(widths) / 2, "end": sum(widths)}[anchor]
            baseline = at(x, y)[1]
            for (text, size, colour), width in zip(runs, widths):
                blf.size(0, size * scale)
                blf.color(0, *colour)
                blf.position(0, start, baseline, 0)
                blf.draw(0, text)
                start += width
    gpu.state.blend_set("NONE")
