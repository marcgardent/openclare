"""A run of the engine that Blender does not wait for: the thread it goes on
in (`Run`), and what the operators that remesh do while it goes
(`Background`): a timer reads it, Esc stops it, its draft is shown first."""

import queue
import re
import threading
import time

import bpy

from ..base import engine
from ..base.objects import select_only
from . import extend, place, shown, tmesh, watching
from .report import last_report, said_of, worth_a_line
from .request import drafted, engine_run
from .results import source_of
from .settings import decimating, draft_first


# Stages of a run on a model in one piece, for the progress shown.
STAGES = 9


#: What a run tells, between its stages, once its draft is in.
DRAFT_DONE = object()


# The run going on in the background, if any: one at a time.
RUNNING = None


def running_on(owner):
    """Whether the run going on is of `owner`, or of the object `owner` was
    remeshed from, whose mesh it is about to replace."""
    if RUNNING is None or RUNNING.view is None:
        return False
    return RUNNING.view.owner_name in {each.name for each in (owner, source_of(owner)) if each is not None}


def progress_of(stages):
    """How far a run is, from 0 to 1: the stages begun out of `STAGES` for
    each piece. The pieces are meshed at the same time, so the count, not
    the piece last heard of, says how far it is."""
    if not stages:
        return 0.0
    piece = re.match(r"piece \d+ of (\d+): ", stages[-1])
    count = int(piece[1]) if piece else 1
    return min(len(stages) / (count * STAGES), 1.0)


class Stop(threading.Event):
    """The wish that a run be stopped: heard between its stages, and by the
    making of the Forms it is decided on, if it has to make them."""

    def __init__(self, given):
        super().__init__()
        self.forms = given.forms

    def set(self):
        super().set()
        if self.forms is not None:
            self.forms.stop.set()


class Run:
    """A run of the engine going on in a thread of its own. The thread only
    calls the engine; what it says of its stages is queued, and read on
    Blender's main thread, the only one that may touch Blender."""

    def __init__(self, given, draft=False, view=None):
        self.given = given
        self.told = queue.SimpleQueue()
        self.stop = Stop(given)
        self.made = self.error = None
        # With `draft`, a run whose loops are not closed comes first: what it
        # made, once in, is `drafted`, until the main thread shows it.
        self.draft, self.drafted = draft, None
        # What the stages show goes to `view` (a `watching.View`), if any. The
        # run that closes the loops can be hurried: it then keeps the loops
        # it has closed so far. `closing` once it is under way.
        self.view, self.hurry, self.closing = view, engine.Hurry(), not draft
        if view is not None:
            view.progress.passes = 2 if draft else 1
        # Read on the main thread, for the panel: where the run is.
        self.stages, self.done = [], 0.0
        self.stage = "making the Forms" if self.makes_forms() else "starting"
        self.thread = threading.Thread(target=self.work, name="openclare", daemon=True)

    def work(self):
        shown = None if self.view is None else self.view.receive
        try:
            if self.draft:
                self.drafted = engine_run(
                    drafted(self.given), self.on_stage, shown, watching.STAGES, on_count=self.on_count)
                # The stages start again, for the bar of the run that closes.
                self.told.put(DRAFT_DONE)
                self.closing = True
            self.made = engine_run(self.given, self.on_stage, shown, watching.STAGES, self.hurry, self.on_count)
        except Exception as error:  # noqa: BLE001
            self.error = error
        finally:
            self.hurry.free()

    def makes_forms(self):
        """Whether the run has the Forms it is decided on still to make."""
        return self.given.forms is not None and self.given.forms.forms is None

    def hurry_up(self):
        """While the loops are being closed, has the run keep those it has
        closed so far and end; whether it did. Otherwise (the Forms or the
        draft under way, or hurried already) it is for the caller to stop
        it."""
        if not self.closing or self.makes_forms() or self.hurry.is_set or self.stop.is_set():
            return False
        self.hurry.set()
        return self.hurry.is_set

    def on_stage(self, stage):
        self.told.put(stage)
        return self.stop.is_set()

    def on_count(self, what, value):
        # For the diagram of the view alone, in turn with the stages.
        if self.view is not None:
            self.told.put((what, value))

    def news(self):
        """The stages begun since last asked, in order; `stage` and `done`
        are brought up to date. What the stages counted (("tris", 30164))
        goes to the diagram of the view alone, in turn with the stages."""
        new = []
        now = time.monotonic()
        diagram = None if self.view is None else self.view.progress
        while True:
            try:
                stage = self.told.get_nowait()
            except queue.Empty:
                break
            if stage is DRAFT_DONE:
                # The run that closes the loops starts: the bar from nought.
                self.stages, new = [], []
                self.stage, self.done = "closing the loops", 0.0
                if diagram is not None:
                    diagram.next_pass(now)
                continue
            if isinstance(stage, tuple):
                diagram.counted(*stage)
                continue
            if diagram is not None:
                diagram.told(stage, now)
            new.append(stage)
        if new:
            self.stages += new
            self.stage, self.done = new[-1], progress_of(self.stages)
        return new


