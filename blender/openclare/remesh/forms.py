"""Forms: the source of a remesh with every detail smaller than its Detail
Size smoothed out, the steps of a voxel remesh, the pores, the scratches;
the forms larger than that stay (docs/INSPECT.md, Forms). The engine makes
it (`engine.forms`): a triangle mesh of its own, held as a model of the
object (`shown`), the menu of its modifier offering it between Source and
Draft. Each of its vertices keeps the point of the source nearest to it
(the attribute `ON_SOURCE`): what is found on the forms is laid back
there, on the source.

The hard edges are sought on the forms when the Detail Size is set
(`given_of`, `finder_of`): Computed Mesh Overlay, the questions of
Enable Remesh Project and the preview of Openclare Inspect.

They are made when the artist asks for them, by the button Forms, or for
what needs them, a remesh or a computed overlay: setting the Detail Size
makes nothing. Forms of millions of faces take a minute: they are made on a
thread of their own (`Job`), which the artist may stop (`stop`), and held for
what reads them next while the shape and the Detail Size are those they were
made for (`held`).

The artist may sculpt them (`forms_sculpt`): sculpted, they are theirs, and
held whatever the source and the Detail Size become, until Make Forms Again
smooths the source anew (docs/INSPECT.md, Sculpting the Forms)."""

import threading
import time
import uuid

import bpy
import numpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from ..base import engine, generations, keys
from ..base.objects import object_of, scale_of, stretch_of
from . import shown
from .request import engine_input
from .settings import BASE_PRESET

MODEL = "Forms"
# The point of the source nearest to each vertex of the forms, in the space
# of the object.
ON_SOURCE = keys.ON_SOURCE
# What the forms held were made for, on their holder: the Detail Size and
# the scale of the object (`key_of`).
KEY = keys.FORMS_KEY
# The generation of the shape (`generations`) each object's forms were made
# from in this session, by its `session_uid` and the name of their holder
# (`made_at`): a copy of an object has forms of its own.
# Forms of a file opened are taken as made from its shape, as saved.
MADE_AT = {}
# How long the forms held took to make, in seconds, on their holder.
SECONDS = keys.FORMS_SECONDS
# On the holder of forms the artist sculpted: they are theirs, never made
# again but by Make Forms Again.
SCULPTED = keys.FORMS_SCULPTED
# Another each time forms are made or sculpted, on their holder: what was found
# on them is of these (`computed`).
STAMP = keys.FORMS_STAMP
# The forms being made, by the `session_uid` of their object.
JOBS = {}
# Why the last forms of an object could not be made, by its `session_uid`.
FAILED = {}


def size_of(owner):
    """The Detail Size set on `owner`, its Forms turned on or off, in the units
    of the scene; 0 for none."""
    return owner.oc1_settings.detail_size if owner is not None else 0.0


def detail_of(owner):
    """The Detail Size `owner` is read with, in the units of the scene; 0 for
    none, and with its Forms turned off."""
    return size_of(owner) if owner is not None and owner.oc1_settings.forms_on else 0.0


def has_forms(owner):
    """Whether `owner` has the panel Forms: added, or given a Detail Size or
    Forms before there was one."""
    if owner is None or owner.type != "MESH":
        return False
    return owner.oc1_settings.forms_added or size_of(owner) > 0.0 or shown.holder(owner, MODEL) is not None


def engine_detail(owner):
    """The Detail Size in the units the engine is given the mesh in: the
    object's own, before its scale when it is the same along all axes, as
    for the sizes of the quads (`request.engine_settings_of`)."""
    detail = detail_of(owner)
    return detail if stretch_of(owner) is not None else detail / scale_of(owner)


def key_of(owner):
    """What the forms of `owner` depend on beside its shape: its Detail
    Size, and its scale, by which the engine reads it."""
    return f"{size_of(owner):.6g} " + " ".join(f"{factor:.6g}" for factor in owner.matrix_world.to_scale())


