"""Show Loops off hides the loops with their control points and their pins,
in every mode that draws points: read off the screen of a Blender in a
screen of its own, the blue of the pins counted with Show Loops on, then off.

Run with (no screen needed):
scripts/blender-hidden.sh --factory-startup --python-exit-code 1 --python blender/test_show_loops_off.py"""

import os
import pathlib
import sys
import tempfile
import traceback

import bpy
from mathutils import Vector

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.mesh_overlay import draw, overlay, pins, tool_state  # noqa: E402
from openclare.mesh_overlay.loops import layer_to_write  # noqa: E402

openclare.register()
# No splash over the viewport read off the screen.
bpy.context.preferences.view.show_splash = False
SHOT = pathlib.Path(os.environ.get("OPENCLARE_SHOT") or tempfile.mkdtemp(prefix="openclare-show-")) / "shot.png"
MODES = ["KEYBOARD", "EDIT", "PIN", "SPLIT", "EXTRUDE"]
STATE = {"step": 0, "counts": {}}


def view():
    window = bpy.context.window_manager.windows[0]
    area = next(area for area in window.screen.areas if area.type == "VIEW_3D")
    region = next(region for region in area.regions if region.type == "WINDOW")
    return window, area, region


def on_sphere(x, y, z):
    return tuple(Vector((x, y, z)).normalized())


def setup():
    for owner in list(bpy.data.objects):
        bpy.data.objects.remove(owner)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5)
    ball = bpy.context.active_object
    # Two crossing loops on the front, pinned where they cross.
    draw.kept(bpy.context, ball, [on_sphere(-0.6 + 0.03 * k, -0.8, 0.0) for k in range(40)], False,
              (False, False), None, 0.02)
    draw.kept(bpy.context, ball, [on_sphere(0.0, -0.8, -0.6 + 0.03 * k) for k in range(40)], False,
              (False, False), None, 0.02)
    # Pinned where they cross, as a lasso round the crossing does (DOM-19).
    pins.pin_together(bpy.context, ball, [], [0, 1], on_sphere(0.0, -0.8, 0.0))
    window, area, region = view()
    with bpy.context.temp_override(window=window, area=area, region=region):
        bpy.ops.view3d.view_axis(type="FRONT")
        bpy.ops.view3d.view_selected()
        bpy.ops.wm.tool_set_by_id(name=tool_state.LOOPS)
    area.spaces.active.overlay.show_overlays = True
    STATE["pinned"] = sum(bool(control.pin_kind) for loop in layer_to_write(ball.data).items for control in loop.controls)


def blue_pixels():
    """The pixels of the colour of the pins (overlay.PINNED) on the screen."""
    import numpy

    window, area, region = view()
    with bpy.context.temp_override(window=window, area=area, region=region):
        bpy.ops.screen.screenshot_area(filepath=str(SHOT))
    image = bpy.data.images.load(str(SHOT))
    pixels = numpy.array(image.pixels[:], numpy.float32).reshape(-1, 4)[:, :3]
    bpy.data.images.remove(image)
    target = numpy.array(overlay.PINNED[:3], numpy.float32)
    return int((numpy.abs(pixels - target).max(axis=1) < 0.06).sum())


def steps():
    out = []
    for mode in MODES:
        for show in (True, False):
            def put(mode=mode, show=show):
                window, area, region = view()
                with bpy.context.temp_override(window=window, area=area, region=region):
                    bpy.ops.object.openclare_loops_mode(mode=mode)
                layer_to_write(bpy.context.active_object.data).show = show
                area.tag_redraw()

            def read(mode=mode, show=show):
                STATE["counts"][(mode, show)] = blue_pixels()
            out += [put, None, None, read]
    return out


STEPS = steps()


def run():
    try:
        if STATE["step"] == 0:
            setup()
        elif STEPS:
            step = STEPS.pop(0)
            if step is not None:
                step()
        else:
            counts = STATE["counts"]
            print("SHOW LOOPS: pinned points", STATE["pinned"], "blue pixels", counts)
            assert STATE["pinned"] >= 2, "the loops were not pinned where they cross"
            for mode in MODES:
                assert counts[(mode, True)] > 20, f"{mode}: the pins are not drawn with Show Loops on"
                assert counts[(mode, False)] == 0, f"{mode}: pins drawn with Show Loops off ({counts[(mode, False)]})"
            print("SHOW LOOPS OFF OK")
            sys.stdout.flush()
            os._exit(0)
        STATE["step"] += 1
    except BaseException:
        traceback.print_exc()
        sys.stdout.flush()
        os._exit(1)
    return 0.3


bpy.app.timers.register(run, first_interval=1.5)
