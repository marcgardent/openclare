"""The size of face asked for at each vertex, `h(p)`, as the engine sizes a
run (`engine.Analysis`, docs/CURVE_EDITING.md, CUR-12): what the rows of
quads along the curves are laid with (`loop_rows`), so that they grow smaller
where the quads of the result will, in bends and round thin parts, with a
number asked for as with a size; what Show Density draws (`density_drawn`)
and Make Editable paints (`density`). It is read on the Forms while the object
has some up to date, else on the object, and is always given at the vertices
of the object as it is seen.

Measuring the shape takes seconds on a big mesh: it is done in a thread of
its own, once for each shape and each setting of the shape, and kept.
Reading it for a number or for sizes is quicker, and is done in the thread
too. Until the sizes are ready, `sizes_of` gives None and the rows take one
size for the whole surface; when they are, the views are redrawn and the rows
laid again."""

import threading

import bpy
import numpy
from mathutils.kdtree import KDTree

from ..base import engine, errors, generations
from ..base.objects import scale_of, stretch_of
from . import curves, forms, place
from .request import weights_of
from .settings import BASE_PRESET, asks_sizes, contrast_of, painted_by, shape_of, sizes_of as asked_sizes, squares_of


# How often the thread is looked at while it works, in seconds.
INTERVAL = 0.2

# The shape measured last and what it was measured for; the sizes read of
# it last and what they were read for; why the last measure failed, for
# the shape it was of; the thread at work, if any; and how many measures
# and readings have come in, which tells the rows that the sizes changed.
STATE = {
    "shape_key": None, "measure": None, "reading_key": None, "sizes": None, "error": None, "thread": None,
    "done": 0,
}


class Given:
    """What the engine measures an object from, copied out of Blender for a
    thread to use: the `positions` and the `triangles` of the shape read, the
    object or its forms, as the engine is given them; the settings of the
    `shape`; the weights painted (`density`), one per vertex `seen`, or None;
    `seen` and `on_source`, where the vertices of the object as it is seen
    and those of the forms are, in the space of the object, None without
    forms; and how long a unit of the mesh is for the engine (`unit`)."""

    def __init__(self, positions, triangles, shape, density, unit, seen=None, on_source=None):
        self.positions, self.triangles, self.shape, self.density = positions, triangles, shape, density
        self.unit, self.seen, self.on_source = unit, seen, on_source


class Measure:
    """What the shape of `given` calls for, measured by the engine: on any
    thread, touching nothing of Blender."""

    def __init__(self, given):
        self.unit, self.nearest, density = given.unit, None, given.density
        if given.on_source is not None:
            self.nearest = nearest_of(given.on_source, given.seen)
            if density is not None:
                density = density[nearest_of(given.seen, given.on_source)]
        self.analysis = engine.Analysis(given.positions, given.triangles, BASE_PRESET, given.shape, density)

    def read(self, reading):
        """The size at each vertex of the object as it is seen for `reading`,
        in the units of its mesh."""
        if reading[0] == "sizes":
            sizes = self.analysis.at_vertices(reading[1], reading[2])[0]
        else:
            sizes = self.analysis.at_vertices_for(reading[1])
        return (sizes if self.nearest is None else sizes[self.nearest]) / self.unit


def nearest_of(points, places):
    """For each of `places`, the index of the nearest of `points`, both n by
    3."""
    tree = KDTree(len(points))
    for index, point in enumerate(points.tolist()):
        tree.insert(point, index)
    tree.balance()
    return numpy.fromiter((tree.find(place)[1] for place in places.tolist()), numpy.int64, len(places))


def shape_key(owner, mesh):
    """What the measure of `owner` depends on, `mesh` being its mesh as it
    is seen: its shape, the Forms it is read on, the settings of the shape
    and the density painted."""
    settings = owner.oc1_settings
    painted = painted_by(settings)
    holder, stretch = forms.held(owner), stretch_of(owner)
    return (
        owner.name, generations.generation_of(owner.name), len(mesh.vertices), len(mesh.polygons),
        holder.get(forms.STAMP, holder.name) if holder is not None else None,
        None if stretch is None else tuple(round(float(one), 6) for one in stretch),
        tuple(sorted(shape_of(settings).items())),
        (painted, round(contrast_of(settings), 6)) if painted else None,
    )


def unit_of(owner):
    """How long a unit of the mesh of `owner` is for the engine: it is given
    the mesh as the object holds it, or, scaled otherwise along each axis,
    as it is in the scene."""
    return 1.0 if stretch_of(owner) is None else scale_of(owner)


def reading_of(owner):
    """What the sizes are read for, in the units the engine is given: the
    largest and the smallest with a size asked for, else the number."""
    settings = owner.oc1_settings
    if asks_sizes(settings):
        scale = scale_of(owner) if stretch_of(owner) is None else 1.0
        largest, smallest = asked_sizes(settings)
        return ("sizes", largest / scale, smallest / scale)
    return ("number", squares_of(settings))


