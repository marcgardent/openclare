"""Computed Mesh Overlay (docs/MESH_OVERLAY.md CPT-01 to CPT-17,
docs/MESH_OVERLAY_IMPLEMENTATION.md OCP-01 to OCP-17): the curves computed
from the edges of an object, set as a modifier is and kept on the object,
apart from its mesh and from the Mesh Overlays drawn on it.

Three sources find the edges, in this order: Marked Edges, those marked
sharp or as seams; Degrees, those whose two faces turn by more than an
angle, measured on the source or on its Forms; Materials, those between two
materials. An edge that several find gives the curve of the first.

Nothing is computed until Compute, or a remesh that follows curves out of
date. What is read of Blender is read first (`Reading`), the edges are then
found on a thread of their own (`Job`), Blender free meanwhile. What the
curves were computed for is kept with them (`parts_of`), and compared with
what the object is now to say that they are out of date (`changed`).

Apply makes them curves of a new Mesh Overlay, which `bridge` writes
(`curves.write`), and takes the computed overlay away."""

import json
import math
import threading
import time
import uuid
import zlib
from types import SimpleNamespace

import bpy
import numpy

from ..base import engine, generations, keys
from ..base.objects import object_of, object_to_remesh, scale_of, stretch_of
from . import convert, curves, forms, job, shown
from .edges import along_lines, array_of, branches_of, edges_between_materials
from .results import is_enabled
from .settings import asked_of, asks_sizes, painted_by

MARKED, DEGREES, MATERIALS = "MARKED", "DEGREES", "MATERIALS"
SOURCES = (MARKED, DEGREES, MATERIALS)
NAMES = {MARKED: "Marked Edges", DEGREES: "Degrees", MATERIALS: "Materials"}
# What the overlay made by Apply is called, and the row of the block Input.
NAME = "Computed"
SOURCE, FORMS = "SOURCE", "FORMS"

# The computations going on, by the `session_uid` of their object.
JOBS = {}
# Why the last computation of an object failed, by its `session_uid`.
FAILED = {}
# The generation of the shape (`generations`) the curves of each object were
# computed from in this session, or was last seen the same at; -1 when it is
# another. By its `session_uid`.
MADE_AT = {}
# The signatures of the meshes read last, each with the generation it is of,
# by the `session_uid` of the object and which mesh (`signature_of`).
SIGNATURES = {}
# The points of the curves of the objects seen last, by the `session_uid` of
# the object, each with the stamp of its computation.
POINTS = {}

# The ID property of the hard edges found (`keep_hard`).
HARD = "hard"
# What the panel says changed, for each part of `parts_of`, in the order they
# are looked at.
CHANGES = (("settings", "a setting changed"), ("mesh", "the mesh changed"), ("materials", "the materials changed"),
           ("scale", "the scale changed"), ("mirror", "the mirror changed"), ("forms", "the Forms changed"),
           ("sizes", "the size of the faces changed"))


def follow_property(default):
    return bpy.props.EnumProperty(
        options=set(),
        name="Follow",
        description="How the quads follow these curves",
        items=[("STRICT", "Strict", "The quads keep to each curve, or nothing is made and the curve is named"),
               ("LOOSE", "Loose", "The quads follow each curve where they can, and let go of it elsewhere")],
        default=default,
    )


class ComputedCurve(bpy.types.PropertyGroup):
    """A curve computed. Its points are kept as the ID property "co", three
    numbers each, in the space of the object."""

    source: bpy.props.StringProperty(options={"HIDDEN"})
    closed: bpy.props.BoolProperty(options={"HIDDEN"})
    sharp: bpy.props.BoolProperty(options={"HIDDEN"})
    seam: bpy.props.BoolProperty(options={"HIDDEN"})


