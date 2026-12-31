"""The normal map of the engine beside that of Cycles, texel by texel.

    blender -b --factory-startup --python-exit-code 1 --python bench/normal_map.py --
        --out <dir> [--cases ogre,part] [--size 1024] [--render]

Blender script; `make addon` first, for the engine. For each case, a detailed
source and a plain target with a UV map, both bake the same image: Cycles by
Selected to Active, one sample, from a cage as far out as the engine looks;
the engine by `engine.bake_normal`, once with the tangents of Blender's
`calc_tangents`, which Blender's bake writes in, once with its own. Under each
face of the target the angle between the two normals is measured.

Each texel more than ANGLE apart is then read again here, by Blender's own ray
casting: once by the rule of Cycles (what is met first coming from outside),
once by that of the engine (the nearest that faces the way the target does).
Where each reading gives what each image has, the rule is the cause, or, if
both readings meet one place, the edge of the source there, of which each image
has one side. A ray that brushes an edge of the source meets it or not as the
last digits fall: a texel whose readings are found with the ray moved by HAIR,
or that Cycles has wrong exactly on an edge, is counted apart. What is left
over is unexplained.

Writes <dir>/normal_map.json, and for each case the pictures <case>-ours.png,
<case>-cycles.png and <case>-difference.png (black for no angle, white for
WHITE degrees or more); with --render, also the source, and the target shaded
with each image, side by side (<case>-render.png).
"""

import argparse
import json
import math
import struct
import sys
import time
import zlib
from pathlib import Path

import bmesh
import bpy
import numpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "blender"))

from openclare.base import engine  # noqa: E402

# Degrees beyond which a texel is looked into, and those shown as white.
ANGLE, WHITE = 1.0, 20.0
# Faces this near the point met, in reaches, meet there.
ON_EDGE = 1e-4
# How far a ray is moved to tell whether it brushes an edge, in texels.
HAIR = 0.01
# How far the source is looked for, in mean edges of the target.
REACH = 2.0


# The cases ----------------------------------------------------------------------------------------

def scene_object(name):
    """The object of a scene of the bench, its triangles only."""
    path = ROOT / "bench" / "scenes" / f"{name}.blend"
    with bpy.data.libraries.load(str(path)) as (there, wanted):
        wanted.objects = [name] if name in there.objects else there.objects[:1]
    found = wanted.objects[0]
    mesh = found.data
    mesh.transform(found.matrix_world)
    made = bmesh.new()
    made.from_mesh(mesh)
    bmesh.ops.triangulate(made, faces=made.faces)
    clean = bpy.data.meshes.new(name)
    made.to_mesh(clean)
    made.free()
    return linked(name, clean)


def linked(name, mesh):
    made = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(made)
    return made


def shade(obj, smooth, sharp=None):
    """Shades `obj` smooth or flat; with hard edges beyond `sharp` degrees."""
    obj.data.polygons.foreach_set("use_smooth", [smooth] * len(obj.data.polygons))
    if sharp is not None:
        obj.data.set_sharp_from_angle(angle=math.radians(sharp))
    obj.data.update()


def select(*objects):
    """Selects `objects`, the last one active."""
    bpy.context.view_layer.update()
    for each in bpy.context.view_layer.objects:
        each.select_set(each in objects)
    bpy.context.view_layer.objects.active = objects[-1]


def remeshed(source, quads, preset="organic"):
    """`source` remeshed by the engine, with its atlas as UV map."""
    mesh = source.data
    positions = numbers(mesh.vertices, "co", 3, numpy.float32)
    triangles = numbers(mesh.polygons, "vertices", 3, numpy.uint32)
    made = engine.remesh(
        positions.ctypes.data, len(positions), triangles.ctypes.data, len(triangles), None, 0, preset,
        {"quads": quads}, uv_layers=("atlas",))
    result = bpy.data.meshes.new(source.name + " target")
    starts = numpy.concatenate(([0], numpy.cumsum(made.sizes, dtype=numpy.int64)))
    faces = [made.corners[a:b].tolist() for a, b in zip(starts, starts[1:])]
    result.from_pydata(made.positions.reshape(-1, 3).tolist(), [], faces)
    result.uv_layers.new(name="UVMap").uv.foreach_set("vector", made.uv["atlas"])
    return linked(result.name, result)


