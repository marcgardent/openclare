"""What the two operators that remesh have in common (`Remeshing`): the
object read, the engine run, the result made and said."""

from ..base import engine
from ..base.objects import stretch_of
from . import computed, curves, experimental, extend, forms, poles, shown
from .decimate import decimated
from .job import STAGES
from .report import REPORT, last_report, made_of, said_of, said_of_run, worth_a_line
from .request import drafted, engine_input, engine_run, engine_settings_of
from .result import kind_of, mesh_of, place_result
from .settings import BASE_PRESET, decimating, of_ngons, output_of, symmetry_axis


class Remeshing:
    """What the two buttons that remesh have in common: the run, and what
    is said of it while it goes.

    Clicked in Blender, the engine runs in a thread of its own and Blender
    stays free: the panel shows a bar, Esc stops the run. From a script or
    in the background, the operator waits for the engine."""

    def say(self, context, message, done=0):
        """Shows where the run is: in the status bar and in the Info log, and
        on the cursor as stages out of `STAGES`. While the operator waits
        for the engine, Blender draws them once it is done: nothing forces a
        redraw, which Blender's documentation advises against."""
        context.workspace.status_text_set(f"openclare: {message}...")
        context.window_manager.progress_update(done)
        if worth_a_line(message):
            self.report({"INFO"}, f"openclare: {message}")

    def curves_due(self, original):
        """Whether the remesh of `original` follows computed curves that are
        to be computed first (OCP-06)."""
        return (all(variant.reads_curves(original.oc1_settings) for variant in extend.VARIANTS)
                and computed.followed(original) and computed.out_of_date(original))

    def curves_first(self, original):
        """The computing of the curves `original` follows, begun on a thread
        of its own, that its remesh waits for; None if none is due."""
        return computed.BeforeRemesh(original) if self.curves_due(original) else None

    def begin(self, context, original, copy):
        """Reads `original` and its settings into what the engine is given.
        Returns it with a function to call once the engine is done with the
        evaluated mesh (at once with `copy`), or None if it could not be
        read, which is reported."""
        settings = original.oc1_settings
        last_report.clear()
        # With its modifiers applied: what is seen is what is remeshed; its
        # own shape, not a model of its last remesh.
        shown.ensure_source(original)
        depsgraph = context.evaluated_depsgraph_get()
        try:
            # With a Detail Size, the remesh is decided on the forms
            # (docs/INSPECT.md, Forms): those held, or the source to make
            # them of, read before the source is, which reading frees.
            on_forms = forms.given_of(original, depsgraph)
        except engine.EngineError as error:
            self.report({"ERROR"}, f"openclare: {error}")
            return None
        evaluated = original.evaluated_get(depsgraph)
        source = evaluated.to_mesh()
        try:
            engine_settings, density = engine_settings_of(original, evaluated, source)
            # The loops, the index of each kept for its marks, and what a
            # locked one that could not be held is called.
            self.curves, marks = curves.loops_of(original, symmetry_axis(original))
            self.curve_names = curves.names_of(original, symmetry_axis(original))
            given = engine_input(
                source, BASE_PRESET, engine_settings, density, copy,
                stretch=stretch_of(original), curves=self.curves, curve_marks=marks,
                # Retopology makes the low poly, which is not subdivided: no
                # crease weights, but where faces of many sides would be
                # rounded off without them, or where a variant or an
                # extension needs them.
                creases=(of_ngons(settings) or extend.any_of("creases", settings)
                         or "creases" in extend.needed(original)),
                asked=extend.asked(original),
                poles=poles.placed(original.data, stretch_of(original)) if experimental.shown() else [],
                materials=materials_of(evaluated, source),
                hard=curves.hard_of(original),
            )
            for variant in extend.VARIANTS:
                variant.read(original, source, given)
        except (engine.EngineError, ValueError) as error:
            evaluated.to_mesh_clear()
            self.report({"ERROR"}, f"openclare: {error}")
            return None
        given.forms = on_forms
        if getattr(self, "draft", False):
            given = drafted(given)
        if copy:
            evaluated.to_mesh_clear()
            return given, lambda: None
        return given, evaluated.to_mesh_clear

    def run(self, context, original):
        """Remeshes `original` with its settings into a new object next to
        it, made the active one, and says how it went, waiting for the
        engine. Returns the new object, or None if it could not be made."""
        if decimating(original.oc1_settings):
            return self.decimate(context, original)
        self.stages = []
        context.window_manager.progress_begin(0, STAGES)
        self.say(context, f"reading '{original.name}'")

        def on_stage(stage):
            self.stages.append(stage)
            self.say(context, stage, min(len(self.stages), STAGES))
            return False

        try:
            if self.curves_due(original):
                self.say(context, "computing the curves")
                try:
                    computed.compute(original)
                except engine.EngineError as error:
                    self.report({"ERROR"}, f"openclare: the computed curves failed: {error}")
                    return None
            begun = self.begin(context, original, copy=False)
            if begun is None:
                return None
            given, release = begun
            try:
                made = engine_run(given, on_stage)
            except engine.EngineError as error:
                self.report({"ERROR"}, f"openclare: {said_of(error, getattr(self, 'curve_names', []))}")
                self.failed_on(original, error)
                return None
            finally:
                release()
        finally:
            context.window_manager.progress_end()
            context.workspace.status_text_set(None)
        return self.finish(context, original, made, given)

    def failed_on(self, original, error):
        """A run of `original` made nothing: the locked curves it could not
        hold, if that is why, are marked as let go."""
        held = getattr(error, "curves", ())
        if held:
            curves.mark_let_go(original, symmetry_axis(original), held, failed=True)

    def finish(self, context, original, made, given):
        """Makes the object of what the engine `made` from `original`, next
        to it and the active one, and says how it went. Returns it."""
        if given.forms is not None and given.forms.made:
            # Forms made for this run are held, for the next to read; once,
            # though the draft and the run share them.
            forms.hold(original, given.forms, show=False)
            given.forms.made = False
        mesh, report = mesh_of(made, given)
        if given.settings.get("close_loops") == "false":
            report["draft"] = "1"
        else:
            # The free curves it made no edge along: let go.
            along = set() if made.curve_edges is None else set(made.curve_edges[1].tolist())
            curves.mark_let_go(original, symmetry_axis(original),
                               [k for k in range(len(given.curve_marks)) if k not in along], failed=False)
        for variant in extend.VARIANTS:
            variant.made(original, given, mesh, report)
        report["poles_placed"], report["poles_answered"] = len(given.poles), answered_poles(original, made, given)
        # For the extensions, once the result is in place (`extended`).
        self.made_from, self.engine_made = original, made
        remeshed = place_result(context, original, mesh, kind_of(original.oc1_settings), report,
                                self.in_place(original))
        last_report.update(report)
        said, warning = said_of_run(report, bool(self.curves))
        self.report({"WARNING"} if warning else {"INFO"}, said)
        return remeshed

    def decimate(self, context, original):
        """`run`, by Blender's Decimate instead of the engine (see
        `decimated`): the result is made and said as a run's is. The
        extensions are not called: there is nothing of the engine to give
        them."""
        mesh, report = decimated(context, original)
        remeshed = place_result(context, original, mesh, ".tris", report, self.in_place(original))
        last_report.clear()
        last_report.update(report)
        self.made_from, self.engine_made = original, None
        self.report({"INFO"}, f"openclare: {made_of(report)} by Blender's Decimate (Collapse) in {report['seconds']} s")
        return remeshed

    def extended(self, context, result):
        """Hands `result`, in place, to the extensions (see `extend`), with
        what the engine made of the original; what they add to the report
        is kept on the result. One that fails is said, and passed by."""
        if not extend.EXTENSIONS or self.engine_made is None:
            return
        report = {key: result[REPORT][key] for key in result[REPORT].keys()} if REPORT in result else {}
        for extension in extend.EXTENSIONS:
            try:
                extension.made(context, self.made_from, result, self.engine_made, report)
            except Exception as error:  # noqa: BLE001 - whatever it is, the result stays
                self.report({"WARNING"}, f"openclare: {type(extension).__name__} failed: {error}")
        result[REPORT] = {key: str(value) for key, value in report.items()}
        last_report.update(report)


def materials_of(evaluated, mesh):
    """The materials of the slots of `evaluated`, an evaluated object whose
    mesh is `mesh`: those linked to the object rather than to its mesh too."""
    slots = [slot.material for slot in evaluated.material_slots]
    return slots if len(slots) == len(mesh.materials) else list(mesh.materials)


def answered_poles(original, made, given):
    """The poles of the project brought up to date with what the engine
    `made`: the touched ones kept, the free ones those of this result; how
    many of those placed by hand it answered. Triangles have none."""
    if output_of(original.oc1_settings) == "TRIANGLES":
        return 0
    return poles.refresh(original.data, made, given.stretch)