def sculpted(owner):
    """Whether `owner` holds forms the artist sculpted."""
    holder = shown.holder(owner, MODEL) if owner is not None else None
    return holder is not None and bool(holder.get(SCULPTED))


def forms_name(owner):
    """The key of the forms `owner` holds in `MADE_AT`."""
    holder = shown.holder(owner, MODEL)
    return owner.session_uid, holder.name if holder is not None else None


def made_at(owner):
    """The generation of the shape the forms of `owner` were made from in
    this session; None for forms it was given with, a file, a copy."""
    return MADE_AT.get(forms_name(owner))


def source_changed(owner):
    """Whether the source of `owner` changed since its forms were sculpted,
    in this session."""
    made = made_at(owner)
    return made is not None and made != generations.shape_generation_of(owner.name)


def held(owner):
    """The holder of the forms `owner` is read from: those up to date
    (`up_to_date`), unless its Forms are turned off; None otherwise."""
    return up_to_date(owner) if detail_of(owner) > 0.0 else None


def up_to_date(owner):
    """The holder of the forms of `owner` if they are those of its shape and
    Detail Size now, or the forms the artist sculpted, whatever these are
    now; None otherwise."""
    if owner is None or size_of(owner) <= 0.0:
        return None
    holder = shown.holder(owner, MODEL)
    if holder is None or ON_SOURCE not in holder.data.attributes:
        return None
    if holder.get(SCULPTED):
        return holder
    if holder.get(KEY) != key_of(owner):
        return None
    made = made_at(owner)
    if made is not None and made != generations.shape_generation_of(owner.name):
        return None
    return holder


def stale(owner):
    """Whether `owner` asks for forms it has not: a Detail Size set, and no
    forms held of its shape and size now."""
    return detail_of(owner) > 0.0 and held(owner) is None


class Given:
    """What forms are read from, taken on Blender's thread for another to
    use: the forms held, or the arrays of the source to make them of
    (`made_of`). `forms` is (positions, on_source, triangles): positions as
    the engine reads them, with the stretch of the object; the points on the
    source in the space of the object."""

    def __init__(self, name, key, generation, detail, stretch, source=None, forms=None):
        self.name, self.key, self.generation = name, key, generation
        self.detail, self.stretch = detail, stretch
        self.source, self.forms = source, forms
        # Set, from any thread, to give up making them.
        self.stop = engine.Stop()
        # A byte per vertex of the source, not 0 for one of a face too large
        # to carry a detail (`held_of`); None for none.
        self.held = None
        # Whether the forms were made here, to be held once done, and in how
        # many seconds.
        self.made, self.seconds = False, 0.0


def arrays_of(holder, stretch):
    """The forms held by `holder` as `Given.forms` reads them."""
    mesh = holder.data
    positions = numpy.empty((len(mesh.vertices), 3), numpy.float32)
    mesh.vertices.foreach_get("co", positions.ravel())
    on_source = numpy.empty((len(mesh.vertices), 3), numpy.float32)
    mesh.attributes[ON_SOURCE].data.foreach_get("vector", on_source.ravel())
    corners = numpy.empty(len(mesh.loops), numpy.uint32)
    mesh.loops.foreach_get("vertex_index", corners)
    if stretch is not None:
        positions *= stretch
    return positions, on_source, corners.reshape(-1, 3)


