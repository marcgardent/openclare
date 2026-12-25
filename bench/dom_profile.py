"""Where the time goes when curves are edited on a heavy mesh (docs/MESH_OVERLAY.md),
in a real Blender window with no screen: a scene is opened, curves are drawn
across its object, then the Loops tool is driven by real events, as a hand
would: hover, a click that selects a point, A, a drag of one point, G moved
by the mouse, a lasso with P that pins two points, a drag of a pinned point.

For each gesture it prints how long it took from the first event to the
frame drawn after the last (wall clock, the pauses between gestures
included: about 1.2 s with nothing to do), how many times and how long
Blender evaluated the scene (between depsgraph_update_pre and _post), and
the Python functions of the add-on that took the most (cProfile); and the
mean time of a frame with nothing changed.

    python3 bench/dom_profile.py <scene:quads>... [--loops 12] [--against REF] [--out DIR]

`scene` is one of bench/scenes (human_male, ogre...), `quads` the count the
rows of quads along the curves are sized for. With --against, the add-on of
REF (a commit, a branch) is profiled too, with the engine library of this
checkout, and the two printed side by side. Blender runs with no access to
the screen (scripts/blender-hidden.sh). The add-on is that of this checkout,
with its engine library (make addon first).

Run inside Blender, the same file profiles one add-on, that of the folder
OPENCLARE_ADDON names (this checkout's blender/ by default):
    scripts/blender-hidden.sh --factory-startup --enable-event-simulate \\
        bench/scenes/<scene>.blend --python bench/dom_profile.py -- <quads> [loops] [out.json]
"""

import cProfile
import io
import json
import math
import os
import pathlib
import pstats
import sys
import time
import traceback

try:
    import bpy
except ImportError:
    bpy = None


def outside_blender():
    import argparse
    import shutil
    import subprocess
    import tempfile

    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("cases", nargs="+", help="scene:quads, as human_male:3000")
    parser.add_argument("--loops", type=int, default=12)
    parser.add_argument("--against")
    parser.add_argument("--out", type=pathlib.Path)
    asked = parser.parse_args()
    root = pathlib.Path(__file__).resolve().parents[1]
    out = asked.out or pathlib.Path(tempfile.mkdtemp(prefix="dom-profile-"))
    out.mkdir(parents=True, exist_ok=True)
    library = root / "blender" / "openclare" / "lib"
    if not any(library.glob("*openclare_capi*")):
        sys.exit("no engine library in blender/openclare/lib: make addon first")
    addons = []
    if asked.against:
        other = out / "against"
        shutil.rmtree(other, ignore_errors=True)
        other.mkdir()
        archive = subprocess.run(["git", "archive", asked.against, "blender"], cwd=root, check=True, capture_output=True)
        subprocess.run(["tar", "-x", "-C", str(other)], input=archive.stdout, check=True)
        shutil.copytree(library, other / "blender" / "openclare" / "lib", dirs_exist_ok=True)
        addons.append((asked.against, other / "blender"))
    addons.append(("this checkout", root / "blender"))
    for case in asked.cases:
        scene, _, quads = case.partition(":")
        found = []
        for name, addon in addons:
            record = out / f"{scene}-{len(found)}.json"
            log = out / f"{scene}-{len(found)}.log"
            with open(log, "w") as written:
                subprocess.run(
                    [str(root / "scripts" / "blender-hidden.sh"), "--factory-startup", "--enable-event-simulate",
                     str(root / "bench" / "scenes" / f"{scene}.blend"), "--python", str(pathlib.Path(__file__).resolve()),
                     "--", quads or "3000", str(asked.loops), str(record)],
                    check=True, stdout=written, stderr=subprocess.STDOUT, env=dict(os.environ, OPENCLARE_ADDON=str(addon)),
                )
            found.append((name, json.loads(record.read_text())))
        first = found[-1][1]
        print(f"\n{scene}: {first['faces']} faces as seen, {first['curves']} curves, {first['controls']} control points, "
              f"{first['points']} points; quads {quads or 3000}; milliseconds, the pauses between gestures "
              "(about 1.2 s) included (evaluations of the scene)")
        print(f"{'':40}" + "".join(f"{name[:22]:>26}" for name, _ in found))
        for gesture in first["gestures"]:
            cells = []
            for _, record in found:
                row = record["gestures"].get(gesture)
                cells.append(f"{row['wall_ms']:>18.0f} ({row['evaluations']:>3})" if row else f"{'-':>26}")
            print(f"{gesture:40}" + "".join(f"{cell:>26}" for cell in cells))
        print(f"{'idle frame':40}" + "".join(f"{record['idle_frame_ms']:>26.1f}" for _, record in found))
        (out / f"{scene}.json").write_text(json.dumps({name: record for name, record in found}, indent=1))