def unwrapped(obj, angle):
    """`obj` unwrapped, cut where its faces turn by more than `angle` degrees."""
    select(obj)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=0.01)
    bpy.ops.object.mode_set(mode="OBJECT")
    return obj


def mirrored(obj):
    """Lays every other island of the UV map of `obj` mirrored, on the right
    half of the image, the others on its left half: none on another."""
    mesh = obj.data
    uv = numbers(mesh.uv_layers.active.uv, "vector", 2, numpy.float32)
    corner_vertex = numbers(mesh.loops, "vertex_index", 1, numpy.int64).ravel()
    parent = {}

    def root(key):
        while parent.setdefault(key, key) != key:
            parent[key] = parent[parent[key]]
            key = parent[key]
        return key

    keys = [(int(v), *place) for v, place in zip(corner_vertex, numpy.round(uv, 6).tolist())]
    for face in mesh.polygons:
        for corner in face.loop_indices:
            parent[root(keys[corner])] = root(keys[face.loop_start])
    islands = {}
    for corner, key in enumerate(keys):
        islands.setdefault(root(key), []).append(corner)
    uv[:, 0] *= 0.5
    for corners in list(islands.values())[::2]:
        uv[corners, 0] = 1.0 - uv[corners, 0]
    mesh.uv_layers.active.uv.foreach_set("vector", uv.ravel())
    return obj


def triangulated(obj):
    made = bmesh.new()
    made.from_mesh(obj.data)
    bmesh.ops.triangulate(made, faces=made.faces)
    made.to_mesh(obj.data)
    made.free()
    return obj


def organic(name, quads=3000, smooth=True, mirror=False, triangles=False):
    def make():
        source = scene_object(name)
        target = remeshed(source, quads)
        if triangles:
            triangulated(target)
        shade(source, smooth)
        shade(target, True)
        return source, mirrored(target) if mirror else target
    return make


def part():
    """A mechanical part, its edges rounded: the part with hard edges is the
    target."""
    target = scene_object("part")
    source = linked("part source", target.data.copy())
    bevel = source.modifiers.new("Bevel", "BEVEL")
    bevel.width, bevel.segments, bevel.limit_method = 0.02, 4, "ANGLE"
    bevel.angle_limit, bevel.harden_normals = math.radians(30.0), True
    shade(source, True)
    source.data = applied(source)
    source.modifiers.clear()
    shade(target, True, 30.0)
    return source, unwrapped(target, 30.0)


def panel():
    """A box, its faces covered with hard blocks, shaded flat."""
    made = bmesh.new()
    bmesh.ops.create_cube(made, size=2.0)
    target = bpy.data.meshes.new("panel")
    made.to_mesh(target)
    bmesh.ops.subdivide_edges(made, edges=made.edges, cuts=8, use_grid_fill=True)
    faces = sorted(made.faces, key=lambda face: tuple(round(x, 4) for x in face.calc_center_median()))
    for depth in (0.05, -0.05):
        raised = [face for k, face in enumerate(faces) if k % 5 == (0 if depth > 0 else 2)
                  and all(len(edge.link_faces) == 2 and edge.calc_face_angle(0.0) < 0.1 for edge in face.edges)]
        # In, then out: the sides of the blocks lean, for rays to see them.
        bmesh.ops.inset_individual(made, faces=raised, thickness=0.03, depth=0.0)
        bmesh.ops.inset_individual(made, faces=raised, thickness=0.03, depth=depth)
    bmesh.ops.triangulate(made, faces=made.faces)
    source = bpy.data.meshes.new("panel source")
    made.to_mesh(source)
    made.free()
    source, target = linked("panel source", source), linked("panel", target)
    shade(source, False)
    shade(target, True, 30.0)
    return source, unwrapped(target, 30.0)


CASES = {
    "ogre": organic("ogre"),
    "ogre-flat": organic("ogre", smooth=False),
    "ogre-triangles": organic("ogre", triangles=True),
    "ogre-mirrored": organic("ogre", mirror=True),
    "ogre_hp": organic("ogre_hp"),
    "rose": organic("rose"),
    "part": part,
    "panel": panel,
}


# What is read of a mesh ---------------------------------------------------------------------------

def numbers(collection, name, per, kind):
    """The attribute `name` of all of `collection`, `per` numbers each."""
    found = numpy.empty(per * len(collection), kind)
    collection.foreach_get(name, found)
    return found.reshape(-1, per)


