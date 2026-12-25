"""What the panel Density does (docs/DENSITY.md): the density the shape calls
for written as a vertex group to paint on (Make Editable), the group read
picked, Weight Paint opened on it, and back to the shape. The settings are
those of `settings`, what they ask for at each vertex is measured by
`shape_sizes`, the panel is `density_panel` and Show Density is
`density_drawn`."""

import math
import zlib

import bpy
import numpy

from ..base import engine, generations
from ..base.objects import object_to_remesh, scale_of
from . import forms, setup, shape_sizes, shown
from .edges import array_of
from .results import is_enabled, source_of
from .settings import OpenclareSettings, adapts, asks_sizes, automatic, contrast_of, decimating, painted_by


# The vertex group Make Editable writes; Blender numbers it where the object
# has one of that name.
GROUP = "Density"
# Weights are written in steps of this much: one call to Blender per value.
WEIGHT_STEP = 1.0 / 1000.0
# What tells the mesh of each object the same (`signature_of`), with the
# count of its changes it was read at, by its `session_uid`.
SIGNATURES = {}


def has(owner):
    """Whether `owner` has the panel Density: it comes and goes with
    openclare."""
    return owner is not None and is_enabled(owner) and source_of(owner) is None and not setup.asking(owner)


# The paint, and the mesh it was made on (DEN-22).


def signature_of(owner):
    """What tells the shape of the mesh of `owner` the same: its vertices and
    faces, not its weights. Read once for each change of the object."""
    generation, found = generations.generation_of(owner.name), SIGNATURES.get(owner.session_uid)
    if found is None or found[0] != generation:
        mesh = owner.data
        said = [len(mesh.vertices), len(mesh.polygons)]
        said += [zlib.crc32(array_of(mesh, name)) for name in ("positions", "corner_vertices")]
        found = SIGNATURES[owner.session_uid] = generation, " ".join(map(str, said))
    return found[1]


def painted_on(owner):
    """The vertex group read was written or picked: on the mesh as it is."""
    if isinstance(owner, bpy.types.Object) and owner.type == "MESH":
        settings = owner.oc1_settings
        # Read again: the mesh may have changed with nothing told of it yet.
        SIGNATURES.pop(owner.session_uid, None)
        settings.density_painted_on = signature_of(owner) if settings.density_group else ""


def changed_since(owner):
    """Whether the mesh of `owner` changed since the vertex group read was
    written or picked."""
    settings = owner.oc1_settings
    return bool(painted_by(settings) and settings.density_painted_on
                and settings.density_painted_on != signature_of(owner))


def forget():
    """Another file: the signatures were of the objects of the one before."""
    SIGNATURES.clear()


# What Make Editable writes.


def nearest_seen(mesh, seen):
    """For each vertex of `mesh`, the nearest vertex of `seen`, the mesh as
    its modifiers make it: a numpy array, or None when the two have as many
    vertices, each then being its own."""
    if len(seen.vertices) == len(mesh.vertices):
        return None
    return shape_sizes.nearest_of(*(array_of(one, "positions").reshape(-1, 3) for one in (seen, mesh)))


def weights_from_sizes(sizes, largest, factor):
    """The painted density that makes quads of the edges `sizes` where the
    largest would be `largest`, with a `factor` (the engine's
    `density_contrast`: the Factor, or by size what takes the Largest to the
    Smallest): one weight per size, from 0 to 1.

    The engine reads a weight w as a density `factor`**w times that of the
    weight 0, per unit of area (sizing.rs, `Demand::measure`): the edge of
    the quads is multiplied by `factor`**(-w / 2), the inverse square root.
    An edge s where the weight 0 has `largest` is then the weight
    w = 2 ln(largest / s) / ln(factor), kept between 0 and 1: no smaller
    than `largest` / sqrt(`factor`) can be painted. A size not known (not a
    number) is the weight 0, and so are they all with a factor of 1."""
    if not factor > 1.0:
        return numpy.zeros(len(sizes), numpy.float32)
    sizes = numpy.nan_to_num(numpy.asarray(sizes, numpy.float64), nan=largest)
    weights = 2.0 * numpy.log(largest / numpy.maximum(sizes, 1e-30)) / math.log(factor)
    return numpy.clip(weights, 0.0, 1.0).astype(numpy.float32)


