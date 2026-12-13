"""Blender script: renders the vote of openclare-slices on its mesh, without a window.

    blender -b --python render_votes.py -- <mesh.obj> <votes.txt> <picture.png> [views]

Each triangle is coloured by the direction it voted for, sign left out:
red along X (side to side), green along Y (front to back), blue along Z (up).
Short black strokes show the direction itself on a sample of triangles.
`views` is a comma-separated list among front, side, back, top (default
front,side); the views are put side by side in one picture.
"""

import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

arguments = sys.argv[sys.argv.index("--") + 1 :]
mesh_path, votes_path, picture = arguments[0], arguments[1], Path(arguments[2])
views = arguments[3].split(",") if len(arguments) > 3 else ["front", "side"]

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.obj_import(filepath=mesh_path, forward_axis="Y", up_axis="Z")
model = bpy.context.selected_objects[0]
mesh = model.data
faces = len(mesh.polygons)

directions = np.zeros((faces, 3))
voted = np.zeros(faces, dtype=bool)
with open(votes_path) as lines:
    for f, line in enumerate(lines):
        parts = line.split()
        if parts[0] != "-":
            directions[f] = [float(x) for x in parts[:3]]
            voted[f] = True
if f + 1 != faces:
    sys.exit(f"{votes_path}: {f + 1} votes for {faces} faces")

colors = np.ones((faces, 4))
colors[:, :3] = np.where(voted[:, None], np.abs(directions) * 0.85 + 0.1, 0.5)
# Per corner: the workbench shades by colours on corners or points only.
loop_faces = np.zeros(len(mesh.loops), dtype=np.int64)
starts = np.zeros(faces, dtype=np.int64)
totals = np.zeros(faces, dtype=np.int64)
mesh.polygons.foreach_get("loop_start", starts)
mesh.polygons.foreach_get("loop_total", totals)
loop_faces = np.repeat(np.arange(faces), totals)
attribute = mesh.color_attributes.new("vote", "FLOAT_COLOR", "CORNER")
attribute.data.foreach_set("color", colors[loop_faces].ravel())
mesh.color_attributes.active_color = attribute

# Strokes along the voted direction, on one triangle in `every`, lifted off
# the surface a little.
size = max(model.dimensions)
centres = np.zeros(faces * 3)
normals = np.zeros(faces * 3)
mesh.polygons.foreach_get("center", centres)
mesh.polygons.foreach_get("normal", normals)
centres, normals = centres.reshape(-1, 3), normals.reshape(-1, 3)
rng = np.random.default_rng(1)
chosen = rng.choice(np.flatnonzero(voted), size=min(2500, int(voted.sum())), replace=False)
half = 0.012 * size
curve = bpy.data.curves.new("strokes", "CURVE")
curve.dimensions = "3D"
curve.bevel_depth = 0.0015 * size
for f in chosen:
    d = directions[f] - normals[f] * np.dot(directions[f], normals[f])
    c = centres[f] + normals[f] * 0.004 * size
    spline = curve.splines.new("POLY")
    spline.points.add(1)
    spline.points[0].co = (*(c - d * half), 1)
    spline.points[1].co = (*(c + d * half), 1)
strokes = bpy.data.objects.new("strokes", curve)
bpy.context.scene.collection.objects.link(strokes)
# In a mesh of their own, black, as the shading colours by attribute.
for other in bpy.context.selected_objects:
    other.select_set(False)
strokes.select_set(True)
bpy.context.view_layer.objects.active = strokes
bpy.ops.object.convert(target="MESH")
strokes = bpy.context.view_layer.objects.active
ink = strokes.data.color_attributes.new("vote", "FLOAT_COLOR", "POINT")
ink.data.foreach_set("color", np.tile([0.02, 0.02, 0.02, 1.0], len(strokes.data.vertices)))
strokes.data.color_attributes.active_color = ink

scene = bpy.context.scene
scene.render.engine = "BLENDER_WORKBENCH"
shading = scene.display.shading
shading.light = "STUDIO"
shading.color_type = "VERTEX"
scene.render.resolution_x = 900
scene.render.resolution_y = 1100
scene.render.film_transparent = False
scene.world = bpy.data.worlds.new("w")
scene.world.color = (1, 1, 1)

centre = Vector([(a + b) / 2 for a, b in zip(*[[min(v[i] for v in model.bound_box) for i in range(3)], [max(v[i] for v in model.bound_box) for i in range(3)]])])
centre = model.matrix_world @ centre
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
shots = []
for view in views:
    offset, rotation = places[view]
    camera.location = centre + offset * size * 3
    camera.rotation_euler = rotation
    shot = picture.with_name(f"{picture.stem}_{view}.png")
    scene.render.filepath = str(shot)
    bpy.ops.render.render(write_still=True)
    shots.append(shot)

images = [bpy.data.images.load(str(s)) for s in shots]
w, h = images[0].size
sheet = np.ones((h, w * len(images), 4), dtype=np.float32)
for i, image in enumerate(images):
    pixels = np.array(image.pixels[:], dtype=np.float32).reshape(h, w, 4)
    sheet[:, i * w : (i + 1) * w] = pixels
out = bpy.data.images.new("sheet", w * len(images), h, alpha=True)
out.pixels = sheet.ravel()
out.filepath_raw = str(picture)
out.file_format = "PNG"
out.save()
print(f"RENDER wrote {picture}")
