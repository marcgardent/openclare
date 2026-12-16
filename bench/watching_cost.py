"""What showing a run in the viewport costs the engine: Remesh to Quads (the
run that closes the loops, no draft) on one model, watched as the add-on
watches it and not watched, alternated, so that a change of load falls on
both; the median time of each, and whether the two give the same mesh.

    blender -b --factory-startup --python-exit-code 1 --python bench/watching_cost.py -- \
        --model assets/ogre.obj --quads 3000 --rounds 3 --out <folder>

Needs the add-on's library (make addon). Writes <folder>/watching_cost.json.
"""

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "blender"))
import openclare  # noqa: E402
from openclare.remesh import job, watching  # noqa: E402


def arguments():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    parser.add_argument("--quads", type=int, default=3000)
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--out", required=True)
    return parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])


def run(given, watched):
    """The seconds a run takes, what it made, and how many grids it showed."""
    view = watching.View("model") if watched else None
    going = job.Run(given, view=view)
    began = time.monotonic()
    going.thread.start()
    going.thread.join()
    seconds = time.monotonic() - began
    if going.error is not None:
        raise going.error
    shown = {"best": 0, "trying": 0}
    while view is not None and not view.inbox.empty():
        path = view.inbox.get().path
        for kind, layer in (("best", "quantization/best-grid"), ("trying", "quantization/trying")):
            shown[kind] += path.startswith(layer)
    return seconds, going.made, shown


def main():
    args = arguments()
    openclare.register()
    bpy.ops.wm.obj_import(filepath=args.model)
    model = bpy.context.selected_objects[0]
    source = model.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    given = openclare.remesh.request.engine_input(source, "organic", {"quads": args.quads}, copy=True)
    times = {"watched": [], "unwatched": []}
    made, shown = {}, None
    for _ in range(args.rounds):
        for watched in (False, True):
            seconds, result, seen = run(given, watched)
            name = "watched" if watched else "unwatched"
            times[name].append(seconds)
            made[name] = result
            if watched:
                shown = seen
            print(f"{name}: {seconds:.2f} s", flush=True)
    same = (made["watched"].positions.tobytes() == made["unwatched"].positions.tobytes()
            and made["watched"].corners.tobytes() == made["unwatched"].corners.tobytes())
    summary = {
        "model": Path(args.model).name,
        "quads": args.quads,
        "rounds": args.rounds,
        "seconds": times,
        "median_unwatched": statistics.median(times["unwatched"]),
        "median_watched": statistics.median(times["watched"]),
        "grids_shown_per_run": shown,
        "same_mesh": same,
    }
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "watching_cost.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
    assert same, "a run watched makes another mesh"


main()
