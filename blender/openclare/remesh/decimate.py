"""Triangles by Blender's Decimate (Collapse), which keeps closest to the
shape: what the type Decimate asks for while Adaptive is on, in place of the
engine."""

import time

import bmesh
import bpy

from . import shown
from .settings import painted_by


def decimated(context, original):
    """A mesh datablock: `original` as it is seen, cut down to the number of
    triangles of its settings by Blender's Decimate in Collapse mode, with
    its symmetry, and its painted density kept denser (a weight of 1 is
    kept, 0 goes first: Decimate reads them the other way round); and the
    report of the run, said as the engine's is."""
    settings = original.oc1_settings
    started = time.perf_counter()
    # Its own shape, with all its modifiers.
    shown.ensure_source(original)
    depsgraph = context.evaluated_depsgraph_get()
    mesh = bpy.data.meshes.new_from_object(original.evaluated_get(depsgraph))
    work = bpy.data.objects.new("openclare decimate", mesh)
    context.scene.collection.objects.link(work)
    try:
        before = sum(len(polygon.vertices) - 2 for polygon in mesh.polygons)
        modifier = work.modifiers.new("decimate", "DECIMATE")
        modifier.decimate_type = "COLLAPSE"
        modifier.ratio = min(1.0, settings.quads / max(before, 1))
        modifier.use_collapse_triangulate = True
        if settings.symmetry != "NONE":
            modifier.use_symmetry, modifier.symmetry_axis = True, settings.symmetry
        if painted_by(settings) in work.vertex_groups:
            modifier.vertex_group, modifier.invert_vertex_group = painted_by(settings), True
        made = bpy.data.meshes.new_from_object(work.evaluated_get(context.evaluated_depsgraph_get()))
    finally:
        bpy.data.objects.remove(work)
        bpy.data.meshes.remove(mesh)
    # Faces of more than three sides that Collapse left are cut too.
    cut = bmesh.new()
    cut.from_mesh(made)
    bmesh.ops.triangulate(cut, faces=[face for face in cut.faces if len(face.verts) > 3])
    cut.to_mesh(made)
    cut.free()
    report = {
        "faces": len(made.polygons),
        "quads": 0,
        "quads_asked": settings.quads,
        "method": "decimate",
        "seconds": round(time.perf_counter() - started, 3),
    }
    return made, report
