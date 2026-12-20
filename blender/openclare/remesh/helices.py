"""The helices of the mesh shown, drawn over it in the 3D viewport while the
checkbox Helices of Openclare Inspect is on (`base.inspect`): its edge loops
that lie beside themselves, the same way round, along a whole turn, however
many quads apart. The engine finds them (`engine.helix_edges`), as its
measure Helix loop edges counts them (docs/GLOSSARY.md).

The mesh shown is the model of the remesh the active object shows, or its
own mesh: a result of an earlier version, an object whose model was
applied, or any mesh of quads. Its helices are found once per shape.
"""

import bpy
import gpu
import numpy
from gpu_extras.batch import batch_for_shader
from mathutils import Vector

from ..base import engine, errors, generations, inspect
from ..base.viewport import lifted_towards
from . import experimental, shown

# A loop that comes back beside itself is a defect: drawn in a warm red,
# wider than the edges of the mesh.
COLOUR = (1.0, 0.3, 0.45, 1.0)
WIDTH = 3.0

# What was found last: for which mesh and shape (`key`), and the vertices of
# the edges on helices with the positions of the mesh.
FOUND = {"key": None, "positions": None, "edges": None}


def is_on(context=None):
    """Whether the helices are drawn: Openclare Inspect shows them, and the
    experimental features are shown (it is one of them)."""
    return experimental.shown() and inspect.of(context).helices


def mesh_shown(owner):
    """The mesh `owner` shows: that of the model of its remesh shown, else
    its own; None for an object that is not a mesh."""
    if owner is None or owner.type != "MESH":
        return None
    held = shown.shown_holder(owner)
    return held.data if held is not None else owner.data


def helices_of(owner, mesh):
    """The positions of `mesh` and its edges on helices (vertex pairs), found
    once per shape; None if it is not a consistently oriented manifold."""
    key = (mesh.as_pointer(), len(mesh.vertices), len(mesh.edges), len(mesh.polygons),
           generations.generation_of(owner.name))
    if FOUND["key"] != key:
        positions = numpy.empty(3 * len(mesh.vertices), numpy.float32)
        mesh.vertices.foreach_get("co", positions)
        sizes = numpy.empty(len(mesh.polygons), numpy.uint32)
        mesh.polygons.foreach_get("loop_total", sizes)
        corners = numpy.empty(len(mesh.loops), numpy.uint32)
        mesh.loops.foreach_get("vertex_index", corners)
        # No quad, no loop: a sculpt of triangles is not handed over.
        quads = bool((sizes == 4).any())
        edges = engine.helix_edges(positions, sizes, corners, len(mesh.edges)) if quads else numpy.empty((0, 2))
        FOUND.update(key=key, positions=positions.reshape(-1, 3), edges=edges)
    return FOUND["positions"], FOUND["edges"]


@errors.guarded
def draw_helices():
    """Draws the edges on helices of the mesh the active object shows, a
    little towards the viewer so that its surface does not hide them."""
    context = bpy.context
    if not is_on(context):
        return
    owner = context.active_object
    view = context.region_data
    mesh = mesh_shown(owner)
    if mesh is None or view is None or owner.mode == "EDIT" or not owner.visible_get():
        return
    positions, edges = helices_of(owner, mesh)
    if edges is None or not len(edges):
        return
    eye = view.view_matrix.inverted().translation
    backwards = view.view_rotation @ Vector((0.0, 0.0, 1.0))
    lift = 0.002 * max(owner.dimensions)
    lifted = lifted_towards(positions[edges.reshape(-1)], owner.matrix_world, eye, backwards, view.is_perspective,
                            lift)
    shader = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
    shader.uniform_float("viewportSize", (context.region.width, context.region.height))
    shader.uniform_float("lineWidth", WIDTH)
    shader.uniform_float("color", COLOUR)
    gpu.state.depth_test_set("LESS_EQUAL")
    gpu.state.blend_set("ALPHA")
    batch_for_shader(shader, "LINES", {"pos": lifted.tolist()}).draw(shader)
    gpu.state.blend_set("NONE")
    gpu.state.depth_test_set("NONE")


def summary(context=None):
    """What the panel says of the helices drawn, or None while they are not."""
    if not is_on(context):
        return None
    owner = (context or bpy.context).active_object
    mesh = mesh_shown(owner)
    if mesh is None or owner.mode == "EDIT":
        return None
    _, edges = helices_of(owner, mesh)
    if edges is None:
        return "Helices: the mesh is not a manifold"
    return f"Helices: {len(edges)} of {len(mesh.edges)} edges"


handles = []


def register():
    handles.append(bpy.types.SpaceView3D.draw_handler_add(draw_helices, (), "WINDOW", "POST_VIEW"))


def unregister():
    while handles:
        bpy.types.SpaceView3D.draw_handler_remove(handles.pop(), "WINDOW")
    FOUND.update(key=None, positions=None, edges=None)
