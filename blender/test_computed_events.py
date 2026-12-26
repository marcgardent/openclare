"""The computed overlay in a window, driven by real events
(docs/MESH_OVERLAY.md CPT-08 to CPT-15): its curves drawn dashed, in the
colour of their marks; a click of each tool on one, which takes nothing and
says that it is to be applied; Compute on a thread, kept in one step of undo;
a remesh that computes them first, and one stopped while it does; applied,
the same click takes the curve.

Run with (no screen needed):
scripts/blender-hidden.sh --factory-startup \\
    --enable-event-simulate --python-exit-code 1 --python blender/test_computed_events.py"""

import math
import os
import pathlib
import sys
import time
import traceback

import bpy
import gpu
import numpy
from bpy_extras import view3d_utils
from mathutils import Vector

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.base import pixels  # noqa: E402
from openclare.mesh_overlay import hooks, selection, tool_state  # noqa: E402
from openclare.remesh import computed, computed_drawn, curves, job, shown  # noqa: E402

openclare.register()
bpy.context.preferences.view.show_splash = False
SAID, STATE = [], {}
MODES = tool_state.MODES
# How long a computation may take, in seconds: a machine at work on something
# else takes several times longer.
LONGEST = 240.0
# The three edges of the cube its faces hide, from the corner in view of each.
HIDDEN = [(corner, (-1.0, 1.0, -1.0)) for corner in ((1.0, 1.0, -1.0), (-1.0, -1.0, -1.0), (-1.0, 1.0, 1.0))]
# On the front edge of the top of the cube, at a quarter of it: where the
# tools take the line of a curve between two points (`picking.pick`).
ON_EDGE, ON_FACE = (0.5, -1.0, 1.0), (0.3, 0.2, 1.0)


def view():
    window = bpy.context.window_manager.windows[0]
    area = next(area for area in window.screen.areas if area.type == "VIEW_3D")
    region = next(region for region in area.regions if region.type == "WINDOW")
    return window, area, region


def in_view():
    window, area, region = view()
    return bpy.context.temp_override(window=window, area=area, region=region)


def pixel(point):
    _, area, region = view()
    at = view3d_utils.location_3d_to_region_2d(region, area.spaces.active.region_3d, Vector(point))
    return region.x + int(round(at.x)), region.y + int(round(at.y))


def cube():
    return bpy.data.objects["Cube"]


def event(kind, value, at, **keys):
    view()[0].event_simulate(type=kind, value=value, x=at[0], y=at[1], **keys)


def click(point):
    def step():
        SAID.clear()
        at = pixel(point)
        event("MOUSEMOVE", "NOTHING", at)
        event("LEFTMOUSE", "PRESS", at)
        event("LEFTMOUSE", "RELEASE", at)
    return step


def key(kind, **keys):
    def step():
        at = pixel(ON_FACE)
        event("MOUSEMOVE", "NOTHING", at)
        event(kind, "PRESS", at, **keys)
        event(kind, "RELEASE", at, **keys)
    return step


def setup():
    """A cube seen from above its front, the front edge of its top marked
    sharp, its curves computed."""
    for one in list(bpy.data.objects):
        bpy.data.objects.remove(one)
    bpy.ops.mesh.primitive_cube_add(size=2.0)
    owner = bpy.context.active_object
    vertices = owner.data.vertices
    front = next(edge for edge in owner.data.edges
                 if all(vertices[v].co.y < 0 < vertices[v].co.z for v in edge.vertices))
    front.use_edge_sharp = True
    computed.of(bpy.context.active_object).added = True
    known = hooks.HOOKS["click_said"]

    def listened(context, one, mouse):
        said = known(context, one, mouse)
        SAID.append(said)
        return said

    hooks.HOOKS["click_said"] = listened
    _, area, _ = view()
    with in_view():
        area.spaces.active.region_3d.view_rotation = Vector((-0.5, 1.0, -0.8)).to_track_quat("-Z", "Y")
        bpy.ops.view3d.view_selected()
        area.spaces.active.overlay.show_floor = area.spaces.active.overlay.show_axis_x = False
        area.spaces.active.overlay.show_axis_y = area.spaces.active.overlay.show_outline_selected = False
        area.spaces.active.show_gizmo = False
        bpy.ops.wm.tool_set_by_id(name=tool_state.LOOPS)


