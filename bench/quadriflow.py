"""Runs QuadriFlow, the remesher built into Blender, on an OBJ, once per seed.

    blender -b --python bench/quadriflow.py -- <in.obj> <out prefix> <faces> <sharp 0|1> <boundary 0|1> <seed>...

Writes <out prefix>_<seed>.obj and prints one "QUADRIFLOW <seed> <status> <seconds>" line per run.

QuadriFlow runs at the source's scale. When it refuses a model there (the male
body of #117), it runs once more with the model scaled by RETRY_SCALE, and the
output is brought back to the source's scale. "QUADRIFLOW_RETRY <seed>" says so.
The time counts the refused attempt too. Models that pass at their own scale
are unchanged.
"""

import os
import sys
import time

import bpy
from mathutils import Matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from blender_io import activate, read_obj, write_obj  # noqa: E402

RETRY_SCALE = 100.0

arguments = sys.argv[sys.argv.index("--") + 1:]
source_path, prefix, faces, sharp, boundary = arguments[0], arguments[1], int(arguments[2]), arguments[3], arguments[4]
seeds = [int(s) for s in arguments[5:]]


def remesh(obj, seed, scale):
    """QuadriFlow on obj at `scale`, the result back at the source's scale.
    Returns the status."""
    obj.data.transform(Matrix.Scale(scale, 4))
    activate(obj)
    try:
        result = bpy.ops.object.quadriflow_remesh(
            # On by default; it would mirror the mesh and distort the comparison.
            use_mesh_symmetry=False,
            use_preserve_sharp=sharp == "1",
            use_preserve_boundary=boundary == "1",
            preserve_attributes=False,
            smooth_normals=False,
            mode="FACES",
            target_faces=faces,
            seed=seed,
        )
        status = "ok" if "FINISHED" in result else "cancelled"
    except RuntimeError as error:
        status = "error:" + str(error).strip().replace("\n", " ")[:120].replace(" ", "_")
    obj.data.transform(Matrix.Scale(1.0 / scale, 4))
    return status


bpy.ops.wm.read_factory_settings(use_empty=True)
for seed in seeds:
    obj = read_obj(source_path, f"source_{seed}")
    start = time.perf_counter()
    status = remesh(obj, seed, 1.0)
    retried = status != "ok"
    if retried:
        status = remesh(obj, seed, RETRY_SCALE)
    seconds = time.perf_counter() - start
    if status == "ok":
        write_obj(f"{prefix}_{seed}.obj", obj.data)
    if retried:
        print(f"QUADRIFLOW_RETRY {seed}", flush=True)
    print(f"QUADRIFLOW {seed} {status} {seconds:.3f}", flush=True)
    bpy.data.objects.remove(obj)
