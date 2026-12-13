"""Blender script: renders the cage of openclare-slices, without a window.

    blender -b --factory-startup --python render_cage.py -- <source.obj> <cage.obj> <creases.txt> <picture.png> [views]

Two rows, one picture per view in each: on top, the edges of the cage over
the source (grey), the creased edges in red; below, the cage as it is
delivered, under a Catmull-Clark Subdivision Surface of two levels that
reads its creases. `views` is a comma-separated list among front, side,
back, top (default front,side).
"""

import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

arguments = sys.argv[sys.argv.index("--") + 1 :]
source_path, cage_path, creases_path, picture = arguments[0], arguments[1], arguments[2], Path(arguments[3])
views = arguments[4].split(",") if len(arguments) > 4 else ["front", "side"]

bpy.ops.wm.read_factory_settings(use_empty=True)


def load(path):
    bpy.ops.wm.obj_import(filepath=path, forward_axis="Y", up_axis="Z")
    return bpy.context.selected_objects[0]


source = load(source_path)
cage = load(cage_path)
mesh = cage.data

# The creases, on the edges given by their two vertices (counted from 1).
edge_of = {tuple(sorted(e.vertices)): e.index for e in mesh.edges}
weights = np.zeros(len(mesh.edges))
creased = []
for line in Path(creases_path).read_text().split("\n"):
    if line.strip():
        a, b, w = line.split()
        key = tuple(sorted((int(a) - 1, int(b) - 1)))
        if key in edge_of:
            weights[edge_of[key]] = float(w)
            creased.append(key)
attribute = mesh.attributes.get("crease_edge") or mesh.attributes.new("crease_edge", "FLOAT", "EDGE")
attribute.data.foreach_set("value", weights)
print(f"RENDER {len(creased)} creased edges")

size = max(source.dimensions)

# The edges of the cage, as thin tubes.
wire = cage.copy()
wire.data = mesh.copy()
bpy.context.scene.collection.objects.link(wire)
modifier = wire.modifiers.new("wire", "WIREFRAME")
modifier.thickness = 0.0025 * size
modifier.use_replace = True
modifier.use_even_offset = True

# The creased edges, as red tubes a little thicker.
strokes = None
if creased:
    curve = bpy.data.curves.new("creases", "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = 0.003 * size
    for a, b in creased:
        spline = curve.splines.new("POLY")
        spline.points.add(1)
        spline.points[0].co = (*mesh.vertices[a].co, 1)
        spline.points[1].co = (*mesh.vertices[b].co, 1)
    strokes = bpy.data.objects.new("creases", curve)
    bpy.context.scene.collection.objects.link(strokes)
    strokes.color = (0.85, 0.1, 0.1, 1)

subdivision = cage.modifiers.new("subdivision", "SUBSURF")
subdivision.levels = 2
subdivision.render_levels = 2
subdivision.use_creases = True
for polygon in mesh.polygons:
    polygon.use_smooth = True

source.color = (0.78, 0.78, 0.78, 1)
wire.color = (0.08, 0.12, 0.35, 1)
cage.color = (0.95, 0.7, 0.45, 1)

scene = bpy.context.scene
scene.render.engine = "BLENDER_WORKBENCH"
shading = scene.display.shading
shading.light = "STUDIO"
shading.color_type = "OBJECT"
scene.render.resolution_x = 900
scene.render.resolution_y = 1100
scene.world = bpy.data.worlds.new("w")
scene.world.color = (1, 1, 1)

low = [min(v[i] for v in source.bound_box) for i in range(3)]
high = [max(v[i] for v in source.bound_box) for i in range(3)]
centre = source.matrix_world @ Vector([(a + b) / 2 for a, b in zip(low, high)])
camera_data = bpy.data.cameras.new("camera")
camera_data.type = "ORTHO"
camera_data.ortho_scale = size * 1.15
camera = bpy.data.objects.new("camera", camera_data)
scene.collection.objects.link(camera)
scene.camera = camera

places = {
    "front": (Vector((0, -1, 0)), (math.pi / 2, 0, 0)),
    "back": (Vector((0, 1, 0)), (math.pi / 2, 0, math.pi)),
    "side": (Vector((1, 0, 0)), (math.pi / 2, 0, math.pi / 2)),
    "top": (Vector((0, 0, 1)), (0, 0, 0)),
}
rows = {"wire": [source, wire] + ([strokes] if strokes else []), "smooth": [cage]}
everything = [source, wire, cage] + ([strokes] if strokes else [])
shots = {}
for row, shown in rows.items():
    for other in everything:
        other.hide_render = other not in shown
    for view in views:
        offset, rotation = places[view]
        camera.location = centre + offset * size * 3
        camera.rotation_euler = rotation
        shot = picture.with_name(f"{picture.stem}_{row}_{view}.png")
        scene.render.filepath = str(shot)
        bpy.ops.render.render(write_still=True)
        shots[(row, view)] = shot

images = {key: bpy.data.images.load(str(path)) for key, path in shots.items()}
w, h = next(iter(images.values())).size
sheet = np.ones((h * len(rows), w * len(views), 4), dtype=np.float32)
for r, row in enumerate(reversed(list(rows))):
    for c, view in enumerate(views):
        pixels = np.array(images[(row, view)].pixels[:], dtype=np.float32).reshape(h, w, 4)
        sheet[r * h : (r + 1) * h, c * w : (c + 1) * w] = pixels
out = bpy.data.images.new("sheet", w * len(views), h * len(rows), alpha=True)
out.pixels = sheet.ravel()
out.filepath_raw = str(picture)
out.file_format = "PNG"
out.save()
print(f"RENDER wrote {picture}")