class ComputedOverlay(bpy.types.PropertyGroup):
    """The computed overlay of an object: its settings, and its curves as
    they were last computed."""

    added: bpy.props.BoolProperty(options={"HIDDEN"}, name="Computed Mesh Overlay", default=False)
    followed: bpy.props.BoolProperty(
        options=set(),
        name="Follow",
        description="The remesh follows the computed curves, and computes them first if they are out of date",
        default=True,
    )
    marked: bpy.props.BoolProperty(
        options=set(), name="Marked Edges", description="Curves along the edges marked sharp or as seams", default=True)
    sharp: bpy.props.BoolProperty(options=set(), name="Sharp", description="The edges marked sharp", default=True)
    seam: bpy.props.BoolProperty(options=set(), name="Seam", description="The edges marked as seams", default=True)
    marked_follow: follow_property("STRICT")
    degrees: bpy.props.BoolProperty(
        options=set(), name="Degrees", description="Curves along the edges sharper than an angle", default=True)
    angle: bpy.props.FloatProperty(
        options=set(),
        name="Angle",
        description="How much the two faces of an edge turn, at least",
        subtype="ANGLE",
        default=math.radians(30.0),
        min=0.0,
        max=math.pi,
    )
    measured_on: bpy.props.EnumProperty(
        options={"HIDDEN"},
        name="Measured On",
        items=[(SOURCE, "Source", ""), (FORMS, "Forms", "")],
        default=FORMS,
    )
    # The same, as it is now: the source while the Forms are off. Not kept.
    measured_now: bpy.props.EnumProperty(
        options={"SKIP_SAVE"},
        name="Measured On",
        description="The shape the angle is measured on",
        items=[(SOURCE, "Source", "The object with its modifiers"),
               (FORMS, "Forms", "The object with its small details smoothed out, by the panel Forms")],
        get=lambda settings: int(measured_on(settings.id_data) == FORMS),
        set=lambda settings, index: setattr(settings, "measured_on", (SOURCE, FORMS)[index]),
    )
    degrees_follow: follow_property("LOOSE")
    materials: bpy.props.BoolProperty(
        options=set(), name="Materials", description="Curves along the edges between two materials", default=True)
    materials_follow: follow_property("LOOSE")
    curves: bpy.props.CollectionProperty(type=ComputedCurve, options={"HIDDEN"})
    # Kept as the ID property `HARD`, the ends of the hard edges found by
    # their angle along the curves, six numbers each, in the space of the
    # object: a mesh made to be subdivided has full creases there.
    # What the curves were computed for (`parts_of`), as JSON; empty until
    # they are, whether an edge was found or not.
    made_for: bpy.props.StringProperty(options={"HIDDEN"})
    # Another at each computation: what is kept in memory of the curves is
    # of one of them.
    stamp: bpy.props.StringProperty(options={"HIDDEN"})


class Curve:
    """A computed curve, as `curves` gives the curves of an object: `kept` is
    the `ComputedCurve` that holds it, and its marks of let go."""

    # Taken out of the remesh all together, mirrored by the object only.
    use, hide, mirror = True, False, (False, False, False)

    def __init__(self, kept, name, points, locked):
        self.kept, self.name, self.points, self.locked = kept, name, points, locked
        self.source, self.closed, self.sharp, self.seam = kept.source, kept.closed, kept.sharp, kept.seam

    def get(self, key, default=None):
        return self.kept.get(key, default)

    def __contains__(self, key):
        return key in self.kept

    def __setitem__(self, key, value):
        self.kept[key] = value

    def __delitem__(self, key):
        del self.kept[key]


def of(owner):
    return owner.oc1_computed


def has(owner):
    """Whether `owner` has a computed overlay."""
    return owner is not None and owner.type == "MESH" and of(owner).added


def followed(owner):
    """Whether the remesh of `owner` follows its computed overlay."""
    return has(owner) and of(owner).followed


def computed(owner):
    """Whether the curves of `owner` were computed, up to date or not, found
    or not."""
    return has(owner) and bool(of(owner).made_for)


def locked(settings, source):
    """Whether the curves of `source` are Strict."""
    return {MARKED: settings.marked_follow, DEGREES: settings.degrees_follow,
            MATERIALS: settings.materials_follow}[source] == "STRICT"