class Background:
    """The operators that remesh, run without waiting for the engine when
    clicked: `target` is the object to remesh, `done` what follows once its
    result is made."""

    def invoke(self, context, event):
        global RUNNING
        if bpy.app.background:
            return self.execute(context)
        # Clicked: the models go into the object (`in_place`).
        self.clicked = True
        try:
            engine.library()
        except engine.EngineError as error:
            self.report({"ERROR"}, f"openclare: {error}")
            return {"CANCELLED"}
        original = self.target(context)
        if decimating(original.oc1_settings):
            # Blender's own, and quick: no thread.
            return self.done(context, self.decimate(context, original))
        self.original, self.workspace = original, context.workspace
        # The holder of the draft, once it is shown.
        self.draft_object = None
        # The curves computed first, on a thread of their own too: the engine
        # runs once they are (`modal`).
        self.before = self.curves_first(original)
        if self.before is not None:
            self.job = RUNNING = self.before
            self.workspace.status_text_set("openclare: computing the curves... (Esc to stop)")
        elif not self.launch(context):
            return {"CANCELLED"}
        manager = context.window_manager
        self.timer = manager.event_timer_add(0.1, window=context.window)
        manager.modal_handler_add(self)
        place.redraw()
        return {"RUNNING_MODAL"}

    def launch(self, context):
        """Runs the engine on a thread of its own; whether the object could
        be read."""
        global RUNNING
        original = self.original
        begun = self.begin(context, original, copy=True)
        if begun is None:
            return False
        given, _ = begun
        view = watching.start(original, getattr(given, "stretch", None))
        self.job = RUNNING = Run(given, draft=self.draft_comes_first(original), view=view)
        self.workspace.status_text_set(f"openclare: remeshing '{original.name}'... (Esc to stop)")
        self.job.thread.start()
        return True

    def after_curves(self, context):
        """The curves computed first: once they are, the engine is run."""
        place.redraw()
        if self.before.going():
            return {"PASS_THROUGH"}
        before, self.before, launched = self.before, None, False
        said = before.said()
        if said is not None:
            self.report({"WARNING" if before.failed is None else "ERROR"}, f"openclare: {said}")
        else:
            try:
                launched = self.launch(context)
            except ReferenceError:
                self.report({"ERROR"}, "openclare: the object was removed while its curves were being computed")
        if launched:
            return {"PASS_THROUGH"}
        self.end(context)
        return {"CANCELLED"}

    def modal(self, context, event):
        job = self.job
        if event.type == "ESC" and event.value == "PRESS":
            if job.hurry_up():
                self.workspace.status_text_set("openclare: keeping the loops closed so far... (Esc to stop)")
            else:
                job.stop.set()
                self.workspace.status_text_set("openclare: stopping...")
            return {"RUNNING_MODAL"}
        # Read at each tick of a timer, ours or another's; every other event
        # goes on to Blender, which stays free.
        if event.type != "TIMER":
            return {"PASS_THROUGH"}
        if self.before is not None:
            return self.after_curves(context)
        self.read_news(context, job)
        watching.tick()
        place.redraw()
        if job.thread.is_alive():
            return {"PASS_THROUGH"}
        made = job.made is not None and job.error is None and not job.stop.is_set()
        self.end(context, watching.DIAGRAM_LINGER if made else 0.0)
        return self.ended(context, job)

    def read_news(self, context, job):
        """Says the stages `job` began since the last tick, and shows its
        draft once it is in."""
        stop = "Esc keeps the best loops so far" if job.closing else "Esc to stop"
        for stage in job.news():
            if not job.stop.is_set() and not job.hurry.is_set:
                self.workspace.status_text_set(f"openclare: {stage}... ({stop})")
            if worth_a_line(stage):
                self.report({"INFO"}, f"openclare: {stage}")
        if job.drafted is not None and self.draft_object is None and not job.stop.is_set():
            try:
                self.show_draft(context, job)
            except ReferenceError:
                job.stop.set()

    def ended(self, context, job):
        """What the operator comes to once `job` is over: stopped, failed, or
        its result made."""
        kept = self.draft_object is not None
        if job.stop.is_set():
            if kept:
                self.report({"WARNING"}, "openclare: stopped, the draft is kept: its loops are not closed")
                return {"FINISHED"}
            self.report({"WARNING"}, "openclare: stopped, nothing made")
            return {"CANCELLED"}
        if job.error is not None:
            said = said_of(job.error, getattr(self, "curve_names", []))
            self.report({"ERROR"}, f"openclare: {said}" + ("; the draft is kept" if kept else ""))
            self.failed_on(self.original, job.error)
            return {"FINISHED"} if kept else {"CANCELLED"}
        last_report.pop("draft", None)
        try:
            made = self.finish(context, self.original, job.made, job.given)
        except ReferenceError:
            self.report({"ERROR"}, "openclare: the object was removed while it was being remeshed")
            return {"CANCELLED"}
        return self.done(context, made)

    def show_draft(self, context, job):
        """Shows the draft `job` made, its loops not closed, in the object
        remeshed (see `shown`), while the loops are closed."""
        made = self.finish(context, self.original, job.drafted, drafted(job.given))
        self.draft_object = self.adopted(context, self.original, made, "Draft")
        self.report({"INFO"}, "openclare: draft shown; closing the loops (Esc keeps the best so far)")

    def draft_comes_first(self, original):
        """Whether the run on `original` makes and shows a draft before the
        refined mesh: for the refined mesh, in place, with loops to close,
        when the object holds no draft yet. A draft it holds is kept as it
        is: the run makes the refined mesh alone."""
        return (self.in_place(original) and draft_first(original.oc1_settings) and not getattr(self, "draft", False)
                and shown.holder(original, "Draft") is None)

    def in_place(self, original):
        """Whether the models of the remesh of `original` go into it (see
        `shown`), rather than into an object of their own: for a click, not
        a script (the bench, the tests read the result as an object); not for
        Remesh Again on a result of an earlier version, nor while an extension (the PRO edition) is to take the result on."""
        settings = original.oc1_settings
        # Triangles (Decimate) have no draft: they are the Refined model.
        return (getattr(self, "clicked", False) and self.drafts
                and (draft_first(settings) or settings.output == "TRIANGLES") and not extend.EXTENSIONS)

    def adopted(self, context, original, made, name, keep_draft=True):
        """Takes the object `made` into `original` as its model `name`, shown;
        `original` is made the active object again. Returns the holder."""
        shown.adopt(original, made, name, keep_draft)
        select_only(context, original)
        return shown.holder(original, name)

    def cancel(self, context):
        # Blender ends the operator (a file loaded, Blender closed): the
        # engine is asked to stop, and what it makes is dropped.
        self.job.stop.set()
        self.end(context)

    def end(self, context, linger=0.0):
        global RUNNING
        context.window_manager.event_timer_remove(self.timer)
        RUNNING = None
        laid = watching.stop(linger)
        if laid:
            # The T-mesh of the run that made its mesh, kept in the file.
            try:
                tmesh.keep(self.original, laid)
            except ReferenceError:
                pass
        try:
            self.workspace.status_text_set(None)
        except ReferenceError:
            pass
        place.redraw()

    def execute(self, context):
        return self.done(context, self.run(context, self.target(context)))
