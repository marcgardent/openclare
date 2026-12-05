"""Pins made by a lasso, driven by real events (blender/openclare/pins.py,
keyboard.py): P then a lasso round where the equator and a meridian of a
sphere cross pins the crossing; a lasso alone chooses its two points; Alt+P
unpins them; P then a lasso round two ends pins them together; the Pin mode,
picked by its button in the column, pins the crossing again by a lasso.

Run with (no screen needed; OPENCLARE_SHOT=<file.png> keeps a picture of the
window after the pins are made):
env -u WAYLAND_DISPLAY xvfb-run -a -s "-screen 0 1600x900x24" blender --factory-startup \
    --enable-event-simulate --python-exit-code 1 --python blender/test_loop_pins_keys.py"""

import math
import os
import pathlib
import sys
import traceback

import bpy
from bpy_extras import view3d_utils
from mathutils import Vector

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare import draw, keyboard, pins  # noqa: E402

openclare.register()
STATE = {}


def ring(point, count=360):
    return [point(2 * math.pi * k / count) for k in range(count)]


def view():
    window = bpy.context.window_manager.windows[0]
    area = next(area for area in window.screen.areas if area.type == "VIEW_3D")
    region = next(region for region in area.regions if region.type == "WINDOW")
    return window, area, region


def pixel(point):
    window, area, region = view()
    at = view3d_utils.location_3d_to_region_2d(region, area.spaces.active.region_3d, Vector(point))
    return region.x + int(round(at.x)), region.y + int(round(at.y))


def setup():
    for owner in list(bpy.data.objects):
        bpy.data.objects.remove(owner)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5)
    ball = bpy.context.active_object
    marks = (False, 0.0, False)
    draw.kept(bpy.context, ball, ring(lambda a: (math.cos(a), math.sin(a), 0.0)), True, marks, None, 0.02)
    draw.kept(bpy.context, ball, ring(lambda a: (0.0, math.cos(a), math.sin(a))), True, marks, None, 0.02)
    # Two arcs on the front, ending near each other below the equator.
    for side in (-1.0, 1.0):
        arc = [Vector((side * (0.5 - 0.0076 * k), -0.8, -0.3)).normalized() for k in range(60)]
        draw.kept(bpy.context, ball, [tuple(point) for point in arc], False, marks, None, 0.02)
    assert all(len(loop.controls) >= 2 for loop in ball.data.openclare_loops.items)
    window, area, region = view()
    with bpy.context.temp_override(window=window, area=area, region=region):
        bpy.ops.view3d.view_axis(type="FRONT")
        bpy.ops.view3d.view_selected()
        bpy.ops.wm.tool_set_by_id(name=draw.LOOPS)


def event(kind, value, at, **keys):
    view()[0].event_simulate(type=kind, value=value, x=at[0], y=at[1], **keys)


def move(at):
    event("MOUSEMOVE", "NOTHING", at)


def click(at, **keys):
    move(at)
    event("LEFTMOUSE", "PRESS", at, **keys)
    event("LEFTMOUSE", "RELEASE", at, **keys)


def key(kind, **keys):
    at = STATE.get("mouse", pixel((0.0, -1.0, 0.6)))
    event(kind, "PRESS", at, **keys)
    event(kind, "RELEASE", at, **keys)


def warm_up():
    # Esc takes the splash screen away, which takes every event before.
    at = pixel((0.0, -1.0, 0.95))
    move(at)
    event("ESC", "PRESS", at)
    event("ESC", "RELEASE", at)


def owner():
    return bpy.context.active_object


def lasso(around, radius=40, **keys):
    cx, cy = pixel(around)
    path = [(cx + int(radius * math.cos(a)), cy + int(radius * math.sin(a)))
            for a in (math.pi / 4 + 2 * math.pi * k / 24 for k in range(25))]
    move(path[0])
    event("LEFTMOUSE", "PRESS", path[0], **keys)
    for at in path[1:]:
        move(at)
    event("LEFTMOUSE", "RELEASE", path[-1], **keys)


