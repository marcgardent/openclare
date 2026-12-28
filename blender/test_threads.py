"""The threads of the engine, as the preference of the add-on sets them
(ALG-166): 0, all those of the machine, or a number of them it has; said to
the engine as soon as it is changed and when the add-on is enabled. With a
limit, the threads of the engine's pool are as many.

Run with (no screen needed):
blender -b --factory-startup --python-exit-code 1 --python blender/test_threads.py"""

import os
import pathlib
import sys

import addon_utils
import bmesh
import numpy

import bpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))


def pool_threads():
    """The threads of the engine's pool there are, by their names; None where
    they cannot be listed."""
    tasks = pathlib.Path("/proc/self/task")
    if not tasks.is_dir():
        return None
    names = []
    for task in tasks.iterdir():
        try:
            names.append((task / "comm").read_text())
        except OSError:
            pass
    return sum(name.startswith("openclare-") for name in names)


def remesh(engine):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=4, radius=1.0)
    bm.verts.index_update()
    points = numpy.array([v.co[:] for v in bm.verts], dtype=numpy.float32)
    triangles = numpy.array([[v.index for v in f.verts] for f in bm.faces], dtype=numpy.uint32)
    bm.free()
    corners = triangles.ravel().copy()
    made = engine.remesh(points.ctypes.data, len(points), triangles.ctypes.data, len(triangles),
                         corners.ctypes.data, len(corners), "organic", {"quads": "300"})
    return made.positions.tobytes(), made.corners.tobytes()


def check(said, held):
    assert held, said
    print("ok:", said)


addon_utils.enable("openclare", default_set=True, handle_error=None)
engine = sys.modules["openclare"].engine
preferences = bpy.context.preferences.addons["openclare"].preferences
cores = os.cpu_count()

check("automatic by default", preferences.threads == 0 and engine._threads == 0)
automatic = remesh(engine)
check("no pool of its own in automatic", pool_threads() in (0, None))

preferences.threads = cores + 100
check("no more threads than the machine has", preferences.threads == cores)
preferences.threads = -3
check("no fewer than automatic", preferences.threads == 0)

for limit in (1, 2):
    preferences.threads = limit
    check(f"{limit} said to the engine", engine._threads == limit)
    check(f"the same mesh on {limit}", remesh(engine) == automatic)
    check(f"a pool of {limit}", pool_threads() in (min(limit, cores), None))

# What was saved is said again when the add-on is enabled.
addon_utils.disable("openclare", default_set=False)
engine.set_threads(0)
addon_utils.enable("openclare", default_set=False, handle_error=None)
engine = sys.modules["openclare"].engine
check("said again once enabled", engine._threads == 2)
check("the same mesh still", remesh(engine) == automatic)