if bpy is None:
    if __name__ == "__main__":
        outside_blender()
    raise SystemExit(0)

from bpy_extras import view3d_utils  # noqa: E402
from mathutils import Vector  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
# The add-on profiled: this checkout's, or the folder OPENCLARE_ADDON names
# (which holds an openclare package), to compare two of them.
sys.path.insert(0, os.environ.get("OPENCLARE_ADDON") or str(ROOT / "blender"))
import openclare  # noqa: E402
from openclare.base import mesh_surface, trace  # noqa: E402
from openclare.mesh_overlay import draw, selection, tool_state  # noqa: E402
from openclare.mesh_overlay.loops import layer_to_write  # noqa: E402

arguments = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
QUADS = int(arguments[0]) if arguments else 3000
LOOPS = int(arguments[1]) if len(arguments) > 1 else 12
OUT = pathlib.Path(arguments[2]) if len(arguments) > 2 else None

openclare.register()
bpy.context.preferences.view.show_splash = False

STATE = {"evaluating": 0.0, "evaluations": 0, "pre": None, "frames": []}
RECORD = {"gestures": {}}


def pre(_scene, _depsgraph=None):
    STATE["pre"] = time.perf_counter()


def post(_scene, _depsgraph=None):
    if STATE["pre"] is not None:
        STATE["evaluating"] += time.perf_counter() - STATE["pre"]
        STATE["evaluations"] += 1
        STATE["pre"] = None


bpy.app.handlers.depsgraph_update_pre.append(pre)
bpy.app.handlers.depsgraph_update_post.append(post)


def view():
    window = bpy.context.window_manager.windows[0]
    area = next(area for area in window.screen.areas if area.type == "VIEW_3D")
    region = next(region for region in area.regions if region.type == "WINDOW")
    return window, area, region


def owner():
    return bpy.context.active_object


def pixel(point):
    _, area, region = view()
    at = view3d_utils.location_3d_to_region_2d(region, area.spaces.active.region_3d, owner().matrix_world @ Vector(point))
    return region.x + int(round(at.x)), region.y + int(round(at.y))


def event(kind, value, at, **keys):
    view()[0].event_simulate(type=kind, value=value, x=int(at[0]), y=int(at[1]), **keys)


def frame_drawn():
    STATE["frames"].append(time.perf_counter())


