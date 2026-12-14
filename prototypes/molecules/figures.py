"""Pictures for the report, redrawn from the meshes the runs wrote (no computation):
    python3 prototypes/molecules/figures.py RUNS_FOLDER OUT_FOLDER
Each entry: (output name, mesh file stem, good face sides, views, caption)."""

import json
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render  # noqa: E402


def read_obj(path):
    points, faces = [], []
    for line in open(path):
        if line.startswith("v "):
            points.append([float(x) for x in line.split()[1:4]])
        elif line.startswith("f "):
            faces.append([int(t) - 1 for t in line.split()[1:]])
    return np.array(points), faces


def panel(runs, stem, good, views, path, size=4.2):
    points, faces = read_obj(os.path.join(runs, stem + ".obj"))
    fig, axes = plt.subplots(1, len(views), figsize=(size * len(views), size), dpi=120)
    for ax, (azimuth, elevation) in zip(np.atleast_1d(axes), views):
        render.draw(ax, points, faces, good, azimuth, elevation, edge_width=0.35)
    fig.tight_layout(pad=0.2)
    fig.savefig(path, facecolor="white")
    plt.close(fig)


def main():
    runs, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    spec = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "figures.json")))
    for name, (folder, stem, good, views) in spec.items():
        source = os.path.join(runs, folder)
        if os.path.exists(os.path.join(source, stem + ".obj")):
            panel(source, stem, good, [tuple(v) for v in views], os.path.join(out, name + ".png"))
            print("wrote", name)
        else:
            print("missing", stem)


if __name__ == "__main__":
    main()
