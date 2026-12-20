"""The edges of the mesh of the object marked sharp or as seams, drawn over
it in the 3D viewport while Openclare Inspect asks (`base.inspect`): in the
colour a curve with that mark has, since Convert to Mesh Overlay makes them
such curves. The object is the active one, if it is a mesh to remesh (not a
result); its own mesh is read, not its modifiers', as the remesh reads its
marks. What is read is kept until the shape of the object changes."""

import bpy
import gpu
import numpy
from gpu_extras.batch import batch_for_shader

from ..base import errors, generations, inspect
from . import curves
from .edges import marked_seams, marked_sharp
from .results import source_of

# Thinner than a curve, which is drawn 3 pixels wide.
WIDTH = 2.0
# How far the lines are brought towards the eye, as `preview` does.
OFFSET = 1.0


class State:
    def __init__(self):
        self.handle = None
        # (object name, shape generation, mark) -> the batch, or None.
        self.cache = {}


state = State()


def watched_object(context):
    view_layer = getattr(context, "view_layer", None)
    owner = view_layer.objects.active if view_layer is not None else None
    if owner is None or owner.type != "MESH" or source_of(owner) is not None:
        return None
    return owner


def colour_of(mark):
    """The colour of a curve with only `mark` on: "sharp" or "seam"."""
    return curves.colour_of(_Marked(mark))


class _Marked:
    """A curve as `curves` reads its marks, with only `mark` on."""

    def __init__(self, mark):
        self.sharp, self.seam = mark == "sharp", mark == "seam"


def points_of(mesh, mark):
    """The ends of the edges of `mesh` with `mark`, two points per edge, in
    the space of the object; None if none."""
    pairs = marked_sharp(mesh) if mark == "sharp" else marked_seams(mesh)
    if pairs is None:
        return None
    positions = numpy.empty(3 * len(mesh.vertices), numpy.float32)
    mesh.vertices.foreach_get("co", positions)
    return positions.reshape(-1, 3)[pairs.astype(numpy.int64)]


def batch_of(owner, mark, shader):
    key = (owner.name, generations.generation_of(owner.name), mark)
    if key not in state.cache:
        # One shape at a time per object and mark: the older goes.
        for old in [k for k in state.cache if k[0] == key[0] and k[2] == mark]:
            del state.cache[old]
        points = points_of(owner.data, mark)
        state.cache[key] = None if points is None else batch_for_shader(shader, "LINES", {"pos": points})
    return state.cache[key]


def marks_shown(context):
    boxes = inspect.of(context)
    return [mark for mark, on in (("sharp", boxes.marked_sharp), ("seam", boxes.marked_seams)) if on]


@errors.guarded
def draw():
    context = bpy.context
    marks = marks_shown(context)
    owner = watched_object(context) if marks else None
    if owner is None or not owner.visible_get() or owner.mode == "EDIT":
        return
    region, view = context.region, context.region_data
    if view is None:
        return
    shader = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
    projection = gpu.matrix.get_projection_matrix().copy()
    if projection[3][3] > 0.5:
        projection[2][3] -= 0.00001 * OFFSET * view.view_distance
    else:
        projection[2][3] -= 0.0005 * OFFSET
    gpu.state.depth_test_set("LESS_EQUAL")
    gpu.state.depth_mask_set(False)
    gpu.state.blend_set("ALPHA")
    with gpu.matrix.push_pop_projection():
        gpu.matrix.load_projection_matrix(projection)
        with gpu.matrix.push_pop():
            gpu.matrix.multiply_matrix(owner.matrix_world)
            shader.bind()
            shader.uniform_float("viewportSize", (region.width, region.height))
            shader.uniform_float("lineWidth", WIDTH)
            for mark in marks:
                batch = batch_of(owner, mark, shader)
                if batch is not None:
                    shader.uniform_float("color", colour_of(mark))
                    batch.draw(shader)
    gpu.state.blend_set("NONE")
    gpu.state.depth_mask_set(True)
    gpu.state.depth_test_set("NONE")


def count(owner, mark):
    """How many edges of the mesh of `owner` have `mark`."""
    pairs = marked_sharp(owner.data) if mark == "sharp" else marked_seams(owner.data)
    return 0 if pairs is None else len(pairs) // 2


def summary(context):
    """What the panel says of the marked edges shown, short; empty if none
    is."""
    owner = watched_object(context)
    if owner is None:
        return ""
    boxes = inspect.of(context)
    said = [f"{count(owner, mark):,} {name}" for mark, name, on in
            (("sharp", "sharp", boxes.marked_sharp), ("seam", "seam", boxes.marked_seams)) if on]
    return ", ".join(said) + " edges" if said else ""


def register():
    state.handle = bpy.types.SpaceView3D.draw_handler_add(draw, (), "WINDOW", "POST_VIEW")


def unregister():
    if state.handle is not None:
        bpy.types.SpaceView3D.draw_handler_remove(state.handle, "WINDOW")
    state.__init__()
