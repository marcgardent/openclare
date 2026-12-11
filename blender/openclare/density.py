"""Density from Shape: the density the shape calls for, written as a vertex
group to paint on top of."""

import math

import bpy

from . import engine, shown
from .legacy import adopt_preset, adopt_scene_settings
from .objects import object_to_remesh, scale_of, source_of
from .settings import BASE_PRESET, OpenclareSettings, shape_of, smallest_of


# The vertex group Density from Shape writes.
SHAPE_DENSITY = "openclare density"
# Weights are written in steps of this much: one call to Blender per value.
WEIGHT_STEP = 1.0 / 1000.0


def nearest_seen(mesh, seen):
    """For each vertex of `mesh`, the nearest vertex of `seen`, the mesh as
    its modifiers make it: a numpy array, or None when the two have as many
    vertices, each then being its own."""
    import numpy
    from mathutils.kdtree import KDTree

    if len(seen.vertices) == len(mesh.vertices):
        return None
    tree = KDTree(len(seen.vertices))
    for vertex in seen.vertices:
        tree.insert(vertex.co, vertex.index)
    tree.balance()
    return numpy.array([tree.find(vertex.co)[1] for vertex in mesh.vertices])


def weights_from_sizes(sizes, largest, factor):
    """The painted density that makes quads of the edges `sizes` where the
    largest would be `largest`, with a `factor` (Density's Factor, the
    engine's `density_contrast`): one weight per size, from 0 to 1.

    The engine reads a weight w as a density `factor`**w times that of the
    weight 0, per unit of area (sizing.rs, `Demand::measure`): the edge of
    the quads is multiplied by `factor`**(-w / 2), the inverse square root.
    An edge s where the weight 0 has `largest` is then the weight
    w = 2 ln(largest / s) / ln(factor), kept between 0 and 1: no smaller
    than `largest` / sqrt(`factor`) can be painted. A size not known (not a
    number) is the weight 0. The engine takes the least weight painted for
    the weight 0, so only how the weights differ counts."""
    import numpy

    if not factor > 1.0:
        raise engine.EngineError("a Factor of 1 gives the paint no effect: raise it")
    sizes = numpy.nan_to_num(numpy.asarray(sizes, numpy.float64), nan=largest)
    weights = 2.0 * numpy.log(largest / numpy.maximum(sizes, 1e-30)) / math.log(factor)
    return numpy.clip(weights, 0.0, 1.0).astype(numpy.float32)


def write_weights(owner, name, weights):
    """Writes `weights`, one per vertex of `owner`, as its vertex group
    `name`: made if it is not there, emptied first if it is. Weights are
    rounded to `WEIGHT_STEP`, for Blender to be given each value once."""
    import numpy

    group = owner.vertex_groups.get(name)
    everyone = list(range(len(owner.data.vertices)))
    if group is None:
        group = owner.vertex_groups.new(name=name)
    else:
        group.remove(everyone)
    steps = numpy.rint(numpy.asarray(weights, numpy.float64) / WEIGHT_STEP).astype(numpy.int64)
    for step in numpy.unique(steps):
        group.add(numpy.flatnonzero(steps == step).tolist(), float(step * WEIGHT_STEP), "REPLACE")
    return group


class OPENCLARE_OT_density_from_shape(bpy.types.Operator):
    """Experimental. Write the density the shape calls for (Adaptive Size, thin parts) as a vertex group, to paint
    on top in Weight Paint: made the Density, with Adaptive Size switched off for the shape not to count twice"""

    bl_idname = "object.openclare_density_from_shape"
    bl_label = "Density from Shape"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        owner = object_to_remesh(context)
        return owner is not None and source_of(owner) is None and owner.mode != "EDIT"

    def execute(self, context):
        """The shape as it is seen, modifiers applied, is analysed by the engine,
        without any density painted, and its sizes read at each vertex
        as a run would size it: between the sizes asked for (Sizes), the
        largest being the weight 0, or for the number asked for (Number), the
        largest found being the weight 0. They are written as weights
        (`weights_from_sizes`) into the vertex group `SHAPE_DENSITY`, which
        becomes the Density, and Adaptive Size and Quads per Turn, either of
        which would count the bends again, are switched off. Quads Around
        Thin Parts stays as it is: a thin part is a bound on the size, which
        counts once however many times it is given, and keeps what is thinner
        than the Factor can paint. Read again while the group is the Density
        and they are off, the shape is read with the Adaptive Size and the
        Quads per Turn that were switched off."""
        owner = object_to_remesh(context)
        adopt_scene_settings(context.scene)
        settings = owner.openclare
        adopt_preset(settings)
        factor = settings.density_factor
        if factor <= 1.0:
            self.report({"ERROR"}, "openclare: a Factor of 1 gives the paint no effect: raise it")
            return {"CANCELLED"}
        shape, adaptive, turn = shape_read_with(settings)
        try:
            analysis, nearest = analysed(owner, context.evaluated_depsgraph_get(), shape)
        except engine.EngineError as error:
            self.report({"ERROR"}, f"openclare: {error}")
            return {"CANCELLED"}
        sizes, largest = sizes_at_vertices(owner, settings, analysis)
        weights = weights_from_sizes(sizes, largest, factor)
        beyond, enough = unpainted(sizes, largest, factor)
        if nearest is not None:
            weights = weights[nearest]
        write_weights(owner, SHAPE_DENSITY, weights)
        read_with = f"Quads per Turn {turn}" if asks_sizes(settings) else f"Adaptive Size {adaptive:.0f} %"
        switch_shape_off(settings, adaptive, turn)
        self.report({"INFO"}, said_written(read_with, weights, beyond, enough))
        return {"FINISHED"}


