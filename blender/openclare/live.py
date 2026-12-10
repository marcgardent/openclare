"""Live Draft: the draft of the active object made again by itself, a
moment after its shape, its settings, its loops or its poles stop changing,
and shown in it (see `shown`) once in. A change that comes while a draft is
being made stops it: only the draft of the latest change is shown.

Read as Remesh to Quads reads the object: its source is shown the time it is
read, then the model it showed again while the draft is made, then the new
draft. Another model chosen in the menu of its modifier is no change (see
`preview.shape_changed`), nor what Remesh to Quads or Draft made: what they
made is up to date with what the object was when they began. What the
engine is given is kept by its fingerprint: a change that gives the same
makes nothing again. The toggle belongs to the window manager,
which is not saved, as the preview of the hard edges does.
"""

import time
import zlib

import bpy

# How long the object stays as it is before its draft is made again, in
# seconds: a stroke, a drag of a point or a setting typed is over by then.
QUIET = 0.5
# How often the object is looked at, in seconds.
TICK = 0.2
# How often the ring turns while a draft is made, in seconds, and how long
# it takes to go round.
SPIN_TICK = 0.05
SPIN_TURN = 1.0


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


def is_on(context=None):
    return bool(getattr((context or bpy.context).window_manager, "openclare_live_draft", False))


class Reader:
    """What Remesh to Quads does to read the object and make the object of
    the draft, without its window: what it says is kept, the last line for
    the panel."""

    draft = True

    def __init__(self):
        self.said = []

    def report(self, kind, message):
        self.said.append(message)


def reader_class():
    from . import Remeshing

    return type("LiveReader", (Reader, Remeshing), {})


def curves_key(owner):
    """The loops of `owner` as the engine is given them."""
    from . import loops, mirror

    curves, marks = loops.loops_of(owner.data, mirror.axis_of(owner))
    return tuple((curve[0].tobytes(), *curve[1:]) if len(curve) else () for curve in curves), tuple(marks)


def key_of(owner):
    """What the draft of `owner` depends on and is cheap to look at: which
    object, the changes of its shape, its settings, its loops and poles, its
    scale."""
    from . import experimental, poles, preview, stretch_of

    settings = owner.openclare
    values = tuple(
        repr(getattr(settings, prop.identifier)) for prop in settings.bl_rna.properties
        if prop.identifier not in {"rna_type", "name"}
    )
    placed = tuple(tuple(map(tuple, pole)) if not isinstance(pole, (int, float)) else pole
                   for pole in (poles.placed(owner.data, stretch_of(owner)) if experimental.shown() else []))
    return (owner.name, owner.as_pointer(), preview.generation_of(owner.name), values, curves_key(owner), repr(placed),
            tuple(round(x, 6) for x in owner.matrix_world.to_scale()))


def fingerprint(given):
    """What tells the engine was given the same."""
    crc = 0
    for array in list(given.kept or ()) + [given.density, given.groups, given.edges]:
        if array is not None:
            crc = zlib.crc32(memoryview(array).cast("B"), crc)
    curves = tuple((curve[0].tobytes(), *curve[1:]) for curve in given.curves)
    return crc, given.counts, repr(sorted(given.settings.items())), given.preset, repr(curves), repr(given.poles)


def step(now):
    """One look at the active object, at time `now` (in seconds). Returns
    when to look again, or None once Live is off."""
    from . import RUNNING, draft_first, preview

    if not is_on():
        stop_job()
        state.key, state.status = None, "idle"
        return None
    if RUNNING is not None:
        # Remesh to Quads goes first: its result is what is shown, and up to
        # date with the object as it was when it began.
        stop_job()
        if not state.running:
            state.running, state.pending, state.status = True, False, "idle"
            began = preview.watched_object()
            state.key = key_of(began) if began is not None else None
            if began is not None:
                state.done[began.name] = state.key
        return TICK
    state.running = False
    owner = preview.watched_object()
    if owner is None or not draft_first(owner.openclare):
        stop_job()
        state.key, state.status = None, "idle"
        return TICK
    if owner.mode != "OBJECT":
        # Edited: looked at again once out of Edit Mode, or any other mode.
        if state.job is not None:
            stop_job()
            state.key = None
        return TICK
    key = key_of(owner)
    if key != state.key:
        state.key = key
        stop_job()
        if state.done.get(owner.name) == key:
            state.pending, state.status = False, "idle"
        else:
            state.changed_at, state.pending, state.status = now, True, "waiting"
        redraw()
    job = state.job
    if job is not None and not job.thread.is_alive():
        state.job = None
        if job.error is not None:
            if not job.stop.is_set():
                state.status, state.error = "failed", str(job.error)
                redraw()
        elif state.owner == owner.name and not state.pending:
            show(owner, job)
    if state.pending and state.job is None and now - state.changed_at >= QUIET:
        state.pending = False
        start(owner)
    if state.status == "computing":
        # The ring turns.
        redraw()
        return SPIN_TICK
    return TICK


