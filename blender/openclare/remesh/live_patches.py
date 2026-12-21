"""Live Patches: the patches the loops of the object close, filled with quads
by the engine at each change of the loops and drawn over the object
(docs/DRAW_ON_MESH.md, G1 and G3).

Where loops cross, where an end stops on a loop and where a loop turns
sharply, the engine cuts them into a graph; a small region they close is a
patch (docs/PATCHES.md): a disk of one border, its sides the runs of its
border between corners, or a ring of two, between two loops one inside the
other. Each patch is filled at once: a grid for four sides, quads round a
pole for three, five and six, a grid on corners put along the border for
two or fewer, rows round a ring, the quads along each edge of about the
size the project asks for, as many on the opposite sides of a grid and on
both borders of a ring. A patch that cannot be filled (more than six sides,
or three borders, say) is drawn red. Nothing is added to the scene until
Make Mesh: the quads are drawn, as the quads along the loops are.

The surface is taken in once per shape, so a change of the loops costs only
the patches: milliseconds. The toggle belongs to the window manager, which
is not saved, as the preview of the hard edges does.
"""

import time

import bpy
import gpu
import numpy
from gpu_extras.batch import batch_for_shader
from mathutils import Vector

from ..base import engine, errors
from ..base.engine import PATCH_STATES
from ..base.mesh_surface import cut_surface
from ..base.viewport import lifted_towards
from . import curves, experimental, loop_rows
from .settings import symmetry_axis

# The colours of the quads: their faces, their edges, and the border of a
# patch left empty.
FACES = (0.35, 0.75, 1.0, 0.18)
EDGES = (0.85, 0.95, 1.0, 0.9)
EMPTY = (1.0, 0.25, 0.2, 0.95)
EDGE_WIDTH = 1.5
EMPTY_WIDTH = 3.0

# What was filled last: for which object and loops (`key`), what the engine
# gave, what went wrong, how long it took, and the engine's surface with the
# surface of the tools it was made from.
STATE = {"key": None, "owner": None, "patched": None, "error": None, "seconds": 0.0, "pending": False,
         "surface": None, "patcher": None}


def is_on(context=None):
    """Whether Live Patches runs: its toggle is on, and the Alpha features
    are shown (it is one of them: hidden, it does nothing)."""
    wm = (context or bpy.context).window_manager
    return experimental.shown(experimental.ALPHA) and bool(getattr(wm, "openclare_live_patches", False))


def key_of(owner):
    """What the patches of `owner` depend on and is cheap to look at: its
    shape, the size asked for, and its loops."""
    return loop_rows.quads_key(owner)