def applied(obj):
    """The mesh of `obj` with its modifiers, its triangles only."""
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = bpy.data.meshes.new_from_object(evaluated)
    normals = [normal.vector.copy() for normal in mesh.corner_normals]
    mesh.calc_loop_triangles()
    flat = bpy.data.meshes.new(obj.name)
    flat.from_pydata([v.co for v in mesh.vertices], [], [list(t.vertices) for t in mesh.loop_triangles])
    flat.polygons.foreach_set("use_smooth", [True] * len(flat.polygons))
    flat.normals_split_custom_set([normals[corner] for t in mesh.loop_triangles for corner in t.loops])
    return flat


class Surface:
    """The triangles of a mesh, as the engine takes them."""

    def __init__(self, obj):
        mesh = obj.data
        mesh.calc_loop_triangles()
        self.positions = numbers(mesh.vertices, "co", 3, numpy.float32)
        self.normals = numbers(mesh.vertex_normals, "vector", 3, numpy.float32)
        self.triangles = numbers(mesh.loop_triangles, "vertices", 3, numpy.uint32)
        corners = numbers(mesh.loop_triangles, "loops", 3, numpy.int64)
        self.corner_normals = numbers(mesh.corner_normals, "vector", 3, numpy.float32)[corners]
        if mesh.uv_layers:
            self.uvs = numbers(mesh.uv_layers.active.uv, "vector", 2, numpy.float32)[corners]
            mesh.calc_tangents()
            self.tangents = numpy.concatenate(
                (numbers(mesh.loops, "tangent", 3, numpy.float32),
                 numbers(mesh.loops, "bitangent_sign", 1, numpy.float32)), axis=1)[corners]
            mesh.free_tangents()


# The two bakes ------------------------------------------------------------------------------------

