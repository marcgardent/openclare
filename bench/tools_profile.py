"""How long the loop tools of the add-on take, without a window: what the
first stroke on a mesh reads of it, Draw Loop let go, each frame with the
loops shown, the frame after a tool wrote a loop, the hover of Edit Loop,
a drag of Edit Loop and of Slide Loop, and the rows of quads along the loops
(the timer after each change of a loop). The view is a stand-in, the eye
before the object; gpu is replaced by no-ops, so that the drawing functions
run their Python and draw nothing.

    python3 bench/tools_profile.py <mesh.obj | ico:N> [--loops 12] [--against REF] [--out DIR]

Rings cut across the mesh at even heights are drawn as the loops. With
--against, the add-on of REF (a commit, a branch) is profiled too, with the
engine library of this checkout (make addon), and the two are printed side
by side, with whether the rows of quads along the loops are the same. The
library is that of blender/openclare/lib: make addon first.

Run inside Blender, the same file does the profile of one add-on:
    blender -b --factory-startup --python bench/tools_profile.py -- <mesh> <loops> <addon dir> <out.json>
"""

import json
import os
import pathlib
import sys
import time
import types

ROOT = pathlib.Path(__file__).resolve().parents[1]


def outside_blender():
    import argparse
    import shutil
    import subprocess
    import tempfile

    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("mesh")
    parser.add_argument("--loops", type=int, default=12)
    parser.add_argument("--against")
    parser.add_argument("--out", type=pathlib.Path)
    asked = parser.parse_args()
    out = asked.out or pathlib.Path(tempfile.mkdtemp(prefix="tools-profile-"))
    out.mkdir(parents=True, exist_ok=True)
    library = ROOT / "blender" / "openclare" / "lib"
    if not any(library.glob("*openclare_capi*")):
        sys.exit("no engine library in blender/openclare/lib: make addon first")
    runs = []
    if asked.against:
        other = out / "against"
        shutil.rmtree(other, ignore_errors=True)
        other.mkdir()
        archive = subprocess.run(["git", "archive", asked.against, "blender"], cwd=ROOT, check=True, capture_output=True)
        subprocess.run(["tar", "-x", "-C", str(other)], input=archive.stdout, check=True)
        shutil.copytree(library, other / "blender" / "openclare" / "lib", dirs_exist_ok=True)
        runs.append((asked.against, other / "blender"))
    runs.append(("this checkout", ROOT / "blender"))
    found = []
    for name, addon in runs:
        record = out / f"profile-{len(found)}.json"
        subprocess.run(
            ["blender", "-b", "--factory-startup", "--python-exit-code", "1", "--python", __file__, "--",
             asked.mesh, str(asked.loops), str(addon), str(record)],
            check=True, stdout=subprocess.DEVNULL,
        )
        found.append((name, json.loads(record.read_text())))
    names = list(found[-1][1]["times"])
    print(f"{asked.mesh}: {found[-1][1]['faces']} faces, {found[-1][1]['loops']} loops; milliseconds")
    print(f"{'':58}" + "".join(f"{name[:16]:>18}" for name, _ in found))
    for key in names:
        print(f"{key:58}" + "".join(f"{record['times'].get(key, float('nan')):18.2f}" for _, record in found))
    if len(found) == 2:
        same = found[0][1]["rows"] == found[1][1]["rows"]
        print(f"rows of quads along the loops the same: {same}")
    (out / "profile.json").write_text(json.dumps({name: record for name, record in found}, indent=1))


