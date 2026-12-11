"""Where things are on the screen: the pixel of the region a point of the
object is at (`to_screen`, `screen_of`), the point of the surface under a
pixel (`surface_at`, `hit`, `snapped`, `on_edge`), whether the eye sees a
point (`seen`, `eye_meets`), how long a pixel is where a point is
(`pixel_at`), and what a press takes (`pick`)."""

import mathutils
import numpy
from bpy_extras import view3d_utils

from . import edge_snap, loops, mesh_surface, trace

# The spacing of the points of a stroke, in pixels of the viewport where it
# starts, so that the ribbon follows the mouse however near the eye is
# (`draw`); a point behind the eye takes it from the size of the object.
STEP_PIXELS = 5.0
# In how many rays a side the snap looks across the stroke, as far as its
# radius, and how sharp a crease must be for the stroke to keep to it.
SNAP_RAYS = 5
SNAP_HALVINGS = 8
SNAP_ANGLE = 0.14  # 8 degrees
# How near a press must be to take something, in pixels.
PICK = 12.0


def pixel_at(context, owner, point):
    """How long a pixel of the viewport is at `point`, in the space of
    `owner`, where `point` is."""
    region, view = context.region, context.region_data
    world = owner.matrix_world @ mathutils.Vector(point)
    at = view3d_utils.location_3d_to_region_2d(region, view, world)
    if at is None:
        # Behind the eye: the size of the object says it.
        return mesh_surface.step_of(owner) / STEP_PIXELS
    beside = view3d_utils.region_2d_to_location_3d(region, view, (at.x + 1.0, at.y), world)
    return max((owner.matrix_world.inverted() @ beside - mathutils.Vector(point)).length, 1e-9)


def surface_at(context, owner, tree, mouse):
    """The point of the surface of `owner` under `mouse` (region pixels) and
    its normal, in the space of `owner`; (None, None) off the object."""
    region, view = context.region, context.region_data
    origin = view3d_utils.region_2d_to_origin_3d(region, view, mouse)
    direction = view3d_utils.region_2d_to_vector_3d(region, view, mouse)
    into = owner.matrix_world.inverted()
    start = into @ origin
    toward = (into.to_3x3() @ direction).normalized()
    location, normal, _, _ = tree.ray_cast(start, toward)
    return (None, None) if location is None else (tuple(location), tuple(normal))


def hit(context, owner, tree, mouse):
    """The point of the surface of `owner` under `mouse` (region pixels), in
    the space of `owner`, or None off the object."""
    return surface_at(context, owner, tree, mouse)[0]


def snapped(context, owner, tree, mouse, across, kind, radius):
    """The point of the surface under `mouse`, moved onto the ridge (`kind`
    "RIDGE") or into the valley ("VALLEY") that the rays either side of
    it, along `across` (a unit vector of the screen) as far as `radius`
    pixels, cross; the point under `mouse` if they cross none. The rays
    are as many whatever the radius: a wider one looks for wider creases."""
    samples = []
    for k in range(-SNAP_RAYS, SNAP_RAYS + 1):
        offset = k * radius / SNAP_RAYS
        samples.append(surface_at(context, owner, tree, (mouse[0] + offset * across[0], mouse[1] + offset * across[1])))
    index = trace.crease(samples, kind, SNAP_ANGLE)
    if index is None:
        return samples[SNAP_RAYS][0]
    # The crease is between the rays either side of the one found: looked
    # for by halves, so that on a sharp edge the point is on the edge.

    def sample_at(offset):
        return surface_at(context, owner, tree, (mouse[0] + offset * across[0], mouse[1] + offset * across[1]))

    spacing = radius / SNAP_RAYS
    offset = (index - SNAP_RAYS) * spacing
    edge = trace.edge_between(sample_at, offset - spacing, offset + spacing, SNAP_HALVINGS)
    return samples[index][0] if edge is None else edge


def on_edge(context, owner, tree, mouse, radius):
    """The point of the hard edge of `owner` seen nearest `mouse`, within
    `radius` pixels, that the eye sees (not behind the object), and that
    edge as its pair of vertices: (point, edge) in the space of `owner`; a
    corner of the edges near is taken first, its edge (vertex, vertex). The
    point of the surface under `mouse` and None if no edge is near."""
    region, view = context.region, context.region_data
    found = mesh_surface.hard_edges(context, owner)
    matrix = view.perspective_matrix @ owner.matrix_world
    size = (region.width, region.height)
    for vertex, _ in edge_snap.nearest_corner(found.positions, found.corners, matrix, size, mouse, radius):
        point = tuple(float(x) for x in found.positions[vertex])
        if eye_meets(context, owner, tree, point):
            return point, (vertex, vertex)
    for index, point, _ in edge_snap.nearest_edges(found.positions, found.edges, matrix,
                                                    size, mouse, radius):
        if eye_meets(context, owner, tree, point):
            return point, tuple(int(vertex) for vertex in found.edges[index])
    return hit(context, owner, tree, mouse), None


def eye_meets(context, owner, tree, point):
    """Whether the eye sees `point` of the surface of `owner`: the ray from
    the eye through it meets the surface there first, within 3 pixels."""
    region, view = context.region, context.region_data
    world = owner.matrix_world @ mathutils.Vector(point)
    at = view3d_utils.location_3d_to_region_2d(region, view, world)
    if at is None:
        return False
    found, _ = surface_at(context, owner, tree, at)
    return found is not None and trace.distance(found, point) <= 3.0 * pixel_at(context, owner, point)


