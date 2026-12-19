"""The size of quad the shape calls for at each vertex, `h(p)`, as the engine
sizes a run (`engine.Analysis`, docs/CURVE_EDITING.md section 1): what the
rows of quads along the curves are laid with (`loop_rows`), so that they
grow smaller where the quads of the result will, in bends and round thin
parts, with a number of quads asked for as with sizes.

Measuring the shape takes seconds on a big mesh: it is done in a thread of
its own, once for each shape and each setting of the shape, and kept.
Reading it for a number of quads or for sizes is quicker, and is done in the
thread too. Until the sizes are ready, `sizes_of` gives None and the rows
take one size for the whole surface; when they are, the views are redrawn
and the rows laid again."""

import threading

import bpy
import numpy

from ..base import engine, errors, generations
from ..base.objects import scale_of
from . import curves
from .request import weights_of
from .settings import BASE_PRESET, shape_of, smallest_of


# How often the thread is looked at while it works, in seconds.
INTERVAL = 0.2

# The shape measured last and what it was measured for; the sizes read of
# it last and what they were read for; why the last measure failed, for
# the shape it was of; the thread at work, if any; and how many measures
# and readings have come in, which tells the rows that the sizes changed.
STATE = {
    "shape_key": None, "analysis": None, "reading_key": None, "sizes": None, "error": None, "thread": None,
    "done": 0,
}


def shape_key(owner, mesh):
    """What the measure of `owner` depends on, `mesh` being its mesh as it
    is seen: its shape, the settings of the shape and the density painted."""
    settings = owner.openclare
    painted = (settings.density_group, round(settings.density_factor, 6)) if settings.density_group else None
    return (
        owner.name, generations.generation_of(owner.name), len(mesh.vertices), len(mesh.polygons),
        tuple(sorted(shape_of(settings).items())), painted,
    )


def reading_of(owner):
    """What the sizes are read for, in the units of the mesh of `owner`:
    the Largest and the Smallest with Sizes, else the number of quads."""
    settings = owner.openclare
    if settings.target == "SIZE" and settings.largest_quad > 0.0:
        scale = scale_of(owner)
        return ("sizes", settings.largest_quad / scale, smallest_of(settings) / scale)
    return ("number", float(max(settings.quads, 1)))


def given_of(owner, evaluated, mesh):
    """What the engine measures `owner` from: copies of the positions and the
    triangles of `mesh`, the mesh of `evaluated`, `owner` as it is seen; the
    settings of the shape; and the density painted, if any."""
    settings = owner.openclare
    mesh.calc_loop_triangles()
    positions = numpy.empty(3 * len(mesh.vertices), numpy.float32)
    mesh.vertices.foreach_get("co", positions)
    triangles = numpy.empty(3 * len(mesh.loop_triangles), numpy.uint32)
    mesh.loop_triangles.foreach_get("vertices", triangles)
    shape = shape_of(settings)
    density = None
    if settings.density_group:
        density = weights_of(evaluated, mesh, settings.density_group)
        shape["density_contrast"] = settings.density_factor
    return positions, triangles, BASE_PRESET, shape, density


def read(analysis, reading):
    """The size at each vertex that `analysis` gives for `reading`."""
    if reading[0] == "sizes":
        return analysis.at_vertices(reading[1], reading[2])[0]
    return analysis.at_vertices_for(reading[1])


def sizes_of(owner, evaluated, mesh):
    """The size the shape calls for at each vertex of `mesh`, the mesh of
    `evaluated`, `owner` as it is seen, in the units of its mesh, a numpy
    array, not a number where nothing could be measured. None while they
    are being worked out, which this starts if nothing is at work, and when
    the shape could not be measured."""
    shape, reading = shape_key(owner, mesh), reading_of(owner)
    if STATE["shape_key"] == shape and (STATE["reading_key"] == reading or STATE["error"] is not None):
        return STATE["sizes"]
    if STATE["thread"] is not None:
        # When it is done the rows are laid again, and ask again.
        return None
    analysis = STATE["analysis"] if STATE["shape_key"] == shape else None
    try:
        given = None if analysis is not None else given_of(owner, evaluated, mesh)
    except engine.EngineError as error:
        STATE.update(shape_key=shape, analysis=None, reading_key=reading, sizes=None, error=str(error))
        return None
    start(shape, reading, analysis, given)
    return None


def start(shape, reading, analysis, given):
    """The measure of `given`, unless `analysis` holds already, and its
    sizes for `reading`, worked out in a thread that touches nothing of
    Blender; a timer takes them in when it is done (`taken_in`)."""

    def work():
        made = analysis
        try:
            if made is None:
                made = engine.Analysis(*given)
            thread.done = (shape, reading, made, read(made, reading), None)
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
    for window in getattr(bpy.context.window_manager, "windows", ()):
        for area in window.screen.areas if window.screen else ():
            if area.type == "PROPERTIES":
                area.tag_redraw()
    return None


def keep(thread):
    """What `thread`, done, worked out, kept."""
    shape, reading, analysis, sizes, error = thread.done
    STATE.update(shape_key=shape, analysis=analysis, reading_key=reading, sizes=sizes, error=error, thread=None)
    STATE["done"] += 1


def wait():
    """Waits for the thread at work, if any, and keeps what it worked out:
    for the tests, which have no timers."""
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
    STATE.update(shape_key=None, analysis=None, reading_key=None, sizes=None, error=None, thread=None)
    STATE["done"] += 1


def unregister():
    if bpy.app.timers.is_registered(taken_in):
        bpy.app.timers.unregister(taken_in)
    forget()