def bake_cycles(source, target, size, reach):
    """What Cycles bakes, as rows of three numbers from the bottom, and how
    long it took."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device, scene.cycles.samples, scene.cycles.use_denoising = "CPU", 1, False
    image = bpy.data.images.new("cycles", size, size, alpha=False, float_buffer=True, is_data=True)
    material = bpy.data.materials.new("bake")
    material.use_nodes = True
    node = material.node_tree.nodes.new("ShaderNodeTexImage")
    node.image = image
    material.node_tree.nodes.active = node
    target.data.materials.clear()
    target.data.materials.append(material)
    select(source, target)
    clock = time.perf_counter()
    bpy.ops.object.bake(
        type="NORMAL", normal_space="TANGENT", use_selected_to_active=True, use_cage=True,
        cage_extrusion=reach, max_ray_distance=2.0 * reach, margin=0, use_clear=True)
    seconds = time.perf_counter() - clock
    pixels = numpy.empty(4 * size * size, numpy.float32)
    image.pixels.foreach_get(pixels)
    return pixels.reshape(size, size, 4)[..., :3], seconds


def bake_ours(source, target, size, reach, tangents):
    return engine.bake_normal(
        target.positions, target.normals, target.triangles, target.uvs, target.corner_normals, source.positions,
        source.triangles, source.corner_normals, size, size, reach, padding=0, corner_tangents=tangents)


def directions(colours):
    """The unit vectors `colours` stand for."""
    found = 2.0 * colours.astype(numpy.float64) - 1.0
    return found / numpy.linalg.norm(found, axis=-1, keepdims=True)


def between(one, other):
    """The angles between unit vectors, in degrees."""
    return numpy.degrees(2.0 * numpy.arcsin(numpy.clip(numpy.linalg.norm(one - other, axis=-1) / 2.0, 0.0, 1.0)))


def spread(angles):
    return {
        "mean": float(angles.mean()), "median": float(numpy.median(angles)),
        "p99": float(numpy.percentile(angles, 99.0)), "worst": float(angles.max()),
        "over 1 degree": float((angles > 1.0).mean()), "over 5 degrees": float((angles > 5.0).mean()),
    }


# Why they differ ----------------------------------------------------------------------------------

class Check:
    """Reads the source from the target again, by Blender's ray casting."""

    def __init__(self, source_object, source, target, size, reach):
        self.tree = BVHTree.FromObject(source_object, bpy.context.evaluated_depsgraph_get())
        self.source, self.target, self.size, self.reach = source, target, size, reach
        self.face_of = numpy.full((size, size), -1, numpy.int64)
        for triangle, uvs in enumerate(target.uvs.astype(numpy.float64) * size):
            low = numpy.maximum(numpy.floor(uvs.min(axis=0)).astype(int), 0)
            high = numpy.minimum(numpy.ceil(uvs.max(axis=0)).astype(int), size)
            if (high <= low).any():
                continue
            x, y = numpy.meshgrid(numpy.arange(low[0], high[0]) + 0.5, numpy.arange(low[1], high[1]) + 0.5)
            shares = self.shares(uvs, numpy.stack((x, y), axis=-1))
            if shares is not None:
                box = self.face_of[low[1]:high[1], low[0]:high[0]]
                box[(shares >= -1e-9).all(axis=-1) & (box < 0)] = triangle

    @staticmethod
    def shares(uvs, p):
        """How much of each corner at `uvs` the points `p` are made of."""
        (a, b, c), cross = uvs, lambda s, t: s[..., 0] * t[..., 1] - s[..., 1] * t[..., 0]
        area = cross(b - a, c - a)
        if abs(area) < 1e-12:
            return None
        of_a, of_b = cross(b - p, c - p) / area, cross(c - p, a - p) / area
        return numpy.stack((of_a, of_b, 1.0 - of_a - of_b), axis=-1)

    def read(self, row, column, moved=(0.0, 0.0)):
        """The normals the texel may have by the rule of Cycles and by that of
        the engine, none where the rule finds nothing, the first of each that
        of the face Blender's ray met; and whether the rule of Cycles meets
        the source on an edge. The ray is `moved` by so many texels."""
        target, triangle = self.target, self.face_of[row, column]
        shares = self.shares(target.uvs[triangle].astype(numpy.float64) * self.size,
                             numpy.array((column + 0.5 + moved[0], row + 0.5 + moved[1])))
        vertices = target.triangles[triangle]
        point = Vector(shares @ target.positions[vertices].astype(numpy.float64))
        out = Vector(shares @ target.normals[vertices].astype(numpy.float64)).normalized()
        met, start, left = [], point + out * self.reach, 2.0 * self.reach
        # Past what was met by more than the last digits of a place, not to
        # meet it again.
        past = max(1e-5 * self.reach, 1e-6 * max(abs(x) for x in point))
        while left > 0.0:
            place, normal, face, away = self.tree.ray_cast(start, -out, left)
            if place is None:
                break
            met.append((place, normal, face))
            start, left = start - out * (away + past), left - away - past
        first = met[0] if met else None
        facing = [hit for hit in met if hit[1].dot(out) > 0.0]
        nearest = min(facing, key=lambda hit: (hit[0] - point).length, default=None)
        on_edge = first is not None and min(self.shares_at(first)) < 1e-3
        return [self.normals_at(triangle, shares, hit) for hit in (first, nearest)], on_edge

    def shares_at(self, hit):
        """How much of each corner of its face the point met is made of."""
        place, _, face = hit
        a, b, c = self.source.positions[self.source.triangles[face]].astype(numpy.float64)
        solved, *_ = numpy.linalg.lstsq(numpy.stack((b - a, c - a), axis=1), numpy.array(place) - a, rcond=None)
        return numpy.array((1.0 - solved.sum(), *solved))

    def normals_at(self, triangle, shares, hit):
        """The normals the source may be said to have where `hit`: one, or
        those of each of its faces that meet there."""
        if hit is None:
            return []
        around = self.tree.find_nearest_range(hit[0], ON_EDGE * self.reach)
        return [self.told(triangle, shares, each) for each in (hit, *(near[:3] for near in around))]

    def told(self, triangle, shares, hit):
        """The normal of the source at `hit`, in the frame of the target."""
        there = self.shares_at(hit) @ self.source.corner_normals[hit[2]].astype(numpy.float64)
        normal = shares @ self.target.corner_normals[triangle].astype(numpy.float64)
        tangent = shares @ self.target.tangents[triangle, :, :3].astype(numpy.float64)
        bitangent = numpy.cross(normal, tangent) * self.target.tangents[triangle, 0, 3]
        found = numpy.linalg.solve(numpy.stack((tangent, bitangent, normal), axis=1), there)
        return found / numpy.linalg.norm(found)