def start(owner):
    """Reads `owner` as Remesh to Quads does and has the engine make its draft
    in a thread of its own, unless it was given the same for the draft shown."""
    from . import Run, shown

    reader = reader_class()()
    # Shown again once the object is read: its source only the time to read
    # it, the model chosen stays until the new draft is in.
    before = shown.choice(owner)
    begun = reader.begin(bpy.context, owner, copy=True)
    if before != "Source":
        shown.choose(owner, before)
    if begun is None:
        state.status, state.error = "failed", reader.said[-1] if reader.said else "could not be read"
        redraw()
        return
    given, _ = begun
    printed = fingerprint(given)
    if printed == state.shown and shown.holder(owner, "Draft") is not None:
        # The same as the draft there: not made again.
        state.done[owner.name] = state.key
        state.status = "idle"
        redraw()
        return
    state.owner, state.given, state.reader, state.printed = owner.name, given, reader, printed
    state.started_key = state.key
    state.job = Run(given)
    state.job.thread.start()
    state.status, state.error = "computing", None
    redraw()


def show(owner, job):
    """Puts the draft `job` made into `owner`, and shows it."""
    from . import last_report, shown

    last_report.pop("draft", None)
    context = bpy.context
    selected = list(context.selected_objects)
    made = state.reader.finish(context, owner, job.made, state.given)
    shown.adopt(owner, made, "Draft")
    # The selection as it was: the object made is gone.
    for other in selected:
        other.select_set(True)
    context.view_layer.objects.active = owner
    state.shown, state.status = state.printed, "idle"
    state.done[owner.name] = state.started_key
    redraw()


def stop_job():
    if state.job is not None:
        state.job.stop.set()


def redraw():
    for window in getattr(bpy.context.window_manager, "windows", ()):
        for area in window.screen.areas:
            if area.type in {"PROPERTIES", "VIEW_3D"}:
                area.tag_redraw()


def status_text():
    """What the panel says of Live, or None while there is nothing to say."""
    if not is_on():
        return None
    if state.status == "computing":
        return "Live: making the draft..."
    if state.status == "waiting":
        return "Live: waiting for the changes to stop"
    if state.status == "failed":
        return f"Live: {state.error}"
    return "Live: the draft is up to date"


def draw_busy(layout, text="Live: making the draft"):
    """A ring that turns while the draft is made: no stages, just that it is
    being made. Returns whether it was drawn."""
    if not is_on() or state.status != "computing":
        return False
    turn = (time.monotonic() % SPIN_TURN) / SPIN_TURN
    layout.progress(factor=turn, type="RING", text=text)
    return True


def tick():
    try:
        return step(time.monotonic())
    except ReferenceError:
        state.key = None
        return TICK


def toggled(wm, context):
    if wm.openclare_live_draft:
        state.key, state.shown, state.done = None, None, {}
        if not bpy.app.timers.is_registered(tick):
            bpy.app.timers.register(tick, first_interval=0.0, persistent=True)
    else:
        stop()


def stop():
    stop_job()
    state.key, state.status, state.pending, state.done = None, "idle", False, {}
    if bpy.app.timers.is_registered(tick):
        bpy.app.timers.unregister(tick)


@bpy.app.handlers.persistent
def file_loaded(*_):
    stop_job()
    state.__init__()
    if is_on() and not bpy.app.timers.is_registered(tick):
        bpy.app.timers.register(tick, first_interval=0.0, persistent=True)


def register():
    bpy.types.WindowManager.openclare_live_draft = bpy.props.BoolProperty(
        name="Live",
        description=(
            "Make the draft again by itself a moment after the object, its settings, its loops or its poles "
            "stop changing, and show it"
        ),
        default=False,
        update=toggled,
    )
    bpy.app.handlers.load_post.append(file_loaded)


def unregister():
    stop()
    if file_loaded in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(file_loaded)
    del bpy.types.WindowManager.openclare_live_draft
