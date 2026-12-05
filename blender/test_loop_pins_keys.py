"""Pin in the keyboard mode of the Loops tool, driven by real events
(blender/openclare/pins.py, keyboard.py): a click on the equator of a sphere,
Shift+click on a meridian, P pins their crossings; a lasso drawn from nothing
round the front crossing chooses its two points; Alt+P unpins them; a lasso
round two ends, P, pins them together.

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


def choose_equator():
    # The line of the equator, then of the meridian, between their points.
    curve = owner().data.openclare_loops.items[0].points
    at = min((tuple(p.co) for p in curve), key=lambda p: math.dist(p, (0.6, -0.8, 0.0)))
    click(pixel(at))


def choose_meridian():
    found = keyboard.chosen(owner())
    assert set(found) == {0}, found
    curve = owner().data.openclare_loops.items[1].points
    at = min((tuple(p.co) for p in curve), key=lambda p: math.dist(p, (0.0, -0.8, 0.6)))
    click(pixel(at), shift=True)


def pin():
    found = keyboard.chosen(owner())
    items = owner().data.openclare_loops.items
    assert set(found) == {0, 1} and all(len(found[k]) == len(items[k].controls) for k in found), found
    STATE["mouse"] = pixel((0.0, -1.0, 0.6))
    # P waits for a lasso; Enter pins what is chosen instead.
    key("P")
    key("RET")


def check_crossings():
    groups = pins.groups(pins.by_id(owner().data.openclare_loops))
    assert len(groups) == 2, groups
    if os.environ.get("OPENCLARE_SHOT"):
        bpy.ops.screen.screenshot(filepath=os.environ["OPENCLARE_SHOT"])
    print("PINS keys: two crossings pinned by P and Enter")


def lasso(around, radius=40, **keys):
    cx, cy = pixel(around)
    path = [(cx + int(radius * math.cos(a)), cy + int(radius * math.sin(a)))
            for a in (math.pi / 4 + 2 * math.pi * k / 24 for k in range(25))]
    move(path[0])
    event("LEFTMOUSE", "PRESS", path[0], **keys)
    for at in path[1:]:
        move(at)
    event("LEFTMOUSE", "RELEASE", path[-1], **keys)


def lasso_front():
    # From nothing: a little off the front crossing, round it.
    lasso((0.0, -1.0, 0.0))


def unpin():
    found = keyboard.chosen(owner())
    assert sum(len(points) for points in found.values()) == 2 and set(found) == {0, 1}, found
    key("P", alt=True)
    # The Alt of the simulated event is let go, as a hand would.
    key("LEFT_ALT")


def check_unpinned():
    groups = pins.groups(pins.by_id(owner().data.openclare_loops))
    assert len(groups) == 1, groups
    print("PINS keys: the lasso chose the front crossing, Alt+P unpinned it")


def lasso_ends():
    items = owner().data.openclare_loops.items
    a, b = (tuple(items[k].controls[-1].co) for k in (2, 3))
    gap = math.dist(pixel(a), pixel(b))
    # P, then the lasso: what it takes is pinned.
    key("P")
    lasso(tuple(0.5 * (x + y) for x, y in zip(a, b)), radius=int(0.5 * gap) + 15)


def pin_ends():
    pass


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


def first_points():
    assert draw.loop_tool(bpy.context) == keyboard.PIN, draw.loop_tool(bpy.context)
    items = owner().data.openclare_loops.items
    click(pixel(tuple(items[2].controls[0].co)))


def second_points():
    items = owner().data.openclare_loops.items
    assert keyboard.chosen(owner()) == {2: {0}}, keyboard.chosen(owner())
    click(pixel(tuple(items[3].controls[0].co)))


def check_points():
    items = owner().data.openclare_loops.items
    a, b = items[2].controls[0], items[3].controls[0]
    assert a.pin_kind == b.pin_kind == pins.X and math.dist(a.co, b.co) < 1e-5, (tuple(a.co), tuple(b.co))
    print("PINS mode: two clicks on two points pinned them together")
    click(pixel(tuple(a.co)))


def same_again():
    click(pixel(tuple(owner().data.openclare_loops.items[2].controls[0].co)))


def check_unpinned_by_clicks():
    items = owner().data.openclare_loops.items
    assert items[2].controls[0].pin_kind == items[3].controls[0].pin_kind == pins.NONE
    print("PINS mode: the same pinned point clicked twice unpinned it")
    click(pixel(tuple(items[2].controls[0].co)))


def on_equator():
    curve = owner().data.openclare_loops.items[0].points
    at = min((tuple(p.co) for p in curve), key=lambda p: math.dist(p, (-0.6, -0.8, 0.0)))
    click(pixel(at))


def check_t():
    tip = owner().data.openclare_loops.items[2].controls[0]
    assert tip.pin_kind == pins.T and abs(tip.co[2]) < 0.02, (tip.pin_kind, tuple(tip.co))
    print("PINS mode: a point then a loop, the point rests on the loop (T)")


def lasso_in_pin_mode():
    # The points of the front crossing, unpinned by Alt+P, pinned again by a
    # drag of the Pin mode.
    lasso((0.0, -1.0, 0.0))


def check_lasso_pin_mode():
    groups = pins.groups(pins.by_id(owner().data.openclare_loops))
    places = [pins.by_id(owner().data.openclare_loops)[group[0]][2].co for group in groups]
    assert any(abs(co[1] + 1.0) < 0.02 and abs(co[2]) < 0.02 for co in places), [tuple(co) for co in places]
    print("PINS mode: a lasso round the front crossing pinned it again")


def wait():
    pass


PAUSE = [wait] * 4  # two clicks apart are not a double click
STEPS = ([warm_up, wait, choose_equator, wait, choose_meridian, wait, pin, wait, check_crossings, lasso_front, wait,
          unpin, wait, check_unpinned, lasso_ends, wait, pin_ends, wait, check_ends] + PAUSE
         + [pick_pin_mode, wait, lasso_in_pin_mode, wait, check_lasso_pin_mode] + PAUSE + [first_points] + PAUSE
         + [second_points, wait, check_points] + PAUSE + [same_again, wait, check_unpinned_by_clicks] + PAUSE
         + [on_equator, wait, check_t])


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
