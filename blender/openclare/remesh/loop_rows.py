"""The rows of quads along the loops (`loop_quads`), as the panel lists them
and the viewport draws them (`overlay`): a row either side of each loop, of
the size the project asks for, `h(p)` (`SizeField`): the sizes the shape
calls for as the engine reads it (`shape_sizes`), one size for the whole
surface until they are ready. Worked out away from the draw, by a timer,
and kept while the loops, the shape and the sizes stay the same."""

import math

import bpy
import numpy
from mathutils import Vector

from ..base import errors, generations, mesh_surface
from ..base.objects import scale_of
from . import curves, loop_quads, shape_sizes, shown
from .results import is_enabled
from .settings import shape_of, symmetry_axis


class SizeField:
    """The size the project asks for, `h(p)`, on the surface of `owner` as it
    is seen, in the units of its mesh: the size the shape calls for at the
    vertex nearest a point (`shape_sizes`), with the number of quads asked
    for as with sizes. Until those are worked out, or if the shape could not
    be measured, one size everywhere, `uniform`: the Largest asked for with
    Sizes, or the edge of as many equal squares as the quads asked for.
    Also the borders of the surface, which crowd the rows of quads as other
    loops do."""

    def __init__(self, context, owner):
        settings = owner.oc1_settings
        evaluated = shown.evaluated(owner, context.evaluated_depsgraph_get())
        mesh = evaluated.data
        scale = scale_of(owner)
        area = numpy.empty(len(mesh.polygons), numpy.float64)
        mesh.polygons.foreach_get("area", area)
        by_size = settings.target == "SIZE" and settings.largest_quad > 0.0
        self.uniform = settings.largest_quad / scale if by_size else math.sqrt(float(area.sum()) / max(settings.quads, 1))
        self.scale = scale
        positions = numpy.empty(3 * len(mesh.vertices), numpy.float64)
        mesh.vertices.foreach_get("co", positions)
        self.positions = positions.reshape(-1, 3)
        sizes = shape_sizes.sizes_of(owner, evaluated, mesh)
        self.error = shape_sizes.error_of(owner, mesh)
        self.sizes = sizes if sizes is not None and len(sizes) == len(mesh.vertices) else None
        if self.sizes is not None:
            self.corners = numpy.empty(len(mesh.loops), numpy.int64)
            mesh.loops.foreach_get("vertex_index", self.corners)
            self.starts = numpy.empty(len(mesh.polygons), numpy.int64)
            mesh.polygons.foreach_get("loop_start", self.starts)
            self.totals = numpy.empty(len(mesh.polygons), numpy.int64)
            mesh.polygons.foreach_get("loop_total", self.totals)
            seen = self.sizes[numpy.isfinite(self.sizes) & (self.sizes > 0.0)]
            self.span = (float(seen.min()), float(seen.max())) if len(seen) else (self.uniform, self.uniform)
        # The borders: the edges of one face, as their middles and directions.
        edges = numpy.empty(len(mesh.loops), numpy.int64)
        mesh.loops.foreach_get("edge_index", edges)
        faces = numpy.bincount(edges, minlength=len(mesh.edges))
        ends = numpy.empty(2 * len(mesh.edges), numpy.int64)
        mesh.edges.foreach_get("vertices", ends)
        ends = ends.reshape(-1, 2)[faces == 1]
        a, b = self.positions[ends[:, 0]], self.positions[ends[:, 1]]
        self.borders = (0.5 * (a + b), b - a)

    def at(self, polygon, point):
        """The size at `point`, on the polygon of that index: that of its
        vertex nearest the point; `uniform` where none is known."""
        if self.sizes is None or polygon is None or not 0 <= polygon < len(self.starts):
            return self.uniform
        start, total = self.starts[polygon], self.totals[polygon]
        vertices = self.corners[start : start + total]
        offsets = self.positions[vertices] - numpy.asarray(point, numpy.float64)
        nearest = vertices[int((offsets * offsets).sum(axis=1).argmin())]
        size = float(self.sizes[nearest])
        return size if math.isfinite(size) and size > 0.0 else self.uniform

    def said(self):
        """The size, in words, in the units of the scene."""
        if self.sizes is not None:
            low, high = self.span
            return f"Quad size {low * self.scale:.4g} to {high * self.scale:.4g}, as the shape calls for"
        if self.error is not None:
            return f"Quad size {self.uniform * self.scale:.4g} everywhere: the shape could not be read ({self.error})"
        return f"Quad size {self.uniform * self.scale:.4g} everywhere, until the shape is read"


