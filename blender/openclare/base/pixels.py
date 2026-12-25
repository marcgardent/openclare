"""Where things are on the screen: the pixel of the region a point of the
object is at (`to_screen`, `screen_of`), the point of the surface under a
pixel (`surface_at`, `hit`, `on_edge`), whether the eye sees a
point (`seen`, `eye_meets`), how long a pixel is where a point is
(`pixel_at`). What a press takes on the curves is in `mesh_overlay.picking`."""

import mathutils
import numpy
from bpy_extras import view3d_utils

from . import edge_snap, mesh_surface, trace

# The spacing of the points of a stroke, in pixels of the viewport where it
# starts, so that the ribbon follows the mouse however near the eye is
# (`draw`); a point behind the eye takes it from the size of the object.
STEP_PIXELS = 5.0
# How near a press must be to take something, in pixels.
PICK = 12.0
# How far apart the two places a pixel is measured between are, in pixels.
PIXELS_APART = 64.0


def pixel_at(context, owner, point):
    """How long a pixel of the viewport is at `point`, in the space of
    `owner`, where `point` is."""
    region, view = context.region, context.region_data
    world = owner.matrix_world @ mathutils.Vector(point)
    at = view3d_utils.location_3d_to_region_2d(region, view, world)
    if at is None:
        # Behind the eye: the size of the object says it.
        return mesh_surface.step_of(owner) / STEP_PIXELS
    # Between two places found the same way, some pixels apart: in an
    # orthographic view, whose eye is far away, each is off by about a pixel,
    # both alike.
    into = owner.matrix_world.inverted()
    here, beside = (into @ view3d_utils.region_2d_to_location_3d(region, view, (at.x + ahead, at.y), world)
                    for ahead in (0.0, PIXELS_APART))
    return max((beside - here).length / PIXELS_APART, 1e-9)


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


def on_edge(context, owner, tree, mouse, radius, given=None):
    """The point of the hard edge of `owner` seen nearest `mouse`, within
    `radius` pixels, that the eye sees (not behind the object), and that
    edge as its pair of vertices: (point, edge) in the space of `owner`; a
    corner of the edges near is taken first, its edge (vertex, vertex). The
    point of the surface under `mouse` and None if no edge is near. `given`
    as for `mesh_surface.hard_edges`."""
    region, view = context.region, context.region_data
    found = mesh_surface.hard_edges(context, owner, given)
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
