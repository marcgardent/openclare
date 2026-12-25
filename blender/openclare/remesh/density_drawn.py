"""Show Density (docs/DENSITY.md, DEN-13): the size of the faces aimed at,
drawn over the object in the 3D viewport in the colours of Weight Paint, blue
where they are largest and red where they are smallest, with a legend. The
toggle belongs to the window manager, which is not saved.

A timer looks at the active object while it is on (`step`): once the object
and its settings have stayed as they are for a moment, `shape_sizes` measures
them on a thread of its own, Blender free meanwhile, and what it finds is
drawn. A setting changed, the colours of before stay until those of now are
ready; the shape changed, they go at once."""

import time
import zlib

import blf
import bpy
import gpu
import numpy
from gpu_extras.batch import batch_for_shader
from mathutils import Vector

from ..base import errors
from ..base.viewport import lifted_projection
from . import curves, density, forms, place, shape_sizes, shown
from .edges import array_of
from .settings import adapts, asks_sizes, decimating

# How often the object is looked at, in seconds: when all is drawn, and while
# something is waited for.
TICK = 0.2
BUSY_TICK = 0.05
# How long the object and its settings stay as they are before they are
# measured, in seconds.
QUIET = 0.25
# How far the colours are drawn before the surface, as a share of their
# distance: enough to cover it.
LIFT = 0.001
# The colour where nothing could be measured.
UNKNOWN = -1.0
# The legend, in pixels before the scale of the interface: how far from the
# corner of the view, and how large its bar.
MARGIN, BAR_WIDTH, BAR_HEIGHT, TEXT_SIZE = 20.0, 150.0, 12.0, 12.0
LARGEST, SMALLEST, MEASURING = "Largest", "Smallest", "Measuring the density…"

VERTEX = """
void main()
{
  shade = normal;
  weight = value;
  gl_Position = Projection * vec4(pos, 1.0);
}
"""
# The colours are those Blender gives the weights in Weight Paint, over a
# light that comes from the eye, for the shape to be seen through them.
FRAGMENT = """
vec3 colour_of(float w)
{
  vec3 ramp = vec3(4.0 * w - 2.0, 2.0 - abs(4.0 * w - 2.0), 2.0 - 4.0 * w);
  return (0.5 + 0.5 * w) * pow(clamp(ramp, 0.0, 1.0), vec3(2.0 / 3.0));
}
vec3 linear_of(vec3 c)
{
  return mix(c / 12.92, pow((c + 0.055) / 1.055, vec3(2.4)), step(vec3(0.04045), c));
}
void main()
{
  vec3 colour = weight < -0.001 ? vec3(0.5) : colour_of(clamp(weight, 0.0, 1.0));
  float lit = 0.45 + 0.55 * abs(dot(normalize(shade), eye));
  fragColor = vec4(srgbTarget ? linear_of(colour * lit) : colour * lit, 1.0);
}
"""


class State:
    """What is drawn: the object, its colours and what they were read for;
    what the object was when it was last looked at, and since when."""

    def __init__(self):
        self.key, self.changed_at = None, 0.0
        self.owner = self.drawn_key = self.weights = self.points = self.normals = self.shape = self.batch = None
        self.measuring, self.error = False, None


state = State()
HANDLES = []
SHADER = {"made": None}


def is_on(context=None):
    return bool(getattr((context or bpy.context).window_manager, "openclare_show_density", False))


def offered(owner):
    """Whether Show Density is offered for `owner`: its faces are smaller in
    places, and the engine makes them."""
    return density.has(owner) and adapts(owner.oc1_settings) and not decimating(owner.oc1_settings)


def owner_shown():
    """The active object, if its density can be shown: not while its weights
    are painted, which Blender shows, nor in Edit Mode."""
    view_layer = getattr(bpy.context, "view_layer", None)
    owner = view_layer.objects.active if view_layer is not None else None
    if owner is None or owner.type != "MESH" or not offered(owner) or owner.mode in {"EDIT", "WEIGHT_PAINT"}:
        return None
    return owner


def weights_drawn(owner, sizes):
    """The colour of each of the `sizes` as a weight, 0 for the largest and 1
    for the smallest: of those asked for with sizes, of those found with a
    number."""
    settings = owner.oc1_settings
    known = numpy.isfinite(sizes) & (sizes > 0.0)
    if not known.any():
        return numpy.full(len(sizes), UNKNOWN, numpy.float32)
    if asks_sizes(settings):
        largest, contrast = density.range_of(owner, sizes)
    else:
        largest = float(sizes[known].max())
        contrast = (largest / float(sizes[known].min())) ** 2
    weights = density.weights_from_sizes(sizes, largest, contrast if contrast > 1.001 else 1.0)
    weights[~known] = UNKNOWN
    return weights