def given_of(owner, evaluated, mesh):
    """The `Given` of `owner`, `mesh` being the mesh of `evaluated`, `owner`
    as it is seen."""
    settings, stretch = owner.oc1_settings, stretch_of(owner)
    seen = numpy.empty(3 * len(mesh.vertices), numpy.float32)
    mesh.vertices.foreach_get("co", seen)
    seen = seen.reshape(-1, 3)
    shape, density, painted = shape_of(settings), None, painted_by(settings)
    if painted:
        density = weights_of(evaluated, mesh, painted)
        shape["density_contrast"] = contrast_of(settings)
    holder = forms.held(owner)
    if holder is not None:
        positions, on_source, triangles = forms.arrays_of(holder, stretch)
        return Given(positions, triangles, shape, density, unit_of(owner), seen, on_source)
    mesh.calc_loop_triangles()
    triangles = numpy.empty(3 * len(mesh.loop_triangles), numpy.uint32)
    mesh.loop_triangles.foreach_get("vertices", triangles)
    return Given(seen if stretch is None else seen * stretch, triangles, shape, density, unit_of(owner))


def sizes_of(owner, evaluated, mesh):
    """The size asked for at each vertex of `mesh`, the mesh of `evaluated`,
    `owner` as it is seen, in the units of its mesh, a numpy array, not a
    number where nothing could be measured. None while they are being worked
    out, which this starts if nothing is at work, and when the shape could
    not be measured."""
    shape, reading = shape_key(owner, mesh), reading_of(owner)
    if STATE["shape_key"] == shape and (STATE["reading_key"] == reading or STATE["error"] is not None):
        return STATE["sizes"]
    if STATE["thread"] is not None:
        # When it is done the rows are laid again, and ask again.
        return None
    measure = STATE["measure"] if STATE["shape_key"] == shape else None
    try:
        given = None if measure is not None else given_of(owner, evaluated, mesh)
    except engine.EngineError as error:
        STATE.update(shape_key=shape, measure=None, reading_key=reading, sizes=None, error=str(error))
        return None
    start(shape, reading, measure, given)
    return None


def sizes_now(owner, evaluated, mesh):
    """The same, waited for: for an operator. `engine.EngineError` if the
    shape could not be measured."""
    sizes = sizes_of(owner, evaluated, mesh)
    # What is at work first may be of another shape.
    while sizes is None and STATE["thread"] is not None:
        wait()
        sizes = sizes_of(owner, evaluated, mesh)
    if sizes is None:
        raise engine.EngineError(STATE["error"] or "the shape could not be measured")
    return sizes


def start(shape, reading, measure, given):
    """The measure of `given`, unless `measure` holds already, and its
    sizes for `reading`, worked out in a thread that touches nothing of
    Blender; a timer takes them in when it is done (`taken_in`)."""

    def work():
        made = measure
        try:
            if made is None:
                made = Measure(given)
            thread.done = (shape, reading, made, made.read(reading), None)
        except engine.EngineError as error:
            thread.done = (shape, reading, made, None, str(error))
        except Exception as error:  # noqa: BLE001 - said in the panel, tried again when the shape changes
            thread.done = (shape, reading, made, None, f"{type(error).__name__}: {error}")

    thread = threading.Thread(target=work, name="openclare shape sizes", daemon=True)
    thread.done = None
    STATE["thread"] = thread
    thread.start()
    if not bpy.app.timers.is_registered(taken_in):
        bpy.app.timers.register(taken_in, first_interval=INTERVAL)


@errors.guarded
def taken_in():
    """The timer: what the thread worked out, kept once it is done, and the
    views and the panels redrawn for the rows to be laid again."""
    thread = STATE["thread"]
    if thread is None:
        return None
    if thread.is_alive():
        return INTERVAL
    keep(thread)
    curves.redraw_views()
    place.redraw()
    return None


def keep(thread):
    """What `thread`, done, worked out, kept."""
    shape, reading, measure, sizes, error = thread.done
    STATE.update(shape_key=shape, measure=measure, reading_key=reading, sizes=sizes, error=error, thread=None)
    STATE["done"] += 1


def wait():
    """Waits for the thread at work, if any, and keeps what it worked out."""
    thread = STATE["thread"]
    if thread is not None:
        thread.join()
        keep(thread)


def error_of(owner, mesh):
    """Why the shape of `owner`, its mesh as it is seen being `mesh`, could
    not be measured; None if it was, or is being."""
    return STATE["error"] if STATE["shape_key"] == shape_key(owner, mesh) else None


def forget():
    """Another file, or the add-on going: what was measured was of objects
    that may share a name, a size and a count of changes with those of now.
    A thread at work ends by itself, and what it worked out is not taken in.
    The count of what came in goes on, for the rows to be laid again."""
    STATE.update(shape_key=None, measure=None, reading_key=None, sizes=None, error=None, thread=None)
    STATE["done"] += 1


def unregister():
    if bpy.app.timers.is_registered(taken_in):
        bpy.app.timers.unregister(taken_in)
    forget()