def given_of(owner, depsgraph, fresh=False):
    """What the forms of `owner` are read from: those held, unless `fresh`
    asks for new ones; otherwise its shape as seen, with its modifiers, to
    make them of. None when no Detail Size is set."""
    if detail_of(owner) <= 0.0:
        return None
    stretch = stretch_of(owner)
    given = Given(owner.name, key_of(owner), generations.shape_generation_of(owner.name), engine_detail(owner), stretch)
    holder = None if fresh else held(owner)
    if holder is not None:
        if holder.get(SCULPTED) and source_changed(owner):
            # Sculpted, then the source changed: where the forms land on it
            # is sought again.
            holder = shown.own(owner, MODEL)
            lay_on_source(owner, holder.data, depsgraph)
            MADE_AT[forms_name(owner)] = generations.shape_generation_of(owner.name)
        given.forms = arrays_of(holder, stretch)
        return given
    evaluated = shown.evaluated(owner, depsgraph)
    source = evaluated.to_mesh()
    try:
        given.source = engine_input(source, BASE_PRESET, {}, None, copy=True, stretch=stretch)
        given.held = held_of(source, given.detail, stretch)
    finally:
        evaluated.to_mesh_clear()
    return given


def held_of(mesh, detail, stretch):
    """A byte per vertex of `mesh`, 1 for a vertex of a face whose shortest
    edge is `detail` long or longer, in the units the engine reads: such a
    face cannot carry a detail smaller than that, and stays as it is.
    Measured on the faces of Blender, quads and n-gons, not on their
    triangles, whose diagonals would count."""
    held = numpy.zeros(len(mesh.vertices), numpy.uint8)
    if not len(mesh.polygons):
        return held
    positions = numpy.empty((len(mesh.vertices), 3), numpy.float64)
    mesh.vertices.foreach_get("co", positions.ravel())
    if stretch is not None:
        positions *= stretch
    corners = numpy.empty(len(mesh.loops), numpy.int64)
    mesh.loops.foreach_get("vertex_index", corners)
    starts = numpy.empty(len(mesh.polygons), numpy.int64)
    sizes = numpy.empty(len(mesh.polygons), numpy.int64)
    mesh.polygons.foreach_get("loop_start", starts)
    mesh.polygons.foreach_get("loop_total", sizes)
    # The corner after each, within its face.
    face = numpy.repeat(numpy.arange(len(starts)), sizes)
    following = numpy.arange(len(corners)) + 1
    last = starts + sizes - 1
    following[last] = starts
    lengths = numpy.linalg.norm(positions[corners[following]] - positions[corners], axis=1)
    shortest = numpy.minimum.reduceat(lengths, starts)
    large = shortest >= detail
    held[corners[large[face]]] = 1
    return held


def lay_on_source(owner, mesh, depsgraph):
    """Writes on each vertex of `mesh`, forms of `owner` the artist sculpted,
    the point of the source nearest to it (`ON_SOURCE`), in the space of
    the object; the source read as the forms are made of it."""
    evaluated = shown.evaluated(owner, depsgraph)
    source = evaluated.to_mesh()
    try:
        source.calc_loop_triangles()
        points = numpy.empty((len(source.vertices), 3), numpy.float64)
        source.vertices.foreach_get("co", points.ravel())
        triangles = numpy.empty((len(source.loop_triangles), 3), numpy.int64)
        source.loop_triangles.foreach_get("vertices", triangles.ravel())
        tree = BVHTree.FromPolygons(points.tolist(), triangles.tolist())
    finally:
        evaluated.to_mesh_clear()
    positions = numpy.empty((len(mesh.vertices), 3), numpy.float64)
    mesh.vertices.foreach_get("co", positions.ravel())
    nearest = positions.copy()
    for index, position in enumerate(positions):
        found = tree.find_nearest(Vector(position))[0]
        if found is not None:
            nearest[index] = found
    if ON_SOURCE in mesh.attributes:
        mesh.attributes.remove(mesh.attributes[ON_SOURCE])
    mesh.attributes.new(ON_SOURCE, "FLOAT_VECTOR", "POINT").data.foreach_set(
        "vector", nearest.astype(numpy.float32).ravel())


