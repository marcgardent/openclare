"""The poles of a retopo project (DT-181): the irregular vertices of the last
result, kept on the mesh of the object it was made from, drawn on it, and
those the artist touched given to the next remesh, which places the others
freely.

A pole is a point in the space of the mesh, a valence (3 or 5), and whether
it was touched: moved, added or pinned by hand. The first remesh of an
object fills its poles; each remesh after keeps the touched ones as they
are and takes the free ones from its result.

The poles are drawn and edited on the result, where they are: the curves
drawn on the object change the next remesh, and with it its poles, so none
is drawn on the object itself.
"""

import bpy

from . import errors, experimental, glyphs

# Colours of the poles drawn: a valence 3 warm, a valence 5 cool; a touched
# one has a light ring round it. A pole of the result is drawn as its own
# edges, coloured from its vertex to `SPOKE_SHARE` of their length, and a
# small circle round it; one moved or added by hand, where the result has
# no vertex yet, as a circle with as many spokes as its valence. Neither is
# a dot, which would be taken for a point of a curve. The radius of the
# circles and of the ring in pixels, the width of the lines, and that of the
# dark outline under them.
COLOURS = {3: (0.95, 0.55, 0.12, 1.0), 5: (0.25, 0.6, 1.0, 1.0)}
RING = (1.0, 1.0, 1.0, 1.0)
OUTLINE = (0.0, 0.0, 0.0, 0.7)
RADIUS, RING_RADIUS = 7.0, 10.0
LINE_WIDTH, OUTLINE_WIDTH = 2.0, 4.0
CIRCLE_SIDES = 20
SPOKE_SHARE = 0.5
CENTRE_RADIUS = 3.5


def redraw_views(_settings=None, _context=None):
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas if window.screen else ():
            if area.type == "VIEW_3D":
                area.tag_redraw()


class OpenclarePole(bpy.types.PropertyGroup):
    """A pole of the project."""

    position: bpy.props.FloatVectorProperty(options=set(), name="Position", size=3, subtype="XYZ")
    valence: bpy.props.IntProperty(options=set(), name="Valence", min=3, max=5, default=3)
    touched: bpy.props.BoolProperty(
        options=set(),
        name="Touched",
        description="Placed by hand: the next remesh has a pole of this valence here",
        update=redraw_views,
    )


class OpenclarePoles(bpy.types.PropertyGroup):
    """The poles of the retopo project of a mesh."""

    items: bpy.props.CollectionProperty(type=OpenclarePole, options=set())
    show: bpy.props.BoolProperty(
        options=set(),
        name="Show Poles",
        description=(
            "Draw the poles on the result, each as its own edges, or a circle with as many spokes as its valence "
            "where it was moved or added by hand: 3 orange, 5 blue, touched ringed"
        ),
        default=True,
        update=redraw_views,
    )


def placed(mesh, stretch=None):
    """The touched poles of `mesh`, as the engine takes them: the point
    (stretched as the positions are, see `stretch_of`) and the valence."""
    import numpy

    poles = []
    for pole in mesh.openclare_poles.items:
        if pole.touched:
            point = numpy.array(pole.position, numpy.float32)
            poles.append((point * numpy.float32(stretch) if stretch is not None else point, pole.valence))
    return poles


def refresh(mesh, made, stretch=None):
    """The poles of `mesh` after a run that `made` its result: the touched
    ones kept as they are, the free ones those of the result. Returns how
    many of the touched ones the result answers."""
    import numpy

    items = mesh.openclare_poles.items
    for index in reversed(range(len(items))):
        if not items[index].touched:
            items.remove(index)
    if made.poles is None:
        return 0
    points, valences, imposed = made.poles
    points = points.reshape(-1, 3)
    if stretch is not None:
        points = points / numpy.asarray(stretch, numpy.float32)
    for point, valence, answers in zip(points, valences, imposed):
        if answers < 0:
            pole = items.add()
            pole.position, pole.valence = tuple(float(x) for x in point), int(valence)
    return len(set(int(k) for k in imposed if k >= 0))


