"""A loop edited as a Bezier curve (`Session`), and the pins imposed after
each write of a loop (`impose`): the one way a tool writes the curve of a
loop. Nothing here needs a window.

A curve taken (`Session.take`) is clipped at the cut of the mirror
(`mirror.clipped`), laid on the surface, written (`loops.set_curve`), and
the points pinned with those of the loop follow it, each moved only through
its own loop's curve, laid again (docs/DOM.md, docs/PINS.md)."""

import math
import time

import bpy

from . import bezier, loops, mesh_surface, mirror, pin_cycles

# How long the cuts of the mesh may take at one move of the mouse, seconds.
PATIENCE = 0.03


class Session:
    """A loop of `owner` edited: its curve, and how it is laid. Nothing here
    needs a window."""

    def __init__(self, context, owner, index):
        self.owner, self.index = owner, index
        self.loop = owner.data.openclare_loops.items[index]
        self.closed = self.loop.closed and len(self.loop.points) > 2
        self.surface = mesh_surface.surface_of(mesh_surface.surface_tree(context, owner))
        self.step = mesh_surface.step_of(owner)
        self.tolerance = 0.25 * self.step
        self.bridge = mesh_surface.bridge_of(context, owner)
        self.paper = mesh_surface.paper_of(context, owner)
        self.lay = mesh_surface.laying(context, owner, self.step, self.tolerance)
        self.spent, self.hurried = 0.0, False
        self.before = [tuple(map(float, point)) for point in loops.points_of(self.loop)], loops.curve_of(self.loop)
        self.curve = self.before[1]
        if not self.curve:
            # A stroke kept as drawn: the curve that holds it best, looser and
            # looser, rather than none to edit.
            for looser in (1.0, 4.0, 16.0):
                found = loops.fitted(context, owner, self.before[0], self.closed, looser * self.step)
                if found is not None:
                    break
            self.curve = found[0] if found is not None else []
        self.start = self.curve

    def cut(self, a, b):
        if self.hurried and self.spent > PATIENCE:
            return None
        began = time.perf_counter()
        way = self.bridge(a, b)
        self.spent += time.perf_counter() - began
        return way

    def take(self, curve, hurried=False, kept=None):
        """`curve` made that of the loop, if it can be laid whole: whether it
        was. `hurried` while the mouse moves; `kept` as for `loops.set_curve`."""
        if not curve:
            return False
        self.spent, self.hurried = 0.0, hurried
        # Clipped at the cut of the mirror, the points beyond it held there.
        curve, held, axis = mirror.clipped(self, curve)
        line, torn = self.lay(curve, self.closed)
        if torn or len(line) < 2:
            return False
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
    project = owner.data.openclare_loops
    if not pin_cycles.any_pin(project) and not mirror.any_held(owner):
        return set()
    with quiet():
        return _impose(context, owner, project, set(moved), hurried, settle)


def remember(owner, found=None):
    """Where the control points of `owner` are now, for the next `impose`."""
    found = pin_cycles.by_id(owner.data.openclare_loops) if found is None else found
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
