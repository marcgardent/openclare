"""What the add-on asks the engine to bake (docs/NORMAL_MAP.md): the heights
and the normals of a slope over a square, both ways of the green, the tangents
of Blender given or not, and what is refused.

Run with (no screen needed):
blender -b --factory-startup --python-exit-code 1 --python blender/test_bake.py"""

import pathlib
import sys

import numpy

import bpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from openclare.base import engine  # noqa: E402

SIZE = 8


def square(height):
    """The mesh of the square from 0 to 1, at `height(x, y)`, its UV map the
    square itself."""
    corners = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    mesh = bpy.data.meshes.new("square")
    mesh.from_pydata([(x, y, height(x, y)) for x, y in corners], [], [(0, 1, 2), (0, 2, 3)])
    mesh.uv_layers.new().uv.foreach_set("vector", [part for face in ((0, 1, 2), (0, 2, 3))
                                                   for v in face for part in corners[v]])
    return mesh


def read(collection, name, per, kind=numpy.float32):
    found = numpy.empty(per * len(collection), kind)
    collection.foreach_get(name, found)
    return found.reshape(-1, per)


flat, slope = square(lambda x, y: 0.0), square(lambda x, y: 0.1 + 0.3 * x - 0.1 * y)
flat.calc_tangents()
tangents = numpy.concatenate((read(flat.loops, "tangent", 3), read(flat.loops, "bitangent_sign", 1)), axis=1)
triangles = read(flat.polygons, "vertices", 3, numpy.uint32)
target = (read(flat.vertices, "co", 3), read(flat.vertex_normals, "vector", 3), triangles,
          read(flat.uv_layers[0].uv, "vector", 2))
source = (read(slope.vertices, "co", 3), triangles)
shaded, source_shaded = (read(mesh.corner_normals, "vector", 3) for mesh in (flat, slope))

heights, report = engine.bake_height(*target, *source, SIZE, SIZE, 0.5)
y, x = (numpy.mgrid[0:SIZE, 0:SIZE] + 0.5) / SIZE
assert numpy.abs(heights - (0.1 + 0.3 * x - 0.1 * y)).max() < 1e-5
assert report["covered"] == str(SIZE * SIZE) and report["astray"] == "0", report


def bake(**options):
    return engine.bake_normal(*target, shaded, *source, source_shaded, SIZE, SIZE, 0.5, **options)


def colour(*normal):
    return 0.5 + 0.5 * numpy.array(normal) / numpy.linalg.norm(normal)


for given in (None, tangents):
    for green_down, green in ((False, 0.1), (True, -0.1)):
        colours, report = bake(corner_tangents=given, green_down=green_down)
        assert colours.shape == (SIZE, SIZE, 3)
        assert numpy.abs(colours - colour(-0.3, green, 1.0)).max() < 1e-5, colours[0, 0]
        assert report["covered"] == str(SIZE * SIZE) and report["astray"] == "0", report

for wrong in ({"corner_tangents": tangents[:3]}, {"corner_tangents": tangents[:, :3]}):
    try:
        bake(**wrong)
    except engine.EngineError as error:
        assert "expected" in str(error), error
    else:
        raise AssertionError("tangents that do not go with the triangles were taken")
# A plane reads the same however many times; and no more than 8 a side.
assert numpy.abs(bake(samples=4)[0] - colour(-0.3, 0.1, 1.0)).max() < 1e-5
assert numpy.array_equal(bake(samples=1)[0], bake()[0])
for samples in (0, 9):
    try:
        bake(samples=samples)
    except engine.EngineError as error:
        assert "readings" in str(error), error
    else:
        raise AssertionError(f"{samples} readings a side were taken")
try:
    engine.bake_normal(*target, shaded, *source, source_shaded, SIZE, SIZE, 0.0)
except engine.EngineError as error:
    assert "reach" in str(error), error
else:
    raise AssertionError("a reach of 0 was taken")

print("BAKE OK")
