"""A loop edited as a Bezier curve (`Session`), and the pins imposed after
each write of a loop (`impose`): the one way a tool writes the curve of a
loop. Nothing here needs a window.

A curve taken (`Session.take`) is clipped at the cut of the mirror
(`mirror.clipped`), laid on the surface, written (`loops.set_curve`), and
the points pinned with those of the loop follow it, each moved only through
its own loop's curve, laid again (docs/MESH_OVERLAY.md, docs/PINS.md)."""

import math

import bpy

from ..base import bezier, mesh_surface
from . import loops, mirror, pin_cycles

# A line converted from edges that turns by more than this has a corner
# there: the ring of a prism of eight sides goes through its vertices.
EDGE_CORNER = math.radians(40.0)


class Session:
    """A loop of `owner` edited: its curve, and how it is laid. Nothing here
    needs a window."""

    def __init__(self, context, owner, index):
        self.owner, self.index = owner, index
        self.loop = loops.layer(owner.data).items[index]
        self.closed = self.loop.closed and len(self.loop.points) > 2
        self.surface = mesh_surface.surface_of(mesh_surface.surface_tree(context, owner))
        self.step = mesh_surface.step_of(owner)
        self.tolerance = 0.25 * self.step
        self.paper = mesh_surface.paper_of(context, owner)
        self.lay = mesh_surface.laying(context, owner, self.step)
        self.before = [tuple(map(float, point)) for point in loops.points_of(self.loop)], loops.curve_of(self.loop)
        self.curve = self.before[1]
        if not self.curve:
            # A stroke kept as drawn, or a line converted from edges: the
            # curve that holds it best, looser and looser, rather than none
            # to edit. It is laid as this session lays it (`take`): a curve
            # laid whole only at a coarser step would be refused there, and
            # the press on the line would do nothing.
            self.curve = []
            line = bezier.spaced(self.before[0], self.closed, self.step)
            for looser in (0.25, 1.0, 4.0, 16.0):
                tolerance = looser * self.step
                curve, gap = bezier.fit_on(line, self.closed, self.surface, tolerance, self.lay,
                                         corner_angle=EDGE_CORNER)
                if curve and gap <= 2.0 * tolerance:
                    self.curve = curve
                    break
        self.start = self.curve

    def take(self, curve, hurried=False, kept=None):
        """`curve` made that of the loop, if it can be laid whole: whether it
        was. `hurried` while the mouse moves; `kept` as for `loops.set_curve`."""
        if not curve:
            return False
        # Clipped at the cut of the mirror, the points beyond it held there,
        # an end held there leaving it square, by a shorter handle where a
        # long one cannot be laid.
        for share in mirror.SQUARED_SHARES:
            clipped, held, axis = mirror.clipped(self, curve, share)
            line, torn = self.lay(clipped, self.closed)
            if not torn and len(line) >= 2:
                break
            if not held:
                return False
        else:
            return False
        curve = clipped
        self.curve = curve
        loops.set_curve(self.loop, curve, line, self.closed, kept if kept is not None and len(kept) == len(curve) else None)
        if held:
            mirror.hold(self.loop, held, axis)
        # The points pinned on this loop follow it (`pins`).
        impose(bpy.context, self.owner, {self.index}, hurried)
        return True

    def put_back(self):
        points, curve = self.before
        loops.set_curve(self.loop, curve, points, self.closed)
        self.curve = self.start
        impose(bpy.context, self.owner, {self.index})


# How many times the pins are imposed in a row, each loop moved telling the
# pins on it.
ROUNDS = 4
# A point nearer its place than this share of the step is left where it is.
STILL = 1e-3
# A pin being imposed: the writes it makes impose none.
IMPOSING = [False]
# Where each control point was when the pins were last imposed, by the
# address of the mesh: {id: position}. What moved since is what was dragged.
LAST = {}


def give_points(context, owner, k):
    """The control points of loop `k` of `owner` fitted, if it has none yet
    (a line just converted from edges, a stroke kept as drawn), its line left as
    it is until an edit lays it: whether it has control points."""
    loop = loops.layer(owner.data).items[k]
    if len(loop.controls):
        return True
    session = Session(context, owner, k)
    if not session.curve:
        return False
    loops.set_curve(loop, session.curve, session.before[0], session.closed)
    return True


