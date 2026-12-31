"""What smoothing the normal map gains, and costs (docs/NORMAL_MAP.md).

    blender -b --factory-startup --python-exit-code 1 --python bench/smoothing.py --
        --out <dir> [--cases ogre,part] [--size 1024] [--samples 1,2,3,4]

Blender script; `make addon` first, for the engine. For each case of
`normal_map.py`, a reference holds in each texel the mean of 8 x 8 readings,
made of 64 bakes read once each, the UV map moved by a part of a texel for
each: it owes nothing to the smoothing measured. The map is then baked with
each number of readings a side, and the angle to the reference measured in the
covered texels, as is the time, the median of TIMES bakes.

Writes <dir>/smoothing.json, and for each case and number of readings the
pictures <case>-<n>.png (the map) and <case>-<n>-error.png (black for no
angle to the reference, white for WHITE degrees or more).
"""

import argparse
import copy
import json
import statistics
import sys
import time
from pathlib import Path

import bpy
import numpy

sys.path.insert(0, str(Path(__file__).resolve().parent))

import normal_map as beside  # noqa: E402

# Readings a side of the reference.
FINE = 8
TIMES = 3
WHITE = 20.0


def bake(source, target, size, reach, samples=1):
    colours, _ = beside.engine.bake_normal(
        target.positions, target.normals, target.triangles, target.uvs, target.corner_normals, source.positions,
        source.triangles, source.corner_normals, size, size, reach, padding=0, corner_tangents=target.tangents,
        samples=samples)
    return colours


def reference(source, target, size, reach):
    """The mean direction of FINE x FINE readings of each texel, those that
    are on a face."""
    total = numpy.zeros((size, size, 3))
    moved = copy.copy(target)
    for row in range(FINE):
        for column in range(FINE):
            shift = numpy.array(((column + 0.5) / FINE - 0.5, (row + 0.5) / FINE - 0.5)) / size
            moved.uvs = (target.uvs.astype(numpy.float64) - shift).astype(numpy.float32)
            colours = bake(source, moved, size, reach)
            covered = ~numpy.isnan(colours[..., 0])
            total[covered] += beside.directions(colours[covered])
    length = numpy.linalg.norm(total, axis=-1, keepdims=True)
    return total / numpy.where(length > 0.0, length, 1.0)


def run(name, size, out, numbers):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    source_object, target_object = beside.CASES[name]()
    source, target = beside.Surface(source_object), beside.Surface(target_object)
    ends = target.positions[target.triangles]
    edge = float(numpy.linalg.norm(ends - ends[:, (1, 2, 0)], axis=2).mean())
    reach = min(beside.REACH * edge, 0.05 * float(numpy.linalg.norm(numpy.ptp(target.positions, axis=0))))
    true = reference(source, target, size, reach)
    entry = {"source triangles": len(source.triangles), "target triangles": len(target.triangles), "size": size,
             "readings": {}}
    for samples in numbers:
        seconds = []
        for _ in range(TIMES):
            clock = time.perf_counter()
            colours = bake(source, target, size, reach, samples)
            seconds.append(time.perf_counter() - clock)
        covered = ~numpy.isnan(colours[..., 0])
        angles = numpy.zeros((size, size))
        angles[covered] = beside.between(beside.directions(colours[covered]), true[covered])
        entry["readings"][samples * samples] = {
            "seconds": round(statistics.median(seconds), 3), **beside.spread(angles[covered])}
        beside.write_png(out / f"{name}-{samples * samples}.png",
                         numpy.where(covered[..., None], colours, (0.5, 0.5, 1.0)))
        beside.write_png(out / f"{name}-{samples * samples}-error.png",
                         numpy.repeat((angles / WHITE)[..., None], 3, axis=2))
    return entry


def main():
    parser = argparse.ArgumentParser(prog="smoothing.py")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--cases", default="ogre,ogre_hp,part,panel")
    parser.add_argument("--size", type=int, default=1024)
    parser.add_argument("--samples", default="1,2,3,4")
    options = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    options.out.mkdir(parents=True, exist_ok=True)
    results = {}
    for name in options.cases.split(","):
        results[name] = run(name, options.size, options.out, [int(n) for n in options.samples.split(",")])
        print(f"{name}: {json.dumps(results[name], indent=1)}", flush=True)
    (options.out / "smoothing.json").write_text(json.dumps(results, indent=1) + "\n")


if __name__ == "__main__":
    main()
