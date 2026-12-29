"""What a run of the engine is given (`EngineInput`), read from Blender
beforehand, and the run itself, which touches nothing of Blender."""

import copy
import ctypes

import bpy
import numpy

from ..base import engine
from ..base.objects import stretch_of
from . import experimental
from .settings import asks_sizes, contrast_of, of_cage, output_of, painted_by, shape_of, sizes_of


# The attribute the weights of a vertex group are copied into, to be read
# whole (`weights_of`).
WEIGHTS = "openclare_weights"


def weights_of(evaluated, mesh, name):
    """The weights of the vertex group `name` on `mesh`, the evaluated mesh
    of the object `evaluated`: one 32-bit float per vertex, 0 where the group
    has nothing.

    Blender's Python reads a vertex group one vertex at a time, a second per
    million vertices; geometry nodes read it as an attribute. A copy of
    `mesh` is given a node that stores the group in an attribute of its
    own, read at once, and everything made for it is taken away."""
    if evaluated.vertex_groups.get(name) is None:
        raise engine.EngineError(f"the object has no vertex group named '{name}'")
    nodes = bpy.data.node_groups.new("openclare weights", "GeometryNodeTree")
    copied = mesh.copy()
    holder = bpy.data.objects.new("openclare weights", copied)
    scene = bpy.data.scenes.new("openclare weights")
    try:
        nodes.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
        nodes.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
        given, made = nodes.nodes.new("NodeGroupInput"), nodes.nodes.new("NodeGroupOutput")
        group = nodes.nodes.new("GeometryNodeInputNamedAttribute")
        group.data_type = "FLOAT"
        group.inputs["Name"].default_value = name
        store = nodes.nodes.new("GeometryNodeStoreNamedAttribute")
        store.data_type, store.domain = "FLOAT", "POINT"
        store.inputs["Name"].default_value = WEIGHTS
        nodes.links.new(given.outputs[0], store.inputs["Geometry"])
        nodes.links.new(group.outputs["Attribute"], store.inputs["Value"])
        nodes.links.new(store.outputs["Geometry"], made.inputs[0])
        holder.modifiers.new("openclare weights", "NODES").node_group = nodes
        # In a scene of its own: the scene of the object is not evaluated
        # again, which would free `mesh`.
        scene.collection.objects.link(holder)
        with bpy.context.temp_override(scene=scene, view_layer=scene.view_layers[0]):
            depsgraph = bpy.context.evaluated_depsgraph_get()
        stored = holder.evaluated_get(depsgraph)
        read = stored.to_mesh()
        try:
            attribute = read.attributes.get(WEIGHTS)
            if attribute is None or len(attribute.data) != len(mesh.vertices):
                raise engine.EngineError(f"the weights of the vertex group '{name}' could not be read")
            weights = numpy.empty(len(mesh.vertices), numpy.float32)
            attribute.data.foreach_get("value", weights)
        finally:
            stored.to_mesh_clear()
    finally:
        bpy.data.objects.remove(holder)
        bpy.data.scenes.remove(scene)
        bpy.data.meshes.remove(copied)
        bpy.data.node_groups.remove(nodes)
    return weights