def owner_shown(context):
    """The object whose poles they are: the active one, or the object the
    active result was made from; None if it has none."""
    active = context.active_object
    if active is None:
        return None
    source = getattr(active, "openclare_source", None)
    owner = source if source is not None else active
    if owner.type != "MESH" or not owner.data.openclare_poles.items:
        return None
    return owner


def result_shown(context):
    """The result the poles are drawn and edited on, if its object has
    poles: the holder of the draft or the refined mesh the active object
    shows (see `shown`), or the active object if it is a result of an
    earlier version; None otherwise."""
    from . import shown

    active = context.active_object
    if active is None or active.type != "MESH":
        return None
    held = shown.shown_holder(active)
    if held is not None:
        return held if active.data.openclare_poles.items else None
    source = getattr(active, "openclare_source", None)
    if source is None or source.type != "MESH":
        return None
    return active if source.data.openclare_poles.items else None


# The poles of a result found among its vertices, kept while neither changes:
# the key they were found for, and what `spokes` gives for it. A pole is the
# vertex of its valence nearest to it within `MATCH_SHARE` of the mean edge:
# the engine says where its poles are before the last fitting, which moves
# them a little.
SPOKES = {"key": None, "found": None}
MATCH_SHARE = 0.25


def spokes(result, project):
    """For each pole of `project`, the vertex of `result` it is, as its
    position and the far ends of its spokes, in the space of the mesh:
    `SPOKE_SHARE` of the way along each of its edges; None where the result
    has no vertex of its valence there (a pole moved or added by hand)."""
    import numpy

    mesh = result.data
    key = (mesh.as_pointer(), len(mesh.vertices), len(mesh.edges),
           tuple((tuple(pole.position), pole.valence) for pole in project.items))
    if SPOKES["key"] == key:
        return SPOKES["found"]
    positions = numpy.empty(3 * len(mesh.vertices), numpy.float64)
    mesh.vertices.foreach_get("co", positions)
    positions = positions.reshape(-1, 3)
    edges = numpy.empty(2 * len(mesh.edges), numpy.int64)
    mesh.edges.foreach_get("vertices", edges)
    edges = edges.reshape(-1, 2)
    found = [None] * len(project.items)
    if len(edges):
        valences = numpy.bincount(edges.ravel(), minlength=len(positions))
        reach = MATCH_SHARE * float(numpy.linalg.norm(positions[edges[:, 0]] - positions[edges[:, 1]], axis=1).mean())
        for index, pole in enumerate(project.items):
            candidates = numpy.flatnonzero(valences == pole.valence)
            if not len(candidates):
                continue
            distances = numpy.linalg.norm(positions[candidates] - numpy.array(pole.position), axis=1)
            if distances.min() > reach:
                continue
            vertex = int(candidates[distances.argmin()])
            others = numpy.concatenate((edges[edges[:, 0] == vertex, 1], edges[edges[:, 1] == vertex, 0]))
            centre = positions[vertex]
            found[index] = (tuple(centre), [tuple(centre + SPOKE_SHARE * (positions[other] - centre)) for other in others])
    SPOKES.update(key=key, found=found)
    return found


def star(valence, radius, spokes=True):
    """A pole's mark, in pixels round its centre: the segments of a circle of
    `radius` and, with `spokes`, `valence` spokes from the centre, the first
    upwards. Pairs of (x, y) points, as LINES take them."""
    import math

    turns = [2.0 * math.pi * k / CIRCLE_SIDES for k in range(CIRCLE_SIDES)]
    corners = [(radius * math.sin(turn), radius * math.cos(turn)) for turn in turns]
    lines = [point for k in range(CIRCLE_SIDES) for point in (corners[k], corners[(k + 1) % CIRCLE_SIDES])]
    if spokes:
        for k in range(valence):
            angle = 2.0 * math.pi * k / valence
            lines += [(0.0, 0.0), (radius * math.sin(angle), radius * math.cos(angle))]
    return lines


def hidden_by_tool(context):
    """Whether a tool of the curves (Draw on Mesh, docs/DOM.md) is active:
    the poles are not drawn then, so that they are not taken for its points."""
    from . import draw

    return draw.loop_tool(context) is not None


