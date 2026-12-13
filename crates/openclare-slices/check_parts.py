"""Compares the vote of openclare-slices with the axis of the ogre's limbs, measured on the mesh.

    python3 check_parts.py <ogre.obj> <votes.txt>

Each part is a box read off a render of the ogre (Z up, facing -Y). Its axis
is not assumed: it is the line through the centres of the part's cuts along
the part's main extent (a straight tube cut on the slant still has its centre
on its axis). The angle between each triangle's vote and that axis is then
summed up per part.
"""

import sys

import numpy as np

mesh, votes = sys.argv[1], sys.argv[2]
positions, triangles = [], []
for line in open(mesh):
    if line.startswith("v "):
        positions.append([float(x) for x in line.split()[1:4]])
    elif line.startswith("f "):
        triangles.append([int(p.split("/")[0]) - 1 for p in line.split()[1:4]])
centres = np.array(positions)[np.array(triangles)].mean(axis=1)
directions = np.array([[float(x) for x in l.split()[:3]] if l.strip() != "-" else [np.nan] * 3 for l in open(votes)])
x, y, z = centres.T

# name: (triangles in the box, the coordinate the part extends along)
parts = {
    "left leg": ((x > 0.3) & (x < 1.3) & (z > 0.6) & (z < 1.8), 2),
    "right leg": ((x < -0.3) & (x > -1.3) & (z > 0.6) & (z < 1.8), 2),
    "left forearm": ((x > 1.9) & (z > 1.6) & (z < 3.4), 2),
    "right forearm": ((x < -1.9) & (z > 1.6) & (z < 3.4), 2),
    "belly": ((np.abs(x) < 1.0) & (z > 2.6) & (z < 3.8), 2),
    "left foot": ((x > 0) & (z < 0.35) & (y < 0.2), 1),
    "right foot": ((x < 0) & (z < 0.35) & (y < 0.2), 1),
}
print(f"{'part':14s} {'triangles':>9s}  {'axis':>20s}  {'median angle':>12s}  {'within 25°':>10s}")
for name, (inside, along) in parts.items():
    c = centres[inside]
    bins = np.linspace(c[:, along].min(), c[:, along].max(), 9)
    middles = np.array([c[(c[:, along] >= a) & (c[:, along] < b)].mean(axis=0) for a, b in zip(bins[:-1], bins[1:])])
    middles = middles[~np.isnan(middles).any(axis=1)]
    # The line through the centres: their main direction.
    axis = np.linalg.svd(middles - middles.mean(axis=0))[2][0]
    angle = np.degrees(np.arccos(np.clip(np.abs(directions[inside] @ axis), 0, 1)))
    angle = angle[~np.isnan(angle)]
    shown = "(" + ", ".join(f"{a:+.2f}" for a in axis) + ")"
    print(f"{name:14s} {inside.sum():9d}  {shown:>20s}  {np.median(angle):11.1f}°  {100 * np.mean(angle < 25):9.1f} %")
