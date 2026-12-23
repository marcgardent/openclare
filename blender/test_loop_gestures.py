"""What the gestures of Draw on Mesh leave chosen and reach for
(docs/MESH_OVERLAY.md), driven by real events: a stroke, Add Point, F, Y and
the Pin lasso leave what they made chosen; E and Ctrl+click extrude every point
chosen; V sets the handles of every point chosen; only the handles of points chosen are
taken; in Curves a lasso takes a curve by its line; Delete Curve takes a
curve within 12 pixels; Alt frees a handle from the other; a press of Draw
off the model says so; the points lost with their faces are said.

Run with (no screen needed):
scripts/blender-hidden.sh --factory-startup \\
    --enable-event-simulate --python-exit-code 1 --python blender/test_loop_gestures.py"""

import math
import os
import pathlib
import sys
import tempfile
import traceback

import bmesh
import bpy
from bpy_extras import view3d_utils
from mathutils import Vector

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.base import pixels  # noqa: E402
from openclare.mesh_overlay import anchor, draw, edit, edit_session, picking, selection, tool_state  # noqa: E402
from openclare.mesh_overlay.loops import layer_to_write  # noqa: E402

openclare.register()
STATE = {}


def view():
    window = bpy.context.window_manager.windows[0]
    area = next(area for area in window.screen.areas if area.type == "VIEW_3D")
    region = next(region for region in area.regions if region.type == "WINDOW")
    return window, area, region


def in_view():
    window, area, region = view()
    return bpy.context.temp_override(window=window, area=area, region=region)


def pixel(point):
    window, area, region = view()
    at = view3d_utils.location_3d_to_region_2d(region, area.spaces.active.region_3d, Vector(point))
    return region.x + int(round(at.x)), region.y + int(round(at.y))


def front(x, z):
    """The point of the unit sphere seen from the front at (x, z)."""
    return (x, -math.sqrt(max(1.0 - x * x - z * z, 0.0)), z)


def owner():
    return bpy.context.active_object


def items():
    return layer_to_write(owner().data).items


def arc(z, start, end, steps=40):
    return [front(start + (end - start) * k / steps, z) for k in range(steps + 1)]


def setup():
    for one in list(bpy.data.objects):
        bpy.data.objects.remove(one)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5)
    window, area, region = view()
    with in_view():
        bpy.ops.view3d.view_axis(type="FRONT")
        bpy.ops.view3d.view_selected()
        area.spaces.active.region_3d.view_distance *= 1.4
        bpy.ops.wm.tool_set_by_id(name=tool_state.LOOPS)


def curves():
    """Two open curves, above and below the equator, nothing chosen."""
    layer_to_write(owner().data).items.clear()
    for z in (0.3, -0.3):
        draw.kept(bpy.context, owner(), arc(z, -0.5, 0.3), False, (False, False), None, 0.01)
        project = layer_to_write(owner().data)
        from openclare.mesh_overlay import loops

        loops.give_ids(project)
    selection.choose(owner(), {})


def event(kind, value, at, **keys):
    view()[0].event_simulate(type=kind, value=value, x=at[0], y=at[1], **keys)


def move(at, **keys):
    STATE["mouse"] = at
    event("MOUSEMOVE", "NOTHING", at, **keys)


def press(at, **keys):
    move(at)
    event("LEFTMOUSE", "PRESS", at, **keys)


def release(at, **keys):
    event("LEFTMOUSE", "RELEASE", at, **keys)


def click(at, **keys):
    press(at, **keys)
    release(at, **keys)


def key(kind, **keys):
    at = STATE.get("mouse", pixel(front(0.0, 0.7)))
    event(kind, "PRESS", at, **keys)
    event(kind, "RELEASE", at, **keys)


def warm_up():
    # Esc takes the splash screen away, which takes every event before.
    move(pixel(front(0.0, 0.8)))
    key("ESC")