def causes(check, ours, cycles, angles, covered, most=20000):
    """How many of the texels more than ANGLE apart each cause explains, over
    `most` of them drawn at random if there are more."""
    rows, columns = numpy.nonzero(covered & (numpy.nan_to_num(angles) > ANGLE))
    found = {"texels": len(rows), "looked into": min(len(rows), most), "rule of the ray": 0,
             "edge of the source": 0, "ray that brushes an edge": 0, "nothing met by Cycles": 0,
             "nothing met by the engine": 0, "unexplained": 0}
    drawn = numpy.random.default_rng(1).permutation(len(rows))[:most]
    left = []
    flat = numpy.array((0.0, 0.0, 1.0))
    hairs = [(HAIR * math.cos(turn), HAIR * math.sin(turn)) for turn in numpy.linspace(0.0, math.tau, 8, False)]

    def one_of(normal, normals, apart):
        # Where the ray grazes the source the last digits move the place met:
        # what is far nearer to this reading than to the other image is it.
        return any(between(normal, each) < max(ANGLE / 2.0, apart / 50.0) for each in normals)

    for row, column in zip(rows[drawn], columns[drawn]):
        def is_read(first, nearest):
            apart = angles[row, column]
            return (one_of(cycles[row, column], first or [flat], apart),
                    not nearest or one_of(ours[row, column], nearest, apart))

        (first, nearest), on_edge = check.read(row, column)
        by_cycles, by_us = is_read(first, nearest)
        if by_cycles and by_us:
            if not first:
                cause = "nothing met by Cycles"
            elif not nearest:
                cause = "nothing met by the engine"
            elif between(first[0], nearest[0]) < ANGLE / 2.0:
                # One face by both rules: each image has another that meets it.
                cause = "edge of the source"
            else:
                cause = "rule of the ray"
        else:
            near = [is_read(*check.read(row, column, hair)[0]) for hair in hairs]
            by_cycles = by_cycles or on_edge or any(each for each, _ in near)
            by_us = by_us or any(each for _, each in near)
            cause = "ray that brushes an edge" if by_cycles and by_us else "unexplained"
        found[cause] += 1
        if cause == "unexplained":
            left.append((int(row), int(column)))
    return found, left


# Pictures -----------------------------------------------------------------------------------------

