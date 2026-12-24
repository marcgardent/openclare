"""All or nothing: the curves of the active overlay put back as they were,
their pins and the points chosen with them, when a gesture is refused half
way. Nothing here needs a window."""

import contextlib
import functools

import numpy

from . import edit_session, loops, selection

# The columns of the points of a loop's line, read and written in one go:
# name, type, how many numbers a point.
POINTS = (("co", numpy.float32, 3), ("anchor_vertices", numpy.int32, 3), ("anchor_weights", numpy.float32, 2),
          ("anchor_face", numpy.int32, 1))
# What the overlay itself keeps of its curves.
OVERLAY = ("active", "control", "next_id")


def fields(struct):
    """Every property of `struct` but its collections, {name: value}."""
    found = {}
    for one in struct.bl_rna.properties:
        if one.identifier != "rna_type" and one.type != "COLLECTION":
            value = getattr(struct, one.identifier)
            found[one.identifier] = tuple(value) if getattr(one, "is_array", False) else value
    return found


def column(loop, name, kind, width):
    values = numpy.empty(width * len(loop.points), kind)
    loop.points.foreach_get(name, values)
    return values.tobytes()


def curves_of(project):
    """The curves of the overlay `project` as they are, to compare and to
    put back."""
    return [(fields(loop), [column(loop, *one) for one in POINTS], [fields(control) for control in loop.controls])
            for loop in project.items]


class Kept:
    """The curves of the active overlay of `owner` as they are now."""

    def __init__(self, owner):
        self.owner, self.index = owner, loops.layer_index(owner.data)
        project = loops.layer(owner.data)
        # A mesh with no overlay yet has no curve to lose.
        self.curves = None if project is loops.NO_OVERLAY else curves_of(project)
        self.overlay = None if project is loops.NO_OVERLAY else [getattr(project, name) for name in OVERLAY]
        self.chosen = selection.kept(owner)

    def put_back(self):
        """The curves made what they were. Nothing is written if nothing
        changed."""
        if self.curves is None:
            return
        project = self.owner.data.mesh_overlays.items[self.index]
        if curves_of(project) != self.curves:
            project.items.clear()
            for said, columns, controls in self.curves:
                loop = project.items.add()
                for name, value in said.items():
                    loops.put(loop, name, value)
                loops.put_points(loop, {
                    name: numpy.frombuffer(data, kind).reshape((-1,) if width == 1 else (-1, width))
                    for (name, kind, width), data in zip(POINTS, columns)})
                for values in controls:
                    control = loop.controls.add()
                    for name, value in values.items():
                        setattr(control, name, value)
            loops.redraw_views()
        for name, value in zip(OVERLAY, self.overlay):
            if getattr(project, name) != value:
                loops.put(project, name, value)
        selection.choose(self.owner, self.chosen)
        edit_session.remember(self.owner)


@contextlib.contextmanager
def all_or_nothing(owner):
    """The curves of `owner` put back if what runs within raises."""
    kept = Kept(owner)
    try:
        yield kept
    except Exception:
        kept.put_back()
        raise


def whole(gesture):
    """`gesture`(context, owner, ...) made whole or not at all: if it raises,
    a refusal above all, the curves are as they were."""

    @functools.wraps(gesture)
    def done(context, owner, *arguments, **options):
        with all_or_nothing(owner):
            return gesture(context, owner, *arguments, **options)

    return done
