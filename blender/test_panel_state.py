"""What the remesh panel holds beside the file: the Forms and the hard edges
sought on threads of their own, the questions of Enable Remesh Project, the
timers. None of it may outlive its file, be lost to a rename, or keep an
error to itself. And the old settings of a file already open when the add-on
is enabled.

Run with (no screen needed):
blender -b --factory-startup --python-exit-code 1 --python blender/test_panel_state.py"""

import math
import pathlib
import sys
import tempfile
import threading
import traceback

import bpy
from _bpy_restrict_state import RestrictBlend

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare import bridge  # noqa: E402
from openclare.base import engine  # noqa: E402
from openclare.mesh_overlay import draw  # noqa: E402
from openclare.remesh import convert, forms, loop_rows, settings, setup, shape_sizes, shown, watching  # noqa: E402

openclare.register()

FAILURES = []


def check(test):
    """Runs `test`; a failure is kept, the next test still runs."""
    try:
        test()
        print(f"OK {test.__name__}")
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        FAILURES.append(test.__name__)
    return test


def another_file():
    bpy.ops.wm.read_homefile(use_empty=True)


def ball(name="Ball"):
    """A ball in a file of its own, a Detail Size set, its shape counted."""
    another_file()
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16)
    owner = bpy.context.active_object
    owner.name = name
    bpy.context.view_layer.update()
    owner.data.vertices[0].co.z += 0.01
    owner.data.update()
    bpy.context.view_layer.update()
    owner.openclare.target, owner.openclare.largest_quad = "SIZE", 0.25
    owner.openclare.detail_size = 0.05
    bpy.context.view_layer.update()
    return owner


def finish(job):
    job.thread.join()
    while job.poll() is not None:
        pass


class Held:
    """`module.name` replaced by `value` for the time of a `with`."""

    def __init__(self, module, name, value):
        self.module, self.name, self.value = module, name, value

    def __enter__(self):
        self.before = getattr(self.module, self.name)
        setattr(self.module, self.name, self.value)

    def __exit__(self, *_):
        setattr(self.module, self.name, self.before)


def waiting(release):
    """A `forms.made_of` that does not end before `release` is set."""
    made_of = forms.made_of

    def made(given):
        release.wait(30)
        return made_of(given)

    return made


@check
def forms_of_another_file_are_forgotten():
    owner, release = ball(), threading.Event()
    with Held(forms, "made_of", waiting(release)):
        job = forms.Job(owner)
        owner = ball()
        assert not forms.making(owner), "still making the Forms of the file closed"
        assert forms.status_of(owner)[0] == "No Forms yet", forms.status_of(owner)
        release.set()
        job.thread.join()


@check
def forms_tell_any_error():
    owner = ball()

    def made(given):
        raise MemoryError("no memory left")

    with Held(forms, "made_of", made):
        finish(forms.Job(owner))
    said = forms.status_of(owner)[0]
    assert "no memory left" in said, said


@check
def forms_of_a_renamed_object_are_held():
    owner, release = ball(), threading.Event()
    with Held(forms, "made_of", waiting(release)):
        job = forms.Job(owner)
        owner.name = "Renamed"
        bpy.context.view_layer.update()
        assert forms.making(owner), "a renamed object no longer says its Forms are being made"
        release.set()
        finish(job)
    assert forms.held(owner) is not None, forms.status_of(owner)
    owner.name = "Renamed again"
    assert forms.held(owner) is not None, "Forms lost to a rename once made"


@check
def changes_after_a_rename_still_count():
    owner = ball()
    finish(forms.Job(owner))
    owner.name = "Renamed"
    owner.data.vertices[0].co.z += 0.01
    owner.data.update()
    bpy.context.view_layer.update()
    assert forms.held(owner) is None, "Forms of another shape taken as those of this one"


def searched(owner, raised=None, release=None):
    """A search of hard edges of `owner` held until `release`, raising
    `raised` if given; the answers `done` got."""
    search_of, answers = convert.search_of, []

    def made(*arguments):
        find, given = search_of(*arguments)

        def held():
            if release is not None:
                release.wait(30)
            if raised is not None:
                raise raised
            return find()

        return held, given

    with Held(convert, "search_of", made):
        search = convert.Search(owner, convert.ANGLE, lambda *answer: answers.append(answer))
    return search, answers


@check
def search_tells_any_error():
    owner = ball()
    owner.openclare.detail_size = 0.0
    error = MemoryError("no memory left")
    search, answers = searched(owner, raised=error)
    finish(search)
    assert [answer[1:] for answer in answers] == [(None, error)], answers


@check
def search_of_a_renamed_object_is_answered():
    owner, release = ball(), threading.Event()
    search, answers = searched(owner, release=release)
    owner.name = "Renamed"
    assert convert.searching(owner), "a renamed object no longer says its edges are sought"
    release.set()
    finish(search)
    assert [answer[0] for answer in answers] == [owner], answers