def triangles_of(mesh):
    """The corners of the triangles of `mesh`: which vertex each is, where,
    and which way its face looks."""
    mesh.calc_loop_triangles()
    vertices = numpy.empty(3 * len(mesh.loop_triangles), numpy.int32)
    mesh.loop_triangles.foreach_get("vertices", vertices)
    points = array_of(mesh, "positions").reshape(-1, 3)[vertices]
    normals = numpy.empty(9 * len(mesh.loop_triangles), numpy.float32)
    mesh.loop_triangles.foreach_get("split_normals", normals)
    return vertices, points, normals.reshape(-1, 3)


def shape_of(mesh):
    """What tells the shape drawn the same."""
    return len(mesh.vertices), len(mesh.polygons), zlib.crc32(array_of(mesh, "positions"))


def step(now):
    """One look at the active object, at time `now` (in seconds). Returns
    when to look again, or None once Show Density is off."""
    if not is_on():
        clear()
        return None
    owner = owner_shown()
    if owner is None or forms.stale(owner):
        clear()
        return TICK
    evaluated = shown.evaluated(owner, bpy.context.evaluated_depsgraph_get())
    mesh = evaluated.data
    key = owner.session_uid, shape_sizes.shape_key(owner, mesh), shape_sizes.reading_of(owner)
    if key == state.drawn_key:
        said(False, None)
        return TICK
    if key != state.key:
        if state.owner is not None and (state.owner != owner.session_uid or state.shape != shape_of(mesh)):
            hide()
        state.key, state.changed_at = key, now
    if now - state.changed_at < QUIET:
        said(True, None)
        return BUSY_TICK
    sizes = shape_sizes.sizes_of(owner, evaluated, mesh)
    if sizes is None:
        error = None if shape_sizes.STATE["thread"] is not None else shape_sizes.error_of(owner, mesh)
        if error is not None:
            hide()
        said(error is None, error)
        return BUSY_TICK if error is None else TICK
    if len(sizes) != len(mesh.vertices):
        return BUSY_TICK
    vertices, state.points, state.normals = triangles_of(mesh)
    state.weights = weights_drawn(owner, sizes)[vertices]
    state.owner, state.drawn_key, state.shape, state.batch = owner.session_uid, key, shape_of(mesh), None
    said(False, None)
    curves.redraw_views()
    return TICK


def said(measuring, error):
    """What the panel and the view say: whether the shape is being measured,
    or why it could not be."""
    if (measuring, error) != (state.measuring, state.error):
        state.measuring, state.error = measuring, error
        place.redraw()
        curves.redraw_views()


def hide():
    """Nothing drawn, until the next measure."""
    if state.owner is not None:
        state.owner = state.drawn_key = state.weights = state.points = state.normals = state.shape = None
        state.batch = None
        curves.redraw_views()


def clear():
    """Nothing drawn, nothing waited for."""
    hide()
    state.key = None
    said(False, None)


@errors.guarded
def tick():
    """The timer that keeps what is drawn up to date while it is on."""
    try:
        return step(time.monotonic())
    except ReferenceError:
        # The object went while it was being read: looked at again next time.
        state.key = None
        return TICK


def toggled(wm, context):
    if wm.openclare_show_density:
        state.key = None
        if not bpy.app.timers.is_registered(tick):
            bpy.app.timers.register(tick, first_interval=0.0, persistent=True)
    else:
        clear()


def shader():
    """The shader of the colours, made at the first draw."""
    if SHADER["made"] is None:
        info, between = gpu.types.GPUShaderCreateInfo(), gpu.types.GPUStageInterfaceInfo("openclare_density")
        between.smooth("VEC3", "shade")
        between.smooth("FLOAT", "weight")
        info.push_constant("MAT4", "Projection")
        info.push_constant("VEC3", "eye")
        # Set by Blender itself, by this name: whether it draws where colours
        # are kept linear.
        info.push_constant("BOOL", "srgbTarget")
        info.vertex_in(0, "VEC3", "pos")
        info.vertex_in(1, "VEC3", "normal")
        info.vertex_in(2, "FLOAT", "value")
        info.vertex_out(between)
        info.fragment_out(0, "VEC4", "fragColor")
        info.vertex_source(VERTEX)
        info.fragment_source(FRAGMENT)
        SHADER["made"] = gpu.shader.create_from_info(info)
    return SHADER["made"]


