"""Points, Curves, Pins (docs/MESH_OVERLAY.md OUT-05 to OUT-07), driven by real events:
1, 2, 3 pick what the Loops tool works on; a click takes a point, a curve
whole, or a pinned point only; the column shows Select, Draw and the tools
of the kind; a curve chosen whole is drawn on a band of the selection
colour, read off the screen.

Run with (no screen needed):
scripts/blender-hidden.sh --factory-startup \\
    --enable-event-simulate --python-exit-code 1 --python blender/test_loop_select_filter.py"""

import os
import pathlib
import sys
import tempfile
import traceback

import bpy
from bpy_extras import view3d_utils
from mathutils import Vector

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.mesh_overlay import draw, overlay, pins, selection, tool_state  # noqa: E402
from openclare.mesh_overlay.loops import layer_to_write  # noqa: E402

openclare.register()
bpy.context.preferences.view.show_splash = False
SHOT = pathlib.Path(tempfile.mkdtemp(prefix="openclare-filter-")) / "shot.png"
STATE = {}


def view():
    window = bpy.context.window_manager.windows[0]
    area = next(area for area in window.screen.areas if area.type == "VIEW_3D")
    region = next(region for region in area.regions if region.type == "WINDOW")
    return window, area, region


def pixel(point):
    _, area, region = view()
    at = view3d_utils.location_3d_to_region_2d(region, area.spaces.active.region_3d, Vector(point))
    return region.x + int(round(at.x)), region.y + int(round(at.y))


def on_sphere(x, y, z):
    return tuple(Vector((x, y, z)).normalized())


def owner():
    return bpy.context.active_object


def setup():
    for one in list(bpy.data.objects):
        bpy.data.objects.remove(one)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5)
    ball = bpy.context.active_object
    draw.kept(bpy.context, ball, [on_sphere(-0.6 + 0.03 * k, -0.8, 0.0) for k in range(40)], False,
              (False, False), None, 0.02)
    draw.kept(bpy.context, ball, [on_sphere(0.0, -0.8, -0.6 + 0.03 * k) for k in range(40)], False,
              (False, False), None, 0.02)
    pins.pin_together(bpy.context, ball, [], [0, 1], on_sphere(0.0, -0.8, 0.0))
    window, area, region = view()
    with bpy.context.temp_override(window=window, area=area, region=region):
        bpy.ops.view3d.view_axis(type="FRONT")
        bpy.ops.view3d.view_selected()
        bpy.ops.wm.tool_set_by_id(name=tool_state.LOOPS)


def event(kind, value, at, **keys):
    view()[0].event_simulate(type=kind, value=value, x=at[0], y=at[1], **keys)


def click(at):
    event("MOUSEMOVE", "NOTHING", at)
    event("LEFTMOUSE", "PRESS", at)
    event("LEFTMOUSE", "RELEASE", at)


def key(kind):
    at = pixel(on_sphere(0.4, -0.8, 0.4))
    event("MOUSEMOVE", "NOTHING", at)
    event(kind, "PRESS", at)
    event(kind, "RELEASE", at)


def point_of(k, pinned):
    """A control point of loop `k`, pinned or not, away from the others."""
    loop = layer_to_write(owner().data).items[k]
    for n, control in enumerate(loop.controls):
        if selection.is_pinned(control) == pinned and (pinned or abs(control.co[0]) + abs(control.co[2]) > 0.3):
            return n, tuple(control.co)
    raise AssertionError(f"no {'pinned' if pinned else 'free'} point on loop {k}")


def orange():
    """The pixels of the band under a curve chosen whole, on the screen."""
    import numpy

    window, area, region = view()
    with bpy.context.temp_override(window=window, area=area, region=region):
        bpy.ops.screen.screenshot_area(filepath=str(SHOT))
    image = bpy.data.images.load(str(SHOT))
    pixels = numpy.array(image.pixels[:], numpy.float32).reshape(-1, 4)[:, :3]
    bpy.data.images.remove(image)
    found = 0
    for colour in (overlay.SELECTED, overlay.ACTIVE):
        found += int((numpy.abs(pixels - numpy.array(colour[:3], numpy.float32)).max(axis=1) < 0.05).sum())
    return found


