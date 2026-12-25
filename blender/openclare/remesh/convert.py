"""The edges of an object that Enable Remesh Project makes curves of
(`lines_of`), and where those of its computed overlay are sought
(`search_of`, `runs`, for `computed`). Each kind on its own: the hard edges, found by their angle at
the size of the quads the settings ask for now; the edges marked sharp; the
edges marked as seams. The edges are joined into runs (`edges.chains_of`),
one curve each. The curves are written by the overlay
(`mesh_overlay.convert`), which `bridge` gives these sources."""

import math
import threading

import bpy
import numpy

from ..base import engine
from ..base.objects import object_of, stretch_of
from . import forms, shown
from .edges import chains_of, marked_seams, marked_sharp
from .request import engine_input, engine_settings_of
from .settings import BASE_PRESET

# The kinds of edges, as the popup lists them: (identifier, name, what it
# is, the marks of the curves made of them: sharp, seam, and whether they
# are locked). All are locked: the quads keep to each, or the remesh says
# which one it could not follow; the artist edits it there.
SOURCES = (
    ("HARD", "Hard Edges", "The edges sharper than the angle that the quads asked for now would follow: plain "
     "curves, since the result carries only the Sharp marks the artist set", (False, False, True)),
    ("SHARP", "Marked Sharp", "The edges marked sharp: curves marked Sharp", (True, False, True)),
    ("SEAMS", "Marked Seams", "The edges marked as seams: curves marked Seam", (False, True, True)),
)
MARKS = {key: marks[:2] for key, _, _, marks in SOURCES}
NAMES = {key: name for key, name, _, _ in SOURCES}
# The angle of the hard edges when none is given: that of the presets.
ANGLE = math.radians(30.0)


def runs(positions, pairs, cuts=()):
    """The edges given as `pairs` of vertices at `positions`, joined into
    runs, cut at the vertices `cuts` too: (points, closed) each."""
    if pairs is None or not len(pairs):
        return []
    return [(positions[run].copy(), closed) for run, closed in chains_of(pairs, cuts) if len(run) >= 2]


def positions_of(mesh):
    positions = numpy.empty(3 * len(mesh.vertices), numpy.float32)
    mesh.vertices.foreach_get("co", positions)
    return positions.reshape(-1, 3)


def search_of(owner, depsgraph, angle=ANGLE, on_forms=True):
    """The search of the hard edges of `owner` sharper than `angle` (in
    radians) the quads asked for now would follow, read from the object
    with its modifiers, or from its forms when it has a Detail Size
    (`forms`), unless `on_forms` is false: (find, forms given), `find()` giving the edges kept and those
    left out as too small for the quads, as pairs of vertices at positions
    it gives too, in the space of the object: those of the forms are where
    they land on the source. Read here, on Blender's thread; `find` may run
    on another: what it reads is copied. The forms given are None, or those
    the search made, to hold once it is done (`forms.hold`)."""
    given = forms.given_of(owner, depsgraph) if on_forms else None
    if given is not None:
        # The density is painted on the source, not on its forms.
        settings, _ = engine_settings_of(owner, None, None, weights=False)
        settings["edge_angle"] = round(math.degrees(angle), 4)

        def find_on_forms():
            finder, positions = forms.finder_of(given)
            kept, left_out = finder.find(BASE_PRESET, settings)
            return kept, left_out, positions

        return find_on_forms, given
    evaluated = shown.evaluated(owner, depsgraph)
    source = evaluated.to_mesh()
    try:
        settings, density = engine_settings_of(owner, evaluated, source)
        settings["edge_angle"] = round(math.degrees(angle), 4)
        stretch = stretch_of(owner)
        given = engine_input(source, BASE_PRESET, settings, density, copy=True, stretch=stretch)
    finally:
        evaluated.to_mesh_clear()
    vertices, triangles, corners = given.counts
    positions = given.kept[0].reshape(-1, 3)
    if stretch is not None:
        positions = positions / stretch

    def find():
        # Here, not before: what the engine works out of a large mesh takes
        # seconds.
        finder = engine.HardEdgeFinder(
            given.addresses[0], vertices, given.addresses[1], triangles, given.addresses[2], corners)
        return (*finder.find(BASE_PRESET, settings, density), positions)

    return find, None


def hard_edges(owner, depsgraph, angle=ANGLE):
    """The hard edges of `owner` sharper than `angle` (in radians) the quads
    asked for now would follow, and those left out as too small for them:
    (positions, kept pairs, left out pairs), on the object with its
    modifiers, or on its forms laid back on it, in the space of the object.
    Forms made for it are held."""
    find, made = search_of(owner, depsgraph, angle)
    kept, left_out, positions = find()
    if made is not None and made.made:
        forms.hold(owner, made, show=False)
    return positions, kept, left_out