def points_of(owner):
    """The points of each curve of `owner`, n by 3, read once for each
    computation."""
    settings = of(owner)
    found = POINTS.get(owner.session_uid)
    if found is None or found[0] != settings.stamp or len(found[1]) != len(settings.curves):
        points = [numpy.array(kept["co"], numpy.float32).reshape(-1, 3) for kept in settings.curves]
        found = POINTS[owner.session_uid] = settings.stamp, points
    return found[1]


def curves_of(owner):
    """The computed curves of `owner`, as `curves` gives curves."""
    if not has(owner):
        return []
    settings, count, found = of(owner), dict.fromkeys(SOURCES, 0), []
    for kept, points in zip(settings.curves, points_of(owner)):
        count[kept.source] += 1
        found.append(Curve(kept, f"{NAMES[kept.source]} {count[kept.source]}", points, locked(settings, kept.source)))
    return found


def counts(owner):
    """How many curves each source of `owner` gave."""
    found = dict.fromkeys(SOURCES, 0)
    for kept in of(owner).curves:
        found[kept.source] += 1
    return found


def measured_on(owner):
    """The shape the angle of Degrees is measured on now: the source while
    the Forms are off, or there is none (OCP-03)."""
    return FORMS if of(owner).measured_on == FORMS and forms.detail_of(owner) > 0.0 else SOURCE


# What the curves are computed for, and whether it is still so.


def shaped(owner):
    """Whether `owner` is seen as another shape than its mesh: it has shape
    keys, or a modifier shown beside the one that shows its models."""
    mine = shown.modifier_of(owner)
    return owner.data.shape_keys is not None or any(
        modifier.show_viewport and modifier != mine for modifier in owner.modifiers)


def signature(mesh):
    """What tells the shape of `mesh`, its marks and its materials the
    same."""
    said = [len(mesh.vertices), len(mesh.edges), len(mesh.polygons)]
    said += [zlib.crc32(array_of(mesh, name)) for name in
             ("positions", "ends", "sharp", "seam", "corner_vertices", "materials")]
    return " ".join(map(str, said))


def signature_of(owner, which):
    """The `signature` of the mesh of `owner` ("own"), or of the object with
    its modifiers ("seen"), read once for each change of its shape."""
    key, generation = (owner.session_uid, which), generations.generation_of(owner.name)
    found = SIGNATURES.get(key)
    if found is None or found[0] != generation:
        mesh = owner.data
        if which == "seen":
            mesh = owner.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        found = SIGNATURES[key] = generation, signature(mesh)
    return found[1]


def mesh_part(owner):
    """The mesh of `owner` and, where its modifiers change it, the object as
    seen; not that while a model of its remesh is shown in its place."""
    part = {"own": signature_of(owner, "own")}
    if shaped(owner):
        part["seen"] = signature_of(owner, "seen") if shown.choice(owner) == "Source" else None
    return part


def materials_part(owner):
    """Which slots of `owner` hold the same material: the number of the first
    that does, for each."""
    held = [slot.material for slot in owner.material_slots]
    return [held.index(material) for material in held]


def forms_part(owner):
    """The Forms the angle is measured on: None for the source."""
    if measured_on(owner) == SOURCE:
        return None
    holder = forms.held(owner)
    return [forms.key_of(owner), holder.get(forms.STAMP, "") if holder is not None else None]


def sizes_part(owner):
    """The size of the faces the panel Density asks for, which leaves out the
    edges too small for them (OCP-09); None without a Remesh Project."""
    if not is_enabled(owner):
        return None
    asked = asked_of(owner.oc1_settings)
    return asked + [round(scale_of(owner), 6)] if asks_sizes(owner.oc1_settings) else asked