def setup():
    """The object of the scene made active, the view before it, curves cut
    across it at even heights, the Loops tool."""
    target = max((one for one in bpy.data.objects if one.type == "MESH"), key=lambda one: len(one.data.polygons))
    for one in bpy.data.objects:
        one.select_set(False)
    bpy.context.view_layer.objects.active = target
    target.select_set(True)
    target.oc1_settings.density_type = "QUAD_POLYCOUNT"
    target.oc1_settings.quads = QUADS
    window, area, region = view()
    with bpy.context.temp_override(window=window, area=area, region=region):
        bpy.ops.view3d.view_axis(type="FRONT")
        bpy.ops.view3d.view_selected()
        bpy.ops.wm.tool_set_by_id(name=tool_state.LOOPS)
    area.spaces.active.region_3d.view_perspective = "PERSP"
    began = time.perf_counter()
    surface, step = mesh_surface.cut_surface(bpy.context, target), mesh_surface.step_of(target)
    box = [Vector(corner) for corner in target.bound_box]
    low, high = min(c.z for c in box), max(c.z for c in box)
    xs = [c.x for c in box]
    rings = []
    for k in range(LOOPS):
        z = low + (high - low) * (k + 0.5) / LOOPS
        found = [(points, closed) for points, closed in mesh_surface.cut_loops(surface, (0.0, 0.0, z), (0.0, 0.0, 1.0))
                 if closed and len(points) > 10]
        if found:
            points = max(found, key=lambda one: len(one[0]))[0]
            rings.append(trace.resampled([tuple(map(float, point)) for point in points], step, True))
    # One curve round the object through its middle, up the front and down
    # the back, crossing the rings: what pins hold.
    middle = 0.5 * (min(xs) + max(xs))
    found = [points for points, closed in mesh_surface.cut_loops(surface, (middle, 0.0, 0.0), (1.0, 0.0, 0.0))
             if len(points) > 10]
    for ring in rings:
        draw.kept(bpy.context, target, ring, True, (False, False), None, 0.5 * step)
    if found:
        points = [tuple(map(float, p)) for p in max(found, key=len)]
        draw.kept(bpy.context, target, trace.resampled(points, step, True), True, (False, False), None, 0.5 * step)
    RECORD["setup"] = time.perf_counter() - began
    RECORD["faces"] = len(target.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.polygons)
    RECORD["curves"] = len(layer_to_write(target.data).items)
    RECORD["controls"] = sum(len(loop.controls) for loop in layer_to_write(target.data).items)
    RECORD["points"] = sum(len(loop.points) for loop in layer_to_write(target.data).items)
    bpy.types.SpaceView3D.draw_handler_add(frame_drawn, (), "WINDOW", "POST_PIXEL")


def seen_place(tree, region, view_3d, point):
    """Whether the eye sees `point` of the surface: the first place the ray
    to it meets."""
    world = owner().matrix_world @ Vector(point)
    at = view3d_utils.location_3d_to_region_2d(region, view_3d, world)
    if at is None or not (0 <= at.x < region.width and 0 <= at.y < region.height):
        return False
    into = owner().matrix_world.inverted()
    origin = into @ view3d_utils.region_2d_to_origin_3d(region, view_3d, at)
    toward = (into.to_3x3() @ view3d_utils.region_2d_to_vector_3d(region, view_3d, at)).normalized()
    hit = tree.ray_cast(origin, toward)[0]
    return hit is not None and (hit - Vector(point)).length < 2.0 * mesh_surface.step_of(owner())


def seen_control():
    """A control point of a curve in the middle, seen, far from the borders."""
    project = layer_to_write(owner().data)
    _, _, region = view()
    tree = mesh_surface.surface_tree(bpy.context, owner())
    best = None
    for k, loop in enumerate(project.items):
        for n, control in enumerate(loop.controls):
            if not seen_place(tree, region, view()[1].spaces.active.region_3d, tuple(control.co)):
                continue
            at = pixel(tuple(control.co))
            gap = math.dist(at, (region.x + region.width / 2, region.y + region.height / 2))
            if best is None or gap < best[0]:
                best = (gap, k, n, at)
    return best[1:]


GESTURE = {}


def begin(name):
    GESTURE.update(name=name, began=time.perf_counter(), evaluating=STATE["evaluating"],
                   evaluations=STATE["evaluations"], frames=len(STATE["frames"]))
    profile = cProfile.Profile()
    GESTURE["profile"] = profile
    profile.enable()


