"""The T-mesh of the last remesh of the object shown, drawn over it in the
3D viewport while the checkbox Patches of Openclare Inspect is on
(`base.inspect`): its rectangles, the patches the quads are laid in, each
filled in a soft colour, with their borders and the cuts of the layout, as
the run showed them while it went (`watching`).

Kept in the file, on the object remeshed (`Object.openclare_tmesh`), from
the last run that made its mesh: a file opened again draws it as it was.
Only what is drawn is kept, each array as the bytes of its numbers: the
positions of the points in 32 bits, the lengths of the lines; the lines
lose the points they bend by less than a thousandth of the size of the
T-mesh (`TOLERANCE`, `simplified`), which a viewport cannot tell; the
rectangles, drawn as cells of four points, two triangles each, keep their
points and one byte a cell, its colour, from which their triangles are
made again (`packed`). No colour of a line, no stage before the layout.
The shapes are read again once per run kept (`STAMP`), not at every
draw."""

import random

import bpy
import numpy
from bpy.app.handlers import persistent
from mathutils import Matrix

from ..base import engine, errors, inspect
from . import results, watching

# The arrays of a shape, by name, with the type their numbers are kept in.
ARRAYS = {"positions": numpy.float32, "indices": numpy.uint32, "counts": numpy.uint32, "values": numpy.float32}
# How far from a line kept a point it loses may be, out of the length of
# the diagonal of the box around the T-mesh.
TOLERANCE = 1e-3
# The two triangles of a cell of four points.
CELL = numpy.array([0, 1, 2, 0, 2, 3], numpy.uint32)
# Changed by each run kept, for the shapes read from the file to be read
# again (`views`); random, so that a file opened again never matches the
# stamp of another's object of the same name.
STAMP = "stamp"
# The views of the T-meshes read from the file, by the name of the object:
# (its stamp, the view that draws them).
views = {}


class OpenclareTmesh(bpy.types.PropertyGroup):
    """The T-mesh of the last remesh of an object that made its mesh: its
    shapes, as ID properties of their own (`keep`), not shown among the
    custom properties of the object."""


def cells_of(count):
    """The triangles of `count` cells of four points, one after the other."""
    return (numpy.arange(count, dtype=numpy.uint32)[:, None] * 4 + CELL).reshape(-1)


def simplified(points, tolerance):
    """Which of the `points` of a line are kept, as a mask: its ends, and
    those without which it would pass further than `tolerance` from one of
    the others (Ramer, Douglas and Peucker)."""
    kept = numpy.zeros(len(points), bool)
    kept[[0, -1]] = True
    spans = [(0, len(points) - 1)]
    while spans:
        first, last = spans.pop()
        if last - first < 2:
            continue
        chord, offsets = points[last] - points[first], points[first + 1:last] - points[first]
        length = chord @ chord
        along = numpy.clip(offsets @ chord / length, 0.0, 1.0) if length > 0 else numpy.zeros(len(offsets))
        distances = numpy.linalg.norm(offsets - along[:, None] * chord, axis=1)
        farthest = int(numpy.argmax(distances))
        if distances[farthest] > tolerance:
            middle = first + 1 + farthest
            kept[middle] = True
            spans += [(first, middle), (middle, last)]
    return kept


def thinned(shape, tolerance):
    """The positions and the lengths of the lines of `shape`, each with the
    points `simplified` keeps."""
    points, counts, ends = shape.positions.astype(numpy.float64), [], 0
    kept = numpy.zeros(len(points), bool)
    for count in shape.counts.tolist():
        if count > 0:
            mask = simplified(points[ends:ends + count], tolerance)
            kept[ends:ends + count] = mask
            counts.append(int(mask.sum()))
        ends += count
    return shape.positions[kept], numpy.array(counts, numpy.uint32)


def packed(how, shape, tolerance=0.0):
    """What is kept of `shape`, drawn as `how`: its arrays as bytes; lines
    `thinned` to `tolerance`; for rectangles drawn as cells of one colour
    each, their points and the colour of each cell alone."""
    item = {"how": how, "path": shape.path}
    arrays = {name: getattr(shape, name) for name in ARRAYS}
    if how == "lines" and shape.counts is not None and tolerance > 0:
        arrays["positions"], arrays["counts"] = thinned(shape, tolerance)
    values, count = arrays["values"], len(shape.positions) // 4
    if (how == "fill" and len(shape.positions) == 4 * count and arrays["indices"] is not None
            and numpy.array_equal(arrays["indices"], cells_of(count)) and values is not None):
        colours = values.reshape(-1, 4)
        if (colours == colours[:, :1]).all() and ((0 <= colours) & (colours < 256)).all():
            item["cells"] = colours[:, 0].astype(numpy.uint8).tobytes()
            arrays = {"positions": arrays["positions"]}
    for name, array in arrays.items():
        if array is not None and len(array):
            item[name] = numpy.ascontiguousarray(array, ARRAYS[name]).tobytes()
    return item