def parts_of(owner):
    """What the curves of `owner` depend on now beside its mesh, by what the
    panel says of each (`CHANGES`)."""
    settings = of(owner)
    parts = {
        "settings": [settings.marked and [settings.sharp, settings.seam],
                     settings.degrees and [round(settings.angle, 6), settings.measured_on], settings.materials],
        "materials": materials_part(owner) if settings.materials else None,
        "mirror": mirror_part(owner),
        "scale": None, "forms": None, "sizes": None,
    }
    if settings.degrees:
        stretch = stretch_of(owner)
        parts["scale"] = None if stretch is None else [round(float(one), 6) for one in stretch]
        parts["forms"], parts["sizes"] = forms_part(owner), sizes_part(owner)
    return json.loads(json.dumps(parts))


def mirror_part(owner):
    mirror = curves.drawn_side(owner)
    return None if mirror is None else list(mirror[:2])


def changed(owner):
    """What changed since the curves of `owner` were computed, in words; None
    if they are up to date, or were not computed."""
    if not computed(owner):
        return None
    before, now = json.loads(of(owner).made_for), parts_of(owner)
    for name, said in CHANGES:
        if mesh_changed(owner, before["mesh"]) if name == "mesh" else before[name] != now[name]:
            return said
    return None


def mesh_changed(owner, before):
    """Whether the mesh of `owner` changed from its part `before`. While it is
    edited or sculpted its changes are counted, not read; so are always the
    weights painted for the density, which its part does not tell."""
    uid, generation = owner.session_uid, generations.generation_of(owner.name)
    counted = MADE_AT.get(uid, generation) != generation
    if owner.mode in {"EDIT", "SCULPT"}:
        return counted
    if counted and of(owner).degrees and is_enabled(owner) and painted_by(owner.oc1_settings):
        return True
    now = mesh_part(owner)
    if None in (before.get("seen", ""), now.get("seen", "")):
        # One of the two was not seen: a model of the remesh was shown.
        before, now = before["own"], now["own"]
    MADE_AT[uid] = generation if before == now else -1
    return before != now


def out_of_date(owner):
    """Whether `owner` has a computed overlay to compute: never computed, or
    not of what the object is now."""
    return has(owner) and (not computed(owner) or changed(owner) is not None)


# Computing.