def lasso(around, radius=30, **keys):
    cx, cy = pixel(around)
    path = [(cx + int(radius * math.cos(a)), cy + int(radius * math.sin(a)))
            for a in (math.pi / 4 + 2 * math.pi * k / 24 for k in range(25))]
    press(path[0], **keys)
    for at in path[1:]:
        move(at)
    release(path[-1], **keys)


def whole(k):
    return set(range(len(items()[k].controls)))


def mode(idname):
    with in_view():
        bpy.ops.object.openclare_loops_filter(filter=tool_state.filter_for(idname))
        number = next(key for key, value in tool_state.MODES.items() if value == idname)
        bpy.ops.object.openclare_loops_mode(mode=number)
    assert tool_state.loop_tool(bpy.context) == idname, tool_state.loop_tool(bpy.context)


# A stroke is chosen; a press off the model says so.
def draw_mode():
    curves()
    mode("openclare.loop_draw")


def stroke():
    path = [pixel(front(-0.4 + 0.05 * k, 0.0)) for k in range(17)]
    press(path[0])
    for at in path[1:]:
        move(at)
    release(path[-1])


def check_stroke():
    assert len(items()) == 3, len(items())
    assert selection.chosen(owner()) == {2: whole(2)}, selection.chosen(owner())
    print("GESTURES: a stroke leaves its curve chosen")