def inside_blender(mesh, loop_count, addon, record_path):
    import importlib

    import bpy
    import numpy
    from bpy_extras import view3d_utils
    from mathutils import Matrix, Vector

    class Nothing:
        """What gpu draws with: takes everything, draws nothing."""

        def __getattr__(self, name):
            return self

        def __call__(self, *arguments, **named):
            return self

    nothing = Nothing()
    gpu = types.ModuleType("gpu")
    gpu.state = gpu.shader = gpu.matrix = nothing
    batch = types.ModuleType("gpu_extras.batch")
    batch.batch_for_shader = lambda *arguments, **named: nothing
    extras = types.ModuleType("gpu_extras")
    extras.batch = batch
    sys.modules.update({"gpu": gpu, "gpu_extras": extras, "gpu_extras.batch": batch})

    sys.path.insert(0, str(addon))
    openclare = importlib.import_module("openclare")
    for module in ("loops", "draw", "edit"):
        importlib.import_module("openclare.mesh_overlay." + module)
    from openclare.base import engine, mesh_surface, pixels, trace
    from openclare.mesh_overlay import picking
    from openclare.mesh_overlay import draw, edit, edit_session, loops, overlay, tool_state
    from openclare.remesh import loop_rows

    openclare.register()
    times = {}

    def timed(name, call, repeat=1):
        began = time.perf_counter()
        for _ in range(repeat):
            out = call()
        times[name] = 1000.0 * (time.perf_counter() - began) / repeat
        return out

    if mesh.startswith("ico:"):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=int(mesh[4:]))
    else:
        bpy.ops.wm.obj_import(filepath=mesh)
    owner = bpy.context.selected_objects[0]
    bpy.context.view_layer.objects.active = owner
    owner.select_set(True)

    # The eye before the object, looking at its middle, in perspective.
    corners = [owner.matrix_world @ Vector(corner) for corner in owner.bound_box]
    middle = sum(corners, Vector()) / 8.0
    size = max((a - b).length for a in corners for b in corners)
    eye = middle + Vector((0.0, -1.6 * size, 0.2 * size))
    forward = (middle - eye).normalized()
    right = forward.cross(Vector((0.0, 0.0, 1.0))).normalized()
    rotation = Matrix((right, right.cross(forward), -forward)).transposed().to_4x4()
    view_matrix = (Matrix.Translation(eye) @ rotation).inverted()
    width, height = 1920, 1080
    near, far, focal = 0.01 * size, 10.0 * size, 1.0 / 0.4663   # 50 degrees
    projection = Matrix(((focal * height / width, 0, 0, 0), (0, focal, 0, 0),
                         (0, 0, (far + near) / (near - far), 2 * far * near / (near - far)), (0, 0, -1, 0)))

    class View:
        is_perspective, view_perspective = True, "PERSP"
        view_distance = (eye - middle).length

        def __init__(self):
            self.view_matrix, self.perspective_matrix = view_matrix, projection @ view_matrix
            self.view_rotation = rotation.to_quaternion()

    class Region:
        x = y = 0

        def __init__(self):
            self.width, self.height, self.data = width, height, View()

        def tag_redraw(self):
            pass

    class Context:
        """bpy.context, with a region of a 3D view."""

        def __init__(self):
            self.region = Region()
            self.region_data = self.region.data

        def __getattr__(self, name):
            return getattr(bpy.context, name)

    context = Context()
    # The drawing functions read bpy.context: theirs is the stand-in.
    stand_in = types.SimpleNamespace(**{name: getattr(bpy, name) for name in ("types", "props", "ops", "data", "utils", "app")})
    stand_in.context = context
    edit.bpy = edit_session.bpy = loops.bpy = overlay.bpy = loop_rows.bpy = stand_in
    loops.owner_shown = lambda _context: owner
    tool = list(edit.IDS)[0]
    tool_state.active_tool = lambda _context: types.SimpleNamespace(idname=tool)

    def project(point):
        return view3d_utils.location_3d_to_region_2d(context.region, context.region_data, owner.matrix_world @ Vector(point))

    tree = timed("first stroke: BVH tree", lambda: mesh_surface.surface_tree(context, owner))
    timed("first stroke: shape key, warm (each use)", lambda: mesh_surface.surface_tree(context, owner), 20)
    timed("Ring Loop: positions and triangles", lambda: mesh_surface.cut_surface(context, owner))
    timed("Ring Loop: spheres of the cuts", lambda: mesh_surface.cut_surface(context, owner).spheres())
    engine.library()
    timed("first stroke: engine surface", lambda: mesh_surface.paper_of(context, owner))
    timed("Edge snap: hard edges", lambda: mesh_surface.hard_edges(context, owner))

    box = [Vector(corner) for corner in owner.bound_box]
    low, high = min(c.z for c in box), max(c.z for c in box)
    surface, step = mesh_surface.cut_surface(context, owner), mesh_surface.step_of(owner)
    strokes = []
    for k in range(loop_count):
        z = low + (high - low) * (k + 0.5) / loop_count
        found = [(points, closed) for points, closed in mesh_surface.cut_loops(surface, (0.0, 0.0, z), (0.0, 0.0, 1.0))
                 if closed and len(points) > 10]
        if found:
            points = max(found, key=lambda one: len(one[0]))[0]
            strokes.append(trace.resampled([tuple(map(float, point)) for point in points], step, True))
    spent = []
    for ring in strokes:
        began = time.perf_counter()
        draw.kept(context, owner, ring, True, (False, False), None, 0.5 * step)
        spent.append(time.perf_counter() - began)
    times["Draw Loop let go (mean)"] = 1000.0 * sum(spent) / len(spent)
    times["Draw Loop let go (most)"] = 1000.0 * max(spent)
    items = loops.layer_to_write(owner.data).items
    middle_loop = len(items) // 2
    loops.layer_to_write(owner.data).active = middle_loop

    screen = [at for at in (project(point) for point in strokes[middle_loop]) if at is not None]
    start = pixels.hit(context, owner, tree, screen[0])
    pixel = pixels.pixel_at(context, owner, start)
    stroke = trace.Trace(start, 5 * pixel, 15 * pixel, back=30 * pixel)

    def drawn():
        for at in screen[1:]:
            point = pixels.hit(context, owner, tree, at)
            if point is not None:
                stroke.move(point)

    timed("Draw Loop: a stroke (each move of the mouse)", drawn)
    times["Draw Loop: a stroke (each move of the mouse)"] /= max(1, len(screen) - 1)

    timed("each frame: the loops", overlay.draw_loops, 10)
    timed("each frame: the control points", edit.draw_controls, 10)
    loop_rows.quads_along(context, owner)

    def moved_one():
        one = items[0]
        loops.set_points(one, loops.points_of(one) * 1.001, one.closed)
        bpy.context.evaluated_depsgraph_get()

    def frame_after():
        one = items[middle_loop]
        loops.set_curve(one, loops.curve_of(one), loops.points_of(one), one.closed)
        bpy.context.evaluated_depsgraph_get()
        edit.draw_controls()
        overlay.draw_loops()

    timed("the frame after a tool wrote a loop", frame_after, 3)
    moved_one()
    rows = timed("rows of quads after one loop moved", lambda: loop_rows.quads_along(context, owner))
    flat = []
    for row in rows:
        for one in ([row] + row["mirrors"]) if row else []:
            flat += [numpy.asarray(one[name], float).ravel() for name in ("stations", "left", "right", "red_left", "red_right")]
    rows = numpy.concatenate(flat).tolist() if flat else []

    off = (0.9 * width, 0.9 * height)
    timed("Edit Loop: hover, nothing near (each move)", lambda: picking.pick(context, owner, off, edit.TAKES["EDIT"]), 5)

    loop = items[middle_loop]
    control = next((n for n, c in enumerate(loop.controls) if pixels.seen(context, owner, tree, c.co)), 0)

    def dragged(action, count=30):
        session = edit_session.Session(context, owner, middle_loop)
        begin = project(tuple(loop.controls[control].co))
        toward = (Vector((width / 2.0, height / 2.0)) - begin).normalized()
        drag = edit.Drag(session, "POINT", control, tuple(loop.controls[control].co), action)
        moves = []
        for k in range(count):
            began = time.perf_counter()
            place = pixels.hit(context, owner, tree, (begin.x + 2.0 * k * toward.x, begin.y + 2.0 * k * toward.y))
            if place is not None:
                drag.to(place)
            moves.append(time.perf_counter() - began)
        session.put_back()
        return moves

    for action, word in (("EDIT", "Edit Loop"), ("SLIDE", "Slide Loop")):
        moves = dragged(action)
        times[f"{word}: a drag (each move, mean)"] = 1000.0 * sum(moves) / len(moves)
        times[f"{word}: a drag (each move, most)"] = 1000.0 * max(moves)

    record = {"faces": len(owner.data.polygons), "loops": len(items), "times": times, "rows": rows}
    pathlib.Path(record_path).write_text(json.dumps(record))


if "--" in sys.argv and "bpy" in sys.modules:
    mesh, loop_count, addon, record_path = sys.argv[sys.argv.index("--") + 1:][:4]
    inside_blender(mesh, int(loop_count), pathlib.Path(addon), record_path)
elif __name__ == "__main__":
    outside_blender()