class Reading:
    """What computing reads of `owner`, all of it on Blender's thread: `find`
    may then run on another."""

    def __init__(self, owner):
        settings = of(owner)
        if shaped(owner):
            # A model of its remesh hides what its modifiers make of it.
            shown.ensure_source(owner)
        depsgraph = bpy.context.evaluated_depsgraph_get()
        self.generation, self.parts = generations.generation_of(owner.name), parts_of(owner)
        self.parts["mesh"] = mesh_part(owner)
        self.mirror, self.stop = curves.drawn_side(owner), threading.Event()
        evaluated = shown.evaluated(owner, depsgraph)
        mesh = evaluated.to_mesh()
        try:
            self.positions, ends = array_of(mesh, "positions").reshape(-1, 3), array_of(mesh, "ends").reshape(-1, 2)
            marks = numpy.zeros((len(ends), 2), bool)
            for k, (on, name) in enumerate(((settings.sharp, "sharp"), (settings.seam, "seam"))):
                if settings.marked and on:
                    marks[:, k] = array_of(mesh, name)
            marked = marks.any(axis=1)
            self.marked, self.marks = ends[marked], marks[marked]
            self.borders = ends[:0]
            if settings.materials:
                self.borders = ends[edges_between_materials(mesh, materials_part(owner))]
            faces = len(mesh.polygons)
        finally:
            evaluated.to_mesh_clear()
        self.search, self.forms, self.small = None, None, not is_enabled(owner)
        self.hard = curves.no_hard(owner)
        if settings.degrees and faces:
            self.on_forms = measured_on(owner) == FORMS
            self.search, self.forms = convert.search_of(owner, depsgraph, settings.angle, on_forms=self.on_forms)

    def give_up(self):
        self.stop.set()
        if self.forms is not None:
            self.forms.stop.set()

    def stage(self):
        """What is being done, for the panel."""
        if self.forms is not None and self.forms.forms is None:
            return "Making the Forms"
        return "Finding the hard edges" if self.search is not None else "Finding the edges"

    def go_on(self):
        if self.stop.is_set():
            raise engine.Stopped("stopped on request")

    def find(self):
        """The curves: (source, points, closed, (sharp, seam)) each. On any
        thread. The hard edges found are then `hard`."""
        self.go_on()
        found, taken = self.lines(MARKED, self.positions, self.marked, [], self.marks), [(self.positions, self.marked)]
        if self.search is not None:
            kept, left_out, positions = self.search()
            self.go_on()
            # Too small for the quads, where quads are asked for.
            pairs = [one for one in ((kept, left_out) if self.small else (kept,)) if one is not None and len(one)]
            pairs = numpy.concatenate(pairs).astype(numpy.int64).reshape(-1, 2) if pairs else self.marked[:0]
            if not self.on_forms:
                positions = self.positions
            found += self.lines(DEGREES, positions, pairs, taken)
            taken.append((positions, pairs))
            # An edge marked is as hard as another, too small for the quads
            # or not.
            every = [one for one in (kept, left_out) if one is not None and len(one)]
            every = numpy.concatenate(every).astype(numpy.int64).reshape(-1, 2) if every else pairs
            marked = self.marked[~apart(self.positions, self.marked, [(positions, every)])]
            self.hard = numpy.concatenate([positions[pairs], self.positions[marked]]).astype(numpy.float32)
        self.go_on()
        found += self.lines(MATERIALS, self.positions, self.borders, taken)
        self.go_on()
        return [one for one in found if self.reaches(one[1])]

    def lines(self, source, positions, pairs, taken, marks=None):
        """The curves of the edges `pairs` at `positions` that `source`
        found, but those `taken` by a source before it: cut where the edges
        found branch, and where their `marks` change."""
        left = apart(positions, pairs, taken)
        if marks is None:
            cuts = branches_of(pairs)
            return [(source, points, closed, (False, False))
                    for points, closed in convert.runs(positions, pairs[left], cuts)]
        cuts, found = branches_of(pairs, marks), []
        for sharp, seam in ((True, False), (False, True), (True, True)):
            alike = left & (marks == (sharp, seam)).all(axis=1)
            found += [(source, points, closed, (sharp, seam))
                      for points, closed in convert.runs(positions, pairs[alike], cuts)]
        return found

    def reaches(self, points):
        """Whether a curve through `points` reaches the side of the mirror
        drawn on: the mirror gives the others (CPT-07)."""
        if self.mirror is None:
            return True
        axis, side, hair = self.mirror
        along = points[:, axis]
        return bool((along * side).max() > hair or abs(along).max() <= hair)


def apart(positions, pairs, taken):
    """Which of the edges `pairs` at `positions` none of those `taken`,
    (positions, pairs) each, is also: by their vertices on the same mesh,
    otherwise by where they lie, the Forms having vertices of their own."""
    left = numpy.ones(len(pairs), bool)
    for others, there in taken:
        if not len(there) or not len(pairs):
            continue
        if others is positions:
            count = len(positions)
            mine, theirs = (numpy.sort(numpy.asarray(one, numpy.int64), axis=1) for one in (pairs, there))
            left &= ~numpy.isin(mine[:, 0] * count + mine[:, 1], theirs[:, 0] * count + theirs[:, 1])
        else:
            rest = numpy.flatnonzero(left)
            left[rest] = ~along_lines(positions[pairs[rest]].astype(numpy.float64), others[there].astype(numpy.float64))
    return left


