"""The Blender side of test_alt_click_x11.py: a sphere with a loop, the Loops
tool in each of its modes in turn; for each, the place of the loop on the
screen is written for the driver, which clicks there with Alt held through
the X server, as a person would; the loop must then have one point more.
Last, with the emulation on Alt, an Alt+drag must still turn the view.

Talks to the driver through files in the folder $OPENCLARE_ALT_DIR:
ask.json (written here), done-<step> (written by the driver), result.json."""

import json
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
from openclare import draw  # noqa: E402

openclare.register()
FOLDER = pathlib.Path(os.environ["OPENCLARE_ALT_DIR"])
EMULATE = os.environ.get("OPENCLARE_EMULATE", "")
inputs = bpy.context.preferences.inputs
if EMULATE in ("ALT", "OSKEY"):
    inputs.use_mouse_emulate_3_button = True
    inputs.mouse_emulate_3_button_modifier = EMULATE
elif EMULATE == "OFF":
    inputs.use_mouse_emulate_3_button = False
# Otherwise the preferences of the profile, as they are.
MODES = list(draw.MODES)
STATE = {"step": 0, "results": {}, "phase": "setup"}


def view():
    window = bpy.context.window_manager.windows[0]
    area = next(area for area in window.screen.areas if area.type == "VIEW_3D")
    region = next(region for region in area.regions if region.type == "WINDOW")
    return window, area, region


def fresh_loop():
    ball = bpy.context.active_object
    ball.data.openclare_loops.items.clear()
    points = [tuple(Vector((-0.6 + 0.012 * k, -0.8, 0.2 + 0.1 * math.sin(0.06 * k))).normalized()) for k in range(100)]
    draw.kept(bpy.context, ball, points, False, (False, 0.0, False), None, 0.01)
    return ball.data.openclare_loops.items[0]


def screen_of(point):
    window, area, region = view()
    at = view3d_utils.location_3d_to_region_2d(region, area.spaces.active.region_3d, Vector(point))
    return int(region.x + at.x), int(window.height - (region.y + at.y))


def setup():
    for owner in list(bpy.data.objects):
        bpy.data.objects.remove(owner)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5)
    fresh_loop()
    window, area, region = view()
    with bpy.context.temp_override(window=window, area=area, region=region):
        bpy.ops.view3d.view_axis(type="FRONT")
        bpy.ops.view3d.view_selected()
        bpy.ops.wm.tool_set_by_id(name=draw.LOOPS)


def ask(kind, **more):
    STATE["asked"] = step = STATE["step"]
    (FOLDER / "ask.json").write_text(json.dumps({"step": step, "kind": kind, **more}))


def answered():
    return (FOLDER / f"done-{STATE['asked']}").exists()


def run():
    try:
        return tick()
    except BaseException:
        traceback.print_exc()
        (FOLDER / "result.json").write_text(json.dumps({"error": traceback.format_exc()}))
        sys.stdout.flush()
        os._exit(1)


def tick():
    phase = STATE["phase"]
    if phase == "setup":
        setup()
        STATE["phase"] = "warm"
        # The first click of a window only gives it the focus: one on nothing.
        ask("click", x=view()[0].width - 250, y=200)
        return 0.5
    if not answered():
        return 0.2
    if phase == "warm" or phase == "check":
        if phase == "check":
            loop = bpy.context.active_object.data.openclare_loops.items[0]
            STATE["results"][MODES[STATE["mode"]]] = len(loop.controls) == STATE["count"] + 1
        STATE["mode"] = STATE.get("mode", -1) + 1
        if STATE["mode"] >= len(MODES):
            return orbit_check()
        window, area, region = view()
        with bpy.context.temp_override(window=window, area=area, region=region):
            bpy.ops.object.openclare_loops_mode(mode=MODES[STATE["mode"]])
        loop = fresh_loop()
        STATE["count"] = len(loop.controls)
        STATE["step"] += 1
        x, y = screen_of(tuple(loop.points[len(loop.points) // 2 + 7].co))
        STATE["phase"] = "check"
        ask("alt_click", x=x, y=y)
        return 0.5
    if phase == "orbit":
        turned = (Vector(view()[1].spaces.active.region_3d.view_rotation) - Vector(STATE["rotation"])).length > 1e-3
        STATE["results"]["ALT_DRAG_TURNS_VIEW"] = turned
        return finish()
    return 0.2


def orbit_check():
    if not (inputs.use_mouse_emulate_3_button and inputs.mouse_emulate_3_button_modifier == "ALT"):
        return finish()
    window, area, region = view()
    with bpy.context.temp_override(window=window, area=area, region=region):
        bpy.ops.object.openclare_loops_mode(mode="KEYBOARD")
    loop = fresh_loop()
    STATE["rotation"] = tuple(area.spaces.active.region_3d.view_rotation)
    STATE["step"] += 1
    STATE["phase"] = "orbit"
    # From the loop itself: a drag there still turns the view.
    x, y = screen_of(tuple(loop.points[len(loop.points) // 2 + 7].co))
    ask("alt_drag", x=x, y=y)
    return 0.5


def finish():
    emulation = (inputs.mouse_emulate_3_button_modifier if inputs.use_mouse_emulate_3_button else "OFF")
    (FOLDER / "result.json").write_text(json.dumps({"emulation": emulation, "results": STATE["results"]}))
    sys.stdout.flush()
    os._exit(0)


bpy.app.timers.register(run, first_interval=2.0)
