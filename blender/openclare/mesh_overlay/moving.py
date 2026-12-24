"""Several control points moved together on the surface as the mouse goes (G,
R, S, and a drag of one of the points chosen; docs/MESH_OVERLAY.md EDI-01):
each is moved on the screen, and laid on the surface under its new place."""

from ..base import bezier, mesh_surface, pixels
from . import edit_session, loops, pin_cycles


def screen(context, owner, point):
    at = pixels.to_screen(context, owner, point)
    return None if at is None else (at.x, at.y)


def with_pins(owner, found):
    """The control points `found`, {loop: indices}, and those pinned with
    them: a pin moves as one place, whichever of its points are chosen
    (docs/MESH_OVERLAY.md PIN-04)."""
    project = loops.layer(owner.data)
    known, every = pin_cycles.by_id(project), {k: set(points) for k, points in found.items()}
    for k, points in found.items():
        for n in points:
            control = project.items[k].controls[n] if n < len(project.items[k].controls) else None
            for one in pin_cycles.group_of(known, control.id) if control is not None and control.pin_kind else ():
                every.setdefault(known[one][0], set()).add(known[one][1])
    return every


class Moving:
    """The control points `found` of `owner`, {loop: indices}, taken to be
    moved: `sessions`, each loop's session with where its points are on the
    screen, [(session, {index: (x, y)})]."""

    def __init__(self, context, owner, found):
        self.owner, self.tree = owner, mesh_surface.surface_tree(context, owner)
        self.sessions, self.last = [], {}
        for k, points in sorted(found.items()):
            session = edit_session.Session(context, owner, k)
            if not session.curve:
                continue
            if not session.before[1] and not session.take(session.curve):
                continue
            session.start = session.curve
            ats = {n: screen(context, owner, session.curve[n][0]) for n in points if n < len(session.curve)}
            self.sessions.append((session, {n: at for n, at in ats.items() if at is not None}))

    def ats(self):
        """Where every point is on the screen, before it is moved."""
        return [at for _, ats in self.sessions for at in ats.values()]

    def to(self, context, placed, exact=None, move=None):
        """Each point taken under `placed(at)`, a place on the screen given
        the one it was at, its last place kept off the object; whether each
        loop could be laid. `exact`, {(loop, index): place}, are put where it
        says; `move(curve, closed, index, place, surface)` is how a point is
        moved (`bezier.moved`)."""
        move, done = move or bezier.moved, True
        for session, ats in self.sessions:
            # Cut at the mirror by the first move, a loop is no longer the
            # one taken: its points are looked up again (`Session.where`).
            curve, closed = session.start, session.closed
            for n, at in ats.items():
                now = session.where(n)
                if now is None:
                    continue
                place = exact.get((session.index, n)) if exact else None
                if place is None:
                    place = pixels.hit(context, self.owner, self.tree, placed(at))
                place = self.last[session.index, n] = (
                    tuple(place) if place is not None else self.last.get((session.index, n)))
                if place is not None:
                    curve = move(curve, closed, now, place, session.surface)
            done &= session.take(curve, hurried=True)
        return done

    def put_back(self):
        for session, _ in reversed(self.sessions):
            session.put_back()