def keep(owner, reading, found):
    """Keeps the curves `found` on `owner`, in place of those it had, with
    what they were computed for. Written as ID properties: nothing is told
    of it, and nothing is evaluated again."""
    settings = of(owner)
    if reading.forms is not None and reading.forms.made:
        forms.hold(owner, reading.forms, show=False)
        reading.parts["forms"] = json.loads(json.dumps(forms_part(owner)))
    settings.curves.clear()
    if found:
        settings["curves"] = [
            {"source": source, "closed": bool(closed), "sharp": bool(sharp), "seam": bool(seam),
             "co": points.astype(numpy.float64).ravel().tolist()}
            for source, points, closed, (sharp, seam) in found]
    keep_hard(settings, reading.hard)
    settings["made_for"], settings["stamp"] = json.dumps(reading.parts), uuid.uuid4().hex
    MADE_AT[owner.session_uid] = reading.generation
    FAILED.pop(owner.session_uid, None)
    # None of these was in the last remesh.
    if curves.FAILED in owner and not curves.let_go(owner)[0]:
        del owner[curves.FAILED]
    curves.redraw_views()


def keep_hard(struct, hard):
    """Keeps the hard edges `hard`, as `curves.hard_of` gives them, on
    `struct`: the settings of a computed overlay, or a Mesh Overlay."""
    if len(hard):
        struct[HARD] = numpy.asarray(hard, numpy.float64).ravel().tolist()
    elif HARD in struct:
        del struct[HARD]


def hard_kept(struct):
    """The hard edges `keep_hard` kept on `struct`."""
    return numpy.array(struct.get(HARD, ()), numpy.float32).reshape(-1, 2, 3)


def compute(owner):
    """The curves of `owner` computed at once, waiting for them."""
    reading = Reading(owner)
    keep(owner, reading, reading.find())


def said_of(error):
    kind = "" if isinstance(error, engine.EngineError) else f"{type(error).__name__}: "
    return f"{kind}{error}"


class Job:
    """The curves of an object computed on a thread of its own, Blender free
    meanwhile; stopped, those it had stay. `undo`: a step of undo is made
    once they are kept."""

    def __init__(self, owner, undo=True):
        self.uid, self.undo, self.began, self.kept = owner.session_uid, undo, time.monotonic(), False
        FAILED.pop(self.uid, None)
        self.reading, self.found, self.error = Reading(owner), None, None
        self.thread = threading.Thread(target=self.work, name="openclare computed overlay", daemon=True)
        JOBS[self.uid] = self
        self.thread.start()
        bpy.app.timers.register(self.poll, first_interval=0.1)

    def work(self):
        try:
            self.found = self.reading.find()
        except Exception as error:  # noqa: BLE001 - said in the panel, whatever it is
            self.error = error

    def said(self):
        return f"{self.reading.stage()}… {forms.clock(time.monotonic() - self.began)}"

    def poll(self):
        if JOBS.get(self.uid) is not self:
            # Stopped, or another file was opened.
            return None
        if self.thread.is_alive():
            forms.redraw()
            return 0.25
        del JOBS[self.uid]
        owner = object_of(self.uid)
        if self.error is not None:
            FAILED[self.uid] = said_of(self.error)
        elif has(owner):
            keep(owner, self.reading, self.found)
            self.kept = True
            if self.undo:
                bpy.ops.ed.undo_push(message="Compute")
        forms.redraw()
        return None


def start(owner, undo=True):
    """Computes the curves of `owner` on a thread of their own, unless they
    are being computed. The error if they could not be read, None otherwise."""
    if computing(owner):
        return None
    try:
        Job(owner, undo)
    except engine.EngineError as error:
        FAILED[owner.session_uid] = said_of(error)
        return said_of(error)
    return None


def computing(owner):
    return owner is not None and owner.session_uid in JOBS


def stop(owner):
    """Gives up computing the curves of `owner`: what its thread still finds
    is dropped. Returns whether it was."""
    found = JOBS.pop(owner.session_uid, None)
    if found is None:
        return False
    found.reading.give_up()
    return True