@errors.guarded
def draw_poles():
    """Draws the poles on the active result, in the 3D view, a little towards
    the viewer so that its surface does not hide them: each pole of the
    result as its own edges, each moved or added by hand as a circle with as
    many spokes as its valence; none while a tool of the curves is active."""
    import gpu
    from gpu_extras.batch import batch_for_shader

    context = bpy.context
    result = result_shown(context)
    # A holder is in no scene: the object that shows it is what is seen.
    if result is None or not context.active_object.visible_get() or not experimental.shown():
        return
    project = result.openclare_source.data.openclare_poles
    view, region = context.region_data, context.region
    if not project.show or view is None or region is None or hidden_by_tool(context):
        return
    from mathutils import Vector

    inverse = view.view_matrix.inverted()
    eye = inverse.translation
    right = inverse.to_3x3() @ Vector((1.0, 0.0, 0.0))
    up = inverse.to_3x3() @ Vector((0.0, 1.0, 0.0))
    # In an orthographic view, every point looks the same way.
    backwards = view.view_rotation @ Vector((0.0, 0.0, 1.0))
    projection = view.window_matrix
    matrix = result.matrix_world
    lift = 0.004 * max(context.active_object.dimensions)
    stars = {valence: star(valence, RADIUS) for valence in (3, 5)}
    centre = star(0, CENTRE_RADIUS, spokes=False)
    ring = star(0, RING_RADIUS, spokes=False)
    outlines, lines, rings = [], {}, []
    for pole, found in zip(project.items, spokes(result, project)):
        ends = found[1] if found is not None else None
        point = matrix @ Vector(found[0] if found is not None else pole.position)
        towards = (eye - point).normalized() if view.is_perspective else backwards
        # The size of a pixel at the depth of the pole, in the space of the
        # scene; the mark is lifted by the ring's radius more, so that a
        # surface curving towards the viewer does not cut it.
        if view.is_perspective:
            depth = max(-(view.view_matrix @ point).z, 1e-6)
            pixel = 2.0 * depth / (projection[0][0] * region.width)
        else:
            pixel = 2.0 / (projection[0][0] * region.width)
        shift = towards * (lift + RING_RADIUS * pixel)
        lifted = point + shift
        flat = centre if ends is not None else stars.get(pole.valence) or star(pole.valence, RADIUS)
        mark = [lifted + right * (x * pixel) + up * (y * pixel) for x, y in flat]
        if ends is not None:
            for end in ends:
                mark += [lifted, matrix @ Vector(end) + shift]
        outlines += mark
        lines.setdefault(pole.valence, []).extend(mark)
        if pole.touched:
            circle = [lifted + right * (x * pixel) + up * (y * pixel) for x, y in ring]
            outlines += circle
            rings += circle

    shader = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
    gpu.state.depth_test_set("LESS_EQUAL")
    gpu.state.blend_set("ALPHA")
    shader.bind()
    shader.uniform_float("viewportSize", (region.width, region.height))
    for width, colour, points in [(OUTLINE_WIDTH, OUTLINE, outlines), (LINE_WIDTH, RING, rings)] + [
        (LINE_WIDTH, COLOURS.get(valence, COLOURS[5] if valence > 4 else COLOURS[3]), points)
        for valence, points in lines.items()
    ]:
        if points:
            shader.uniform_float("lineWidth", width)
            shader.uniform_float("color", colour)
            batch_for_shader(shader, "LINES", {"pos": points}).draw(shader)
    gpu.state.blend_set("NONE")
    gpu.state.depth_test_set("NONE")


class OPENCLARE_OT_poles_free(bpy.types.Operator):
    """Let the next remesh place every pole of this object freely: none is
    touched any more"""

    bl_idname = "object.openclare_poles_free"
    bl_label = "Free All"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        owner = owner_shown(context)
        return owner is not None and any(pole.touched for pole in owner.data.openclare_poles.items)

    def execute(self, context):
        for pole in owner_shown(context).data.openclare_poles.items:
            pole.touched = False
        return {"FINISHED"}


