"""Headless pictures of a crystal read back as a mesh: orthographic, back faces culled, painter's
order. Good faces are light, the others coloured by their number of sides."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.collections import PolyCollection  # noqa: E402

# the site's palette: regular faces pale, what breaks the lattice in vermillion, holes in slate
GOOD = "#cfe3e2"
COLOURS = {3: "#f0a07a", 4: "#f0a07a", 5: "#d4572a", 6: "#b2441c", 7: "#8a3416"}
HOLE = "#4a5565"


def view_basis(azimuth, elevation):
    a, e = np.radians(azimuth), np.radians(elevation)
    forward = np.array([np.cos(e) * np.sin(a), -np.cos(e) * np.cos(a), np.sin(e)])  # towards the eye
    right = np.array([np.cos(a), np.sin(a), 0.0])
    up = np.cross(forward, right)
    return right, up, forward


def draw(ax, points, faces, good_sides, azimuth=30, elevation=15, edge_width=0.3, normals=None):
    right, up, forward = view_basis(azimuth, elevation)
    polys, depth, colours = [], [], []
    light = forward * 0.6 + up * 0.5 + right * 0.3
    light /= np.linalg.norm(light)
    for f in faces:
        if len(f) > 12:
            continue
        p = points[f]
        c = p.mean(0)
        n = np.zeros(3)
        for k in range(len(f)):
            n += np.cross(p[k] - c, p[(k + 1) % len(f)] - c)
        norm = np.linalg.norm(n)
        if norm == 0:
            continue
        n /= norm
        if normals is not None and np.dot(n, normals[f].mean(0)) < 0:
            n = -n
        if np.dot(n, forward) <= 0.02:
            continue
        shade = 0.55 + 0.45 * max(0.0, float(np.dot(n, light)))
        base = np.array(matplotlib.colors.to_rgb(COLOURS.get(len(f), HOLE)))
        if len(f) == good_sides:
            base = np.array(matplotlib.colors.to_rgb(GOOD))
        colours.append(np.clip(base * shade, 0, 1))
        polys.append(np.stack([p @ right, p @ up], 1))
        depth.append(c @ forward)
    order = np.argsort(depth)
    collection = PolyCollection([polys[k] for k in order], facecolors=[colours[k] for k in order],
                                edgecolors="#101828", linewidths=edge_width)
    ax.add_collection(collection)
    allp = np.concatenate(polys) if polys else np.zeros((1, 2))
    lo, hi = allp.min(0), allp.max(0)
    pad = 0.03 * (hi - lo).max()
    ax.set_xlim(lo[0] - pad, hi[0] + pad)
    ax.set_ylim(lo[1] - pad, hi[1] + pad)
    ax.set_aspect("equal")
    ax.axis("off")


def picture(path, points, faces, good_sides, views=((30, 15), (210, 15)), title=None, normals=None,
            size=5.0):
    fig, axes = plt.subplots(1, len(views), figsize=(size * len(views), size), dpi=110)
    axes = np.atleast_1d(axes)
    for ax, (azimuth, elevation) in zip(axes, views):
        draw(ax, points, faces, good_sides, azimuth, elevation, normals=normals)
    if title:
        fig.suptitle(title, fontsize=11)
    fig.tight_layout()
    fig.savefig(path, facecolor="white")
    plt.close(fig)