def made_of(given):
    """The forms of `given`, made by the engine if they are not held: on any
    thread, touching nothing of Blender. `engine.Stopped` if `given.stop` is
    set meanwhile."""
    if given.forms is None:
        began = time.monotonic()
        source = given.source
        vertices, triangles, corners = source.counts
        held = given.held.ctypes.data if given.held is not None else None
        positions, on_source, made = engine.forms(
            source.addresses[0], vertices, source.addresses[1], triangles, source.addresses[2], corners, held,
            given.detail, given.stop,
        )
        if given.stretch is not None:
            on_source /= given.stretch
        given.forms, given.made, given.source = (positions, on_source, made), True, None
        given.seconds = time.monotonic() - began
    return given.forms


def finder_of(given):
    """A finder of the hard edges of the forms of `given`, and where each of
    their vertices lands on the source, in the space of the object: the
    edges it finds are drawn and made curves there. On any thread."""
    positions, on_source, triangles = made_of(given)
    finder = engine.HardEdgeFinder(positions.ctypes.data, len(positions), triangles.ctypes.data, len(triangles), None, 0)
    return finder, on_source


def hold(owner, given, show):
    """Holds the forms of `given` in `owner` as its model Forms if they are
    still of its shape and Detail Size; `show` shows them. Returns whether
    they were held."""
    if given.forms is None or given.key != key_of(owner) or given.generation != generations.shape_generation_of(owner.name):
        return False
    positions, on_source, triangles = given.forms
    if given.stretch is not None:
        positions = positions / given.stretch
    mesh = bpy.data.meshes.new(f"{owner.name} forms")
    mesh.vertices.add(len(positions))
    mesh.vertices.foreach_set("co", positions.ravel())
    mesh.loops.add(3 * len(triangles))
    mesh.loops.foreach_set("vertex_index", triangles.astype(numpy.int32).ravel())
    mesh.polygons.add(len(triangles))
    mesh.polygons.foreach_set("loop_start", numpy.arange(0, 3 * len(triangles), 3, dtype=numpy.int32))
    mesh.update()
    mesh.attributes.new(ON_SOURCE, "FLOAT_VECTOR", "POINT").data.foreach_set("vector", on_source.ravel())
    holder = shown.hold_model(owner, mesh, MODEL, show)
    holder[KEY] = given.key
    # Made anew: the sculpt, if any, is gone.
    if SCULPTED in holder:
        del holder[SCULPTED]
    holder[STAMP] = uuid.uuid4().hex
    if given.made:
        holder[SECONDS] = given.seconds
    MADE_AT[forms_name(owner)] = given.generation
    return True


def drop(owner):
    """Drops the forms of `owner`: no Detail Size is set."""
    MADE_AT.pop(forms_name(owner), None)
    FAILED.pop(owner.session_uid, None)
    shown.drop_model(owner, MODEL)


def redraw():
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            area.tag_redraw()


class Job:
    """The forms of an object made on a thread of their own, Blender free
    meanwhile, then held and shown; or given up (`given.stop`), those the
    object had left as they were."""

    def __init__(self, owner):
        self.given = given_of(owner, bpy.context.evaluated_depsgraph_get(), fresh=True)
        self.uid, self.error, self.began = owner.session_uid, None, time.monotonic()
        FAILED.pop(self.uid, None)
        self.thread = threading.Thread(target=self.work, name="openclare forms", daemon=True)
        JOBS[self.uid] = self
        self.thread.start()
        bpy.app.timers.register(self.poll, first_interval=0.25)

    def work(self):
        try:
            made_of(self.given)
        except Exception as error:  # noqa: BLE001 - said in the panel, whatever it is
            self.error = error

    def elapsed(self):
        return time.monotonic() - self.began

    def poll(self):
        if JOBS.get(self.uid) is not self:
            # Forgotten: another file was opened.
            return None
        if self.thread.is_alive():
            # The time it takes, counted in the panel.
            redraw()
            return 0.5
        del JOBS[self.uid]
        owner = object_of(self.uid)
        if self.given.stop.is_set:
            pass
        elif self.error is not None:
            kind = "" if isinstance(self.error, engine.EngineError) else f"{type(self.error).__name__}: "
            FAILED[self.uid] = f"{kind}{self.error}"
        elif owner is not None and not hold(owner, self.given, show=True):
            # Not made again by themselves: it would never end while the
            # artist works on the object.
            FAILED[self.uid] = "the object changed while they were made"
        redraw()
        return None