def to_screen(context, owner, point):
    """The pixel of the region `point` (of the object) is at, or None."""
    region = context.region
    view = getattr(region, "data", None) or context.region_data
    return view3d_utils.location_3d_to_region_2d(region, view, owner.matrix_world @ mathutils.Vector(point))


def seen(context, owner, tree, point):
    """Whether nothing of the object is before `point`, of its surface."""
    region = context.region
    view = getattr(region, "data", None) or context.region_data
    at = to_screen(context, owner, point)
    if at is None:
        return False
    into = owner.matrix_world.inverted()
    origin = into @ view3d_utils.region_2d_to_origin_3d(region, view, at)
    toward = into.to_3x3() @ view3d_utils.region_2d_to_vector_3d(region, view, at)
    place = tree.ray_cast(origin, toward.normalized())[0]
    gap = (mathutils.Vector(point) - origin).length
    return place is None or (place - origin).length >= gap - 2.0 * mesh_surface.step_of(owner)


def handle_ends(context, owner, loop):
    """Where the two handles of each control point of `loop` end on the
    surface: walked from the point along the surface, so that they are drawn
    and taken on the model (docs/SURFACE_BEZIER.md)."""
    paper = mesh_surface.paper_of(context, owner)
    return [tuple(paper.exp(tuple(control.co), tuple(h - p for h, p in zip(getattr(control, side), control.co)))
                  for side in ("left", "right")) for control in loop.controls]


def screen_of(context, owner, points):
    """The pixels of the region `points` (of the object, an array of n by 3)
    are at, as `to_screen` gives each, all at once: an array of n by 2,
    infinite for a point behind the eye."""
    region = context.region
    view = getattr(region, "data", None) or context.region_data
    matrix = numpy.array(view.perspective_matrix @ owner.matrix_world)
    points = numpy.asarray(points, numpy.float64).reshape(-1, 3)
    clip = points @ matrix[:3, :3].T + matrix[:3, 3]
    depth = points @ matrix[3, :3] + matrix[3, 3]
    screen = numpy.full((len(points), 2), numpy.inf)
    ahead = depth > 0.0
    half = numpy.array((region.width / 2.0, region.height / 2.0))
    screen[ahead] = half + half * clip[ahead, :2] / depth[ahead, None]
    return screen


def pick(context, owner, mouse, what):
    """What a press at `mouse` takes, (kind, loop, control point), kind one
    of POINT, LEFT, RIGHT and LINE, those of `what`: the nearest of the first
    kind that has one near and not hidden. The handles are those of the loop
    edited last. None if there is none. The places are put on the screen all
    at once: the mouse is followed over many loops without a lag."""
    tree = mesh_surface.surface_tree(context, owner)
    items = owner.data.openclare_loops.items
    active = owner.data.openclare_loops.active

    def nearest(found, points):
        if not len(found):
            return None
        at = screen_of(context, owner, points)
        gap = numpy.hypot(at[:, 0] - mouse[0], at[:, 1] - mouse[1])
        near = numpy.flatnonzero(gap <= PICK)
        for index in near[numpy.argsort(gap[near], kind="stable")]:
            if seen(context, owner, tree, tuple(map(float, points[index]))):
                return found[index]
        return None

    if "POINT" in what:
        found, points = [], []
        for k, loop in enumerate(items):
            if not loops.visible(loop):
                continue
            controls = numpy.empty(3 * len(loop.controls), numpy.float32)
            loop.controls.foreach_get("co", controls)
            found += [("POINT", k, n) for n in range(len(loop.controls))]
            points.append(controls.reshape(-1, 3))
        found = nearest(found, numpy.concatenate(points) if points else [])
        if found is not None:
            return found
    if "HANDLE" in what and 0 <= active < len(items) and loops.visible(items[active]):
        closed, count = items[active].closed, len(items[active].controls)
        ends = handle_ends(context, owner, items[active])
        candidates = [((kind, active, n), ends[n][side]) for n in range(count)
                      for side, kind in ((0, "LEFT"), (1, "RIGHT"))
                      if ends[n][side] is not None and (closed or (n, kind) not in ((0, "LEFT"), (count - 1, "RIGHT")))]
        found = nearest([one for one, _ in candidates], numpy.array([end for _, end in candidates]))
        if found is not None:
            return found
    if "LINE" in what:
        # The line between its points too, at quarters: a straight one has few.
        found, lines = [], []
        quarters = numpy.array((0.0, 0.25, 0.5, 0.75))[None, :, None]
        for k, loop in enumerate(items):
            if not loops.visible(loop):
                continue
            points = loops.points_of(loop).astype(numpy.float64)
            starts = points if loop.closed else points[:-1]
            ends = numpy.roll(points, -1, axis=0) if loop.closed else points[1:]
            between = (starts[:, None, :] + quarters * (ends - starts)[:, None, :]).reshape(-1, 3)
            found += [("LINE", k, -1)] * len(between)
            lines.append(between)
        return nearest(found, numpy.concatenate(lines) if lines else [])
    return None
