"""The ends of a curve made from the edges of the mesh (Convert to Mesh
Overlay), driven by real events: such a curve is a line with no control
points yet, and its ends, where the rows of quads stop on a red square, are
taken as any control point: clicked, dragged, Shift+clicked, in a lasso, by
A. Taking one leaves the line of the curve where it was; dragging one moves
that end alone.

Run with (no screen needed):
scripts/blender-hidden.sh --factory-startup \\
    --enable-event-simulate --python-exit-code 1 --python blender/test_loop_converted_ends.py"""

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
from openclare.mesh_overlay import loops, selection, tool_state  # noqa: E402

import curves_of_edges  # noqa: E402
openclare.register()
bpy.context.preferences.view.show_splash = False
STATE = {}
# Corners of the cube seen from the view set up, and a place on its top.
CORNER, OTHER, FAR, TARGET = (1.0, -1.0, 1.0), (-1.0, -1.0, 1.0), (1.0, 1.0, 1.0), (0.5, -0.4, 1.0)


def view():
    window = bpy.context.window_manager.windows[0]
    area = next(area for area in window.screen.areas if area.type == "VIEW_3D")
    region = next(region for region in area.regions if region.type == "WINDOW")
    return window, area, region


def pixel(point):
    _, area, region = view()
    at = view3d_utils.location_3d_to_region_2d(region, area.spaces.active.region_3d, Vector(point))
    return region.x + int(round(at.x)), region.y + int(round(at.y))


def cube():
    return bpy.context.active_object


def items():
    return loops.layer(cube().data).items


def lines():
    return [loops.points_of(loop).tolist() for loop in items()]


def setup():
    """A cube, the curves of its hard edges, and the tool: twelve straight
    curves, three at each corner."""
    for one in list(bpy.data.objects):
        bpy.data.objects.remove(one)
    bpy.ops.mesh.primitive_cube_add(size=2.0)
    _, made = curves_of_edges.write(cube(), "HARD")
    assert made == 12 and all(not loop.closed for loop in items()), made
    window, area, region = view()
    with bpy.context.temp_override(window=window, area=area, region=region):
        area.spaces.active.region_3d.view_rotation = Vector((-0.5, 1.0, -0.8)).to_track_quat("-Z", "Y")
        bpy.ops.view3d.view_selected()
        bpy.ops.wm.tool_set_by_id(name=tool_state.LOOPS)
        bpy.ops.object.openclare_loops_filter(filter="POINTS")


def event(kind, value, at, **keys):
    view()[0].event_simulate(type=kind, value=value, x=at[0], y=at[1], **keys)


def click(point, **keys):
    def step():
        at = pixel(point)
        event("MOUSEMOVE", "NOTHING", at)
        event("LEFTMOUSE", "PRESS", at, **keys)
        event("LEFTMOUSE", "RELEASE", at, **keys)
    return step


def key(kind, **keys):
    def step():
        at = pixel(TARGET)
        event("MOUSEMOVE", "NOTHING", at)
        event(kind, "PRESS", at, **keys)
        event(kind, "RELEASE", at, **keys)
    return step


def path(places):
    """A press at the first of `places` (pixels), the mouse led through them."""
    def step():
        event("MOUSEMOVE", "NOTHING", places()[0])
        event("LEFTMOUSE", "PRESS", places()[0])
        for a, b in zip(places(), places()[1:]):
            for t in range(1, 9):
                event("MOUSEMOVE", "NOTHING", tuple(int(p + (q - p) * t / 8) for p, q in zip(a, b)))
    return step


def release(at):
    return lambda: event("LEFTMOUSE", "RELEASE", at())


def round_corner():
    """A lasso round CORNER, from beside the cube."""
    x, y = pixel(CORNER)
    return [(x + 60 * round(math.cos(a), 6), y + 60 * math.sin(a)) for a in (0.2 + 0.7 * k for k in range(9))]


def whole(places):
    return lambda: [tuple(int(v) for v in at) for at in places()]