# The quads along the loops of the object shown, and the size field they were
# laid with: each kept with what it was made from.
QUADS = {"key": None, "made": None, "pending": False, "field_key": None, "field": None, "owner": None,
         "kept_for": None, "placed_kept": {}, "rows_kept": {}}


def field_key(owner):
    settings = owner.oc1_settings
    return (
        owner.name, settings.target, settings.quads, round(settings.largest_quad, 9), round(settings.smallest_share, 6),
        tuple(sorted(shape_of(settings).items())), settings.density_group, round(settings.density_factor, 6),
        shape_sizes.STATE["done"],
        generations.generation_of(owner.name), len(owner.data.vertices), tuple(round(x, 6) for x in owner.matrix_world.to_scale()),
    )


def quads_key(owner):
    loops_seen = (symmetry_axis(owner),) + tuple(
        (len(loop.points), loop.closed, loop.use, tuple(loop.mirror), round(float(curves.points_of(loop).sum()), 6) if len(loop.points) else 0.0)
        for loop in curves.items(owner)
    )
    return field_key(owner), loops_seen


def size_field(context, owner):
    """The size field of `owner`, made again only when what it depends on
    changed."""
    key = field_key(owner)
    if QUADS["field_key"] != key or QUADS["field"] is None:
        QUADS["field"], QUADS["field_key"] = SizeField(context, owner), key
    return QUADS["field"]


# How far round a station the faces are read for the way the surface faces
# there, as a share of the size of its quads: on a hard edge, the faces of
# both sides, so that the row folds over the edge, one side on each face,
# instead of taking the face found nearest, one or the other at random.
FACING_REACH = 0.1
# A face turned further than this from the nearest one is of another sheet,
# the far side of a thin part, not across the same hard edge.
SAME_SHEET = -0.5
# A corner laid on the nearest place of the surface closer to its station
# than this share of the size has fallen back over a hard edge.
SHORT = 0.9
# The most quads along all the loops of a shape: the loops past them are shown
# without theirs.
MOST = 50_000


def facing(tree, point, normal, reach):
    """The way the surface faces at `point`, `normal` that of the face
    nearest it: the mean of the faces within `reach` that face the same
    side. On a hard edge, between the faces either side."""
    normal = Vector(normal)
    total = Vector(normal)
    for _, other, _, _ in tree.find_nearest_range(Vector(point), reach):
        if other.dot(normal) > SAME_SHEET:
            total += other
    return tuple(total.normalized()) if total.length > 1e-12 else tuple(normal)


