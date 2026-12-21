"""Pull to Hard Edges without Blender: curves near the edges of a cube,
pulled by dabs of the brush, checked for a line that lands on the edge,
turns at its corner, and leaves alone what the brush does not touch. Run with
python3 blender/test_edge_pull.py (make test-trace)."""

import importlib
import math
import pathlib
import sys
import types

import numpy

package = types.ModuleType("openclare")
package.__path__ = [str(pathlib.Path(__file__).resolve().parent / "openclare")]
sys.modules["openclare"] = package
edge_pull = importlib.import_module("openclare.base.edge_pull")
fit = importlib.import_module("openclare.base.fit")

# The cube from -1 to 1, its twelve edges.
CORNERS = numpy.array([(x, y, z) for x in (-1.0, 1.0) for y in (-1.0, 1.0) for z in (-1.0, 1.0)])
EDGES = numpy.array([(a, b) for a in range(8) for b in range(a + 1, 8)
                     if numpy.abs(CORNERS[a] - CORNERS[b]).sum() == 2.0])
TOLERANCE = 0.005


def cube(point, facing=None):
    """The point of the cube's surface nearest `point`, and the way it faces."""
    point = numpy.asarray(point, float)
    inside = numpy.clip(point, -1.0, 1.0)
    if (numpy.abs(point) > 1.0).any():
        place = inside
    else:
        axis = int(numpy.argmax(numpy.abs(point)))
        place = point.copy()
        place[axis] = math.copysign(1.0, point[axis])
    axis = int(numpy.argmax(numpy.abs(place)))
    normal = numpy.zeros(3)
    normal[axis] = math.copysign(1.0, place[axis])
    return tuple(place), tuple(normal)


def curve_through(points, closed=False):
    return fit.fit([tuple(p) for p in points], closed, TOLERANCE)


def line_of(curve, closed=False):
    return numpy.array(fit.sampled(curve, closed, per_segment=32))


def brushed(curve, path, radius, strength=0.5, passes=3, held=None, closed=False):
    """`curve` after dabs at each point of `path`, `passes` times over."""
    for _ in range(passes):
        for centre in path:
            found = edge_pull.pulled(curve, closed, held or [False] * len(curve), CORNERS, EDGES, centre, radius,
                                     strength, TOLERANCE)
            if found is not None:
                curve, kept = found
                assert len(kept) == len(curve)
                if held is not None:
                    held = [k is not None and held[k] for k in kept]
    return curve


def test_lands_on_an_edge():
    """A line on the top face near the edge y = 1 ends on it where the brush
    went, and stays where it did not."""
    xs = numpy.linspace(-0.9, 0.9, 40)
    curve = curve_through([(x, 0.8, 1.0) for x in xs])
    path = [(x, 0.9, 1.0) for x in numpy.linspace(-0.3, 0.3, 13)]
    after = line_of(brushed(curve, path, radius=0.4))
    middle = after[numpy.abs(after[:, 0]) < 0.25]
    assert len(middle), "nothing left in the middle"
    assert numpy.abs(middle[:, 1] - 1.0).max() < 0.02, numpy.abs(middle[:, 1] - 1.0).max()
    ends = after[numpy.abs(after[:, 0]) > 0.85]
    assert numpy.abs(ends[:, 1] - 0.8).max() < 0.02, numpy.abs(ends[:, 1] - 0.8).max()


def test_turns_at_a_corner():
    """A line across the top face near the corner (1, 1, 1), brushed there,
    gets a control point at the corner, made a corner."""
    points = [(x, 0.75, 1.0) for x in numpy.linspace(-0.6, 0.75, 30)] + \
             [(0.75, y, 1.0) for y in numpy.linspace(0.7, -0.6, 30)]
    curve = curve_through(points)
    path = [(0.9, y, 1.0) for y in numpy.linspace(0.6, 0.9, 6)] + [(x, 0.9, 1.0) for x in numpy.linspace(0.9, 0.6, 6)]
    after = brushed(curve, path, radius=0.35, passes=5)
    at_corner = [control for control in after if math.dist(control[0], (1.0, 1.0, 1.0)) < 0.03]
    assert at_corner, [tuple(round(x, 3) for x in control[0]) for control in after]
    assert any(control[3] for control in at_corner), "the point at the corner is not a corner"