@check
def search_of_another_file_is_forgotten():
    owner, release = ball(), threading.Event()
    search, answers = searched(owner, release=release)
    owner = ball()
    assert not convert.searching(owner), "still seeking the hard edges of the file closed"
    release.set()
    finish(search)
    assert not answers, "edges of the file closed given to another"


@check
def questions_and_what_was_said_stay_with_their_file():
    owner = ball()
    setup.hard_found(owner, None, "said of this file", ())
    setup.restart(owner)
    owner = ball()
    assert not setup.asking(owner), "questions of the file closed asked of an object of this one"
    assert not setup.FOUND, setup.FOUND


@check
def questions_follow_a_rename():
    owner = ball()
    setup.restart(owner)
    owner.name = "Renamed"
    assert setup.asking(owner) and setup.current() == owner, "the questions were lost to a rename"
    setup.close()


@check
def rows_are_laid_again_after_another_file():
    owner = ball()
    owner.openclare.project_enabled = True
    loop_rows.quads_shown(owner)
    assert loop_rows.QUADS["pending"] and bpy.app.timers.is_registered(loop_rows.refresh)
    owner = ball()
    owner.openclare.project_enabled = True
    loop_rows.quads_shown(owner)
    assert bpy.app.timers.is_registered(loop_rows.refresh), "the rows are never worked out again"


class Labels:
    """A panel layout that keeps what is written on it."""

    def __init__(self):
        self.said = []

    def label(self, text="", **_):
        self.said.append(text)


def active(owner):
    bpy.context.view_layer.objects.active = owner
    bpy.context.view_layer.update()


def shown_on(owner):
    """The rows of quads of `owner` as the view shows them, its header above
    the list of the curves, and what the row of its first curve says."""
    active(owner)
    loop_rows.quads_shown(owner)
    loop_rows.refresh()
    layout = Labels()
    bridge.list_header(layout, owner)
    loop = owner.data.mesh_overlays.items[0].items[0]
    return loop_rows.quads_shown(owner), layout.said, bridge.curve_said(owner, loop, 0)


@check
def rows_of_quads_need_a_remesh_project():
    owner = ball()
    points = [(math.cos(a), math.sin(a), 0.0) for a in (math.tau * k / 40 for k in range(40))]
    draw.kept(bpy.context, owner, points, True, (False, False), None, 0.02)
    other = bpy.data.objects.new("same mesh", owner.data)
    bpy.context.collection.objects.link(other)
    for one in (owner, other):
        for overlay in owner.data.mesh_overlays.items:
            settings.follow(one.openclare, overlay.name, True)

    rows, header, said = shown_on(owner)
    assert rows is None and not header and said == (False, ""), (rows, header, said)

    owner.openclare.project_enabled = True
    rows, header, said = shown_on(owner)
    assert rows and rows[0] is not None and header and said[1], (rows, header, said)

    rows, header, said = shown_on(other)
    assert rows is None and not header and said == (False, ""), "rows on the object without a project"

    owner.openclare.project_enabled = False
    rows, header, said = shown_on(owner)
    assert rows is None and not header and said == (False, ""), "rows left after the project was removed"


@check
def diagram_of_another_file_goes():
    owner = ball()
    watching.start(owner)
    # As a run with a window leaves it: a diagram drawn, that a timer takes
    # away a moment after.
    watching._diagram_handle = bpy.types.SpaceView3D.draw_handler_add(
        watching.draw_diagram, (), "WINDOW", "POST_PIXEL")
    watching.stop(watching.DIAGRAM_LINGER)
    another_file()
    assert watching.current is None and watching._diagram_handle is None, "the diagram stays for ever"


@check
def a_library_that_cannot_be_loaded_is_an_engine_error():
    with tempfile.TemporaryDirectory() as folder:
        broken = pathlib.Path(folder) / "broken.so"
        broken.write_bytes(b"not a library")
        with Held(engine, "_library", None), Held(engine, "_own_copy", lambda path: broken):
            try:
                engine.library()
            except engine.EngineError as error:
                assert "could not be loaded" in str(error), error


@check
def enabled_on_an_open_file_takes_over_as_loading_does():
    another_file()
    bpy.ops.mesh.primitive_cube_add()
    # As a file of 0.40 and before kept it: the Smallest as a length.
    owner = bpy.context.active_object
    owner.openclare.largest_quad = 0.4
    owner.openclare["smallest_quad"] = 0.1
    openclare.unregister()
    # As Blender enables an add-on: the file not to be read meanwhile.
    with RestrictBlend():
        openclare.register()
    owner = bpy.context.active_object
    adopt = getattr(openclare.bridge, "adopt_open_file", None)
    if adopt is not None and bpy.app.timers.is_registered(adopt):
        # No timers run without a window.
        bpy.app.timers.unregister(adopt)
        adopt()
    kept = owner.openclare.get("smallest_quad")
    assert kept is None, f"the Smallest is still a length: {kept}"
    assert abs(owner.openclare.smallest_share - 25.0) < 1e-4, owner.openclare.smallest_share


assert not FAILURES, FAILURES
