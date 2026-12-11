"""What Live knows (`live`): where it is (`state`), what the draft of an
object depends on (`key_of`), and the models Remesh to Quads or Draft made
by hand, up to date with the object as it was read (`made_by_hand`). Below
Live, Remesh to Quads and its job: they tell it what they read and made."""

from . import experimental, generations, loops, mirror, poles
from .objects import stretch_of


class State:
    def __init__(self):
        self.key, self.changed_at, self.pending = None, 0.0, False
        self.job = self.owner = self.given = None
        # The fingerprint of what the engine was given for the draft shown.
        self.shown = None
        # What the panel says: idle, waiting, computing, or the error.
        self.status, self.error = "idle", None
        # What the object was when Remesh to Quads began, while it runs.
        self.running = False
        # For each object (by name), what it was when its draft shown was
        # made: what it is again (selected again, out of Edit Mode with
        # nothing edited) makes nothing.
        self.done = {}


state = State()


def curves_key(owner):
    """The loops of `owner` as the engine is given them."""
    curves, marks = loops.loops_of(owner.data, mirror.axis_of(owner))
    return tuple((curve[0].tobytes(), *curve[1:]) if len(curve) else () for curve in curves), tuple(marks)


def key_of(owner):
    """What the draft of `owner` depends on and is cheap to look at: which
    object, the changes of its shape, its settings, its loops and poles, its
    scale."""
    settings = owner.openclare
    values = tuple(
        repr(getattr(settings, prop.identifier)) for prop in settings.bl_rna.properties
        if prop.identifier not in {"rna_type", "name"}
    )
    placed = poles.placed(owner.data, stretch_of(owner)) if experimental.shown() else []
    return (owner.name, owner.as_pointer(), generations.generation_of(owner.name), values, curves_key(owner), frozen(placed),
            tuple(round(x, 6) for x in owner.matrix_world.to_scale()))


def frozen(value):
    """`value` (numbers, arrays, and lists or tuples of them, such as the
    poles placed: a point and a valence each) as a tuple that compares."""
    if hasattr(value, "tobytes"):
        return (value.dtype.str, value.shape, value.tobytes())
    if isinstance(value, (list, tuple)):
        return tuple(frozen(item) for item in value)
    return value


def made_by_hand(owner, key):
    """Remesh to Quads or Draft put models into `owner`, read when it was as
    `key` says (`key_of`): Live, on or turned on later, makes nothing again
    while it stays so."""
    if key is not None:
        state.done[owner.name] = key