def places_chosen():
    return [tuple(round(v, 4) for v in items()[k].controls[n].co)
            for k, points in selection.chosen(cube()).items() for n in points]


def one_end(corner):
    def step():
        assert places_chosen() == [corner], f"a click on the end at {corner} chose {selection.chosen(cube())}: {places_chosen()}"
        assert lines() == STATE["lines"], "choosing an end moved the line of a curve"
        print(f"ENDS: a click on the end at {corner} takes it")
    return step


def both_ends():
    assert sorted(places_chosen()) == sorted([CORNER, OTHER]), places_chosen()
    assert lines() == STATE["lines"], "choosing an end moved the line of a curve"
    print("ENDS: Shift+click adds the end of another curve")


def dragged(corner, target):
    return lambda: check_dragged(corner, target)


def check_dragged(corner, target):
    moved = [k for k, (was, now) in enumerate(zip(STATE["lines"], lines()))
             if max(math.dist(was[0], now[0]), math.dist(was[-1], now[-1])) > 1e-3]
    assert len(moved) == 1, f"a drag of the end moved the curves {moved}"
    was, now = STATE["lines"][moved[0]], lines()[moved[0]]
    if math.dist(was[0], corner) > 1e-6:
        was, now = was[::-1], now[::-1]
    assert math.dist(now[0], target) < 0.05, f"the end went to {now[0]}, not under the mouse at {target}"
    assert math.dist(now[-1], was[-1]) < 1e-3, f"the other end moved: {was[-1]} to {now[-1]}"
    print(f"ENDS: a drag moves the end at {corner}, and it alone")


def corner_lassoed():
    assert places_chosen() == [CORNER] * 3, places_chosen()
    assert lines() == STATE["lines"], "a lasso moved the line of a curve"
    print("ENDS: a lasso round a corner takes the three ends there")


def every_end():
    assert set(selection.chosen(cube())) == set(range(12)), selection.chosen(cube())
    assert lines() == STATE["lines"], "A moved the line of a curve"
    print("ENDS: A takes every curve")


def remember():
    STATE["lines"] = lines()


def fresh():
    """The curves converted again: with no control points."""
    overlay = loops.layer(cube().data)
    overlay.items.clear()
    for points in STATE["first"]:
        loops.add(cube().data, points, False, (False, False))
    selection.choose(cube(), {})
    assert not any(len(loop.controls) for loop in items())
    remember()


def first():
    STATE["first"] = lines()
    remember()


def wait():
    pass


PAUSE = [wait] * 5
STEPS = [first, key("ESC")] + PAUSE
STEPS += [click(CORNER)] + PAUSE + [one_end(CORNER)]
STEPS += [click(OTHER, shift=True)] + PAUSE + [both_ends]
# The outline of the cube goes through OTHER and FAR: pressed a few pixels off
# the object too, where no surface is under the mouse.
for corner, off in ((CORNER, (0, 0)), (OTHER, (-6, 0)), (FAR, (6, 0))):
    def pressed(corner=corner, off=off):
        return pixel(corner)[0] + off[0], pixel(corner)[1] + off[1]

    STEPS += [fresh] + PAUSE + [path(lambda pressed=pressed: [pressed(), pixel(TARGET)])] + PAUSE
    STEPS += [release(lambda: pixel(TARGET))] + PAUSE + [dragged(corner, TARGET)]
STEPS += [fresh] + PAUSE + [path(whole(round_corner))] + PAUSE
STEPS += [release(lambda: whole(round_corner)()[-1])] + PAUSE + [corner_lassoed]
STEPS += [fresh] + PAUSE + [key("A")] + PAUSE + [every_end]


def run():
    try:
        STEPS.pop(0)()
    except BaseException:
        traceback.print_exc()
        sys.stdout.flush()
        os._exit(1)
    if not STEPS:
        print("CONVERTED ENDS OK")
        sys.stdout.flush()
        os._exit(0)
    return 0.1


bpy.app.timers.register(setup, first_interval=1.0)
bpy.app.timers.register(run, first_interval=3.0)
