"""Closed loops drawn on the top face of a cube, at 550 quads: how many of
the meshes keep them, and how many quads come out turned over.

    python3 bench/drawn_loops.py --openclare <engine> --solid <name> --loops <name> --out DIR

A solid is the cube of side 2 as `cube` (12 triangles), `grid` (48 x 48
squares a face, cut in two), `quarters` (the 12 triangles cut in four,
twice) or `open` (`quarters` without its bottom face). `--loops` names ten
drawings of one to three uneven loops each, `a0` to `a7` and `b0` to `b7`
(tens of the 80 drawings of seeds 1 and 2), or `rims`: 28 circles and
squares close to the rim, across it, or past a corner.

Writes loops.json into DIR, summed over those drawings: files; no_mesh; held
(nothing let go); tips (let go round acute tips only); other (something else
let go); turned_files and turned_quads, by `openclare measure`; told_turned
(quads the engine says are turned over); broken_files, with a hard edge of
the cube that is not whole; lost, loops with no edge of the mesh along them,
counted here apart from the engine; edges along the loops; and what was said
of each drawing.
"""

import argparse
import json
import math
import random
import re
import subprocess
import sys
from pathlib import Path

QUADS = 550
BOX = [(0, 3, 2), (0, 2, 1), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
       (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)]
CORNERS = [(-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1), (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)]


def grid(n):
    index, points, triangles = {}, [], []
    for axis in range(3):
        for sign in (-1, 1):
            def at(i, j):
                p = [0.0, 0.0, 0.0]
                p[axis], p[(axis + 1) % 3], p[(axis + 2) % 3] = sign, -1 + 2 * i / n, -1 + 2 * j / n
                key = tuple(round(c, 9) for c in p)
                if key not in index:
                    index[key] = len(points)
                    points.append(key)
                return index[key]

            for i in range(n):
                for j in range(n):
                    a, b, c, d = at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j + 1)
                    triangles += [(a, b, c), (a, c, d)] if sign > 0 else [(a, c, b), (a, d, c)]
    return points, triangles


def solid(name):
    if name == "grid":
        return grid(48)
    points, triangles = list(CORNERS), list(BOX)
    for _ in range(0 if name == "cube" else 2):
        middles, cut = {}, []
        for a, b, c in triangles:
            def middle(u, v):
                key = (min(u, v), max(u, v))
                if key not in middles:
                    middles[key] = len(points)
                    points.append(tuple((x + y) / 2 for x, y in zip(points[u], points[v])))
                return middles[key]

            x, y, z = middle(a, b), middle(b, c), middle(c, a)
            cut += [(a, x, z), (x, b, y), (z, y, c), (x, y, z)]
        triangles = cut
    if name == "open":
        triangles = [t for t in triangles if not all(points[v][2] == -1 for v in t)]
        used = sorted({v for t in triangles for v in t})
        where = {v: k for k, v in enumerate(used)}
        points, triangles = [points[v] for v in used], [tuple(where[v] for v in t) for t in triangles]
    return points, triangles


def uneven(r, flat, centre, turn, wobble):
    out = []
    for k in range(100):
        t = 2 * math.pi * k / 100
        w = 1 + wobble * math.sin(3 * t + 1) * math.cos(2 * t)
        x, y = r * w * math.cos(t), r * flat * w * math.sin(t)
        out.append((centre[0] + x * math.cos(turn) - y * math.sin(turn),
                    centre[1] + x * math.sin(turn) + y * math.cos(turn)))
    return out


def drawings(name):
    """Each drawing of the group, as its name and its loops."""
    if name == "rims":
        out = {}
        for r in (0.3, 0.5):
            for gap in (-0.2, -0.1, -0.05, 0.0, 0.05, 0.1, 0.15):
                c = 1 - gap - r
                out[f"c_r{r}_g{gap}"] = [uneven(r, 1, (c, c), 0, 0)]
                out[f"s_r{r}_g{gap}"] = [uneven(r, 1, (c, 0), 0, 0)]
        return out
    random.seed({"a": 1, "b": 2}[name[0]])
    out = {}
    for i in range(80):
        loops = []
        for _ in range(random.choice([1, 2, 3])):
            loops.append((random.uniform(0.1, 0.6), random.uniform(0.35, 1.0),
                          (random.uniform(-0.7, 0.7), random.uniform(-0.7, 0.7)),
                          random.uniform(0, math.pi), random.uniform(0, 0.2)))
        if i // 10 == int(name[1]):
            out[f"{name[0]}{i:03}"] = [uneven(*loop) for loop in loops]
    return out