def making(owner):
    """Whether the forms of `owner` are being made."""
    return owner is not None and owner.session_uid in JOBS


def stopping(owner):
    """Whether the forms of `owner` being made are being given up: the engine
    ends within a second or so."""
    return making(owner) and JOBS[owner.session_uid].given.stop.is_set


def stop(owner):
    """Gives up the forms of `owner` being made, if any: those it had stay."""
    if making(owner):
        JOBS[owner.session_uid].given.stop.set()


def stop_all():
    """Gives up all the forms being made, and forgets them: their file is
    closed, or the add-on taken off."""
    for job in JOBS.values():
        job.given.stop.set()
    JOBS.clear()


def status_of(owner):
    """Where the forms of `owner` are, for the panel: a line and its icon,
    and whether they can be shown. None without a Detail Size."""
    if size_of(owner) <= 0.0:
        return None
    job = JOBS.get(owner.session_uid)
    if job is not None:
        if stopping(owner):
            return "Stopping…", "TIME", False
        return f"Making… {clock(job.elapsed())}", "TIME", False
    if owner.session_uid in FAILED:
        return f"No Forms: {FAILED[owner.session_uid]}", "ERROR", False
    holder = up_to_date(owner)
    if holder is None:
        before = shown.holder(owner, MODEL) is not None
        return "Forms out of date" if before else "No Forms yet", "INFO", False
    if holder.get(SCULPTED):
        if source_changed(owner):
            return "Forms sculpted; the source changed since", "SCULPTMODE_HLT", True
        return "Forms sculpted", "SCULPTMODE_HLT", True
    seconds = holder.get(SECONDS)
    return f"Forms made in {clock(seconds)}" if seconds is not None else "Forms made", "CHECKMARK", True


def clock(seconds):
    """`seconds` as 42 s or 2 min 13 s."""
    if seconds < 10.0:
        return f"{seconds:.1f} s"
    seconds = round(seconds)
    return f"{seconds} s" if seconds < 60 else f"{seconds // 60} min {seconds % 60:02d} s"


def start(owner):
    """Makes the forms of `owner` on a thread of their own, unless they are
    being made."""
    if making(owner) or detail_of(owner) <= 0.0:
        return
    if bpy.app.background:
        given = given_of(owner, bpy.context.evaluated_depsgraph_get(), fresh=True)
        made_of(given)
        hold(owner, given, show=True)
        return
    Job(owner)


def turned(owner):
    """The checkbox of the panel Forms was clicked. Off, the forms being made
    are given up, and the object shows its source rather than them."""
    if not isinstance(owner, bpy.types.Object) or owner.type != "MESH" or owner.oc1_settings.forms_on:
        return
    stop(owner)
    if shown.modifier_of(owner) is not None and shown.choice(owner) == MODEL:
        shown.choose(owner, "Source")


def detail_changed(settings, context):
    """The Detail Size was changed: nothing is made, that is for the button
    Forms. The forms being made at another size are given up; those held
    stay, out of date, or are dropped with the size."""
    owner = settings.id_data
    if not isinstance(owner, bpy.types.Object) or owner.type != "MESH":
        return
    FAILED.pop(owner.session_uid, None)
    # The panel stays, the size set back to 0 too.
    if not settings.forms_added:
        settings.forms_added = True
    if making(owner) and JOBS[owner.session_uid].given.key != key_of(owner):
        stop(owner)
    # Sculpted forms are the artist's: kept, unread, until a Detail Size is
    # set again.
    if size_of(owner) <= 0.0 and not sculpted(owner):
        drop(owner)