def quads_along(context, owner):
    """The quads along each loop of `owner` (`loop_quads.row`), in the order
    of its loops, laid on its surface, those along its mirrors in the list
    "mirrors" of its row; None for a loop the remesh does not follow
    (`sent`). What each line gives is kept with what it was made from, so
    that while one loop is dragged only it, and the rows of the lines it
    comes near, are worked out again."""
    axis = symmetry_axis(owner)
    field = size_field(context, owner)
    tree = mesh_surface.surface_tree(context, owner)
    # Kept for this field and this surface only.
    kept_for = QUADS.get("kept_for")
    if kept_for is None or kept_for[0] is not field or kept_for[1] is not tree:
        QUADS["kept_for"], QUADS["placed_kept"], QUADS["rows_kept"] = (field, tree), {}, {}
    placed_kept, rows_kept = {}, {}

    def laid(points):
        found = [tree.find_nearest(Vector(point)) for point in points]
        at = numpy.array([tuple(hit[0]) if hit[0] is not None else tuple(p) for hit, p in zip(found, points)])
        normals = numpy.array([tuple(hit[1]) if hit[1] is not None else (0.0, 0.0, 1.0) for hit in found])
        return at, normals, [hit[2] for hit in found]

    def walked(stations, corners):
        """The far corners of the quads, from each station toward its
        corner: laid on the nearest place of the surface, unless that falls
        back toward the station, as over a hard edge, where the corner is
        walked on the surface instead, as far, and the quad folds onto the
        face across the edge. The engine's surface is read only then: the
        rows of a smooth shape do without it."""
        out = laid(corners)[0]
        fallen = numpy.linalg.norm(out - stations, axis=1) < SHORT * numpy.linalg.norm(corners - stations, axis=1)
        if fallen.any():
            paper = mesh_surface.paper_of(context, owner)
            for k in numpy.flatnonzero(fallen):
                end = paper.exp(tuple(stations[k]), tuple(corners[k] - stations[k]))
                if end is not None:
                    out[k] = end
        return out

    # Each line: the loop it is of, and where its quads go. A loop the
    # remesh does without has no quads along it, and crowds none of the
    # others.
    placed, of, keys, quads = [], [], [], 0
    for index, loop in enumerate(curves.items(owner)):
        if not curves.sent(loop):
            continue
        for points, _, closed, _ in curves.lines_of(loop, axis):
            points = points.astype(numpy.float64)
            key = (points.tobytes(), closed)
            here = QUADS["placed_kept"].get(key)
            if here is None:
                on, _, polygons = laid(points)
                sizes = numpy.array([field.at(polygon, point) for polygon, point in zip(polygons, on)])
                stations, at, _ = loop_quads.stations(on, sizes, closed)
                stations, normals, _ = laid(stations)
                normals = numpy.array([facing(tree, station, normal, FACING_REACH * size)
                                       for station, normal, size in zip(stations, normals, at)])
                here = (stations, normals, at, closed, loop_quads.tangents(stations, closed))
            placed_kept[key] = here
            quads += len(here[0])
            if quads > MOST:
                here = tuple(part if part is closed else part[:1] for part in here)
            placed.append(here)
            of.append(index)
            keys.append(key)
    made = [None] * len(curves.items(owner))
    for index, here in enumerate(placed):
        stations, normals, at, closed, _ = here
        reach = float(at.max())
        low, high = stations.min(axis=0) - reach, stations.max(axis=0) + reach
        # What lies beyond the box of the stations, grown by the largest
        # size, is farther than any size from them, and crowds none: the
        # others are only their points within it.
        others, near = [], []
        for other, there in enumerate(placed):
            if other != index:
                inside = ((there[0] >= low) & (there[0] <= high)).all(axis=1)
                others.append((there[0][inside], there[4][inside]))
                if inside.any():
                    near.append((keys[other], inside.tobytes()))
        middles, directions = field.borders
        inside = ((middles >= low) & (middles <= high)).all(axis=1)
        if inside.any():
            others.append((middles[inside], directions[inside]))
        key = (keys[index], tuple(near), inside.tobytes())
        row = QUADS["rows_kept"].get(key)
        if row is None:
            row = loop_quads.row(stations, normals, at, closed, others)
            row["left"] = walked(stations, row["left"])
            row["right"] = walked(stations, row["right"])
        rows_kept[key] = row
        row = dict(row, mirrors=[])
        if made[of[index]] is None:
            made[of[index]] = row
        else:
            made[of[index]]["mirrors"].append(row)
    QUADS["placed_kept"], QUADS["rows_kept"] = placed_kept, rows_kept
    return made


@errors.guarded
def refresh():
    """The timer: the quads along the loops of the object shown worked out
    again if what they were made from changed, and the views redrawn."""
    QUADS["pending"] = False
    owner = curves.owner_shown(bpy.context)
    if not is_enabled(owner):
        return None
    key = quads_key(owner)
    if key != QUADS["key"]:
        try:
            QUADS["made"] = quads_along(bpy.context, owner)
        except Exception as error:  # noqa: BLE001 - said once, and not tried again until the loops change
            print(f"openclare: the quads along the curves could not be laid: {type(error).__name__}: {error}")
            QUADS["made"] = None
        QUADS["key"], QUADS["owner"] = key, owner.name
        curves.redraw_views()
    return None


def quads_shown(owner):
    """The quads along the loops of `owner` as they were last worked out,
    and the timer asked to work them out again if they no longer hold.
    Until it has, those of before are shown, so that the quads do not blink
    while a brush moves the loops; None if they were of another object, or if
    `owner` has no Remesh Project: its curves are only lines."""
    if not is_enabled(owner):
        return None
    if QUADS["key"] == quads_key(owner):
        return QUADS["made"]
    if not QUADS["pending"]:
        QUADS["pending"] = True
        bpy.app.timers.register(refresh, first_interval=0.0)
    return QUADS["made"] if QUADS["owner"] == owner.name else None


def red(row):
    """Whether quads along a loop, or along one of its mirrors, cannot be
    laid."""
    return row is not None and any(
        one["red_left"].any() or one["red_right"].any() for one in [row] + row["mirrors"])


def row_text(row):
    """What the panel says of the quads along one loop."""
    if row is None:
        return ""
    said = f"{row['edges']} round" if row["closed"] else f"{row['edges']} along"
    red = int(row["red_left"].sum() + row["red_right"].sum())
    if red:
        said += f", {red} red"
    if row["ends"]:
        said += ", 2 ends"
    return said


def forget():
    """Another file, or the add-on going: the rows kept were of its objects,
    and the timer asked to work them out again is gone with it."""
    QUADS.update(key=None, made=None, pending=False, field_key=None, field=None, kept_for=None, placed_kept={}, rows_kept={})


def unregister():
    shape_sizes.unregister()
    if bpy.app.timers.is_registered(refresh):
        bpy.app.timers.unregister(refresh)
    forget()