def test_untouched_points_stay():
    """The control points out of the brush keep their place and handles."""
    xs = numpy.linspace(-0.9, 0.9, 60)
    curve = curve_through([(x, 0.8 + 0.05 * math.sin(4 * x), 1.0) for x in xs])
    far = [control for control in curve if control[0][0] < -0.6]
    after = brushed(curve, [(0.4, 0.9, 1.0)], radius=0.3, passes=1)
    for control in far:
        assert any(math.dist(control[0], other[0]) < 1e-12 and math.dist(control[1], other[1]) < 1e-12
                   for other in after), control


def test_pinned_point_stays():
    """A pinned control point inside the brush does not move."""
    xs = numpy.linspace(-0.9, 0.9, 40)
    curve = curve_through([(x, 0.8 + 0.1 * x * x, 1.0) for x in xs])
    middle = min(range(len(curve)), key=lambda k: abs(curve[k][0][0]))
    if abs(curve[middle][0][0]) > 0.5:
        # A curve of two points: put one in the middle.
        bezier = importlib.import_module("openclare.base.bezier")
        curve = bezier.added(curve, False, 0, 0.5, cube)
        middle = 1
    held = [k == middle for k in range(len(curve))]
    place = curve[middle][0]
    after = brushed(curve, [(place[0], 0.9, 1.0)], radius=0.4, passes=4, held=held)
    assert any(math.dist(control[0], place) < 1e-12 for control in after)


def test_nothing_near():
    """No hard edge within reach: nothing happens."""
    curve = curve_through([(x, 0.0, 1.0) for x in numpy.linspace(-0.3, 0.3, 20)])
    assert edge_pull.pulled(curve, False, [False] * len(curve), CORNERS, EDGES, (0.0, 0.0, 1.0), 0.2, 0.5,
                            TOLERANCE) is None


def test_no_edges():
    curve = curve_through([(x, 0.9, 1.0) for x in numpy.linspace(-0.3, 0.3, 20)])
    empty = numpy.zeros((0, 2), numpy.int64)
    assert edge_pull.pulled(curve, False, [False] * len(curve), CORNERS, empty, (0.0, 0.9, 1.0), 0.5, 0.5,
                            TOLERANCE) is None


def test_closed_ring_whole():
    """A small ring round the corner of the top face, all under the brush,
    is fitted again whole and goes onto the two edges there."""
    ring = [(0.85 + 0.1 * math.cos(a), 0.85 + 0.1 * math.sin(a), 1.0)
            for a in numpy.linspace(0.0, 2.0 * math.pi, 40, endpoint=False)]
    curve = curve_through(ring, closed=True)
    after = brushed(curve, [(0.9, 0.9, 1.0)], radius=0.5, strength=1.0, passes=4, closed=True)
    line = line_of(after, closed=True)
    on_edge = numpy.minimum(numpy.abs(line[:, 0] - 1.0), numpy.abs(line[:, 1] - 1.0))
    assert on_edge.max() < 0.05, on_edge.max()


def test_carried_onto_surface():
    """New control points are put on the surface when one is given."""
    xs = numpy.linspace(-0.9, 0.9, 40)
    curve = curve_through([(x, 0.8, 1.0) for x in xs])
    found = edge_pull.pulled(curve, False, [False] * len(curve), CORNERS, EDGES, (0.0, 0.9, 1.0), 0.4, 1.0,
                             TOLERANCE, surface=cube)
    assert found is not None
    for control in found[0]:
        assert math.dist(control[0], cube(control[0])[0]) < 1e-9


def test_falloff():
    weights = edge_pull.falloff([0.0, 0.5, 1.0, 2.0], 1.0)
    assert weights[0] == 1.0 and weights[2] == 0.0 and weights[3] == 0.0 and 0.0 < weights[1] < 1.0


if __name__ == "__main__":
    tests = [value for name, value in sorted(globals().items()) if name.startswith("test_")]
    for test in tests:
        test()
        print("ok", test.__name__)
    print(f"{len(tests)} tests passed")