def write_png(path, picture):
    """Writes rows of three numbers from 0 to 1, from the bottom, as a PNG."""
    rows, columns = picture.shape[:2]
    pixels = numpy.rint(numpy.clip(picture[::-1], 0.0, 1.0) * 255.0).astype(numpy.uint8)
    lines = numpy.concatenate((numpy.zeros((rows, 1), numpy.uint8), pixels.reshape(rows, -1)), axis=1)

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    path.write_bytes(
        b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", columns, rows, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(lines.tobytes(), 6)) + chunk(b"IEND", b""))


def render(path, source, target, maps, size=900):
    """The source, then the target shaded with each of `maps`, side by side."""
    scene = bpy.context.scene
    low, high = (numpy.array(source.bound_box).min(axis=0), numpy.array(source.bound_box).max(axis=0))
    middle, across = Vector((low + high) / 2.0), float(numpy.linalg.norm(high - low))
    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    way = Vector((0.45, -1.0, 0.35)).normalized()
    camera.data.type, camera.data.ortho_scale = "ORTHO", 0.9 * across
    camera.data.clip_end = 10.0 * across
    camera.location, camera.rotation_euler = middle + way * 3.0 * across, way.to_track_quat("Z", "Y").to_euler()
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.0
    sun.rotation_euler = Vector((-0.7, -0.6, 0.6)).to_track_quat("Z", "Y").to_euler()
    for each in (camera, sun):
        scene.collection.objects.link(each)
    scene.camera = camera
    scene.world = scene.world or bpy.data.worlds.new("world")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[1].default_value = 0.3
    scene.render.resolution_x = scene.render.resolution_y = size
    scene.view_settings.view_transform, scene.cycles.samples = "Standard", 32
    clay = bpy.data.materials.new("clay")
    clay.use_nodes = True
    source.data.materials.clear()
    source.data.materials.append(clay)
    shots = []
    for colours in (None, *maps):
        source.hide_render, target.hide_render = colours is not None, colours is None
        if colours is not None:
            material = bpy.data.materials.new("shown")
            material.use_nodes = True
            nodes, links = material.node_tree.nodes, material.node_tree.links
            image = bpy.data.images.new("shown", *colours.shape[1::-1], alpha=False, float_buffer=True, is_data=True)
            pixels = numpy.ones((*colours.shape[:2], 4), numpy.float32)
            pixels[..., :3] = colours
            image.pixels.foreach_set(pixels.ravel())
            texture, normal_map = nodes.new("ShaderNodeTexImage"), nodes.new("ShaderNodeNormalMap")
            texture.image = image
            links.new(texture.outputs["Color"], normal_map.inputs["Color"])
            links.new(normal_map.outputs["Normal"], nodes["Principled BSDF"].inputs["Normal"])
            target.data.materials.clear()
            target.data.materials.append(material)
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        shot = bpy.data.images.load(str(path), check_existing=False)
        pixels = numpy.empty(4 * size * size, numpy.float32)
        shot.pixels.foreach_get(pixels)
        shots.append(pixels.reshape(size, size, 4)[..., :3])
        bpy.data.images.remove(shot)
    write_png(path, numpy.concatenate(shots, axis=1))


# The run ------------------------------------------------------------------------------------------

def run(name, size, out, rendered):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    source_object, target_object = CASES[name]()
    source, target = Surface(source_object), Surface(target_object)
    ends = target.positions[target.triangles]
    edge = float(numpy.linalg.norm(ends - ends[:, (1, 2, 0)], axis=2).mean())
    # A box of twelve triangles has edges as long as itself.
    reach = min(REACH * edge, 0.05 * float(numpy.linalg.norm(numpy.ptp(target.positions, axis=0))))

    cycles, cycles_seconds = bake_cycles(source_object, target_object, size, reach)
    ours, report = bake_ours(source, target, size, reach, target.tangents)
    own, _ = bake_ours(source, target, size, reach, None)
    covered = ~numpy.isnan(ours[..., 0])
    # What Cycles meets nothing for is the flat colour.
    read = [directions(numpy.where(covered[..., None], image, (0.5, 0.5, 1.0))) for image in (ours, cycles, own)]
    angles = between(read[0], read[1])
    check = Check(source_object, source, target, size, reach)
    explained, left = causes(check, read[0], read[1], angles, covered)
    entry = {
        "source triangles": len(source.triangles), "target triangles": len(target.triangles), "size": size,
        "reach": reach, "covered": int(covered.sum()), "astray": int(report["astray"]),
        "seconds": float(report["seconds"]), "seconds of Cycles": round(cycles_seconds, 3),
        "with Cycles": spread(angles[covered]),
        "own tangents": spread(between(read[0], read[2])[covered]),
        "facing in": float((read[0][covered][:, 2] <= 0.0).mean()),
        "causes": explained, "unexplained at": left[:20],
    }
    shown = [numpy.where(covered[..., None], image, (0.5, 0.5, 1.0)) for image in (ours, cycles)]
    write_png(out / f"{name}-ours.png", shown[0])
    write_png(out / f"{name}-cycles.png", shown[1])
    difference = numpy.where(covered, angles / WHITE, 0.0)
    write_png(out / f"{name}-difference.png", numpy.repeat(difference[..., None], 3, axis=2))
    if rendered:
        padded, _ = engine.bake_normal(
            target.positions, target.normals, target.triangles, target.uvs, target.corner_normals, source.positions,
            source.triangles, source.corner_normals, size, size, reach, padding=4)
        render(out / f"{name}-render.png", source_object, target_object,
               [numpy.nan_to_num(padded, nan=0.5), cycles])
    return entry


def main():
    parser = argparse.ArgumentParser(prog="normal_map.py")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--cases", default=",".join(CASES))
    parser.add_argument("--size", type=int, default=1024)
    parser.add_argument("--render", action="store_true")
    options = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    options.out.mkdir(parents=True, exist_ok=True)
    results = {}
    for name in options.cases.split(","):
        results[name] = run(name, options.size, options.out, options.render)
        print(f"{name}: {json.dumps(results[name], indent=1)}", flush=True)
    (options.out / "normal_map.json").write_text(json.dumps(results, indent=1) + "\n")


if __name__ == "__main__":
    main()