def off(p, loop):
    """How far `p` is from the loop, the stretches past the face left out."""
    least = math.inf
    for k in range(len(loop)):
        a, b = loop[k - 1], loop[k]
        if max(map(abs, a + b)) > 1:
            continue
        u = (b[0] - a[0], b[1] - a[1])
        along = u[0] ** 2 + u[1] ** 2
        t = max(0, min(1, ((p[0] - a[0]) * u[0] + (p[1] - a[1]) * u[1]) / along)) if along else 0
        least = min(least, math.hypot(p[0] - a[0] - t * u[0], p[1] - a[1] - t * u[1]))
    return least


def read(path):
    points, faces = [], []
    for line in path.read_text().splitlines():
        words = line.split()
        if words and words[0] == "v":
            points.append(tuple(map(float, words[1:4])))
        elif words and words[0] == "f":
            faces.append([int(word.split("/")[0]) - 1 for word in words[1:]])
    return points, faces


def broken(points, faces, is_open):
    """Hard edges of the cube that the mesh does not run along whole; the
    rim of an open one left out."""
    count = 0
    sides = {(min(f[k - 1], f[k]), max(f[k - 1], f[k])) for f in faces for k in range(len(f))}
    for axis in range(3):
        o = [(axis + 1) % 3, (axis + 2) % 3]
        for ends in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
            if is_open and axis != 2 and ends[o.index(2)] == -1:
                continue
            on = {v for v, p in enumerate(points) if all(abs(p[k] - e) < 1e-6 for k, e in zip(o, ends))}
            length = sum(math.dist(points[a], points[b]) for a, b in sides if a in on and b in on)
            count += abs(length - 2) > 1e-6
    return count


def lost(points, faces, loops):
    sides = {(f[k - 1], f[k]) for f in faces for k in range(len(f))}
    count = 0
    for loop in loops:
        if sum(max(map(abs, p)) <= 1 for p in loop) < 10:
            continue
        on = {v for v, p in enumerate(points) if p[2] > 0.97 and off(p[:2], loop) < 0.02}
        count += not any(a in on and b in on for a, b in sides)
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--openclare", required=True, help="the engine's command line")
    parser.add_argument("--solid", required=True, choices=["cube", "grid", "quarters", "open"])
    parser.add_argument("--loops", required=True, help="a0 to a7, b0 to b7, or rims")
    parser.add_argument("--out", required=True)
    options = parser.parse_args()
    out = Path(options.out)
    out.mkdir(parents=True, exist_ok=True)
    source = out / "solid.obj"
    points, triangles = solid(options.solid)
    source.write_text("".join(f"v {x} {y} {z}\n" for x, y, z in points)
                      + "".join(f"f {a + 1} {b + 1} {c + 1}\n" for a, b, c in triangles))
    total = dict.fromkeys(("files", "no_mesh", "held", "tips", "other", "turned_files", "turned_quads", "told_turned",
                           "broken_files", "lost", "edges"), 0)
    each = {}
    for name, loops in drawings(options.loops).items():
        curves, mesh = out / f"{name}.txt", out / f"{name}.obj"
        curves.write_text("".join("".join(f"{x:.5f} {y:.5f} 1.00000\n" for x, y in loop) + "closed\n\n"
                                  for loop in loops))
        mesh.unlink(missing_ok=True)
        run = subprocess.run(
            [options.openclare, "remesh", str(source), str(mesh), "--quads", str(QUADS), "--adaptivity", "0",
             "--curves", str(curves), "--notes"], capture_output=True, text=True, check=False)
        (out / f"{name}.log").write_text(run.stdout + run.stderr)
        said = dict.fromkeys(total, 0)
        said["files"] = 1
        if run.returncode != 0 or not mesh.exists():
            said["no_mesh"] = 1
        else:
            causes = re.findall(r"^ +\d+ x (.*)$", run.stdout, re.M)
            tips = [cause for cause in causes if "acute angle" in cause]
            said["other" if len(causes) > len(tips) else "tips" if tips else "held"] = 1
            measured = subprocess.run([options.openclare, "measure", str(source), str(mesh), "--json"],
                                      capture_output=True, text=True, check=True)
            said["turned_quads"] = json.loads(measured.stdout)["inverted_faces"]
            said["turned_files"] = int(said["turned_quads"] > 0)
            told = re.search(r"^folds +(\d+) quad", run.stdout, re.M)
            said["told_turned"] = int(told.group(1)) if told else 0
            edges = re.search(r"^guides +(\d+) edges", run.stdout, re.M)
            said["edges"] = int(edges.group(1)) if edges else 0
            at, faces = read(mesh)
            said["broken_files"] = int(broken(at, faces, options.solid == "open") > 0)
            said["lost"] = lost(at, faces, loops)
        each[name] = said
        for key, value in said.items():
            total[key] += value
    (out / "loops.json").write_text(json.dumps({**total, "each": each}) + "\n")
    print(json.dumps(total))
    return 0


if __name__ == "__main__":
    sys.exit(main())