def write_weights(owner, name, weights):
    """Writes `weights`, one per vertex of `owner`, as a new vertex group
    named after `name`. Weights are rounded to `WEIGHT_STEP`, for Blender to
    be given each value once. Returns the group."""
    group = owner.vertex_groups.new(name=name)
    steps = numpy.rint(numpy.asarray(weights, numpy.float64) / WEIGHT_STEP).astype(numpy.int64)
    for step in numpy.unique(steps):
        group.add(numpy.flatnonzero(steps == step).tolist(), float(step * WEIGHT_STEP), "REPLACE")
    return group


def unpainted(sizes, largest, factor):
    """What the shape asks for and the Factor cannot paint, faces smaller
    than the largest over its square root: their share, and the Factor that
    would paint them all."""
    beyond = float(numpy.mean(numpy.nan_to_num(sizes, nan=largest) < 0.999 * largest / math.sqrt(factor)))
    enough = (largest / float(numpy.nanmin(sizes))) ** 2 if beyond > 0.0 else factor
    return beyond, enough


def range_of(owner, sizes):
    """The largest of the `sizes` at the vertices of `owner`, the weight 0,
    and how many times more faces the weight 1 gets: by size, the Largest and
    the Smallest asked for; by number, the largest found and the Factor; and
    for Decimate, which has no Factor, what takes the largest found to the
    smallest."""
    settings = owner.oc1_settings
    if asks_sizes(settings):
        return settings.largest_quad / scale_of(owner), contrast_of(settings)
    known = sizes[numpy.isfinite(sizes)]
    if not len(known):
        raise engine.EngineError("nothing could be measured on the shape")
    largest = float(known.max())
    return largest, (largest / float(known.min())) ** 2 if decimating(settings) else settings.density_factor


def make_editable(owner, depsgraph):
    """Writes the density Auto reads on `owner` into a new vertex group, made
    the active one, and goes to Manual with it. Returns what is to be said:
    where the shape asks for smaller faces than the Factor can give, on what
    share of the object and the Factor that would do (DEN-20); None if
    nothing is."""
    settings = owner.oc1_settings
    evaluated = shown.evaluated(owner, depsgraph)
    mesh = evaluated.data
    sizes = shape_sizes.sizes_now(owner, evaluated, mesh)
    largest, factor = range_of(owner, sizes)
    if not asks_sizes(settings) and not decimating(settings) and factor <= 1.0:
        raise engine.EngineError("a Factor of 1 gives the paint no effect: raise it")
    weights, by_number = weights_from_sizes(sizes, largest, factor), not asks_sizes(settings)
    said = said_beyond(*unpainted(sizes, largest, factor)) if by_number and not decimating(settings) else None
    nearest = nearest_seen(owner.data, mesh)
    group = write_weights(owner, GROUP, weights if nearest is None else weights[nearest])
    owner.vertex_groups.active = group
    settings.density_group, settings.density_mode = group.name, "MANUAL"
    # The group written changed no shape.
    painted_on(owner)
    return said


def said_beyond(beyond, enough):
    """What is said of the share `beyond` of the object whose shape asks for
    smaller faces than the Factor allows, `enough` being the Factor that
    would do; None where next to nothing does."""
    if beyond < 0.005:
        return None
    most = OpenclareSettings.bl_rna.properties["density_factor"].hard_max
    message = f"The shape asks for smaller faces than the Factor allows on {100.0 * beyond:.0f} % of the object"
    if enough > most:
        return f"{message}: that takes a Factor of {math.ceil(enough):,}, more than the most, {most:.0f}"
    return f"{message}: that takes a Factor of {math.ceil(enough)}"


# The operators.


def usable(cls, context):
    """The object shown, if its density can be changed now; None
    otherwise."""
    owner = object_to_remesh(context)
    return owner if has(owner) and owner.is_editable and adapts(owner.oc1_settings) else None