class BeforeRemesh:
    """The curves of `owner` computed before its remesh, which waits for
    them (OCP-06): as `job.Run` for the panel, its bar and its stop."""

    view = drafted = None
    done = 0.0

    def __init__(self, owner):
        self.uid, self.view, self.stop = owner.session_uid, SimpleNamespace(owner_name=owner.name), self
        self.job, self.stopped = None, False
        self.failed = start(owner, undo=False)
        if self.failed is None:
            self.job = JOBS[self.uid]

    # Its own `stop`, as an event.

    def set(self):
        self.stopped = True
        if self.going():
            JOBS.pop(self.uid).reading.give_up()

    def is_set(self):
        return self.stopped

    def hurry_up(self):
        return False

    @property
    def stage(self):
        return self.job.reading.stage() if self.job is not None else "computing the curves"

    def going(self):
        return self.job is not None and JOBS.get(self.uid) is self.job

    def said(self):
        """Why no curve was computed; None if they were. Stopped is no
        failure, though its thread, which may have seen it by now, ends on
        `engine.Stopped`."""
        if self.stopped:
            return "stopped, nothing made"
        if self.failed is None and self.job.error is not None:
            self.failed = said_of(self.job.error)
        if self.failed is not None:
            return f"the computed curves failed: {self.failed}"
        return None if self.job.kept else "stopped, nothing made"


def forget():
    """Another file: nothing of the one before is kept."""
    for each in JOBS.values():
        each.reading.give_up()
    for kept in (JOBS, FAILED, MADE_AT, SIGNATURES, POINTS):
        kept.clear()


def status_of(owner):
    """Where the curves of `owner` are, for the panel: a line and its icon."""
    if computing(owner):
        return JOBS[owner.session_uid].said(), "TIME"
    if owner.session_uid in FAILED:
        return f"Not computed: {FAILED[owner.session_uid]}", "ERROR"
    if not computed(owner):
        return "Not computed yet", "INFO"
    change = changed(owner)
    if change is not None:
        return f"Out of date: {change}", "ERROR"
    count = len(of(owner).curves)
    return (f"{count} curve{'s' if count != 1 else ''}", "CHECKMARK") if count else ("No edge found", "INFO")


def remove(owner):
    """Takes the computed overlay off `owner`: added again, it is as at
    first."""
    stop(owner)
    owner.property_unset(keys.COMPUTED)
    for kept in (FAILED, MADE_AT, POINTS):
        kept.pop(owner.session_uid, None)
    if curves.FAILED in owner and not curves.let_go(owner)[0]:
        del owner[curves.FAILED]
    curves.redraw_views()


def apply(owner):
    """The curves of `owner`, as they are shown, made those of a new Mesh
    Overlay, and its computed overlay taken off (CPT-15). Returns the name of
    the new one."""
    made, on, hard = curves_of(owner), of(owner).followed, hard_kept(of(owner))
    name = curves.write(owner, NAME, [
        (curve.name, curve.points, curve.closed,
         {"sharp": curve.sharp, "seam": curve.seam, "locked": curve.locked}) for curve in made])
    overlays, items = curves.overlays_of(owner)
    keep_hard(getattr(overlays, items)[name], hard)
    remove(owner)
    curves.follow(owner, name, on)
    return name


# The operators.


def usable(cls, context):
    """The object shown, if its computed overlay can be changed now; None
    otherwise, `cls` saying why."""
    owner = object_to_remesh(context)
    if not has(owner) or not owner.is_editable:
        return None
    if job.running_on(owner):
        cls.poll_message_set("Stop the remesh first")
        return None
    return owner


class OPENCLARE_OT_add_computed(bpy.types.Operator):
    """Add the panel Computed Mesh Overlay: curves computed from the edges of the object"""

    bl_idname = "object.openclare_add_computed"
    bl_label = "Computed Mesh Overlay"
    bl_options = {"REGISTER", "UNDO", "INTERNAL"}

    @classmethod
    def poll(cls, context):
        owner = object_to_remesh(context)
        return is_enabled(owner) and owner.is_editable and not has(owner)

    def execute(self, context):
        of(object_to_remesh(context)).added = True
        return {"FINISHED"}


