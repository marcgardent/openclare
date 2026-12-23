"""Pins in the Loops tool, driven by real events (blender/openclare/mesh_overlay/pins.py,
keyboard.py): P then a lasso round where the equator and a meridian of a
sphere cross pins the crossing; a lasso alone chooses its points; Alt+P
unpins them; P then a lasso round two ends merges them; the Pin mode, picked
by its button in the column, pins a point dropped on a point, the crossing
again by a lasso, a point dropped on a loop; back in the keyboard mode,
Alt+click puts a point on a loop and E from it starts a new loop pinned to
it.

Run with (no screen needed; OPENCLARE_SHOT=<file.png> keeps a picture of the
window after the pins are made):
scripts/blender-hidden.sh --factory-startup \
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
from openclare.mesh_overlay import draw, pin_cycles, selection, tool_state  # noqa: E402
from openclare.mesh_overlay.loops import layer_to_write  # noqa: E402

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
    marks = (False, False)
    draw.kept(bpy.context, ball, ring(lambda a: (math.cos(a), math.sin(a), 0.0)), True, marks, None, 0.02)
    draw.kept(bpy.context, ball, ring(lambda a: (0.0, math.cos(a), math.sin(a))), True, marks, None, 0.02)
    # Two arcs on the front, ending near each other below the equator.
    for side in (-1.0, 1.0):
        # Ends near x = 0.3, away from the meridian, which a lasso round them
        # would take too.
        arc = [Vector((0.3 + side * (0.45 - 0.0068 * k), -0.8, -0.3)).normalized() for k in range(60)]
        draw.kept(bpy.context, ball, [tuple(point) for point in arc], False, marks, None, 0.02)
    # A short arc above the equator, its ends free.
    arc = [Vector((0.25 + 0.01 * k, -0.9, 0.35)).normalized() for k in range(40)]
    draw.kept(bpy.context, ball, [tuple(point) for point in arc], False, marks, None, 0.02)
    assert all(len(loop.controls) >= 2 for loop in layer_to_write(ball.data).items)
    window, area, region = view()
    with bpy.context.temp_override(window=window, area=area, region=region):
        bpy.ops.view3d.view_axis(type="FRONT")
        bpy.ops.view3d.view_selected()
        bpy.ops.wm.tool_set_by_id(name=tool_state.LOOPS)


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
    """The kinds of the pins at the front crossing."""
    return {control.pin_kind for loop in layer_to_write(owner().data).items for control in loop.controls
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
    found = selection.chosen(owner())
    assert found and set(found) <= {0, 1}, found
    key("P", alt=True)
    # The Alt of the simulated event is let go, as a hand would.
    key("LEFT_ALT")


def check_unpinned():
    assert not pinned_front(), pinned_front()
    print("PINS keys: a lasso chose the crossing, Alt+P unpinned it")


def pin_ends():
    items = layer_to_write(owner().data).items
    STATE["loops"] = len(items)
    a, b = (tuple(items[k].controls[-1].co) for k in (2, 3))
    gap = math.dist(pixel(a), pixel(b))
    key("P")
    lasso(tuple(0.5 * (x + y) for x, y in zip(a, b)), radius=int(0.5 * gap) + 15)


def check_ends():
    # Two ends alone: merged, not pinned; the two arcs are one loop now.
    items = layer_to_write(owner().data).items
    assert len(items) == STATE["loops"] - 1, (len(items), STATE["loops"])
    assert not any(c.pin_kind for c in items[2].controls), [c.pin_kind for c in items[2].controls]
    print("PINS keys: P then a lasso round two ends merged them")


def column_button(mode):
    """Where the button of `mode` is in the column, in the window."""
    from openclare.mesh_overlay import column

    window, area, region = view()
    with bpy.context.temp_override(window=window, area=area, region=region):
        if tool_state.filter_for(mode) != tool_state.select_filter(bpy.context):
            bpy.ops.object.openclare_loops_filter(filter=tool_state.filter_for(mode))
        _, buttons = tool_state.column_layout(bpy.context, region)
    _, left, bottom, side = next(button for button in buttons if button[0] == mode)
    return region.x + int(left + side / 2), region.y + int(bottom + side / 2)


def pick_pin_mode():
    click(column_button(tool_state.PIN))


def lasso_in_pin_mode():
    # The points of the front crossing, unpinned, pinned again by a lasso of
    # the Pin mode, started away from any point.
    assert tool_state.loop_tool(bpy.context) == tool_state.PIN, tool_state.loop_tool(bpy.context)
    lasso((0.0, -1.0, 0.0))


def check_lasso_pin_mode():
    assert pinned_front(), pinned_front()
    print("PINS mode: a lasso round the crossing pinned it again")


def drag(start, end, steps=12):
    move(start)
    event("LEFTMOUSE", "PRESS", start)
    for k in range(1, steps + 1):
        move((start[0] + (end[0] - start[0]) * k // steps, start[1] + (end[1] - start[1]) * k // steps))
    event("LEFTMOUSE", "RELEASE", end)


def drop_on_point():
    # The first point of the short arc dragged and dropped on the point where
    # the two low arcs were merged.
    items = layer_to_write(owner().data).items
    STATE["middle"] = len(items[2].controls) // 2
    STATE["target"] = tuple(items[2].controls[STATE["middle"]].co)
    drag(pixel(tuple(items[3].controls[0].co)), pixel(STATE["target"]))


def check_drop_on_point():
    items = layer_to_write(owner().data).items
    a, b = items[3].controls[0], items[2].controls[STATE["middle"]]
    assert a.pin_kind == b.pin_kind == pin_cycles.X and math.dist(a.co, b.co) < 1e-5, (tuple(a.co), tuple(b.co))
    assert math.dist(b.co, STATE["target"]) < 0.02, "the point dropped on stays where it is"
    print("PINS mode: a point dropped on a point: pinned together there")


def drop_on_loop():
    # The last point of the short arc dragged down and dropped on the equator.
    items = layer_to_write(owner().data).items
    curve = items[0].points
    at = min((tuple(p.co) for p in curve), key=lambda p: math.dist(p, (0.6, -0.8, 0.0)))
    drag(pixel(tuple(items[3].controls[-1].co)), pixel(at))


def check_drop_on_loop():
    control = layer_to_write(owner().data).items[3].controls[-1]
    assert control.pin_kind == pin_cycles.X and abs(control.co[2]) < 0.02 and control.co[0] > 0.3, tuple(control.co)
    partner = pin_cycles.by_id(layer_to_write(owner().data))[control.pin_target]
    assert partner[0] == 0, partner
    print("PINS mode: a point dropped on a loop: a point put there, the two pinned")


def back_to_keys():
    # The Pin button clicked again: back to the keyboard mode.
    click(column_button(tool_state.PIN))


def alt_click():
    assert tool_state.loop_tool(bpy.context) == tool_state.LOOPS, tool_state.loop_tool(bpy.context)
    items = layer_to_write(owner().data).items
    STATE["count"] = len(items[1].controls)
    curve = items[1].points
    STATE["added"] = min((tuple(p.co) for p in curve), key=lambda p: math.dist(p, (0.0, -0.75, 0.66)))
    STATE["mouse"] = pixel(STATE["added"])
    click(STATE["mouse"], alt=True)
    key("LEFT_ALT")


def check_alt_click():
    items = layer_to_write(owner().data).items
    assert len(items[1].controls) == STATE["count"] + 1, (len(items[1].controls), STATE["count"])
    print("PINS keys: Alt+click put a point on the loop")


def extrude_inside():
    items = layer_to_write(owner().data).items
    n = min(range(len(items[1].controls)), key=lambda n: math.dist(items[1].controls[n].co, STATE["added"]))
    STATE["inside"], STATE["loops"] = n, len(items)
    # A free point: the Points filter takes it, Pins would not (OUT-05).
    bpy.ops.object.openclare_loops_filter(filter="POINTS")
    click(pixel(tuple(items[1].controls[n].co)))


def press_e():
    assert selection.chosen(owner()) == {1: {STATE["inside"]}}, selection.chosen(owner())
    STATE["mouse"] = pixel(STATE["added"])
    key("E")


def follow_and_click():
    at = pixel(bezier_point((0.4, -0.75, 0.55)))
    move(at)
    event("LEFTMOUSE", "PRESS", at)
    event("LEFTMOUSE", "RELEASE", at)


def bezier_point(point):
    return tuple(x / math.sqrt(sum(c * c for c in point)) for x in point)


def check_extrude():
    items = layer_to_write(owner().data).items
    assert len(items) == STATE["loops"] + 1, (len(items), STATE["loops"])
    first, second = items[-1].controls[0], items[-1].controls[-1]
    inside = items[1].controls[STATE["inside"]]
    assert first.pin_kind == pin_cycles.X and math.dist(first.co, inside.co) < 1e-4, (tuple(first.co), tuple(inside.co))
    assert math.dist(second.co, first.co) > 0.1 and second.co[0] > 0.2, tuple(second.co)  # taken by the mouse
    print("PINS keys: E on a point inside a loop started a new loop pinned to it")


def draw_across():
    # Draw Loop: a stroke down across the equator, at x = 0.6.
    click(column_button("openclare.loop_draw"))
    STATE["loops"] = len(layer_to_write(owner().data).items)


def stroke():
    assert tool_state.loop_tool(bpy.context) == "openclare.loop_draw", tool_state.loop_tool(bpy.context)
    top = (0.6, -math.sqrt(1.0 - 0.36 - 0.09), 0.3)
    bottom = (0.6, -math.sqrt(1.0 - 0.36 - 0.09), -0.3)
    drag(pixel(top), pixel(bottom), steps=40)


def check_stroke():
    items = layer_to_write(owner().data).items
    assert len(items) == STATE["loops"] + 1, (len(items), STATE["loops"])
    found = pin_cycles.by_id(layer_to_write(owner().data))
    partners = {found[one][0] for c in items[-1].controls if c.pin_kind for one in pin_cycles.group_of(found, c.id)}
    assert 0 in partners, partners
    print("PINS draw: a stroke across the equator is pinned at the crossing")


def back_from_draw():
    click(column_button("openclare.loop_draw"))


def choose_two_ends():
    # The two ends of the low arc merged before: F closes it.
    items = layer_to_write(owner().data).items
    STATE["closing"] = 2
    loop = items[2]
    a, b = tuple(loop.controls[0].co), tuple(loop.controls[-1].co)
    click(pixel(a))
    STATE["second"] = pixel(b)


def shift_second():
    click(STATE["second"], shift=True)


def press_f():
    items = layer_to_write(owner().data).items
    assert selection.chosen(owner()) == {2: {0, len(items[2].controls) - 1}}, selection.chosen(owner())
    key("F")


def check_f():
    assert layer_to_write(owner().data).items[2].closed
    print("PINS keys: F on the two ends of a loop closed it")


def ctrl_click_nothing():
    # Ctrl+click with nothing chosen: a point alone, a new loop.
    key("A", alt=True)
    key("LEFT_ALT")
    STATE["loops"] = len(layer_to_write(owner().data).items)
    # The Ctrl let go where the click was: a key sent elsewhere would move
    # the mouse the click is read at.
    STATE["mouse"] = pixel(bezier_point((-0.3, -0.8, 0.55)))
    click(STATE["mouse"], ctrl=True)
    key("LEFT_CTRL")


def ctrl_click_again():
    items = layer_to_write(owner().data).items
    assert len(items) == STATE["loops"] + 1 and len(items[-1].controls) == 1, len(items)
    STATE["mouse"] = pixel(bezier_point((-0.6, -0.7, 0.4)))
    click(STATE["mouse"], ctrl=True)
    key("LEFT_CTRL")


def check_ctrl_click():
    loop = layer_to_write(owner().data).items[-1]
    assert len(loop.controls) == 2 and len(loop.points) >= 2, (len(loop.controls), len(loop.points))
    assert math.dist(loop.controls[0].co, loop.controls[1].co) > 0.1, "the points where clicked"
    print("PINS keys: Ctrl+click made a point from nothing, then extruded from it")


def alt_click_with_point():
    # The end of the loop Ctrl+click made is chosen; Alt+click on the
    # equator only puts a point there: what is chosen does not count
    # (docs/MESH_OVERLAY.md EDI-10).
    loop = layer_to_write(owner().data).items[-1]
    assert not any(c.pin_kind for c in loop.controls), "Ctrl+click from an end pins nothing"
    STATE["count"] = len(loop.controls)
    STATE["equator"] = len(layer_to_write(owner().data).items[0].controls)
    curve = layer_to_write(owner().data).items[0].points
    STATE["at"] = min((tuple(p.co) for p in curve), key=lambda p: math.dist(p, (-0.75, -0.66, 0.0)))
    STATE["mouse"] = pixel(STATE["at"])
    click(STATE["mouse"], alt=True)
    key("LEFT_ALT")


def check_alt_click_with_point():
    loop = layer_to_write(owner().data).items[-1]
    assert len(loop.controls) == STATE["count"] and not any(c.pin_kind for c in loop.controls), len(loop.controls)
    equator = layer_to_write(owner().data).items[0]
    assert len(equator.controls) == STATE["equator"] + 1, (len(equator.controls), STATE["equator"])
    print("PINS keys: Alt+click on a loop with a point chosen only put a point on it")


def wait():
    pass


PAUSE = [wait] * 8  # two clicks apart are not a double click
STEPS = ([warm_up, wait, pin_front, wait, check_front] + PAUSE + [choose_front, wait, unpin, wait, check_unpinned]
         + PAUSE + [pin_ends, wait, check_ends] + PAUSE + [pick_pin_mode] + PAUSE
         + [drop_on_point, wait, check_drop_on_point] + PAUSE + [lasso_in_pin_mode, wait, check_lasso_pin_mode]
         + PAUSE + [drop_on_loop, wait, check_drop_on_loop] + PAUSE + [back_to_keys] + PAUSE
         + [alt_click, wait, check_alt_click] + PAUSE + [extrude_inside] + PAUSE + [press_e, wait, follow_and_click,
                                                                                    wait, check_extrude]
         + PAUSE + [draw_across] + PAUSE + [stroke] + PAUSE + [check_stroke] + PAUSE + [back_from_draw] + PAUSE
         + [choose_two_ends] + PAUSE + [shift_second] + PAUSE + [press_f, wait, check_f] + PAUSE
         + [ctrl_click_nothing] + PAUSE + [ctrl_click_again] + PAUSE + [check_ctrl_click] + PAUSE
         + [alt_click_with_point] + PAUSE + [check_alt_click_with_point])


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