class OPENCLARE_OT_poles_clear(bpy.types.Operator):
    """Forget the poles of this object, touched or not: the next remesh starts
    the project again"""

    bl_idname = "object.openclare_poles_clear"
    bl_label = "Clear"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return owner_shown(context) is not None

    def execute(self, context):
        owner_shown(context).data.openclare_poles.items.clear()
        redraw_views()
        return {"FINISHED"}


# How near the mouse, in pixels, a pole must be drawn for the tool to take it.
PICK_PIXELS = 15.0


def project_of(result):
    """The poles of the object `result` was made from."""
    return result.openclare_source.data.openclare_poles


def under_mouse(context, result, mouse):
    """The index of the pole drawn on `result` the mouse (region pixels) is
    on, or None: among those drawn within `PICK_PIXELS` of it, the nearest
    to the point of the surface under it, so that one on the far side is not
    taken through the object."""
    from bpy_extras import view3d_utils
    from mathutils import Vector

    from . import draw

    region, view = context.region, context.region_data
    hit = draw.hit(context, result, draw.surface_tree(context, result), mouse)
    near = []
    for index, pole in enumerate(project_of(result).items):
        at = view3d_utils.location_3d_to_region_2d(region, view, result.matrix_world @ Vector(pole.position))
        if at is not None and (at - Vector(mouse)).length <= PICK_PIXELS:
            depth = (Vector(pole.position) - Vector(hit)).length if hit is not None else 0.0
            near.append((depth, (at - Vector(mouse)).length, index))
    return min(near)[2] if near else None


def mouse_of(event):
    return (event.mouse_region_x, event.mouse_region_y)


class OPENCLARE_OT_pole_move(bpy.types.Operator):
    """Drag a pole along the surface: the next remesh has a pole of its
    valence where it is let go"""

    bl_idname = "object.openclare_pole_move"
    bl_label = "Move Pole"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return context.area is not None and context.area.type == "VIEW_3D" and result_shown(context) is not None

    def invoke(self, context, event):
        from . import draw

        self.result = result_shown(context)
        self.index = under_mouse(context, self.result, mouse_of(event))
        if self.index is None:
            return {"CANCELLED", "PASS_THROUGH"}
        pole = project_of(self.result).items[self.index]
        self.before = (tuple(pole.position), pole.touched)
        self.tree = draw.surface_tree(context, self.result)
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        from . import draw

        pole = project_of(self.result).items[self.index]
        if event.type == "MOUSEMOVE":
            point = draw.hit(context, self.result, self.tree, mouse_of(event))
            if point is not None:
                pole.position, pole.touched = point, True
                context.region.tag_redraw()
        elif event.type == "LEFTMOUSE" and event.value == "RELEASE":
            pole.touched = True
            return {"FINISHED"}
        elif event.type in {"RIGHTMOUSE", "ESC"}:
            pole.position, pole.touched = self.before
            context.region.tag_redraw()
            return {"CANCELLED"}
        return {"RUNNING_MODAL"}