class OPENCLARE_OT_remove_computed(bpy.types.Operator):
    """Remove the panel Computed Mesh Overlay and its curves"""

    bl_idname = "object.openclare_remove_computed"
    bl_label = "Remove Computed Mesh Overlay"
    bl_options = {"REGISTER", "UNDO", "INTERNAL"}

    @classmethod
    def poll(cls, context):
        return usable(cls, context) is not None

    def execute(self, context):
        remove(object_to_remesh(context))
        return {"FINISHED"}


class OPENCLARE_OT_compute(bpy.types.Operator):
    """Compute the curves from the edges of the object"""

    bl_idname = "object.openclare_compute"
    bl_label = "Compute"
    bl_options = {"REGISTER", "INTERNAL"}

    @classmethod
    def poll(cls, context):
        owner = usable(cls, context)
        if owner is None or computing(owner):
            return False
        if owner.mode == "EDIT":
            cls.poll_message_set("Leave Edit Mode first")
            return False
        if of(owner).degrees and measured_on(owner) == FORMS and forms.making(owner):
            cls.poll_message_set("The Forms are being made")
            return False
        return True

    def invoke(self, context, event):
        if bpy.app.background:
            return self.execute(context)
        said = start(object_to_remesh(context))
        if said is not None:
            self.report({"ERROR"}, f"openclare: {said}")
            return {"CANCELLED"}
        return {"FINISHED"}

    def execute(self, context):
        owner = object_to_remesh(context)
        try:
            compute(owner)
        except engine.EngineError as error:
            FAILED[owner.session_uid] = said_of(error)
            self.report({"ERROR"}, f"openclare: {error}")
            return {"CANCELLED"}
        self.report({"INFO"}, f"openclare: {status_of(owner)[0]}")
        return {"FINISHED"}


class OPENCLARE_OT_stop_computing(bpy.types.Operator):
    """Stop computing: the curves of before stay"""

    bl_idname = "object.openclare_stop_computing"
    bl_label = "Stop"
    bl_options = {"REGISTER", "INTERNAL"}

    @classmethod
    def poll(cls, context):
        return computing(object_to_remesh(context))

    def execute(self, context):
        stop(object_to_remesh(context))
        forms.redraw()
        return {"FINISHED"}


class OPENCLARE_OT_apply_computed(bpy.types.Operator):
    """Make the computed curves those of a new Mesh Overlay, to edit them, and remove this panel"""

    bl_idname = "object.openclare_apply_computed"
    bl_label = "Apply"
    bl_options = {"REGISTER", "UNDO", "INTERNAL"}

    @classmethod
    def poll(cls, context):
        owner = usable(cls, context)
        if owner is None:
            return False
        if computing(owner):
            cls.poll_message_set("The curves are being computed")
            return False
        if not len(of(owner).curves):
            cls.poll_message_set("No curve to apply")
            return False
        if owner.mode != "OBJECT":
            cls.poll_message_set("Go to Object Mode first")
            return False
        if not owner.data.is_editable:
            cls.poll_message_set("The mesh is linked from another file")
            return False
        return True

    def execute(self, context):
        owner = object_to_remesh(context)
        count = len(of(owner).curves)
        name = apply(owner)
        self.report({"INFO"}, f"openclare: {count} curve{'s' if count != 1 else ''} in the Mesh Overlay {name}")
        return {"FINISHED"}


OPERATORS = (OPENCLARE_OT_add_computed, OPENCLARE_OT_remove_computed, OPENCLARE_OT_compute, OPENCLARE_OT_stop_computing,
             OPENCLARE_OT_apply_computed)
CLASSES = (ComputedCurve, ComputedOverlay, *OPERATORS)


def register():
    bpy.types.Object.oc1_computed = bpy.props.PointerProperty(
        name="Computed Mesh Overlay", type=ComputedOverlay, options={"HIDDEN"})


def unregister():
    forget()
    del bpy.types.Object.oc1_computed