def mode(name):
    def step():
        with in_view():
            bpy.ops.object.openclare_loops_filter(filter=tool_state.filter_for(name))
            if tool_state.loop_tool(bpy.context) != name:
                bpy.ops.object.openclare_loops_mode(mode=next(key for key, one in MODES.items() if one == name))
        assert tool_state.loop_tool(bpy.context) == name
    return step


def drawn():
    """What the 3D viewport shows, over nothing: its rows of pixels from the
    foot. Read where it is drawn: a screenshot is black on a hidden screen
    before Blender 5.3."""
    read = []

    def reading():
        _, _, width, height = gpu.state.viewport_get()
        buffer = gpu.state.active_framebuffer_get().read_color(0, 0, width, height, 4, 0, "FLOAT")
        buffer.dimensions = width * height * 4
        read.append(numpy.array(buffer, numpy.float32).reshape(height, width, 4)[:, :, :3])

    handle = bpy.types.SpaceView3D.draw_handler_add(reading, (), "WINDOW", "POST_PIXEL")
    with in_view():
        view()[1].tag_redraw()
        bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=1)
    bpy.types.SpaceView3D.draw_handler_remove(handle, "WINDOW")
    return read[-1]


def along(colour):
    """What is drawn from one end to the other of the front edge of the top:
    for each pixel, whether it is of `colour`, to within its own width."""
    shot = drawn()
    _, _, region = view()
    start, end = (numpy.array(pixel(point)) - (region.x, region.y) for point in ((-1, -1, 1), (1, -1, 1)))
    count, found = int(math.dist(start, end)), []
    for k in range(count + 1):
        x, y = numpy.round(start + (end - start) * k / count).astype(int)
        near = shot[y - 2:y + 3, x - 1:x + 2].reshape(-1, 3)
        found.append(bool((numpy.abs(near - numpy.array(colour[:3])).max(axis=1) < 0.15).any()))
    return found


def drawn_dashed():
    owner = cube()
    curve = computed.curves_of(owner)[0]
    assert curve.sharp and curve.source == "MARKED"
    assert not selection.chosen(owner)
    found = along(curves.colour_of(curve))
    starts = sum(b and not a for a, b in zip(found, found[1:]))
    assert starts >= 8 and 0.4 < sum(found) / len(found) < 0.95, (starts, sum(found) / len(found))
    print(f"DRAWN: {starts} dashes along an edge marked sharp, {sum(found) / len(found):.0%} of it")


def seen_from(orthographic):
    def step():
        with in_view():
            region = bpy.context.region_data
            region.view_perspective = "ORTHO" if orthographic else "PERSP"
    return step


def pixel_known():
    """A pixel is as long as the view draws it, in an orthographic view too."""
    with in_view():
        long = pixels.pixel_at(bpy.context, cube(), (0.0, -1.0, 1.0))
    wide = math.dist(pixel((-1.0, -1.0, 1.0)), pixel((1.0, -1.0, 1.0)))
    # An edge seen aslant is drawn shorter than it is.
    assert 0.6 < long * wide / 2.0 <= 1.05, (long, 2.0 / wide)


def corner_clean():
    """The edges the faces of the cube hide do not show past the corners they
    start from."""
    owner = cube()
    colour = curves.colour_of(computed.curves_of(owner)[1])
    shot = drawn()
    _, _, region = view()
    for corner, end in HIDDEN:
        start, stop = (numpy.array(pixel(one)) - (region.x, region.y) for one in (corner, end))
        way = (stop - start) / numpy.linalg.norm(stop - start)
        for ahead in range(9, 40):
            x, y = numpy.round(start + ahead * way).astype(int)
            near = shot[y - 1:y + 2, x - 1:x + 2].reshape(-1, 3)
            assert (numpy.abs(near - numpy.array(colour[:3])).max(axis=1) > 0.15).all(), (corner, end, ahead)
    print("DRAWN: no hidden edge shows past its corner")


def say(expected, what):
    def step():
        assert [one for one in SAID if one] == expected, (what, SAID)
        assert not len(cube().data.oc1_overlays.items) or not any(
            len(one.items) for one in cube().data.oc1_overlays.items), what
        assert len(computed.curves_of(cube())) == STATE["count"], what
        print(f"CLICK: {what}: {expected}")
    return step


def compute():
    computed.of(cube()).marked_follow = "LOOSE"
    with in_view():
        assert bpy.ops.object.openclare_compute("INVOKE_DEFAULT") == {"FINISHED"}
    assert computed.computing(cube())
    STATE["until"] = time.monotonic() + LONGEST