# The searches of hard edges running, by the `session_uid` of their object.
SEARCHES = {}


class Search:
    """The hard edges of an object sought on a thread of its own, Blender
    free meanwhile (a sculpt of millions of faces takes minutes); `done(owner,
    found)` is called on Blender's thread once they are, `found` the
    (positions, kept pairs) `lines_of` takes, or with the error."""

    def __init__(self, owner, angle, done):
        find, self.forms = search_of(owner, bpy.context.evaluated_depsgraph_get(), angle)
        self.uid, self.done, self.found, self.error = owner.session_uid, done, None, None
        self.thread = threading.Thread(target=self.work, args=(find,), name="openclare hard edges", daemon=True)
        SEARCHES[self.uid] = self
        self.thread.start()
        bpy.app.timers.register(self.poll, first_interval=0.25)

    def stop(self):
        """Has the Forms it may be making given up."""
        if self.forms is not None:
            self.forms.stop.set()

    def work(self, find):
        try:
            kept, _, positions = find()
            self.found = (positions, kept)
        except Exception as error:  # noqa: BLE001 - given to `done`, whatever it is
            self.error = error

    def poll(self):
        if self.thread.is_alive():
            return 0.25
        if SEARCHES.get(self.uid) is not self:
            # Given up, or forgotten: another file was opened.
            return None
        del SEARCHES[self.uid]
        owner = object_of(self.uid)
        if owner is not None:
            if self.forms is not None and self.forms.made:
                forms.hold(owner, self.forms, show=False)
            self.done(owner, None if self.error else self.found, self.error)
        for window in bpy.context.window_manager.windows:
            for area in window.screen.areas:
                area.tag_redraw()
        return None


def searching(owner):
    """Whether the hard edges of `owner` are being sought."""
    return owner is not None and owner.session_uid in SEARCHES


def give_up(owner):
    """The search of the hard edges of `owner`, if one runs, makes nothing of
    what it finds. Returns whether one ran."""
    search = SEARCHES.pop(owner.session_uid, None)
    if search is None:
        return False
    search.stop()
    return True


def forget():
    """Gives up all the searches and forgets them: their file is closed."""
    for search in SEARCHES.values():
        search.stop()
    SEARCHES.clear()


def marked_of(mesh, kind):
    """The edges of `mesh` marked as `kind` says ("SHARP" or "SEAMS"), two
    vertices each; None if there are none."""
    return marked_sharp(mesh) if kind == "SHARP" else marked_seams(mesh)


def middles(positions, pairs):
    """The middles of the edges given as `pairs` of vertices at `positions`,
    rounded so that one edge read on two meshes gives the same."""
    ends = positions[numpy.asarray(pairs, numpy.int64).reshape(-1, 2)]
    return numpy.round(0.5 * (ends[:, 0] + ends[:, 1]), 5)


def apart_from(positions, pairs, mesh, without):
    """The edges `pairs` at `positions` but those that are also among the
    edges of `mesh` marked as the kinds `without` say: two curves along one
    edge would pull the quads two ways."""
    if pairs is None or not len(pairs) or not without:
        return pairs
    taken = set()
    for kind in without:
        marked = marked_of(mesh, kind)
        if marked is not None:
            taken.update(map(tuple, middles(positions_of(mesh), marked).tolist()))
    if not taken:
        return pairs
    keep = numpy.array([tuple(m) not in taken for m in middles(positions, pairs).tolist()], bool)
    return numpy.asarray(pairs).reshape(-1, 2)[keep].ravel()


def lines_of(owner, kind, angle=None, depsgraph=None, without=(), found=None):
    """The curves made of the edges of `owner` of `kind`
    ("HARD", "SHARP" or "SEAMS"): (points, closed) each, in the space
    of the object, leaving out the edges also marked as the kinds `without`
    say. The hard edges are those sharper than `angle`, sought here unless
    `found` gives them (`Search`); the marked edges are read on its own
    mesh, as the remesh read its marks."""
    mesh = owner.data
    if kind == "HARD":
        positions, kept = found if found is not None else hard_edges(
            owner, depsgraph or bpy.context.evaluated_depsgraph_get(), ANGLE if angle is None else angle)[:2]
        return runs(positions, apart_from(positions, kept, mesh, without))
    positions = positions_of(mesh)
    pairs = marked_of(mesh, kind)
    return runs(positions, apart_from(positions, pairs, mesh, [one for one in without if one != kind]))
