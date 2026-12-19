"""Quad Picker, the eyedropper beside Largest: the size of the quads chosen
by eye, on the object, as a colour picker chooses a colour. A press draws a
square on the face under the mouse, of the size asked for now; dragging sizes
it, its edge under the mouse, and releasing makes its side the Largest. A
click that does not drag leaves the square drawn: a press on its edge takes it
up again, a press elsewhere draws it there, of the same size; Enter keeps it
as it is. Esc, the right button or the eyedropper again leaves the size as it
was.

The view turns meanwhile, and no key is held: Emulate 3 Button Mouse keeps
Alt + drag to orbit.

The square is flat, in the plane of the face, in the units of the scene: its
sides are the length shown, whatever the surface does round it, and fainter
where it hides them. Its edges run along the edge of a face of four sides,
else along the axis of the object that the face follows best.
"""

import blf
import bpy
import gpu
import mathutils
from bpy_extras import view3d_utils
from gpu_extras.batch import batch_for_shader

from ..base import errors, mesh_surface, viewport
from ..base.objects import object_to_remesh
from . import shown
from .settings import size_of_quads

COLOUR = (1.0, 0.75, 0.2, 1.0)
# How much of the square is drawn where the surface hides it.
HIDDEN = 0.5
FILL = 0.18
# How far the mouse moves, in pixels, before a press is a drag.
DRAG_PIXELS = 4.0