class quiet:
    """Loops written with no pin imposed meanwhile: the pins are imposed
    once, after (`pin_together`)."""

    def __enter__(self):
        self.was, IMPOSING[0] = IMPOSING[0], True

    def __exit__(self, *_):
        IMPOSING[0] = self.was


class Loops:
    """The sessions of the loops of `owner` that pins move, made when first
    needed: each loop's curve, and how it is laid."""

    def __init__(self, context, owner, hurried=False):
        self.context, self.owner, self.hurried = context, owner, hurried
        self.sessions = {}

    def __getitem__(self, k):
        if k not in self.sessions:
            session = Session(self.context, self.owner, k)
            self.sessions[k] = session if session.curve else None
        return self.sessions[k]

    def take(self, k, curve):
        session = self[k]
        return session is not None and session.take(curve, hurried=self.hurried)


def curve_now(project, k):
    loop = project.items[k]
    return loops.curve_of(loop), loop.closed and len(loop.points) > 2


def impose(context, owner, moved, hurried=False, settle=False):
    """The pins of `owner` imposed after the loops `moved` (indices) were
    written: the points pinned with theirs follow; a point
    slides on the loop it rests on. `settle`: every pin put right, as after
    the shape changed. Returns the loops it moved."""
    if IMPOSING[0]:
        return set()
    project = loops.layer(owner.data)
    if not pin_cycles.any_pin(project) and not mirror.any_held(owner):
        return set()
    with quiet():
        return _impose(context, owner, project, set(moved), hurried, settle)


def remember(owner, found=None):
    """Where the control points of `owner` are now, for the next `impose`."""
    found = pin_cycles.by_id(loops.layer(owner.data)) if found is None else found
    LAST[owner.data.as_pointer()] = {one: tuple(control.co) for one, (_, _, control) in found.items()}


def _impose(context, owner, project, changed, hurried, settle):
    """Rounds of `impose`: where the points pinned together are to go, then
    their loops moved there, until nothing moves."""
    sessions = Loops(context, owner, hurried)
    still = STILL * mesh_surface.step_of(owner)
    moved_now = set()
    for _ in range(ROUNDS):
        found = pin_cycles.tidy(project)
        places = _places(context, owner, found, LAST.get(owner.data.as_pointer(), {}), changed, still, settle)
        remember(owner, found)
        if not places:
            break
        changed = _moved(sessions, places)
        moved_now |= changed
        if not changed:
            break
    remember(owner)
    return moved_now


def _places(context, owner, found, last, changed, still, settle):
    """Where the points of each group of pins are to go, {loop: {index:
    place}}: to the point dragged since `last`, else, after a loop of
    `changed` moved (or always if `settle`), to a point of it; on the cut of
    the mirror if a point of the group is held there. The points held on
    the cut that left it go back on it."""

    def moved(one, control):
        return math.dist(control.co, last.get(one, control.co))

    places = {}
    for group in pin_cycles.groups(found):
        members = [(moved(one, found[one][2]), found[one]) for one in group]
        movers = [m for m in members if m[0] > still]
        spread = max(math.dist(members[0][1][2].co, m[1][2].co) for m in members)
        if movers:
            # The point dragged: the others go with it.
            source = max(movers, key=lambda m: m[0])[1]
        elif spread > still and (settle or any(m[1][0] in changed for m in members)):
            source = next((m[1] for m in members if m[1][0] in changed), members[0][1])
        else:
            continue
        place = mirror.held_place(context, owner, [m[1][2] for m in members], tuple(source[2].co))
        for _, (k, n, control) in members:
            if math.dist(control.co, place) > still:
                places.setdefault(k, {})[n] = place
    for (k, n), place in mirror.strays(context, owner).items():
        places.setdefault(k, {}).setdefault(n, place)
    return places


def _moved(sessions, places):
    """Each loop's control points moved to their `places` through its curve
    (`bezier.moved`), the curve laid again: the loops that took it."""
    changed = set()
    for k, moves in places.items():
        session = sessions[k]
        if session is None:
            continue
        curve = session.curve
        for n, place in moves.items():
            if n < len(curve):
                curve = bezier.moved(curve, session.closed, n, place, session.surface)
        if sessions.take(k, curve):
            changed.add(k)
    return changed