def press_off():
    window, area, region = view()
    move((region.x + region.width * 3 // 4 + 60, region.y + region.height // 4))


def check_press_off():
    # Run as the press is, at the mouse: Blender prints what an operator
    # reports, which is all a script can read of it.
    with tempfile.TemporaryFile() as out:
        kept = os.dup(1)
        sys.stdout.flush()
        os.dup2(out.fileno(), 1)
        try:
            with in_view():
                done = bpy.ops.object.openclare_draw_loop("INVOKE_DEFAULT")
        finally:
            sys.stdout.flush()
            os.dup2(kept, 1)
            os.close(kept)
        out.seek(0)
        said = out.read().decode()
    assert done == {"CANCELLED"} and "Draw on the model" in said, (done, said)
    print("GESTURES: a press of Draw off the model says so")


# Delete Curve takes a curve within 12 pixels, not 15.
def delete_mode():
    curves()
    mode("openclare.loop_delete")


def away(pixels_above):
    at = pixel(front(-0.1, 0.3))
    return at[0], at[1] + pixels_above


def delete_far():
    click(away(14))


def delete_near():
    assert len(items()) == 2, "a click at 14 pixels deleted a curve"
    click(away(10))


def check_delete():
    assert len(items()) == 1, len(items())
    print("GESTURES: Delete Curve takes a curve within 12 pixels")


# E extrudes every point chosen; V sets every point chosen.
def select_mode():
    curves()
    mode(tool_state.LOOPS)
    STATE["counts"] = [len(loop.controls) for loop in items()]
    selection.choose(owner(), {0: {0}, 1: {len(items()[1].controls) - 1}})


def press_e():
    move(pixel(front(0.0, 0.0)))
    key("E")


def follow():
    at = STATE["mouse"]
    move((at[0] + 40, at[1]))


def keep():
    at = STATE["mouse"]
    press(at)
    release(at)


def check_extrude():
    counts = [len(loop.controls) for loop in items()]
    assert counts == [n + 1 for n in STATE["counts"]], (STATE["counts"], counts)
    assert selection.chosen(owner()) == {0: {0}, 1: {counts[1] - 1}}, selection.chosen(owner())
    print("GESTURES: E extruded the two points chosen, the new ones chosen")


def ctrl_two():
    STATE["counts"] = [len(loop.controls) for loop in items()]
    selection.choose(owner(), {0: {STATE["counts"][0] - 1}, 1: {STATE["counts"][1] - 1}})
    window, area, region = view()
    with in_view():
        ats = [pixels.to_screen(bpy.context, owner(), loop.controls[-1].co) for loop in items()]
    middle = (ats[0] + ats[1]) / 2
    STATE["at"] = (region.x + int(middle.x) + 60, region.y + int(middle.y))
    click(STATE["at"], ctrl=True)
    key("LEFT_CTRL")


def check_ctrl_two():
    counts = [len(loop.controls) for loop in items()]
    assert counts == [n + 1 for n in STATE["counts"]], (STATE["counts"], counts)
    assert selection.chosen(owner()) == {0: {counts[0] - 1}, 1: {counts[1] - 1}}, selection.chosen(owner())
    window, area, region = view()
    with in_view():
        new = [pixels.to_screen(bpy.context, owner(), loop.controls[-1].co) for loop in items()]
    gap = (new[0] + new[1]) / 2 - Vector((STATE["at"][0] - region.x, STATE["at"][1] - region.y))
    assert gap.length < 3, gap
    print("GESTURES: Ctrl+click extruded the two points chosen to the click, as E")


def set_handles():
    selection.choose(owner(), {0: {0, 1}, 1: {1}})

    def corners():
        return {(k, n) for k, loop in enumerate(items()) for n, control in enumerate(loop.controls) if control.corner}

    with in_view():
        bpy.ops.object.openclare_handle_type(type="ALIGNED")
        assert not corners() & {(0, 0), (0, 1), (1, 1)}, corners()
        others = corners()
        bpy.ops.object.openclare_handle_type(type="FREE")
    assert corners() == others | {(0, 0), (0, 1), (1, 1)}, corners()
    print("GESTURES: V set the handles of every point chosen")


# Only the handles of the points chosen are taken.
def handles():
    curves()
    selection.choose(owner(), {0: {1}})
    with in_view():
        ends = picking.handle_ends(bpy.context, owner(), items()[0], [0, 1])
        for n, side, found in ((1, 0, ("LEFT", 0, 1)), (0, 1, None)):
            at = pixels.to_screen(bpy.context, owner(), ends[n][side])
            assert picking.pick(bpy.context, owner(), (at.x, at.y), ("HANDLE",)) == found, (n, found)
    print("GESTURES: only the handles of the points chosen are taken")


# Alt leaves the other handle where it is.
def alt_handle():
    selection.choose(owner(), {0: {1}})
    with in_view():
        bpy.ops.object.openclare_handle_type(type="ALIGNED")
        session = edit_session.Session(bpy.context, owner(), 0)
        before = session.curve[1]
        drag = edit.Drag(session, "RIGHT", 1, before[2], "EDIT")
        target = session.surface((before[2][0], before[2][1], before[2][2] + 0.1))[0]
        assert drag.to(target)
        aligned = items()[0].controls[1]
        assert math.dist(aligned.left, before[1]) > 0.01 and not aligned.corner, "without Alt the other handle stays in line"
        assert drag.to(target, free=True)
    freed = items()[0].controls[1]
    assert math.dist(freed.left, before[1]) < 1e-6 and freed.corner, (tuple(freed.left), before[1])
    print("GESTURES: Alt frees a handle from the other")


# Add Point, F, Y and the Pin lasso leave what they made chosen.
def add_mode():
    curves()
    mode("openclare.loop_add")


def add_point():
    STATE["count"] = len(items()[0].controls)
    a, b = (Vector(items()[0].controls[n].co) for n in (0, 1))
    middle = min((Vector(p.co) for p in items()[0].points), key=lambda p: (p - (a + b) / 2).length)
    click(pixel(middle))


def check_add_point():
    assert len(items()[0].controls) == STATE["count"] + 1, len(items()[0].controls)
    assert selection.chosen(owner()) == {0: {1}}, selection.chosen(owner())
    print("GESTURES: Add Point leaves the new point chosen")


def join_and_split():
    mode(tool_state.LOOPS)
    curves()
    count = len(items()[0].controls) + len(items()[1].controls)
    ends = {0: {len(items()[0].controls) - 1}, 1: {len(items()[1].controls) - 1}}
    selection.choose(owner(), ends)
    with in_view():
        bpy.ops.object.openclare_loops_join()
        assert len(items()) == 1 and len(items()[0].controls) == count, (len(items()), len(items()[0].controls))
        found = selection.chosen(owner())
        assert len(found) == 1 and len(found[0]) == 2, found
        print("GESTURES: F leaves the two ends of its segment chosen")
        selection.choose(owner(), {0: {1}})
        bpy.ops.object.openclare_loops_split()
    found = selection.chosen(owner())
    assert len(items()) == 2 and sum(len(points) for points in found.values()) == 2, (len(items()), found)
    print("GESTURES: Y leaves both points of the cut chosen")


def pin_curves():
    curves()
    draw.kept(bpy.context, owner(), [front(-0.1, -0.5 + 0.025 * k) for k in range(41)], False, (False, False), None, 0.01)
    STATE["mouse"] = pixel(front(0.0, 0.7))
    key("P")
    lasso(front(-0.1, 0.3))


def check_pin():
    found = selection.chosen(owner())
    pinned = {k: {n for n, control in enumerate(loop.controls) if control.pin_kind} for k, loop in enumerate(items())}
    pinned = {k: points for k, points in pinned.items() if points}
    assert len(pinned) == 2 and found == pinned, (found, pinned)
    print("GESTURES: the Pin lasso leaves the points pinned chosen")


# In Curves, a lasso takes a curve by its line alone.
def curves_lasso():
    curves()
    with in_view():
        bpy.ops.object.openclare_loops_filter(filter="CURVES")
    a, b = (Vector(items()[0].controls[n].co) for n in (0, 1))
    middle = min((Vector(p.co) for p in items()[0].points), key=lambda p: (p - (a + b) / 2).length)
    with in_view():
        gap = min((pixels.to_screen(bpy.context, owner(), control.co)
                   - pixels.to_screen(bpy.context, owner(), middle)).length for control in items()[0].controls)
    assert gap > 30, gap
    lasso(tuple(middle), radius=20)


def check_curves_lasso():
    assert selection.chosen(owner()) == {0: whole(0)}, selection.chosen(owner())
    with in_view():
        bpy.ops.object.openclare_loops_filter(filter="POINTS")
    print("GESTURES: in Curves a lasso takes a curve by its line")


# The points lost with their faces are said.
def lose_faces():
    curves()


def delete_faces():
    mesh = bmesh.new()
    mesh.from_mesh(owner().data)
    gone = [face for face in mesh.faces
            if face.calc_center_median().y < 0 and face.calc_center_median().x < -0.3 and face.calc_center_median().z > 0.15]
    bmesh.ops.delete(mesh, geom=gone, context="FACES")
    mesh.to_mesh(owner().data)
    mesh.free()
    owner().data.update()


def check_said():
    said = anchor.STATE.get("said", "")
    assert "faces gone under the curves" in said, said
    print("GESTURES: the points lost with their faces are said in the status bar")


def wait():
    pass


PAUSE = [wait] * 8  # two clicks apart are not a double click
STEPS = ([warm_up, wait, draw_mode] + PAUSE + [stroke] + PAUSE + [check_stroke, press_off] + PAUSE
         + [check_press_off, delete_mode] + PAUSE + [delete_far] + PAUSE + [delete_near] + PAUSE + [check_delete]
         + [select_mode] + PAUSE + [press_e] + PAUSE + [follow] + PAUSE + [keep] + PAUSE
         + [check_extrude, ctrl_two] + PAUSE + [check_ctrl_two, set_handles, handles, alt_handle, add_mode] + PAUSE + [add_point] + PAUSE
         + [check_add_point, join_and_split, pin_curves] + PAUSE + [check_pin] + PAUSE + [curves_lasso] + PAUSE
         + [check_curves_lasso, lose_faces] + PAUSE * 4 + [delete_faces] + PAUSE * 4 + [check_said])


def run():
    try:
        STEPS.pop(0)()
    except BaseException:
        traceback.print_exc()
        sys.stdout.flush()
        os._exit(1)
    if not STEPS:
        print("GESTURES OK")
        sys.stdout.flush()
        os._exit(0)
    return 0.1


bpy.app.timers.register(setup, first_interval=1.0)
bpy.app.timers.register(run, first_interval=3.0)