def end():
    profile = GESTURE.pop("profile")
    profile.disable()
    spent = time.perf_counter() - GESTURE["began"]
    text = io.StringIO()
    stats = pstats.Stats(profile, stream=text)
    stats.sort_stats("cumulative").print_stats(r"openclare", 18)
    name = GESTURE["name"]
    RECORD["gestures"][name] = {
        "wall_ms": 1000.0 * spent,
        "evaluating_ms": 1000.0 * (STATE["evaluating"] - GESTURE["evaluating"]),
        "evaluations": STATE["evaluations"] - GESTURE["evaluations"],
        "frames": len(STATE["frames"]) - GESTURE["frames"],
        "events": GESTURE.get("events", 0),
        "profile": text.getvalue(),
    }
    row = RECORD["gestures"][name]
    print(f"DOM-PROFILE {name}: {row['wall_ms']:.0f} ms wall, {row['events']} events, {row['frames']} frames, "
          f"{row['evaluations']} evaluations taking {row['evaluating_ms']:.0f} ms")
    sys.stdout.flush()


def moves(start, end_at, count):
    for t in range(1, count + 1):
        event("MOUSEMOVE", "NOTHING", (start[0] + (end_at[0] - start[0]) * t / count,
                                       start[1] + (end_at[1] - start[1]) * t / count))
    GESTURE["events"] = GESTURE.get("events", 0) + count


def idle_frames():
    """Frames with nothing changed: the cost of drawing the curves."""
    window, area, region = view()
    with bpy.context.temp_override(window=window, area=area, region=region):
        began = time.perf_counter()
        bpy.ops.wm.redraw_timer(type="DRAW", iterations=10)
        RECORD["idle_frame_ms"] = 100.0 * (time.perf_counter() - began)
        profile = cProfile.Profile()
        profile.enable()
        bpy.ops.wm.redraw_timer(type="DRAW", iterations=5)
        profile.disable()
    text = io.StringIO()
    pstats.Stats(profile, stream=text).sort_stats("cumulative").print_stats(r"openclare", 12)
    RECORD["idle_profile"] = text.getvalue()
    print(f"DOM-PROFILE idle frame: {RECORD['idle_frame_ms']:.1f} ms")


def warm():
    event("ESC", "PRESS", pixel_middle())
    event("ESC", "RELEASE", pixel_middle())


def pixel_middle():
    _, _, region = view()
    return region.x + region.width // 2, region.y + region.height // 2


def hover():
    k, n, at = seen_control()
    STATE["target"] = (k, n, at)
    begin("hover (20 moves)")
    moves((at[0] - 60, at[1] - 40), at, 20)


def click():
    end()
    k, n, at = STATE["target"]
    begin("click selects a point")
    event("LEFTMOUSE", "PRESS", at)
    event("LEFTMOUSE", "RELEASE", at)
    GESTURE["events"] = 2


def select_all():
    end()
    assert selection.chosen(owner()), "the click selected nothing"
    begin("A selects all")
    event("A", "PRESS", STATE["target"][2])
    event("A", "RELEASE", STATE["target"][2])
    GESTURE["events"] = 2


def drag_point():
    end()
    k, n, at = STATE["target"]
    event("LEFTMOUSE", "PRESS", at)
    event("LEFTMOUSE", "RELEASE", at)
    begin("drag of a point (20 moves)")
    event("LEFTMOUSE", "PRESS", at)
    moves(at, (at[0] + 40, at[1] + 30), 20)
    event("LEFTMOUSE", "RELEASE", (at[0] + 40, at[1] + 30))
    STATE["target"] = (k, n, (at[0] + 40, at[1] + 30))


def grab():
    end()
    k, n, at = STATE["target"]
    begin("G of one point (20 moves)")
    event("MOUSEMOVE", "NOTHING", at)
    event("G", "PRESS", at)
    event("G", "RELEASE", at)
    moves(at, (at[0] - 40, at[1] - 30), 20)
    event("LEFTMOUSE", "PRESS", (at[0] - 40, at[1] - 30))
    event("LEFTMOUSE", "RELEASE", (at[0] - 40, at[1] - 30))
    STATE["target"] = (k, n, (at[0] - 40, at[1] - 30))


