"""A mesh with no faces (points and edges only, as one whose faces were
deleted) is nothing to draw on: hovering it with the Loops tool, in its
modes, raises nothing (it raised "the mesh has no triangle" from the
engine), and a click there changes nothing. Driven by real events.

Run with (no screen needed):
scripts/blender-hidden.sh --factory-startup \\
    --enable-event-simulate --python-exit-code 1 --python blender/test_loop_no_faces.py"""

import os
import pathlib
import sys
import traceback

import bmesh
import bpy
from bpy_extras import view3d_utils
from mathutils import Vector

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.mesh_overlay import column, draw, tool_state  # noqa: E402
from openclare.mesh_overlay.loops import layer_to_write  # noqa: E402

openclare.register()
RAISED = []
hook = sys.excepthook


def recorded(kind, value, trace):
    RAISED.append(f"{kind.__name__}: {value}")
    hook(kind, value, trace)


sys.excepthook = recorded
MODES = ("KEYBOARD", "DRAW", "EDIT", "SLIDE", "ADD", "REMOVE", "EXTRUDE", "PIN", "SPLIT", "DELETE")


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


def setup():
    for owner in list(bpy.data.objects):
        bpy.data.objects.remove(owner)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4)
    ball = bpy.context.active_object
    draw.kept(bpy.context, ball, [on_sphere(-0.6 + 0.015 * k, -0.8, 0.3) for k in range(40)], False,
              (False, False), None, 0.02)
    # Its loop the one edited last, whose handles are drawn and looked for.
    layer_to_write(ball.data).active = 0
    # Its faces deleted, its points and edges kept, its loop too.
    mesh = bmesh.new()
    mesh.from_mesh(ball.data)
    bmesh.ops.delete(mesh, geom=list(mesh.faces), context="FACES_ONLY")
    mesh.to_mesh(ball.data)
    mesh.free()
    ball.data.update()
    assert len(ball.data.polygons) == 0 and len(ball.data.edges) > 0
    STATE["controls"] = [tuple(control.co) for control in layer_to_write(ball.data).items[0].controls]
    window, area, region = view()
    with bpy.context.temp_override(window=window, area=area, region=region):
        bpy.ops.view3d.view_axis(type="FRONT")
        bpy.ops.view3d.view_selected()
        bpy.ops.wm.tool_set_by_id(name=tool_state.LOOPS)


STATE = {}


def event(kind, value, at, **keys):
    view()[0].event_simulate(type=kind, value=value, x=at[0], y=at[1], **keys)


def hover(mode):
    def step():
        window, area, region = view()
        with bpy.context.temp_override(window=window, area=area, region=region):
            bpy.ops.object.openclare_loops_mode(mode=mode)
        loop = layer_to_write(bpy.context.active_object.data).items[0]
        # On its points, and off them (where a handle is looked for).
        places = [tuple(control.co) for control in list(loop.controls)[::4]]
        places += [on_sphere(0.2, -0.9, -0.4), on_sphere(0.5, -0.5, 0.5), (1.5, -1.0, 0.0)]
        for place in places:
            event("MOUSEMOVE", "NOTHING", pixel(place))
            # What the cursor of the tool draws there, as a redraw would.
            with bpy.context.temp_override(window=window, area=area, region=region):
                try:
                    column.draw_cursor(pixel(place))
                except Exception as error:
                    RAISED.append(f"{type(error).__name__}: {error}")
        at = pixel(tuple(loop.controls[len(loop.controls) // 2].co))
        event("LEFTMOUSE", "PRESS", at)
        event("LEFTMOUSE", "RELEASE", at)
    return step


def check(mode):
    def step():
        assert not RAISED, (mode, RAISED)
        owner = bpy.context.active_object
        now = [tuple(control.co) for control in layer_to_write(owner.data).items[0].controls]
        assert now == STATE["controls"], mode
        print(f"NO FACES: {mode} hovered and clicked, nothing raised")
    return step


def wait():
    pass


PAUSE = [wait] * 4
def nothing_to_draw_on():
    assert tool_state.target(bpy.context) is None


STEPS = PAUSE + [s for mode in MODES for s in [hover(mode)] + PAUSE + [check(mode)]] + [nothing_to_draw_on]


def run():
    try:
        STEPS.pop(0)()
    except BaseException:
        traceback.print_exc()
        sys.stdout.flush()
        os._exit(1)
    if not STEPS:
        print("NO FACES OK")
        sys.stdout.flush()
        os._exit(0)
    return 0.1


bpy.app.timers.register(setup, first_interval=1.0)
bpy.app.timers.register(run, first_interval=3.0)