def column_modes():
    window, area, region = view()
    with bpy.context.temp_override(window=window, area=area, region=region):
        return [mode for mode, *_ in tool_state.column_layout(bpy.context, region)[1]]


def warm():
    key("ESC")


def points_click():
    assert tool_state.select_filter(bpy.context) == "POINTS"
    STATE["free"] = point_of(0, False)
    click(pixel(STATE["free"][1]))


def check_points():
    assert selection.chosen(owner()) == {0: {STATE["free"][0]}}, selection.chosen(owner())
    STATE["orange_points"] = orange()
    print("FILTER: Points, a click took one point")


def press(kind):
    return lambda: key(kind)


def check_curves():
    assert tool_state.select_filter(bpy.context) == "CURVES"
    count = len(layer_to_write(owner().data).items[0].controls)
    # The point chosen kept as it was: the keys act on it (OUT-07).
    assert selection.chosen(owner()) == {0: {STATE["free"][0]}}, selection.chosen(owner())
    assert column_modes() == ["openclare.loops", "openclare.loop_draw", "openclare.loop_edit", "openclare.loop_ring",
                              "openclare.loop_slide", "openclare.loop_pull", "openclare.loop_simplify", "openclare.loop_delete"], column_modes()
    click(pixel(point_of(1, False)[1]))


def check_curve_click():
    count = len(layer_to_write(owner().data).items[1].controls)
    assert selection.chosen(owner()) == {1: set(range(count))}, selection.chosen(owner())
    STATE["orange_curves"] = orange()
    print(f"FILTER: Curves, a click took the curve whole; band of {STATE['orange_curves']} px "
          f"(none with a point: {STATE['orange_points']} px)")
    assert STATE["orange_curves"] > 200 and STATE["orange_points"] == 0
    # In Edit Loop, then 3: Edit is not a tool of the pins, Select is lit.
    window, area, region = view()
    with bpy.context.temp_override(window=window, area=area, region=region):
        bpy.ops.object.openclare_loops_mode(mode="EDIT")


def check_pins():
    assert tool_state.select_filter(bpy.context) == "PINS"
    assert tool_state.loop_tool(bpy.context) == tool_state.LOOPS, tool_state.loop_tool(bpy.context)
    assert column_modes() == ["openclare.loops", "openclare.loop_draw", "openclare.loop_pin", "openclare.loop_split"]
    # The curve chosen kept as it was.
    assert selection.chosen(owner()) == {1: set(range(len(layer_to_write(owner().data).items[1].controls)))}
    click(pixel(point_of(0, False)[1]))


def check_pin_free():
    assert selection.chosen(owner()) == {}, selection.chosen(owner())
    STATE["pin"] = point_of(0, True)
    click(pixel(STATE["pin"][1]))


def check_pin_click():
    chosen = selection.chosen(owner())
    items = layer_to_write(owner().data).items
    assert len(chosen) == 1 and all(selection.is_pinned(items[k].controls[n]) for k, p in chosen.items() for n in p), chosen
    print("FILTER: Pins, a free point left, a pinned one taken; Edit gave way to Select")


def wait():
    pass


PAUSE = [wait] * 5
STEPS = ([warm] + PAUSE + [points_click] + PAUSE + [check_points, press("TWO")] + PAUSE + [check_curves] + PAUSE
         + [check_curve_click, press("THREE")] + PAUSE + [check_pins] + PAUSE + [check_pin_free] + PAUSE
         + [check_pin_click, press("ONE")] + PAUSE)


def run():
    try:
        STEPS.pop(0)()
    except BaseException:
        traceback.print_exc()
        sys.stdout.flush()
        os._exit(1)
    if not STEPS:
        assert tool_state.select_filter(bpy.context) == "POINTS"
        print("SELECT FILTER OK")
        sys.stdout.flush()
        os._exit(0)
    return 0.15


bpy.app.timers.register(setup, first_interval=1.0)
bpy.app.timers.register(run, first_interval=3.0)
