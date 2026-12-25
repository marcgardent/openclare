"""Show Density in a window (docs/DENSITY.md DEN-13): the timer has the shape
measured, then the object is drawn in the colours of Weight Paint, blue where
the faces are largest and red where they are smallest; drawn again when a
setting changes, and no more once off, in Weight Paint or on another object.

Run with (no screen needed):
scripts/blender-hidden.sh --factory-startup \\
    --python-exit-code 1 --python blender/test_density_events.py"""

import os
import pathlib
import sys
import time
import traceback

import bpy
import gpu
import numpy
from bpy_extras import view3d_utils
from mathutils import Quaternion, Vector

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.remesh import density_drawn  # noqa: E402

openclare.register()
bpy.context.preferences.view.show_splash = False
STATE = {}
# How long the measure may take, in seconds, on a machine at work.
LONGEST = 240.0
# On the plate, off the axes the view draws: where its weight is 0, and where
# it is 1.
LARGE, SMALL = (-0.77, 0.33, 0.0), (0.77, 0.33, 0.0)


def view():
    window = bpy.context.window_manager.windows[0]
    area = next(area for area in window.screen.areas if area.type == "VIEW_3D")
    return window, area, next(region for region in area.regions if region.type == "WINDOW")


def in_view():
    window, area, region = view()
    return bpy.context.temp_override(window=window, area=area, region=region)


def plate():
    """A plate seen from above, its weight 0 on the left and 1 on the right."""
    for owner in list(bpy.data.objects):
        bpy.data.objects.remove(owner)
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=40, y_subdivisions=40, size=2.0)
    owner = bpy.context.active_object
    group = owner.vertex_groups.new(name="painted")
    for vertex in owner.data.vertices:
        group.add([vertex.index], 1.0 if vertex.co.x > 0.0 else 0.0, "REPLACE")
    settings = owner.oc1_settings
    settings.project_enabled = True
    settings.density_type, settings.adaptive, settings.density_mode = "QUAD_SIZE", True, "MANUAL"
    settings.largest_quad, settings.smallest_share, settings.quads_around = 0.2, 25.0, 0
    settings.density_group = "painted"
    space = view()[1].spaces.active
    space.region_3d.view_perspective = "ORTHO"
    space.region_3d.view_rotation = Quaternion()
    space.region_3d.view_location = Vector()
    space.region_3d.view_distance = 6.0
    space.overlay.show_overlays = True
    bpy.context.window_manager.openclare_show_density = True


def colour_at(place):
    """What the 3D viewport shows at `place`. Read where it is drawn: a
    screenshot is black on a hidden screen before Blender 5.3."""
    read = []

    def reading():
        _, _, width, height = gpu.state.viewport_get()
        buffer = gpu.state.active_framebuffer_get().read_color(0, 0, width, height, 4, 0, "FLOAT")
        buffer.dimensions = width * height * 4
        read.append(numpy.array(buffer, numpy.float32).reshape(height, width, 4)[:, :, :3])

    handle = bpy.types.SpaceView3D.draw_handler_add(reading, (), "WINDOW", "POST_PIXEL")
    try:
        with in_view():
            view()[1].tag_redraw()
            bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=1)
        # The redraw leaves the context without its region.
        with in_view():
            x, y = view3d_utils.location_3d_to_region_2d(bpy.context.region, bpy.context.region_data, Vector(place))
    finally:
        bpy.types.SpaceView3D.draw_handler_remove(handle, "WINDOW")
    return read[-1][int(y), int(x)]


def is_blue(colour):
    return colour[2] > 0.2 and colour[2] > 4.0 * max(colour[0], colour[1])


def is_red(colour):
    return colour[0] > 0.4 and colour[0] > 4.0 * max(colour[1], colour[2])


def is_grey(colour):
    return colour.max() - colour.min() < 0.1


def until_drawn():
    owner = bpy.context.view_layer.objects.active
    if density_drawn.state.owner == owner.session_uid:
        return True
    assert density_drawn.state.error is None, density_drawn.state.error
    return False


def painted_drawn():
    large, small = colour_at(LARGE), colour_at(SMALL)
    assert is_blue(large) and is_red(small), (large, small)
    print("DRAWN: blue where the weight is 0", large, "red where it is 1", small)


def in_weight_paint():
    with in_view():
        bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
    assert density_drawn.owner_shown() is None, "Blender shows the weights itself"
    with in_view():
        bpy.ops.object.mode_set(mode="OBJECT")


def halfway():
    """Every weight at a half: neither the largest nor the smallest."""
    owner = bpy.context.active_object
    owner.vertex_groups["painted"].add(range(len(owner.data.vertices)), 0.5, "REPLACE")
    owner.data.update()
    STATE["before"] = density_drawn.state.drawn_key


def until_drawn_again():
    return density_drawn.state.drawn_key not in (None, STATE["before"]) and until_drawn()


def half_drawn():
    left, right = colour_at(LARGE), colour_at(SMALL)
    assert not is_blue(left) and not is_red(right) and abs(left - right).max() < 0.1, (left, right)
    print("CHANGED: drawn again after the paint", left)


def one_size():
    bpy.context.active_object.oc1_settings.adaptive = False


def nothing_drawn():
    assert is_grey(colour_at(LARGE)) and is_grey(colour_at(SMALL)), (colour_at(LARGE), colour_at(SMALL))


def turned_off():
    bpy.context.active_object.oc1_settings.adaptive = True
    bpy.context.window_manager.openclare_show_density = False


def ended():
    nothing_drawn()
    assert not bpy.app.timers.is_registered(density_drawn.tick), "the timer ends with it"
    print("OFF: nothing drawn, no timer left")


STEPS = [
    plate, until_drawn, painted_drawn, in_weight_paint, until_drawn, painted_drawn, halfway, until_drawn_again,
    half_drawn, one_size, "wait", nothing_drawn, turned_off, "wait", ended,
]


def run():
    try:
        step = STEPS[0]
        if step == "wait":
            STEPS.pop(0)
            return 1.5
        if step() is False:
            STATE.setdefault("since", time.monotonic())
            assert time.monotonic() - STATE["since"] < LONGEST, step.__name__
            return 0.2
        STATE.pop("since", None)
        STEPS.pop(0)
    except BaseException:
        traceback.print_exc()
        sys.stdout.flush()
        os._exit(1)
    if STEPS:
        return 0.3
    print("DENSITY EVENTS passed")
    sys.stdout.flush()
    os._exit(0)


bpy.app.timers.register(run, first_interval=1.0)