def keep(owner, laid):
    """Keeps in `owner` the T-mesh `laid`, (how, shape) pairs in the space of
    the object (`watching.stop`), in place of any it had."""
    points = numpy.concatenate([shape.positions for _, shape in laid])
    tolerance = TOLERANCE * float(numpy.linalg.norm(points.max(axis=0) - points.min(axis=0))) if len(points) else 0.0
    group = owner.openclare_tmesh
    group["shapes"] = [packed(how, shape, tolerance) for how, shape in laid]
    group[STAMP] = random.randrange(1, 2**31)
    views.pop(owner.name, None)


def unpacked(item):
    """The (how, shape) pair kept as `item` (`packed`)."""
    arrays = {name: numpy.frombuffer(bytes(item[name]), dtype).copy() if name in item else None
              for name, dtype in ARRAYS.items()}
    if "cells" in item:
        cells = numpy.frombuffer(bytes(item["cells"]), numpy.uint8)
        arrays["indices"] = cells_of(len(cells))
        arrays["values"] = numpy.repeat(cells, 4).astype(numpy.float32)
    positions = arrays["positions"]
    positions = numpy.zeros((0, 3), numpy.float32) if positions is None else positions.reshape(-1, 3)
    shape = engine.Shape(item["path"], 0, positions, arrays["indices"], arrays["counts"], arrays["values"],
                         (1.0, 1.0, 1.0))
    return item["how"], shape


def shapes_of(owner):
    """The T-mesh kept in `owner`, as (how, shape) pairs; None if none."""
    group = owner.openclare_tmesh
    if "shapes" not in group:
        return None
    return [unpacked(item) for item in group["shapes"]]


def is_on(context=None):
    """Whether the T-mesh is drawn: Openclare Inspect shows the patches."""
    return inspect.of(context).patches


def laid_for(context):
    """The object shown, the active one or the one the active result was
    made from, and the view that draws the T-mesh it keeps (its `laid`
    are the (how, shape) pairs); None for either if there is none."""
    active = context.active_object
    if active is None:
        return None, None
    owner = results.source_of(active) or active
    stamp = owner.openclare_tmesh.get(STAMP)
    if stamp is None:
        return owner, None
    known = views.get(owner.name)
    if known is None or known[0] != stamp:
        view = watching.View(owner.name)
        view.laid = shapes_of(owner)
        known = views[owner.name] = (stamp, view)
    return owner, known[1]


@errors.guarded
def draw_tmesh():
    context = bpy.context
    # Not over the shapes of a run under way.
    if not is_on(context) or watching.drawing():
        return
    owner, laid = laid_for(context)
    if laid is None or not owner.visible_get():
        return
    region, space = context.region, context.region_data
    if space is None:
        return
    laid.draw_shapes(laid.laid, Matrix(owner.matrix_world), (region.width, region.height), space.view_distance)


def summary(context=None):
    """What the panel says of the T-mesh while it is to be drawn and the
    object shown has none kept; None otherwise."""
    if not is_on(context):
        return None
    _, laid = laid_for(context or bpy.context)
    if laid is None:
        return "Patches: remesh the object to see its T-mesh"
    return None


@persistent
def loaded(_):
    # Another file: the views read from the last one go.
    views.clear()


handles = []


def register():
    bpy.utils.register_class(OpenclareTmesh)
    bpy.types.Object.openclare_tmesh = bpy.props.PointerProperty(type=OpenclareTmesh, options=set())
    bpy.app.handlers.load_post.append(loaded)
    handles.append(bpy.types.SpaceView3D.draw_handler_add(draw_tmesh, (), "WINDOW", "POST_VIEW"))


def unregister():
    while handles:
        bpy.types.SpaceView3D.draw_handler_remove(handles.pop(), "WINDOW")
    if loaded in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(loaded)
    del bpy.types.Object.openclare_tmesh
    bpy.utils.unregister_class(OpenclareTmesh)
    views.clear()
