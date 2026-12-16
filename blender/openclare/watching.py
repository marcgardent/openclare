"""What a run of the engine shows of its work while it goes, drawn over the
object being remeshed in the 3D viewport: the cross field and its poles,
the traces of the T-mesh as they grew, the rectangles of the T-mesh, then
each better grid the closing of the loops finds and, while it searches,
the grid of the lengths it stands at, a few times a second. Over the
viewport, the stage the run is at and the time it has taken. Nothing is
made in the file: the shapes are drawn, never kept, and go when the run
ends.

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

import queue
import time

import blf
import bpy
import gpu
import numpy
from gpu_extras.batch import batch_for_shader
from mathutils import Matrix

from . import errors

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
        # What the run says it is doing, and since when it runs.
        self.caption, self.began = "starting", time.monotonic()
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
        drawn = [item for piece in self.pieces.values() for item in plan(piece, now)]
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


    def heading(self, now):
        """The line drawn over the viewport: the stage, and the time taken."""
        seconds = int(now - self.began)
        return f"openclare: {self.caption}  {seconds // 60}:{seconds % 60:02}"


# The view of the run under way, and the handlers that draw it.
current = None
_handle = None
_heading_handle = None
HEADING_SIZE = 15
HEADING_MARGIN = 20


def start(owner, stretch=None):
    """Shows what the run about to start on `owner` does; returns the view,
    whose `receive` the run is given."""
    global current, _handle, _heading_handle
    stop()
    current = View(owner.name, stretch)
    if not bpy.app.background:
        _handle = bpy.types.SpaceView3D.draw_handler_add(draw, (), "WINDOW", "POST_VIEW")
        _heading_handle = bpy.types.SpaceView3D.draw_handler_add(draw_heading, (), "WINDOW", "POST_PIXEL")
    return current


def stop():
    """The run is over: nothing more is drawn."""
    global current, _handle, _heading_handle
    if _handle is not None:
        bpy.types.SpaceView3D.draw_handler_remove(_handle, "WINDOW")
        _handle = None
    if _heading_handle is not None:
        bpy.types.SpaceView3D.draw_handler_remove(_heading_handle, "WINDOW")
        _heading_handle = None
    current = None
    redraw_views()


def tick(caption=None):
    """Takes in what the run showed, and has the viewports drawn again if
    anything changed, or the heading: `caption`, the stage the run is at,
    and the time it has taken, which changes every second. Called at each
    tick of the run's timer."""
    if current is None:
        return
    now = time.monotonic()
    before = current.heading(now)
    if caption is not None:
        current.caption = caption
    if current.take_in(now) or current.heading(now) != before:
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
def draw_heading():
    view = current
    if view is None:
        return
    scale = bpy.context.preferences.system.ui_scale
    font = 0
    blf.size(font, HEADING_SIZE * scale)
    blf.color(font, 1.0, 1.0, 1.0, 0.95)
    blf.enable(font, blf.SHADOW)
    blf.shadow(font, 3, 0.0, 0.0, 0.0, 0.8)
    blf.position(font, HEADING_MARGIN * scale, HEADING_MARGIN * scale, 0)
    blf.draw(font, view.heading(time.monotonic()))
    blf.disable(font, blf.SHADOW)