class OPENCLARE_OT_make_density_editable(bpy.types.Operator):
    """Write the density read from the shape into a new vertex group, to paint on it"""

    bl_idname = "object.openclare_make_density_editable"
    bl_label = "Make Editable"
    bl_options = {"REGISTER", "UNDO", "INTERNAL"}

    @classmethod
    def poll(cls, context):
        owner = usable(cls, context)
        if owner is None or not automatic(owner.oc1_settings):
            return False
        if owner.mode == "EDIT":
            cls.poll_message_set("Leave Edit Mode first")
            return False
        if not owner.data.is_editable:
            cls.poll_message_set("The mesh is linked from another file")
            return False
        if forms.stale(owner):
            cls.poll_message_set("Make the Forms first: the density is read on them")
            return False
        return True

    def execute(self, context):
        owner = object_to_remesh(context)
        try:
            said = make_editable(owner, context.evaluated_depsgraph_get())
        except engine.EngineError as error:
            self.report({"ERROR"}, f"openclare: {error}")
            return {"CANCELLED"}
        name = owner.oc1_settings.density_group
        self.report({"WARNING"} if said else {"INFO"}, said or f"openclare: density written in the vertex group {name}")
        return {"FINISHED"}


class OPENCLARE_OT_pick_density(bpy.types.Operator):
    """Read the density from this vertex group. Nothing is written in it"""

    bl_idname = "object.openclare_pick_density"
    bl_label = "Read a Vertex Group"
    bl_options = {"REGISTER", "UNDO", "INTERNAL"}

    group: bpy.props.StringProperty(name="Vertex Group", options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return usable(cls, context) is not None

    def execute(self, context):
        owner = object_to_remesh(context)
        if self.group not in owner.vertex_groups:
            self.report({"ERROR"}, f"openclare: the object has no vertex group named {self.group}")
            return {"CANCELLED"}
        owner.vertex_groups.active = owner.vertex_groups[self.group]
        owner.oc1_settings.density_group, owner.oc1_settings.density_mode = self.group, "MANUAL"
        return {"FINISHED"}


class OPENCLARE_OT_density_auto(bpy.types.Operator):
    """Read the density from the shape again. The vertex group stays on the object"""

    bl_idname = "object.openclare_density_auto"
    bl_label = "Back to Auto"
    bl_options = {"REGISTER", "UNDO", "INTERNAL"}

    @classmethod
    def poll(cls, context):
        owner = usable(cls, context)
        return owner is not None and not automatic(owner.oc1_settings)

    def execute(self, context):
        object_to_remesh(context).oc1_settings.density_mode = "AUTO"
        return {"FINISHED"}


class OPENCLARE_OT_paint_density(bpy.types.Operator):
    """Paint the density in Weight Paint: red where the faces are smallest"""

    bl_idname = "object.openclare_paint_density"
    bl_label = "Weight Paint"
    bl_options = {"REGISTER", "UNDO", "INTERNAL"}

    @classmethod
    def poll(cls, context):
        owner = usable(cls, context)
        if owner is None or owner.mode == "WEIGHT_PAINT":
            return False
        if painted_by(owner.oc1_settings) not in owner.vertex_groups:
            cls.poll_message_set("Pick a vertex group first")
            return False
        if not owner.visible_get():
            cls.poll_message_set("The object is hidden")
            return False
        return True

    def execute(self, context):
        owner = object_to_remesh(context)
        # Its own mesh is painted, not a model of its remesh.
        shown.ensure_source(owner)
        owner.vertex_groups.active = owner.vertex_groups[painted_by(owner.oc1_settings)]
        # Blender tells it as a change of geometry: it is none.
        generations.settings_written(owner)
        context.view_layer.objects.active = owner
        bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
        return {"FINISHED"}


CLASSES = (OPENCLARE_OT_make_density_editable, OPENCLARE_OT_pick_density, OPENCLARE_OT_density_auto,
           OPENCLARE_OT_paint_density)