class OPENCLARE_OT_pole_add(bpy.types.Operator):
    """Place a pole on the surface under the mouse, touched: the next remesh
    has a vertex of this valence there, and balances it with the others"""

    bl_idname = "object.openclare_pole_add"
    bl_label = "Add Pole"
    bl_options = {"REGISTER", "UNDO"}

    valence: bpy.props.IntProperty(name="Valence", min=3, max=5, default=3, options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return context.area is not None and context.area.type == "VIEW_3D" and result_shown(context) is not None

    def invoke(self, context, event):
        from . import draw

        if self.valence not in (3, 5):
            self.report({"ERROR"}, "openclare: a pole has a valence of 3 or 5")
            return {"CANCELLED"}
        result = result_shown(context)
        point = draw.hit(context, result, draw.surface_tree(context, result), mouse_of(event))
        if point is None:
            return {"CANCELLED"}
        pole = project_of(result).items.add()
        pole.position, pole.valence, pole.touched = point, self.valence, True
        redraw_views()
        return {"FINISHED"}


class OPENCLARE_OT_pole_remove(bpy.types.Operator):
    """Remove the pole under the mouse: the next remesh places its poles
    without it"""

    bl_idname = "object.openclare_pole_remove"
    bl_label = "Remove Pole"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return context.area is not None and context.area.type == "VIEW_3D" and result_shown(context) is not None

    def invoke(self, context, event):
        result = result_shown(context)
        index = under_mouse(context, result, mouse_of(event))
        if index is None:
            return {"CANCELLED"}
        project_of(result).items.remove(index)
        redraw_views()
        return {"FINISHED"}


class OPENCLARE_OT_pole_pin(bpy.types.Operator):
    """Pin the pole under the mouse where it is, or let it free: a pinned
    pole is kept by the next remesh, a free one placed again"""

    bl_idname = "object.openclare_pole_pin"
    bl_label = "Pin or Free Pole"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return context.area is not None and context.area.type == "VIEW_3D" and result_shown(context) is not None

    def invoke(self, context, event):
        result = result_shown(context)
        index = under_mouse(context, result, mouse_of(event))
        if index is None:
            return {"CANCELLED"}
        pole = project_of(result).items[index]
        pole.touched = not pole.touched
        return {"FINISHED"}


class OPENCLARE_TL_poles(bpy.types.WorkSpaceTool):
    """The tool in the toolbar: the poles of the last result, edited on it
    before the next remesh."""

    bl_space_type = "VIEW_3D"
    bl_context_mode = "OBJECT"
    bl_idname = "openclare.poles"
    bl_label = "Poles (openclare)"
    bl_description = (
        "Experimental. Edit the poles on the result: drag one along the surface, 3 or 5 to add one "
        "under the mouse, P to pin or free one, X to remove one. Those touched are kept by the next remesh, "
        "which places the others round them"
    )
    bl_icon = glyphs.icon_path("poles")
    bl_widget = None
    bl_keymap = (
        (OPENCLARE_OT_pole_move.bl_idname, {"type": "LEFTMOUSE", "value": "PRESS"}, None),
        (OPENCLARE_OT_pole_add.bl_idname, {"type": "THREE", "value": "PRESS"}, {"properties": [("valence", 3)]}),
        (OPENCLARE_OT_pole_add.bl_idname, {"type": "FIVE", "value": "PRESS"}, {"properties": [("valence", 5)]}),
        (OPENCLARE_OT_pole_pin.bl_idname, {"type": "P", "value": "PRESS"}, None),
        (OPENCLARE_OT_pole_remove.bl_idname, {"type": "X", "value": "PRESS"}, None),
        (OPENCLARE_OT_pole_remove.bl_idname, {"type": "DEL", "value": "PRESS"}, None),
    )

    def draw_settings(context, layout, tool):
        result = result_shown(context)
        if result is None:
            layout.label(text="Select a result of the remesh to edit its poles")
            return
        layout.label(text=summary(project_of(result)))
        layout.prop(project_of(result), "show")
        layout.operator(OPENCLARE_OT_poles_free.bl_idname)


def summary(poles):
    """What the panel says of the poles of a project."""
    items = poles.items
    threes = sum(pole.valence == 3 for pole in items)
    touched = sum(pole.touched for pole in items)
    return f"{len(items)} poles: {threes} of valence 3, {len(items) - threes} of 5; {touched} touched"


CLASSES = (
    OpenclarePole,
    OpenclarePoles,
    OPENCLARE_OT_poles_free,
    OPENCLARE_OT_poles_clear,
    OPENCLARE_OT_pole_move,
    OPENCLARE_OT_pole_add,
    OPENCLARE_OT_pole_remove,
    OPENCLARE_OT_pole_pin,
)

handle = None


def tools(shown):
    """The Poles tool put in the toolbar or taken out: it is experimental
    (see `experimental`)."""
    if shown:
        bpy.utils.register_tool(OPENCLARE_TL_poles, separator=True)
    else:
        bpy.utils.unregister_tool(OPENCLARE_TL_poles)


def register():
    global handle
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Mesh.openclare_poles = bpy.props.PointerProperty(type=OpenclarePoles)
    handle = bpy.types.SpaceView3D.draw_handler_add(draw_poles, (), "WINDOW", "POST_VIEW")


def unregister():
    global handle
    if handle is not None:
        bpy.types.SpaceView3D.draw_handler_remove(handle, "WINDOW")
        handle = None
    del bpy.types.Mesh.openclare_poles
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