def waited(done):
    """Waits for `done()`, at most LONGEST seconds."""
    def step():
        if done():
            return None
        assert time.monotonic() < STATE["until"], f"{LONGEST:.0f} s went by"
        return step
    return step


def computed_now():
    assert computed.changed(cube()) is None and len(computed.curves_of(cube())) == 12
    STATE["count"] = 12
    print("COMPUTE: on its thread, kept")


def undone():
    assert not computed.computed(cube()), computed.status_of(cube())
    print("COMPUTE: one step of undo")


def redone():
    assert len(computed.curves_of(cube())) == 12


def remesh():
    owner = cube()
    openclare.remesh.setup.enable(owner, openclare.remesh.setup.default_answers())
    STATE["until"], STATE["phases"] = time.monotonic() + LONGEST, []
    assert computed.out_of_date(owner)
    with in_view():
        assert bpy.ops.object.openclare_remesh("INVOKE_DEFAULT") == {"RUNNING_MODAL"}
    assert isinstance(job.RUNNING, computed.BeforeRemesh) and job.running_on(owner)
    assert not bpy.ops.object.openclare_compute.poll() and not bpy.ops.object.openclare_remove_computed.poll()


def remeshed():
    assert computed.changed(cube()) is None, computed.changed(cube())
    assert shown.choice(cube()) != "Source" and shown.models_held(cube()), shown.models_held(cube())
    print(f"REMESH: the curves computed first, then {shown.models_held(cube())}")


def remesh_stopped():
    owner = cube()
    shown.ensure_source(owner)
    # The Default settings ask for a size.
    owner.oc1_settings.largest_quad *= 0.9
    STATE["stamp"], STATE["models"] = computed.of(owner).stamp, shown.models_held(owner)
    with in_view():
        assert bpy.ops.object.openclare_remesh("INVOKE_DEFAULT") == {"RUNNING_MODAL"}
    assert bpy.ops.object.openclare_stop() == {"FINISHED"}
    STATE["until"] = time.monotonic() + LONGEST


def nothing_made():
    owner = cube()
    assert computed.of(owner).stamp == STATE["stamp"] and shown.models_held(owner) == STATE["models"]
    assert computed.out_of_date(owner) and not computed.computing(owner)
    print("REMESH: stopped while it computes the curves, nothing made")


def apply():
    with in_view():
        assert bpy.ops.object.openclare_apply_computed() == {"FINISHED"}
    assert not computed.has(cube())


def whole_curves():
    with in_view():
        bpy.ops.object.openclare_loops_filter(filter="CURVES")


def taken():
    assert not any(SAID) and list(selection.chosen(cube())) == [0], (SAID, selection.chosen(cube()))
    print("APPLY: the same click takes the curve")


def wait():
    pass


PAUSE = [wait] * 5
STEPS = [key("ESC")] + PAUSE + [compute, waited(lambda: not computed.computing(cube()))] + PAUSE
STEPS += [computed_now, drawn_dashed, corner_clean, pixel_known]
STEPS += [seen_from(True)] + PAUSE + [drawn_dashed, corner_clean, pixel_known, seen_from(False)] + PAUSE
STEPS += [key("Z", ctrl=True)] + PAUSE + [undone, key("Z", ctrl=True, shift=True)] + PAUSE + [redone]
STEPS += [mode(tool_state.LOOPS), click(ON_FACE)] + PAUSE + [say([], "beside the curve")]
for name in ("KEYBOARD", "EDIT", "DELETE", "SLIDE", "SPLIT", "PIN"):
    STEPS += [mode(MODES[name])] + PAUSE + [click(ON_EDGE)] + PAUSE + [say([computed_drawn.SAID], name)]
STEPS += [mode(tool_state.LOOPS)] + PAUSE
STEPS += [remesh, waited(lambda: job.RUNNING is None)] + PAUSE + [remeshed]
STEPS += [remesh_stopped, waited(lambda: job.RUNNING is None)] + PAUSE + [nothing_made]
STEPS += [apply] + PAUSE + [whole_curves, click(ON_EDGE)] + PAUSE + [taken]


def run():
    try:
        step = STEPS.pop(0)
        again = step()
        if again is not None:
            STEPS.insert(0, again)
    except BaseException:
        traceback.print_exc()
        sys.stdout.flush()
        os._exit(1)
    if not STEPS:
        print("COMPUTED EVENTS OK")
        sys.stdout.flush()
        os._exit(0)
    return 0.1


bpy.app.timers.register(setup, first_interval=1.0)
bpy.app.timers.register(run, first_interval=3.0)