def asks_sizes(settings):
    """Whether `settings` ask for sizes, with a largest: not for a number."""
    return settings.target == "SIZE" and settings.largest_quad > 0.0


def shape_read_with(settings):
    """The shape as the engine takes it, and the Adaptive Size and the Quads
    per Turn it is read with: those Density from Shape switched off, when the
    Density is the group it wrote and they are still off."""
    shape = shape_of(settings)
    rewritten = settings.density_group == SHAPE_DENSITY
    adaptive = settings.adaptive_size
    if adaptive == 0.0 and rewritten and settings.shape_adaptive_size > 0.0:
        adaptive = settings.shape_adaptive_size
        shape["adaptivity"] = round(adaptive / 100.0, 6)
    turn = settings.quads_per_turn
    if turn == 0 and rewritten and settings.shape_quads_per_turn > 0:
        turn = settings.shape_quads_per_turn
        shape["quads_a_turn"] = turn
    return shape, adaptive, turn


def analysed(owner, depsgraph, shape):
    """The engine's `Analysis` of `owner` as it is seen, modifiers applied,
    with `shape` and no density painted; and `nearest_seen` of its mesh."""
    import numpy

    evaluated = shown.evaluated(owner, depsgraph)
    mesh = evaluated.to_mesh()
    try:
        mesh.calc_loop_triangles()
        positions = numpy.empty(3 * len(mesh.vertices), numpy.float32)
        mesh.vertices.foreach_get("co", positions)
        triangles = numpy.empty(3 * len(mesh.loop_triangles), numpy.uint32)
        mesh.loop_triangles.foreach_get("vertices", triangles)
        return engine.Analysis(positions, triangles, BASE_PRESET, shape), nearest_seen(owner.data, mesh)
    finally:
        evaluated.to_mesh_clear()


def sizes_at_vertices(owner, settings, analysis):
    """The sizes the shape calls for at each vertex, as a run would size it,
    and the largest, the weight 0: between the sizes asked for (Sizes), or
    for the number asked for (Number), the largest found."""
    import numpy

    if asks_sizes(settings):
        scale = scale_of(owner)
        largest = settings.largest_quad / scale
        sizes, _ = analysis.at_vertices(largest, smallest_of(settings) / scale)
        return sizes, largest
    sizes = analysis.at_vertices_for(settings.quads)
    return sizes, float(numpy.nanmax(sizes)) if numpy.isfinite(sizes).any() else 1.0


def unpainted(sizes, largest, factor):
    """What the shape asks for and the Factor cannot paint, quads smaller
    than the largest over its square root: their share, and the Factor that
    would paint them all."""
    import numpy

    beyond = float(numpy.mean(numpy.nan_to_num(sizes, nan=largest) < 0.999 * largest / math.sqrt(factor)))
    enough = (largest / float(numpy.nanmin(sizes))) ** 2 if beyond > 0.0 else factor
    return beyond, enough


def switch_shape_off(settings, adaptive, turn):
    """The group written made the Density, and Adaptive Size and Quads per
    Turn switched off, kept as `adaptive` and `turn` to read the shape with
    again (`shape_read_with`)."""
    if settings.density_group != SHAPE_DENSITY or settings.adaptive_size > 0.0:
        settings.shape_adaptive_size = adaptive
    if settings.density_group != SHAPE_DENSITY or settings.quads_per_turn > 0:
        settings.shape_quads_per_turn = turn
    settings.density_group = SHAPE_DENSITY
    settings.adaptive_size = 0.0
    settings.quads_per_turn = 0


def said_written(read_with, weights, beyond, enough):
    """What is said of the weights written, read with `read_with`; `beyond`
    and `enough` as `unpainted` gives them."""
    message = (
        f"openclare: '{SHAPE_DENSITY}' written from the shape ({read_with}), "
        f"weights {weights.min():.2f} to {weights.max():.2f}; it is the Density now, and Adaptive Size "
        "and Quads per Turn are off"
    )
    if beyond >= 0.005:
        message += f"; {100.0 * beyond:.0f} % of it asks for smaller quads than the Factor gives"
        if enough <= OpenclareSettings.bl_rna.properties["density_factor"].hard_max:
            message += f" (a Factor of {math.ceil(enough)} would give them all)"
    return message


CLASSES = (OPENCLARE_OT_density_from_shape,)