def pinned_front():
    """The kinds of the pins at the front crossing: an X, or a T if only one
    loop had a point there."""
    return {control.pin_kind for loop in owner().data.openclare_loops.items for control in loop.controls
            if control.pin_kind and math.dist(control.co, (0.0, -1.0, 0.0)) < 0.02}


def pin_front():
    # P, then a lasso round the front crossing of the equator and the
    # meridian: no point inside, two lines crossing.
    assert not pinned_front()
    STATE["mouse"] = pixel((0.0, -1.0, 0.6))
    key("P")
    lasso((0.0, -1.0, 0.0))


def check_front():
    assert pinned_front(), pinned_front()
    if os.environ.get("OPENCLARE_SHOT"):
        bpy.ops.screen.screenshot(filepath=os.environ["OPENCLARE_SHOT"])
    print("PINS keys: P then a lasso round a crossing pinned it")


def choose_front():
    # Without P, the lasso only chooses.
    lasso((0.0, -1.0, 0.0))


def unpin():
    found = keyboard.chosen(owner())
    assert found and set(found) <= {0, 1}, found
    key("P", alt=True)
    # The Alt of the simulated event is let go, as a hand would.
    key("LEFT_ALT")


def check_unpinned():
    assert not pinned_front(), pinned_front()
    print("PINS keys: a lasso chose the crossing, Alt+P unpinned it")


def pin_ends():
    items = owner().data.openclare_loops.items
    a, b = (tuple(items[k].controls[-1].co) for k in (2, 3))
    gap = math.dist(pixel(a), pixel(b))
    key("P")
    lasso(tuple(0.5 * (x + y) for x, y in zip(a, b)), radius=int(0.5 * gap) + 15)


def check_ends():
    items = owner().data.openclare_loops.items
    a, b = items[2].controls[-1], items[3].controls[-1]
    assert a.pin_kind == b.pin_kind == pins.X and math.dist(a.co, b.co) < 1e-5, (tuple(a.co), tuple(b.co))
    print("PINS keys: P then a lasso round two ends pinned them together")


def column_button(mode):
    """Where the button of `mode` is in the column, in the window."""
    from openclare import column

    window, area, region = view()
    with bpy.context.temp_override(window=window, area=area, region=region):
        _, buttons = column.layout(bpy.context, region)
    _, left, bottom, side = next(button for button in buttons if button[0] == mode)
    return region.x + int(left + side / 2), region.y + int(bottom + side / 2)


def pick_pin_mode():
    click(column_button(keyboard.PIN))


def lasso_in_pin_mode():
    # The points of the front crossing, unpinned, pinned again by a lasso of
    # the Pin mode, which may start on a loop.
    assert draw.loop_tool(bpy.context) == keyboard.PIN, draw.loop_tool(bpy.context)
    lasso((0.0, -1.0, 0.0), radius=8)


def check_lasso_pin_mode():
    assert pinned_front(), pinned_front()
    print("PINS mode: a lasso round the crossing pinned it again")


def wait():
    pass


PAUSE = [wait] * 4  # two clicks apart are not a double click
STEPS = ([warm_up, wait, pin_front, wait, check_front] + PAUSE + [choose_front, wait, unpin, wait, check_unpinned]
         + PAUSE + [pin_ends, wait, check_ends] + PAUSE + [pick_pin_mode, wait, lasso_in_pin_mode, wait,
                                                           check_lasso_pin_mode])


def run():
    try:
        STEPS.pop(0)()
    except BaseException:
        traceback.print_exc()
        sys.stdout.flush()
        os._exit(1)
    if not STEPS:
        print("PINS KEYS OK")
        sys.stdout.flush()
        os._exit(0)
    return 0.1


bpy.app.timers.register(setup, first_interval=1.0)
bpy.app.timers.register(run, first_interval=3.0)