def patcher_of(context, owner):
    """The engine's patcher of `owner` as it is seen: taken in once per
    shape, with the surface the tools draw on."""
    surface = cut_surface(context, owner)
    if STATE["surface"] is not surface:
        positions = numpy.ascontiguousarray(surface.positions, numpy.float32).reshape(-1)
        triangles = numpy.ascontiguousarray(surface.triangles, numpy.uint32).reshape(-1)
        STATE["patcher"] = engine.Patcher(positions.ctypes.data, len(positions) // 3, triangles.ctypes.data,
                                          len(triangles) // 3)
        STATE["surface"] = surface
    return STATE["patcher"]


def fill(context, owner):
    """The patches the loops of `owner` close, filled (`engine.Patched`), in
    the space of the object, mirrors included."""
    drawn, _ = curves.loops_of(owner, symmetry_axis(owner))
    lines = [(points, closed) for points, closed, *_ in drawn]
    size = loop_rows.size_field(context, owner).uniform
    return patcher_of(context, owner).fill(lines, size)


@errors.guarded
def refresh():
    """The timer: the patches of the object shown filled again if its loops
    or its shape changed, and the views redrawn."""
    STATE["pending"] = False
    owner = curves.owner_shown(bpy.context)
    if owner is None or not is_on():
        return None
    key = key_of(owner)
    if key != STATE["key"]:
        began = time.perf_counter()
        try:
            STATE["patched"], STATE["error"] = fill(bpy.context, owner), None
        except Exception as error:  # noqa: BLE001 - said in the panel, tried again at the next change
            STATE["patched"], STATE["error"] = None, f"{type(error).__name__}: {error}"
        STATE["seconds"] = time.perf_counter() - began
        # Read again: the first look at the shape of the object may count a
        # change of it (the preview's generation).
        STATE["key"], STATE["owner"] = key_of(owner), owner.name
        curves.redraw_views()
        redraw_panels()
    return None


def shown(owner):
    """The patches of `owner` as last filled, and the timer asked to fill
    them again if they no longer hold; until it has, those of before, so
    that they do not blink while a loop is dragged."""
    if STATE["key"] == key_of(owner):
        return STATE["patched"]
    if not STATE["pending"]:
        STATE["pending"] = True
        bpy.app.timers.register(refresh, first_interval=0.0)
    return STATE["patched"] if STATE["owner"] == owner.name else None


def counts(patched):
    """How many patches are filled, and why each other one is not, in
    words: (filled, [reasons])."""
    filled = int((patched.states == 0).sum())
    return filled, [PATCH_STATES[state] for state in patched.states if state != 0]


def status_text():
    """What the panel says of Live Patches, or None while it is off."""
    if not is_on():
        return None
    if STATE["error"]:
        return f"Live Patches: {STATE['error']}"
    patched = STATE["patched"]
    if patched is None:
        return "Live Patches: no curves closed yet"
    filled, empty = counts(patched)
    said = f"Live Patches: {filled} filled, {len(patched.quads)} quads"
    if empty:
        reasons = sorted(set(empty))
        said += f"; {len(empty)} empty ({', '.join(reasons)})"
    return said + f", {1000.0 * STATE['seconds']:.0f} ms"


def redraw_panels():
    for window in getattr(bpy.context.window_manager, "windows", ()):
        for area in window.screen.areas if window.screen else ():
            if area.type == "PROPERTIES":
                area.tag_redraw()


def edges_of(quads):
    """The edges of `quads` (m by 4), each once, as pairs of vertices."""
    pairs = numpy.stack([quads, numpy.roll(quads, -1, axis=1)], axis=2).reshape(-1, 2)
    return numpy.unique(numpy.sort(pairs, axis=1), axis=0)


@errors.guarded
def draw_patches():
    """Draws the patches of the object shown in the 3D view, a little
    towards the viewer so that the surface does not hide them: the quads of
    those filled, the border of those left empty."""
    context = bpy.context
    if not is_on(context):
        return
    owner = curves.owner_shown(context)
    view = context.region_data
    if owner is None or view is None or not owner.visible_get():
        return
    patched = shown(owner)
    if patched is None:
        return
    eye = view.view_matrix.inverted().translation
    backwards = view.view_rotation @ Vector((0.0, 0.0, 1.0))
    lift = 0.002 * max(owner.dimensions)

    def placed(points):
        return lifted_towards(points, owner.matrix_world, eye, backwards, view.is_perspective, lift).tolist()

    gpu.state.depth_test_set("LESS_EQUAL")
    gpu.state.blend_set("ALPHA")
    if len(patched.quads):
        positions = placed(patched.positions)
        flat = gpu.shader.from_builtin("UNIFORM_COLOR")
        flat.bind()
        flat.uniform_float("color", FACES)
        triangles = numpy.concatenate([patched.quads[:, [0, 1, 2]], patched.quads[:, [0, 2, 3]]]).tolist()
        batch_for_shader(flat, "TRIS", {"pos": positions}, indices=triangles).draw(flat)
        line = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
        line.bind()
        line.uniform_float("viewportSize", (context.region.width, context.region.height))
        line.uniform_float("lineWidth", EDGE_WIDTH)
        line.uniform_float("color", EDGES)
        batch_for_shader(line, "LINES", {"pos": positions}, indices=edges_of(patched.quads).tolist()).draw(line)
    line = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
    line.bind()
    line.uniform_float("viewportSize", (context.region.width, context.region.height))
    line.uniform_float("lineWidth", EMPTY_WIDTH)
    line.uniform_float("color", EMPTY)
    for state, borders in zip(patched.states, patched.borders):
        for border in borders if state != 0 else ():
            if len(border) > 1:
                strip = placed(numpy.concatenate([border, border[:1]]))
                batch_for_shader(line, "LINE_STRIP", {"pos": strip}).draw(line)
    gpu.state.blend_set("NONE")
    gpu.state.depth_test_set("NONE")


def mesh_of(patched, name):
    """A mesh of the quads of `patched`, named `name`."""
    mesh = bpy.data.meshes.new(name)
    mesh.vertices.add(len(patched.positions))
    mesh.vertices.foreach_set("co", numpy.ascontiguousarray(patched.positions, numpy.float32).reshape(-1))
    count = len(patched.quads)
    mesh.loops.add(4 * count)
    mesh.loops.foreach_set("vertex_index", numpy.ascontiguousarray(patched.quads, numpy.int32).reshape(-1))
    mesh.polygons.add(count)
    mesh.polygons.foreach_set("loop_start", numpy.arange(0, 4 * count, 4, dtype=numpy.int32))
    mesh.polygons.foreach_set("loop_total", numpy.full(count, 4, numpy.int32))
    mesh.update(calc_edges=True)
    mesh.validate()
    return mesh


class OPENCLARE_OT_patches_to_mesh(bpy.types.Operator):
    """Make an object of the quads of the patches the curves close, as Live Patches shows them"""

    bl_idname = "openclare.patches_to_mesh"
    bl_label = "Make Mesh"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return curves.owner_shown(context) is not None

    def execute(self, context):
        owner = curves.owner_shown(context)
        try:
            patched = fill(context, owner)
        except Exception as error:  # noqa: BLE001 - said to the user
            self.report({"ERROR"}, f"The patches could not be filled: {error}")
            return {"CANCELLED"}
        if not len(patched.quads):
            self.report({"WARNING"}, "No patch filled: close a region with the curves")
            return {"CANCELLED"}
        made = bpy.data.objects.new(f"{owner.name} Patches", mesh_of(patched, f"{owner.name} Patches"))
        made.matrix_world = owner.matrix_world.copy()
        for collection in owner.users_collection:
            collection.objects.link(made)
        filled, empty = counts(patched)
        self.report({"INFO"}, f"{made.name}: {len(patched.quads)} quads in {filled} patches"
                    + (f", {len(empty)} left empty" if empty else ""))
        return {"FINISHED"}


def toggled(wm, context):
    STATE["key"] = None
    curves.redraw_views()


@bpy.app.handlers.persistent
@errors.guarded
def file_loaded(*_):
    STATE.update(key=None, owner=None, patched=None, error=None, surface=None, patcher=None, pending=False)


handles = []


def register():
    bpy.types.WindowManager.openclare_live_patches = bpy.props.BoolProperty(
        name="Live Patches",
        description=(
            "Fill with quads, as you draw, the patches the curves close, and show them over the object; "
            "a patch that cannot be filled is drawn red"
        ),
        default=False,
        update=toggled,
    )
    bpy.utils.register_class(OPENCLARE_OT_patches_to_mesh)
    bpy.app.handlers.load_post.append(file_loaded)
    handles.append(bpy.types.SpaceView3D.draw_handler_add(draw_patches, (), "WINDOW", "POST_VIEW"))


def unregister():
    while handles:
        bpy.types.SpaceView3D.draw_handler_remove(handles.pop(), "WINDOW")
    if file_loaded in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(file_loaded)
    if bpy.app.timers.is_registered(refresh):
        bpy.app.timers.unregister(refresh)
    bpy.utils.unregister_class(OPENCLARE_OT_patches_to_mesh)
    del bpy.types.WindowManager.openclare_live_patches