def in_place(mesh):
    """Whether the arrays of `mesh` sit in memory the way the engine reads
    them: packed floats for the positions, packed integers for the corners.
    True of Blender since 4.0; checked here on a few values rather than
    assumed, since nothing promises it."""
    def at(pointer, kind, index):
        return ctypes.cast(pointer, ctypes.POINTER(kind))[index]

    last = len(mesh.vertices) - 1
    positions = mesh.vertices[0].as_pointer()
    for index in {0, last // 2, last}:
        if any(at(positions, ctypes.c_float, 3 * index + k) != mesh.vertices[index].co[k] for k in range(3)):
            return False
    corner_vertices = mesh.loops[0].as_pointer()
    last = len(mesh.loops) - 1
    if any(at(corner_vertices, ctypes.c_int32, i) != mesh.loops[i].vertex_index for i in {0, last // 2, last}):
        return False
    triangles = mesh.loop_triangles[0].as_pointer()
    last = len(mesh.loop_triangles) - 1
    return all(
        at(triangles, ctypes.c_int32, 3 * i + k) == mesh.loop_triangles[i].loops[k]
        for i in {0, last // 2, last}
        for k in range(3)
    )


def engine_settings_of(original, evaluated, source, weights=True):
    """What the engine is given for the object `original` with its settings:
    the settings on top of `BASE_PRESET`, and the weights of the density
    painted, if any, on `source`, the mesh of `evaluated`, `original` as it
    is seen; none without `weights`, for a mesh that is not the source (its
    forms). A size asked for with no largest is the number of faces: no size
    is made up for it."""
    settings = experimental.effective(original.oc1_settings)
    engine_settings = {"quads": settings.quads, **shape_of(settings)}
    if asks_sizes(settings):
        # Lengths of the scene, where the engine is given the mesh as the
        # object holds it: before its scale, when the same along all axes.
        largest, smallest = sizes_of(settings)
        # A scale that differs along the axes is applied to the mesh itself.
        uniform = stretch_of(original) is None
        scale = sum(abs(factor) for factor in original.matrix_world.to_scale()) / 3.0 if uniform else 1.0
        scale = scale or 1.0
        del engine_settings["quads"]
        engine_settings["largest_quad"] = largest / scale
        engine_settings["smallest_quad"] = smallest / scale
    if settings.symmetry != "NONE":
        engine_settings["symmetry"] = settings.symmetry.lower()
    if output_of(settings) == "TRIANGLES":
        engine_settings["method"] = "triangles"
    if output_of(settings) == "NGONS":
        engine_settings["faces"] = "ngons"
    if of_cage(settings):
        # Read by the C interface, which hands the chain to the engine.
        engine_settings["chain"] = "slices"
    density = None
    if painted_by(settings) and weights:
        density = weights_of(evaluated, source, painted_by(settings))
        engine_settings["density_contrast"] = contrast_of(settings)
    return engine_settings, density


class EngineInput:
    """What a run of the engine is given, read from Blender beforehand: the
    run itself touches nothing of Blender, and can go on in a thread of its
    own when the arrays are copies."""


def engine_input(
    source, preset, settings, density=None, copy=False, stretch=None, curves=(), creases=False, asked=None,
    curve_marks=(), poles=(), materials=None, hard=(),
):
    """The `EngineInput` of `quads_of`. With `copy`, the arrays of `source`
    are copied out, so that the run does not depend on `source` living as
    long as it does; otherwise they are read in place where they can be.
    `stretch`, if given, the three factors the positions are multiplied by
    (see `stretch_of`), which copies them, and the curves with them.
    `asked` is what more the engine is to give, for an add-on that includes
    this one (see `extend`). `poles` are the poles placed by hand, as
    `poles.placed` gives them. `materials` are those of the slots of the
    object, where they are not those of `source`. `hard` are the hard edges found,
    as `curves.hard_of` gives them."""
    source.calc_loop_triangles()
    vertices, corners, triangles = len(source.vertices), len(source.loops), len(source.loop_triangles)
    if triangles == 0:
        raise engine.EngineError("the object has no faces")
    if not copy and stretch is None and in_place(source):
        # Blender's own arrays, read where they are: nothing is copied here.
        addresses = (
            source.vertices[0].as_pointer(), source.loop_triangles[0].as_pointer(), source.loops[0].as_pointer()
        )
        kept = None
    else:
        # A Blender that lays its meshes out otherwise: copy them out the
        # documented way.
        kept = (
            numpy.empty(3 * vertices, numpy.float32),
            numpy.empty(3 * triangles, numpy.int32),
            numpy.empty(corners, numpy.int32),
        )
        source.vertices.foreach_get("co", kept[0])
        source.loop_triangles.foreach_get("loops", kept[1])
        source.loops.foreach_get("vertex_index", kept[2])
        if stretch is not None:
            kept[0].reshape(-1, 3)[:] *= stretch
        addresses = tuple(array.ctypes.data for array in kept)
    if materials is None:
        materials = source.materials
    # The slot of each triangle, one that is not there read as the last, as
    # Blender draws it. All of one, the engine is told of none.
    groups = numpy.empty(triangles, numpy.int32)
    source.loop_triangles.foreach_get("material_index", groups)
    groups = numpy.clip(groups, 0, max(len(materials) - 1, 0)).astype(numpy.uint32)
    given = EngineInput()
    given.one_material = int(groups[0])
    if (groups == groups[0]).all():
        groups = None
    else:
        # The lines of edges along the borders of the materials are those of
        # Computed Mesh Overlay, curves as the others.
        settings = {**settings, "group_lines": "false"}
    given.counts = (vertices, triangles, corners)
    given.addresses, given.kept, given.groups = addresses, kept, groups
    given.preset, given.settings, given.density, given.curves = preset, settings, density, list(curves)
    given.curve_marks, given.poles = list(curve_marks), list(poles)
    given.hard = hard
    given.creases, given.asked = creases, dict(asked or {})
    given.stretch = stretch
    # The forms the remesh is decided on, as `forms.given_of` gives them, or
    # None: then on the source itself.
    given.forms = None
    if stretch is not None:
        given.curves = [(curve[0] * numpy.float32(stretch), *curve[1:]) for curve in curves]
        given.hard = [end * numpy.float32(stretch) for end in hard]
    # The materials the faces of the result take, kept as references: those of
    # the file. The ones an evaluated mesh has are Blender's own copies, freed
    # at a later update of the scene, which a mesh of the file must not hold.
    given.materials = [None if material is None else material.original for material in materials]
    return given


def engine_run(given, on_stage=None, on_shape=None, stages=(), hurry=None, on_count=None):
    """Runs the engine on an `EngineInput`; `on_stage` as in `quads_of`;
    `on_shape`, `stages`, `hurry` and `on_count` as in `engine.remesh`. Nothing of
    Blender is touched: with copied arrays, this can run in a thread of its
    own. With forms given, the remesh is decided on them, made here if
    they are not held, and the quads laid on the source."""
    vertices, triangles, corners = given.counts
    on_forms = None
    if given.forms is not None:
        # Here, not at the top: the forms are made of an `EngineInput` too.
        from .forms import made_of

        positions, _, made = made_of(given.forms)
        on_forms = (positions, made)
    return engine.remesh(
        given.addresses[0], vertices, given.addresses[1], triangles, given.addresses[2], corners, given.preset,
        given.settings, given.density, on_stage, creases=given.creases,
        curves=given.curves, groups=given.groups, curve_edges=bool(given.curve_marks),
        poles=given.poles, on_shape=on_shape, stages=stages, hurry=hurry, on_count=on_count, forms=on_forms,
        hard=given.hard,
        **given.asked,
    )


def drafted(given):
    """`given`, as the draft is run: the same, its loops left as the lengths
    make them. Closing them is most of the time a run takes, and all it
    changes is helices into rings: the draft shows the rest, the quads and
    their sizes, early. Nor is the layout done again where its map folds
    or lets go of a line (`draft`): a shape whose map folds whatever is
    tried took minutes of tries before its draft came."""
    draft = copy.copy(given)
    draft.settings = {**given.settings, "close_loops": "false", "draft": "true"}
    return draft
