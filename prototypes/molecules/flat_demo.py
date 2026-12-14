"""The physics on a flat, periodic sheet, with the energies of molecules.py and every molecule
oriented the same way: round atoms (k = 0) pack in triangles, molecules with four arms in squares,
with six arms in triangles again but lined up.

    python3 prototypes/molecules/flat_demo.py OUT.png
"""

import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from scipy.spatial import cKDTree  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from molecules import HEXAGONAL, SQUARE, nearest_node  # noqa: E402

SIZE = 14.0


def simulate(arms, iterations=1000, seed=3):
    rng = np.random.default_rng(seed)
    cell = 1.0 if arms == 4 else np.sqrt(3) / 2
    count = int(SIZE * SIZE / cell)
    # blue-noise start, as the geodesic farthest-point seeding gives on a surface
    candidates = rng.uniform(0, SIZE, (30 * count, 2))
    chosen, nearest = [0], np.full(len(candidates), np.inf)
    for _ in range(count - 1):
        d = candidates - candidates[chosen[-1]]
        d -= SIZE * np.round(d / SIZE)
        nearest = np.minimum(nearest, (d ** 2).sum(1))
        chosen.append(int(nearest.argmax()))
    p = candidates[chosen].copy()
    basis = SQUARE if arms == 4 else HEXAGONAL
    cutoff = 1.6 if arms else 1.3
    weight = 2.0 if arms else 1.0
    for it in range(iterations):
        pairs = cKDTree(p, boxsize=SIZE).query_pairs(cutoff, output_type="ndarray")
        force = np.zeros_like(p)
        for i, j in ((pairs[:, 0], pairs[:, 1]), (pairs[:, 1], pairs[:, 0])):
            d = p[j] - p[i]
            d -= SIZE * np.round(d / SIZE)
            r = np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-9)
            g = (weight * -2 * (1 - r / cutoff) / cutoff * 0.5 / r)[:, None] * d
            if arms:
                u = np.clip((r - 1.2) / 0.4, 0, 1)
                w = 1 - u * u * (3 - 2 * u)
                g += w[:, None] * (d - nearest_node(d, basis))
            np.add.at(force, j, -g)
            np.add.at(force, i, g)
        move = 0.2 * force
        size = np.linalg.norm(move, axis=1, keepdims=True)
        move *= np.minimum(1, 0.1 / np.maximum(size, 1e-12))
        agitation = 0.15 * max(0.0, 1 - it / (0.6 * iterations))
        p = (p + move + rng.normal(size=p.shape) * agitation) % SIZE
    return p


def draw(ax, p, arms, title):
    bond = 1.2 if arms == 4 else 1.25
    for a, b in cKDTree(p, boxsize=SIZE).query_pairs(bond, output_type="ndarray"):
        d = p[b] - p[a]
        if np.abs(d).max() < 2:
            ax.plot([p[a, 0], p[b, 0]], [p[a, 1], p[b, 1]], color="#4A5565", lw=0.8, zorder=1)
    ax.scatter(p[:, 0], p[:, 1], s=14, color="#0A8F8A", zorder=2)
    ax.set_xlim(1, SIZE - 1)
    ax.set_ylim(1, SIZE - 1)
    ax.set_aspect("equal")
    ax.set_title(title, fontsize=11)
    ax.axis("off")


def main():
    out = sys.argv[1]
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.6), dpi=130)
    for ax, (arms, title) in zip(axes, [(0, "round atoms (k = 0)"), (4, "four arms (k = 4)"),
                                        (6, "six arms (k = 6)")]):
        draw(ax, simulate(arms), arms, title)
    fig.tight_layout()
    fig.savefig(out, facecolor="white")


if __name__ == "__main__":
    main()
