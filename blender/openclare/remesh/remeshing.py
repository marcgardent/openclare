"""What the two operators that remesh have in common (`Remeshing`): the
object read, the engine run, the result made and said."""

import time

import bpy

from ..base import engine
from ..base.objects import stretch_of
from . import curves, experimental, extend, poles, shown
from .decimate import decimated
from .edges import seam_curves
from .job import STAGES
from .legacy import adopt_preset, adopt_scene_settings
from .report import REPORT, last_report, made_of, said_of, said_of_run, worth_a_line
from .request import drafted, engine_input, engine_run, engine_settings_of
from .result import kind_of, mesh_of, place_result
from .settings import BASE_PRESET, decimating, of_cage, of_ngons, symmetry_axis


class Remeshing:
    """What the two buttons that remesh have in common: the run, and what
    is said of it while it goes.

    Clicked in Blender, the engine runs in a thread of its own and Blender
    stays free: the panel shows a bar, Esc stops the run. From a script or
    in the background, the operator waits for the engine."""

    def say(self, context, message, done=0):
        """Shows where the run is: in the status bar and in the Info log, and
        on the cursor as stages out of `STAGES`. Blender is busy in this
        operator and would not redraw by itself, so it is asked to."""
        context.workspace.status_text_set(f"openclare: {message}...")
        context.window_manager.progress_update(done)
        if worth_a_line(message):
            self.report({"INFO"}, f"openclare: {message}")
        now = time.monotonic()
        if not bpy.app.background and now - self.drawn > 0.05:
            self.drawn = now
            try:
                bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=1)
            except RuntimeError:
                pass

    def begin(self, context, original, copy):
        """Reads `original` and its settings into what the engine is given.
        Returns it with a function to call once the engine is done with the
        evaluated mesh (at once with `copy`), or None if it could not be
        read, which is reported."""
        adopt_scene_settings(context.scene)
        settings = original.openclare
        adopt_preset(settings)
        last_report.clear()
        # With its modifiers applied: what is seen is what is remeshed; its
        # own shape, not a model of its last remesh.
        shown.ensure_source(original)
        evaluated = original.evaluated_get(context.evaluated_depsgraph_get())
        source = evaluated.to_mesh()
        try:
            engine_settings, density = engine_settings_of(original, evaluated, source)
            # The loops, the index of each kept for its marks, and what a
            # locked one that could not be held is called.
            self.curves, marks = curves.loops_of(original, symmetry_axis(original))
            self.curve_names = curves.names_of(original, symmetry_axis(original))
            if experimental.value(settings, "use_marked_seams"):
                # The runs of edges marked as seams, followed as curves
                # marked Seam, which the result marks as the loops' marks.
                seams = seam_curves(source)
                self.curves = [*self.curves, *seams]
                marks = [*marks, *[(False, True)] * len(seams)]
                self.curve_names += [f"marked seam {k + 1}" for k in range(len(seams))]
            given = engine_input(
                source, BASE_PRESET, engine_settings, density, settings.export_materials, copy,
                sharp=settings.use_marked_sharp, stretch=stretch_of(original), curves=self.curves, curve_marks=marks,
                sharp_edges=settings.export_sharp_edges,
                # Retopology makes the low poly, which is not subdivided: no
                # crease weights, but where faces of many sides would be
                # rounded off without them, for the cage, made to be
                # subdivided, or where an extension needs them.
                creases=of_ngons(settings) or of_cage(settings) or "creases" in extend.needed(original),
                asked=extend.asked(original),
                poles=poles.placed(original.data, stretch_of(original)) if experimental.shown() else [],
            )
        except (engine.EngineError, ValueError) as error:
            evaluated.to_mesh_clear()
            self.report({"ERROR"}, f"openclare: {error}")
            return None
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
        if decimating(original.openclare):
            return self.decimate(context, original)
        self.drawn, self.stages = 0.0, []
        context.window_manager.progress_begin(0, STAGES)
        self.say(context, f"reading '{original.name}'")

        def on_stage(stage):
            self.stages.append(stage)
            self.say(context, stage, min(len(self.stages), STAGES))
            return False

        try:
            begun = self.begin(context, original, copy=False)
            if begun is None:
                return None
            given, release = begun
            try:
                made = engine_run(given, on_stage)
            except engine.EngineError as error:
                self.report({"ERROR"}, f"openclare: {said_of(error, getattr(self, 'curve_names', []))}")
                return None
            finally:
                release()
        finally:
            context.window_manager.progress_end()
            context.workspace.status_text_set(None)
        return self.finish(context, original, made, given)

    def finish(self, context, original, made, given):
        """Makes the object of what the engine `made` from `original`, next
        to it and the active one, and says how it went. Returns it."""
        mesh, report = mesh_of(made, given)
        if given.settings.get("close_loops") == "false":
            report["draft"] = "1"
        report["poles_placed"], report["poles_answered"] = len(given.poles), answered_poles(original, made, given)
        # For the extensions, once the result is in place (`extended`).
        self.made_from, self.engine_made = original, made
        remeshed = place_result(context, original, mesh, kind_of(original.openclare), report)
        last_report.update(report)
        said, warning = said_of_run(report, bool(self.curves))
        self.report({"WARNING"} if warning else {"INFO"}, said)
        return remeshed

    def decimate(self, context, original):
        """`run`, by Blender's Decimate instead of the engine (see
        `decimated`): the result is made and said as a run's is. The
        extensions are not called: there is nothing of the engine to give
        them."""
        adopt_scene_settings(context.scene)
        mesh, report = decimated(context, original)
        remeshed = place_result(context, original, mesh, ".tris", report)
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


def answered_poles(original, made, given):
    """The poles of the project brought up to date with what the engine
    `made`: the touched ones kept, the free ones those of this result; how
    many of those placed by hand it answered. Triangles have none."""
    if original.openclare.output == "TRIANGLES":
        return 0
    return poles.refresh(original.data, made, given.stretch)