class Square:
    """A square on the surface of `owner`: its centre, its two directions and
    its normal (unit vectors) and the length of its side, in the scene."""

    def __init__(self, owner, centre, normal, along, size):
        self.owner, self.key, self.size = owner.name, placed_key(owner), size
        self.centre, self.normal = centre, normal
        self.u = (along - normal * along.dot(normal)).normalized()
        self.v = normal.cross(self.u)

    def held(self, owner):
        """Whether it still is on `owner`: the same object, shape and place."""
        return owner is not None and self.owner == owner.name and self.key == placed_key(owner)

    def reached(self, point):
        """The side that brings an edge of the square to `point` of its plane."""
        offset = point - self.centre
        return 2.0 * max(abs(offset.dot(self.u)), abs(offset.dot(self.v)))

    def resize(self, size):
        self.size = size

    def corners(self):
        half = 0.5 * self.size
        return [self.centre + half * (a * self.u + b * self.v) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


# What the eyedropper under way is about: the name of the object, whether one
# is under way, and the square drawn, or None.
STATE = {"owner": "", "on": False, "square": None}
HANDLES = []
# Who is told a size was picked (the owner, the side), and that the picker is
# over, however it ended: the dialog of Enable Remesh Project shuts for it and
# opens again after (`setup`).
PICKED, ENDED = [], []
# What turns the view, which the eyedropper lets through.
VIEW_KEYS = {"HOME", "NDOF_MOTION", "MIDDLEMOUSE", "WHEELUPMOUSE", "WHEELDOWNMOUSE", "WHEELINMOUSE", "WHEELOUTMOUSE",
             "TRACKPADPAN", "TRACKPADZOOM", "MOUSEROTATE", "MOUSESMARTZOOM", "NUMPAD_PERIOD", "ACCENT_GRAVE"} | {
                 f"NUMPAD_{k}" for k in range(10)}


def placed_key(owner):
    """What tells `owner` moved or is another mesh under the square. Not the
    changes counted by the preview: a setting of the panel counts as one."""
    return tuple(round(x, 6) for row in owner.matrix_world for x in row), len(owner.data.vertices)


def size_in_force(context, owner):
    """The side a square has before it is sized: the Largest asked for now,
    or, before there is one, the edge of as many equal squares as Quads."""
    given = owner.openclare.largest_quad
    return given if given > 0.0 else size_of_quads(owner, context.evaluated_depsgraph_get())


def along_face(owner, mesh, polygon, normal):
    """The direction in the scene of the edges of a square on the face of
    index `polygon` of `mesh`, where the surface faces `normal`."""
    matrix = owner.matrix_world.to_3x3()
    if polygon is not None and polygon < len(mesh.polygons) and len(mesh.polygons[polygon].vertices) == 4:
        a, b = (mesh.vertices[index].co for index in mesh.polygons[polygon].vertices[:2])
        edge = matrix @ (b - a)
        if edge.cross(normal).length > 1e-6 * edge.length > 0.0:
            return edge
    axes = [matrix.col[k].normalized() for k in range(3)]
    return max(axes, key=lambda axis: axis.cross(normal).length)


def square_at(context, owner, origin, direction, size):
    """The square of that size on the face the ray of the scene meets, or
    None off the object."""
    into = owner.matrix_world.inverted()
    location, normal, polygon, _ = mesh_surface.surface_tree(context, owner).ray_cast(
        into @ origin, (into.to_3x3() @ direction).normalized())
    if location is None:
        return None
    # A normal goes to the scene by the inverse transpose.
    normal = (into.to_3x3().transposed() @ normal).normalized()
    if normal.dot(direction) > 0.0:
        normal = -normal
    mesh = shown.evaluated(owner, context.evaluated_depsgraph_get()).data
    return Square(owner, owner.matrix_world @ location, normal, along_face(owner, mesh, polygon, normal), size)


def on_plane(square, origin, direction):
    """Where the ray meets the plane of the square, or None if it does not."""
    slope = direction.dot(square.normal)
    # Seen edge on, the plane is met anywhere: no size is read of it.
    if abs(slope) < 0.02:
        return None
    reach = (square.centre - origin).dot(square.normal) / slope
    return origin + reach * direction


def current():
    """The object and the square drawn on it, or None for either."""
    owner, square = bpy.data.objects.get(STATE["owner"]), STATE["square"]
    return owner, square if square is not None and square.held(owner) else None


def on_edge(region, view, square, mouse):
    """Whether `mouse` (pixels of the region) is on the outline."""
    seen = [view3d_utils.location_3d_to_region_2d(region, view, point) for point in square.corners()]
    for a, b in zip(seen, seen[1:] + seen[:1]):
        if a is None or b is None:
            continue
        near, along = mathutils.geometry.intersect_point_line(mouse, a, b)
        near = a if along < 0.0 else b if along > 1.0 else near
        if (mathutils.Vector(mouse) - mathutils.Vector(near[:2])).length <= 0.5 * viewport.BRUSH_PIXELS:
            return True
    return False


def view_under(window, x, y):
    """The region of the 3D viewport at that place of the window; None over
    anything else, the panels that lie on the viewport too."""
    for area in window.screen.areas:
        if area.type != "VIEW_3D":
            continue
        over = [region for region in area.regions if region.width > 1 and region.height > 1
                and region.x <= x < region.x + region.width and region.y <= y < region.y + region.height]
        if over and all(region.type == "WINDOW" for region in over):
            return over[0]
    return None


def ray(region, x, y):
    """The ray of the scene under that place of the window."""
    mouse = (x - region.x, y - region.y)
    return (view3d_utils.region_2d_to_origin_3d(region, region.data, mouse),
            view3d_utils.region_2d_to_vector_3d(region, region.data, mouse))


def apply(settings, size):
    """The side picked, made the Largest asked for."""
    settings.largest_quad = size
    settings.target = "SIZE"


def redraw():
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type in {"VIEW_3D", "PROPERTIES"}:
                area.tag_redraw()


class OPENCLARE_OT_quad_size(bpy.types.Operator):
    """Pick the largest quad on the object: press on a face and drag to size a quad there, release to keep its size;
    Esc leaves the size as it was"""

    bl_idname = "object.openclare_quad_size"
    bl_label = "Pick Quad Size"
    bl_options = {"UNDO", "INTERNAL"}

    @classmethod
    def poll(cls, context):
        owner = object_to_remesh(context)
        return owner is not None and owner.mode == "OBJECT"

    def invoke(self, context, event):
        owner = object_to_remesh(context)
        if STATE["on"]:
            # One is under way: pressed again, it stops.
            STATE["on"] = False
            redraw()
            return {"CANCELLED"}
        if not owner.visible_get():
            self.report({"WARNING"}, f"openclare: '{owner.name}' is hidden: show it to pick a size on it")
            return {"CANCELLED"}
        STATE.update(owner=owner.name, on=True, square=None)
        # The view of the drag under way, or None.
        self.region = None
        context.window.cursor_modal_set("EYEDROPPER")
        context.workspace.status_text_set("Press on a face and drag to size a quad    Release: use its size    Esc: cancel")
        context.window_manager.modal_handler_add(self)
        redraw()
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        owner, square = current()
        if not STATE["on"] or owner is None or owner.mode != "OBJECT":
            self.stop(context)
            return {"CANCELLED"}
        if self.region is not None:
            return self.drag(context, event)
        region = view_under(context.window, event.mouse_x, event.mouse_y)
        if event.type in {"RET", "NUMPAD_ENTER"} and event.value == "PRESS" and square is not None:
            return self.finish(context, owner, square)
        if event.value == "PRESS" and (event.type == "ESC" or event.type == "RIGHTMOUSE" and region is not None):
            self.stop(context)
            return {"CANCELLED"}
        if event.type == "LEFTMOUSE" and region is not None and not (event.alt or event.ctrl or event.shift):
            if event.value == "PRESS":
                self.press(context, event, region, owner, square)
            return {"RUNNING_MODAL"}
        # The view turned and the panels used as usual; the other keys would
        # act on the object.
        if region is None or event.type in VIEW_KEYS or event.type in {"MOUSEMOVE", "INBETWEEN_MOUSEMOVE", "TIMER"}:
            return {"PASS_THROUGH"}
        if event.type == "LEFTMOUSE" and event.alt:
            return {"PASS_THROUGH"}
        return {"RUNNING_MODAL"}

    def press(self, context, event, region, owner, square):
        mouse = (event.mouse_x - region.x, event.mouse_y - region.y)
        self.before = square
        self.grabbed = square is not None and on_edge(region, region.data, square, mouse)
        if self.grabbed:
            self.old_size = square.size
        else:
            size = square.size if square is not None else size_in_force(context, owner)
            square = square_at(context, owner, *ray(region, event.mouse_x, event.mouse_y), size)
            if square is None:
                return
            STATE["square"] = square
        self.region, self.start, self.moved = region, (event.mouse_x, event.mouse_y), False
        redraw()

    def drag(self, context, event):
        square = STATE["square"]
        if event.type == "MOUSEMOVE":
            mouse = (event.mouse_x, event.mouse_y)
            self.moved = self.moved or viewport.distance_2d(mouse, self.start) >= DRAG_PIXELS
            point = on_plane(square, *ray(self.region, *mouse)) if self.moved else None
            size = square.reached(point) if point is not None else 0.0
            if size > 0.0:
                square.resize(size)
                redraw()
        elif event.type == "LEFTMOUSE" and event.value == "RELEASE":
            self.region = None
            if self.moved:
                # A square sized: its side is the size.
                return self.finish(context, bpy.data.objects.get(STATE["owner"]), square)
        elif event.type in {"ESC", "RIGHTMOUSE"} and event.value == "PRESS":
            # This drag only is dropped.
            if self.grabbed:
                square.resize(self.old_size)
            STATE["square"], self.region = self.before, None
            redraw()
        return {"RUNNING_MODAL"}

    def finish(self, context, owner, square):
        apply(owner.openclare, square.size)
        for hook in list(PICKED):
            hook(owner, square.size)
        self.report({"INFO"}, f"openclare: largest quad {length_text(context, square.size)}")
        self.stop(context)
        return {"FINISHED"}

    def cancel(self, context):
        self.stop(context)

    def stop(self, context):
        STATE.update(owner="", on=False, square=None)
        self.region = None
        if context.window is not None:
            context.window.cursor_modal_restore()
        if context.workspace is not None:
            context.workspace.status_text_set(None)
        redraw()
        for hook in list(ENDED):
            hook(context)


def draw_button(layout, settings):
    """The Largest and the eyedropper beside it."""
    row = layout.row(align=True)
    row.prop(settings, "largest_quad")
    row.operator(OPENCLARE_OT_quad_size.bl_idname, text="", icon="EYEDROPPER", depress=STATE["on"])


def length_text(context, length):
    units = context.scene.unit_settings
    if units.system == "NONE":
        return f"{length:.4g}"
    return bpy.utils.units.to_string(units.system, "LENGTH", length * units.scale_length, precision=4,
                                     split_unit=False)


@errors.guarded
def draw_square():
    """The square over the surface: whole where it is seen, faint where the
    surface hides it."""
    context = bpy.context
    square = current()[1]
    if square is None or context.region_data is None:
        return
    line = square.corners()
    identity = mathutils.Matrix.Identity(4)
    viewport.draw_stroke(context, identity, line, True, COLOUR, width=3.0)
    gpu.state.blend_set("ALPHA")
    gpu.state.depth_test_set("NONE")
    edge = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
    edge.bind()
    edge.uniform_float("viewportSize", (context.region.width, context.region.height))
    edge.uniform_float("lineWidth", 1.5)
    edge.uniform_float("color", COLOUR[:3] + (HIDDEN,))
    batch_for_shader(edge, "LINE_LOOP", {"pos": line}).draw(edge)
    fill = gpu.shader.from_builtin("UNIFORM_COLOR")
    fill.bind()
    fill.uniform_float("color", COLOUR[:3] + (FILL,))
    batch_for_shader(fill, "TRI_FAN", {"pos": line}).draw(fill)
    gpu.state.blend_set("NONE")


@errors.guarded
def draw_size():
    """The size beside the square, and the keys."""
    context = bpy.context
    square = current()[1]
    if square is None or context.region_data is None:
        return
    seen = [view3d_utils.location_3d_to_region_2d(context.region, context.region_data, point)
            for point in square.corners()]
    seen = [point for point in seen if point is not None]
    if not seen:
        return
    font, scale = 0, context.preferences.system.ui_scale
    x, y = max(point.x for point in seen) + 10.0, sum(point.y for point in seen) / len(seen)
    blf.enable(font, blf.SHADOW)
    blf.shadow(font, 3, 0.0, 0.0, 0.0, 0.8)
    blf.color(font, *COLOUR)
    blf.size(font, 15.0 * scale)
    blf.position(font, x, y, 0.0)
    blf.draw(font, length_text(context, square.size))
    blf.size(font, 11.0 * scale)
    blf.position(font, x, y - 16.0 * scale, 0.0)
    blf.draw(font, "Drag, release: use this size   Esc: drop")
    blf.disable(font, blf.SHADOW)


def register():
    bpy.utils.register_class(OPENCLARE_OT_quad_size)
    HANDLES.extend((
        bpy.types.SpaceView3D.draw_handler_add(draw_square, (), "WINDOW", "POST_VIEW"),
        bpy.types.SpaceView3D.draw_handler_add(draw_size, (), "WINDOW", "POST_PIXEL"),
    ))


def unregister():
    while HANDLES:
        bpy.types.SpaceView3D.draw_handler_remove(HANDLES.pop(), "WINDOW")
    bpy.utils.unregister_class(OPENCLARE_OT_quad_size)
    STATE.update(owner="", on=False, square=None)
