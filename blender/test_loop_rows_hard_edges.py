"""The rows of quads drawn along a curve on a hard edge: one side on each
face, folded over the edge, each a quad size wide. The face nearest a point
of the edge is one or the other at random, and the row once took the way it
faces at each station: a side then lay flat on one face, the other fell
back onto the edge, and the rails, from one face to the edge and to the
other face, made a saw along the curve.

A floor meeting a wall, the hollow of a room, and the edge of a box, each in
quads and in triangles.

Run with:
blender -b --factory-startup --python-exit-code 1 --python blender/test_loop_rows_hard_edges.py"""

import pathlib
import sys

import bmesh
import bpy
import numpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.base import mesh_surface  # noqa: E402
from openclare.mesh_overlay import loops  # noqa: E402
from openclare.remesh import loop_rows  # noqa: E402

openclare.register()

SIZE, CELL = 2.0, 0.2


def corner(hollow, triangles):
    """A floor, z = 0 and y from 0 to SIZE, and a wall, y = 0, meeting along
    the x axis: the wall up, the hollow of a room, or down, the edge of a
    box."""
    for gone in list(bpy.data.objects):
        bpy.data.objects.remove(gone)
    mesh = bpy.data.meshes.new("Corner")
    made = bmesh.new()
    verts = {}

    def vertex(place):
        key = tuple(round(c, 6) for c in place)
        if key not in verts:
            verts[key] = made.verts.new(key)
        return verts[key]

    up = 1.0 if hollow else -1.0
    count = round(SIZE / CELL)
    for i in range(2 * count):
        for j in range(count):
            x0, x1 = -SIZE + CELL * i, -SIZE + CELL * (i + 1)
            t0, t1 = CELL * j, CELL * (j + 1)
            made.faces.new([vertex((x0, t0, 0.0)), vertex((x1, t0, 0.0)), vertex((x1, t1, 0.0)), vertex((x0, t1, 0.0))])
            wall = [vertex((x0, 0.0, up * t0)), vertex((x0, 0.0, up * t1)), vertex((x1, 0.0, up * t1)), vertex((x1, 0.0, up * t0))]
            made.faces.new(wall)
    # The faces of the wall turned as those of the floor are.
    bmesh.ops.recalc_face_normals(made, faces=made.faces[:])
    if triangles:
        bmesh.ops.triangulate(made, faces=made.faces[:])
    made.to_mesh(mesh)
    made.free()
    owner = bpy.data.objects.new("Corner", mesh)
    bpy.context.collection.objects.link(owner)
    bpy.context.view_layer.objects.active = owner
    owner.select_set(True)
    mesh_surface.SURFACE["key"] = None
    return owner, up


for hollow in (True, False):
    for triangles in (False, True):
        owner, up = corner(hollow, triangles)
        name = f"{'hollow' if hollow else 'box'} in {'triangles' if triangles else 'quads'}"
        points = [(x, 0.0, 0.0) for x in numpy.linspace(-1.7, 1.7, 120)]
        loops.layer_to_write(owner.data)
        loop = loops.add(owner.data, points, False, ())
        loops.made_curve(bpy.context, owner, loop, points, False, 0.01)
        row = loop_rows.quads_along(bpy.context, owner)[0]
        stations = row["stations"]
        size = loop_rows.size_field(bpy.context, owner).uniform
        assert len(stations) > 10, (name, len(stations))
        assert numpy.abs(stations[:, 1:]).max() < 1e-6, f"{name}: the stations are off the edge"
        # One side on the floor, the other on the wall, the same for every
        # station, whichever face is nearest the station.
        floor, wall = (row["left"], row["right"]) if abs(row["left"][0, 2]) < 1e-6 else (row["right"], row["left"])
        assert numpy.abs(floor[:, 2]).max() < 1e-6 and floor[:, 1].min() > 0.9 * size, f"{name}: a corner off the floor {floor}"
        assert numpy.abs(wall[:, 1]).max() < 1e-6 and (up * wall[:, 2]).min() > 0.9 * size, f"{name}: a corner off the wall {wall}"
        # Each side as wide as the other: the quad size, walked on the
        # surface, not shortened by a corner laid back onto the edge.
        width = floor[:, 1]
        assert numpy.allclose(width, up * wall[:, 2], rtol=1e-3), f"{name}: the sides are not as wide {width} {wall[:, 2]}"
        assert numpy.allclose(width, size, rtol=1e-2), f"{name}: the sides are not the quad size {size}: {width}"
        assert not row["red_left"].any() and not row["red_right"].any(), f"{name}: red along a straight edge"
        print(f"{name}: {len(stations)} stations, floor and wall {width.mean():.4f} wide, quad size {size:.4f}")

print("rows of quads on hard edges: ok")
sys.stdout.flush()
