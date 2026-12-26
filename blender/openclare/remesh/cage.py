"""What Apply makes of a SubD cage (docs/DENSITY.md, DEN-30): the cage itself
with Blender's Subdivision Surface, in place of the faces it subdivides to.

The object shows its cage subdivided by the modifier "openclare Show"
(`shown`), which Blender's own Apply bakes: a mesh sixteen times heavier,
that is no longer a cage. A handler sees it as soon as it is there, puts the
cage in the mesh and adds the modifier that subdivides it as it was seen.
Nothing is made nor removed but that modifier: this runs in a handler of the
depsgraph, where a datablock added or freed may be left dangling.

Undo and redo bring back the mesh as Apply left it, with no such update: they
are looked at too. The Undo of Apply is one step.
"""

import bmesh
import bpy
import numpy

from ..base import errors
from . import shown
from .edges import array_of, edge_keys

# How many of the edges along the subdivided line of an edge of the cage are
# to be sharp for it to be: half of them.
SHARP_SHARE = 0.5


def subdivided(obj, levels=2):
    """`obj`, a cage, with the Subdivision Surface modifier it is made for:
    as many `levels` in the viewport and for the render, its creases used."""
    modifier = obj.modifiers.new("Subdivision", "SUBSURF")
    modifier.levels = modifier.render_levels = levels
    modifier.use_creases = True


def cage_applied(owner):
    """The cage `owner` held, if its mesh is that cage subdivided, as Apply
    leaves it; None otherwise."""
    if owner.type != "MESH" or not owner.is_editable or owner.mode != "OBJECT":
        return None
    held = shown.holder(owner, "Refined")
    if held is None or shown.modifier_of(owner) is not None:
        return None
    levels = shown.levels_of(held.data)
    if not levels or shown.counts_of(owner.data) != shown.counts_of(held.data, levels):
        return None
    return held.data


def lines_of(cage, levels):
    """The edges the subdivision makes along each edge of `cage`, as pairs of
    vertices: Blender numbers the vertices of the cage first, then those on
    its edges, edge by edge."""
    ends = array_of(cage, "ends").reshape(-1, 2).astype(numpy.int64)
    steps = 2 ** levels
    between = len(cage.vertices) + (steps - 1) * numpy.arange(len(ends))[:, None] + numpy.arange(steps - 1)
    line = numpy.concatenate((ends[:, :1], between, ends[:, 1:]), axis=1)
    return numpy.stack((line[:, :-1], line[:, 1:]), axis=2)


def sharp_lines(mesh, cage, levels):
    """Which edges of `cage` have a sharp line in `mesh`, the cage
    subdivided."""
    lines = lines_of(cage, levels)
    of_mesh, wanted = edge_keys(mesh, lines)
    sharp = numpy.isin(wanted, of_mesh[array_of(mesh, "sharp")]).reshape(lines.shape[:2])
    return sharp.mean(axis=1) >= SHARP_SHARE


def restore(owner, cage):
    """Puts `cage` in the mesh of `owner`, which is it subdivided, shaded as
    it is, and has a modifier subdivide it."""
    mesh, levels = owner.data, shown.levels_of(cage)
    sharp = sharp_lines(mesh, cage, levels)
    smooth = bool(len(mesh.polygons)) and mesh.polygons[0].use_smooth
    made = bmesh.new()
    try:
        made.from_mesh(cage)
        for face in made.faces:
            face.smooth = smooth
        for edge, marked in zip(made.edges, sharp.tolist()):
            edge.smooth = edge.smooth and not marked
        made.to_mesh(mesh)
    finally:
        made.free()
    mesh.update()
    subdivided(owner, levels)


def restore_applied(owners):
    for owner in owners:
        cage = cage_applied(owner)
        if cage is not None:
            restore(owner, cage)


@bpy.app.handlers.persistent
@errors.guarded
def updated(_scene, depsgraph):
    """An object whose cage was just applied."""
    restore_applied({update.id.original for update in depsgraph.updates
                     if update.is_updated_geometry and isinstance(update.id, bpy.types.Object)})


@bpy.app.handlers.persistent
@errors.guarded
def stepped(*_):
    """An undo or a redo that came to a cage just applied."""
    restore_applied(bpy.data.objects)


HANDLERS = (
    (bpy.app.handlers.depsgraph_update_post, updated),
    (bpy.app.handlers.undo_post, stepped),
    (bpy.app.handlers.redo_post, stepped),
)


def register():
    for handlers, handler in HANDLERS:
        handlers.append(handler)


def unregister():
    for handlers, handler in HANDLERS:
        if handler in handlers:
            handlers.remove(handler)