def drawn_on(context):
    """The object whose density is drawn in this view; None for none."""
    if not is_on(context) or state.owner is None or context.region_data is None:
        return None
    owner = owner_shown()
    return owner if owner is not None and owner.session_uid == state.owner and owner.visible_get() else None


@errors.guarded
def draw():
    context = bpy.context
    owner = drawn_on(context)
    if owner is None:
        return
    colours = shader()
    if state.batch is None:
        state.batch = batch_for_shader(
            colours, "TRIS", {"pos": state.points, "normal": state.normals, "value": state.weights})
    view = context.region_data
    gpu.state.depth_test_set("LESS_EQUAL")
    gpu.state.depth_mask_set(True)
    gpu.state.blend_set("NONE")
    colours.bind()
    seen = view.view_matrix @ owner.matrix_world
    colours.uniform_float("Projection", lifted_projection(context, LIFT) @ seen)
    # Towards the eye, in the space of the object: given with one matrix, what
    # a shader is given stays under what every graphics card takes.
    colours.uniform_float("eye", (seen.inverted_safe().to_3x3() @ Vector((0.0, 0.0, 1.0))).normalized())
    state.batch.draw(colours)
    gpu.state.depth_mask_set(True)
    gpu.state.depth_test_set("NONE")


def weight_colour(weight):
    """The colour of `weight` in Weight Paint, as the shader has it."""
    ramp = 4.0 * weight - 2.0, 2.0 - abs(4.0 * weight - 2.0), 2.0 - 4.0 * weight
    return *((0.5 + 0.5 * weight) * min(max(one, 0.0), 1.0) ** (2.0 / 3.0) for one in ramp), 1.0


@errors.guarded
def draw_legend():
    """In the corner of the view: the colours, from the largest to the
    smallest, or that the shape is being measured."""
    context = bpy.context
    if not is_on(context) or owner_shown() is None:
        return
    scale, font = context.preferences.system.ui_scale, 0
    x, y = MARGIN * scale, MARGIN * scale
    tools = next((each for each in context.area.regions if each.type == "TOOLS"), None)
    if tools is not None and tools.width > 1 and tools.alignment == "LEFT":
        x += tools.width
    blf.size(font, TEXT_SIZE * scale)
    blf.color(font, 1.0, 1.0, 1.0, 1.0)
    blf.enable(font, blf.SHADOW)
    blf.shadow(font, 3, 0.0, 0.0, 0.0, 0.8)
    if drawn_on(context) is not None:
        width, height, steps = BAR_WIDTH * scale, BAR_HEIGHT * scale, 32
        base = y + 1.5 * TEXT_SIZE * scale
        places = [k / steps for k in range(steps + 1)]
        smooth = gpu.shader.from_builtin("SMOOTH_COLOR")
        batch_for_shader(smooth, "TRI_STRIP", {
            "pos": [(x + share * width, base + top * height) for share in places for top in (0, 1)],
            "color": [weight_colour(share) for share in places for _ in (0, 1)],
        }).draw(smooth)
        blf.position(font, x, y, 0.0)
        blf.draw(font, LARGEST)
        blf.position(font, x + width - blf.dimensions(font, SMALLEST)[0], y, 0.0)
        blf.draw(font, SMALLEST)
        y = base + 1.5 * height
    if state.measuring:
        blf.position(font, x, y, 0.0)
        blf.draw(font, MEASURING)
    blf.disable(font, blf.SHADOW)


def register():
    bpy.types.WindowManager.openclare_show_density = bpy.props.BoolProperty(
        name="Show Density",
        description="Show on the object the size of the faces aimed at, in the colours of Weight Paint: blue where "
        "they are largest, red where they are smallest",
        default=False,
        options={"SKIP_SAVE"},
        update=toggled,
    )
    if not bpy.app.background:
        HANDLES.extend((
            bpy.types.SpaceView3D.draw_handler_add(draw, (), "WINDOW", "POST_VIEW"),
            bpy.types.SpaceView3D.draw_handler_add(draw_legend, (), "WINDOW", "POST_PIXEL"),
        ))


def unregister():
    if bpy.app.timers.is_registered(tick):
        bpy.app.timers.unregister(tick)
    while HANDLES:
        bpy.types.SpaceView3D.draw_handler_remove(HANDLES.pop(), "WINDOW")
    del bpy.types.WindowManager.openclare_show_density
    state.__init__()
    SHADER["made"] = None
