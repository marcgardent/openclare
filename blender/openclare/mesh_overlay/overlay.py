"""What the tools of the loops draw over the viewport: the loops of the
object shown with the rows of quads along them, the cut of the mirror and,
while the tool is, the side drawn on tinted (`draw_loops`, a handler of the viewport), and what the modes share: the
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

from ..base import errors
from ..base.viewport import lifted_towards
from . import attributes, hooks, loops, mirror, selection, tool_state

# How wide the lines of the loops are drawn, in pixels, and the rows of
# quads along them.
LINE_WIDTH = 3.0
ROW_WIDTH = 1.5
# Red, for quads that cannot be laid and the ends that need a pole.
RED = (0.9, 0.15, 0.15, 1.0)
RED_FILL = (0.9, 0.15, 0.15, 0.3)
END_SIZE = 10.0
# Grey, for a curve one of whose listed attributes is off (`attributes`).
UNUSED = (0.5, 0.5, 0.5, 0.6)
# The colour of a curve with no mark on (`attributes`): a line and nothing
# more.
LINE = (0.0, 0.85, 1.0, 1.0)
# A loop chosen whole (docs/MESH_OVERLAY.md R12), drawn under its line, wider, in
# the colours Blender gives edges selected and the active one.
SELECTED = (1.0, 0.55, 0.1, 1.0)
ACTIVE = (1.0, 0.85, 0.5, 1.0)
SELECTED_WIDTH = 4.0 * LINE_WIDTH
# The curves of an overlay other than the one edited, fainter by this much.
OTHER_ALPHA = 0.45
# The size of the control points drawn, in pixels; the ring of a hard pin
# (`pins`), in blue.
POINT_SIZE = 9.0
PIN_SIZE = POINT_SIZE + 7.0
PINNED = (0.25, 0.6, 1.0, 1.0)


def curve_colour(marked):
    """The colour of a curve with the marks `marked` (`attributes.marks_of`)."""
    return attributes.colour(marked, LINE)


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
    shown = loops.shown_layers(owner.data)
    if not shown:
        return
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
    edited = loops.layer(owner.data)
    if edited.show and tool_on(context, owner):
        # Under the curves: the side of the mirror drawn on, tinted.
        mirror.draw_tint(context, owner)
    for project in shown:
        is_edited = project == edited
        draw_overlay(owner, project, is_edited, places, (eye, backwards, view.is_perspective, lift), shader)
    if not edited.show:
        gpu.state.blend_set("NONE")
        gpu.state.depth_test_set("NONE")
        return
    if owner.visible_get():
        draw_cut(owner, [owner.matrix_world], eye, backwards, view.is_perspective, lift, shader)
    if active is owner:
        # What others draw along the curves (the quads of the remesh, say)
        # while the source is worked on only: a result lies over it, and on
        # it the curves are lines alone.
        for drawn in hooks.drawn_on_curves():
            drawn(owner, places, eye, backwards, view.is_perspective, lift, shader)
    gpu.state.blend_set("NONE")
    gpu.state.depth_test_set("NONE")


def draw_overlay(owner, project, is_edited, places, sight, shader):
    """The curves of the overlay `project` of `owner`, in the colour of their
    marks; those chosen of the overlay edited on a wide band of the colour
    of the selection; those of another overlay fainter."""
    eye, backwards, perspective, lift = sight
    axis = mirror.axis_of(owner, project)
    chosen = selection.chosen(owner) if is_edited else {}
    whole = {k for k, points in chosen.items() if len(points) == len(project.items[k].controls)}
    for k, loop in enumerate(project.items):
        if len(loop.points) < 2 or not loops.visible(loop):
            continue
        lines = [numpy.concatenate([line, line[:1]]) if closed else line
                 for line, _, closed, _ in loops.lines_of(loop, axis)]
        lifted = [lifted_towards(line, matrix, eye, backwards, perspective, lift)
                  for line, matrix in itertools.product(lines, places)]
        if k in whole:
            # Chosen whole: a wide band of the colour of the selection under
            # the line, lighter for the active loop.
            shader.uniform_float("lineWidth", SELECTED_WIDTH)
            shader.uniform_float("color", ACTIVE if k == project.active else SELECTED)
            for line in lifted:
                batch_for_shader(shader, "LINE_STRIP", {"pos": line.tolist()}).draw(shader)
            shader.uniform_float("lineWidth", LINE_WIDTH)
        colour = curve_colour(loops.marks_of(loop)) if attributes.in_use(loop) else UNUSED
        if not is_edited:
            colour = (*colour[:3], colour[3] * OTHER_ALPHA)
        shader.uniform_float("color", colour)
        for line in lifted:
            batch_for_shader(shader, "LINE_STRIP", {"pos": line.tolist()}).draw(shader)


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


def tool_on(context, owner):
    """Whether the Loops tool is the active tool and draws on `owner`."""
    tool = tool_state.active_tool(context)
    return tool is not None and tool.idname == tool_state.LOOPS and tool_state.target(context) is owner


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
    mirror.draw_tint(context, owner)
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