def pin():
    end()
    # The front curve and the ring nearest the middle cross: a lasso round
    # the crossing with P pins them.
    project = layer_to_write(owner().data)
    front = len(project.items) - 1
    k, n, at = STATE["target"]
    ring = k if k != front else 0
    from openclare.mesh_overlay import pins
    places = pins.soft_pins(owner())
    tree = mesh_surface.surface_tree(bpy.context, owner())
    _, area, region = view()
    shown = [p for p in places if seen_place(tree, region, area.spaces.active.region_3d, p)]
    place = min(shown, key=lambda p: math.dist(pixel(p), at)) if shown else project.items[ring].controls[0].co
    centre = pixel(tuple(place))
    STATE["pin"] = centre
    begin("P and a lasso pins a crossing")
    event("MOUSEMOVE", "NOTHING", centre)
    event("P", "PRESS", centre)
    event("P", "RELEASE", centre)
    ring_points = [(centre[0] + 25 * math.cos(2 * math.pi * t / 16), centre[1] + 25 * math.sin(2 * math.pi * t / 16))
                   for t in range(17)]
    event("MOUSEMOVE", "NOTHING", ring_points[0])
    event("LEFTMOUSE", "PRESS", ring_points[0])
    for p in ring_points[1:]:
        event("MOUSEMOVE", "NOTHING", p)
    event("LEFTMOUSE", "RELEASE", ring_points[-1])
    GESTURE["events"] = 21


def drag_pin():
    end()
    project = layer_to_write(owner().data)
    pinned = [(k, n) for k, loop in enumerate(project.items) for n, c in enumerate(loop.controls) if c.pin_kind]
    RECORD["pinned"] = len(pinned)
    if not pinned:
        print("DOM-PROFILE no pin made")
        STATE["skip_pin"] = True
        return
    k, n = pinned[0]
    at = pixel(tuple(project.items[k].controls[n].co))
    event("MOUSEMOVE", "NOTHING", at)
    event("ESC", "PRESS", at)
    event("ESC", "RELEASE", at)
    begin("drag of a pinned point (20 moves)")
    event("LEFTMOUSE", "PRESS", at)
    moves(at, (at[0] + 30, at[1] - 30), 20)
    event("LEFTMOUSE", "RELEASE", (at[0] + 30, at[1] - 30))


def finish():
    if "profile" in GESTURE:
        end()
    idle_frames()
    for name, row in RECORD["gestures"].items():
        print(f"\n===== {name}\n{row['profile']}")
    print("\n===== idle frames\n" + RECORD["idle_profile"])
    if OUT is not None:
        OUT.write_text(json.dumps(RECORD, indent=1))
    print("DOM-PROFILE", json.dumps({key: value for key, value in RECORD.items() if key not in ("gestures", "idle_profile")}))
    for name, row in RECORD["gestures"].items():
        print(f"DOM-PROFILE | {name} | {row['wall_ms']:.0f} | {row['evaluations']} | {row['evaluating_ms']:.0f} | {row['frames']} |")
    sys.stdout.flush()


def wait():
    pass


PAUSE = [wait] * 3
STEPS = [warm] + PAUSE + [hover] + PAUSE + [click] + PAUSE + [select_all] + PAUSE + [drag_point] + PAUSE \
    + [grab] + PAUSE + [pin] + PAUSE + [drag_pin] + PAUSE + [finish]


def run():
    try:
        STEPS.pop(0)()
    except BaseException:
        traceback.print_exc()
        sys.stdout.flush()
        os._exit(1)
    if not STEPS:
        sys.stdout.flush()
        os._exit(0)
    return 0.3


def start():
    try:
        setup()
    except BaseException:
        traceback.print_exc()
        sys.stdout.flush()
        os._exit(1)
    bpy.app.timers.register(run, first_interval=1.0)


bpy.app.timers.register(start, first_interval=1.0)
