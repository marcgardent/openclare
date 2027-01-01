"""A curve drawn round the eye of the head becomes a line of edges of the
result.

The test: the curve drawn by the mouse is closed and lies under the path of
the mouse; the remeshed head has a closed line of edges along it, no further
from it than TOLERANCE of a quad; and remeshed without the curve, it has none."""

import math

import numpy
from mathutils import Quaternion, Vector

import head
from stage import expect

# How far the curve goes from the eye, across and up, in the plane of the view
# that draws it, and how close to the head that view is.
ACROSS, UP = 0.235, 0.135
CLOSE = 1.0
# How far the line of edges may stray from the curve, in quads: half of the
# half quad that a curve lying between two lines of edges is from both. On
# 2027-01-01 it strayed by 0.13, and by 0.76 without the curve.
TOLERANCE = 0.25
# How far the curve may be from the path of the mouse, in pixels.
UNDER_MOUSE = 4.0
LARGEST_QUAD = 0.045


def round_the_eye(stage):
    """The path of the mouse: an ellipse round the eye, from its outer corner
    over the top, back to its start."""
    rotation = stage.looking()[1]
    right, up = rotation @ Vector((1.0, 0.0, 0.0)), rotation @ Vector((0.0, 1.0, 0.0))
    turns = (2.0 * math.pi * k / 120 for k in range(121))
    return [stage.pixel(Vector(head.EYE) + right * (ACROSS * math.cos(a)) + up * (UP * math.sin(a))) for a in turns]


def off_path(stage, points, path):
    """How far from the `path` of the mouse the `points` are seen, in pixels."""
    seen = numpy.array([stage.pixel(point) for point in points])
    path = numpy.array(path, float)
    a, way = path[:-1], path[1:] - path[:-1]
    long = numpy.maximum((way ** 2).sum(axis=1), 1e-9)
    t = numpy.clip(((seen[:, None] - a) * way).sum(axis=2) / long, 0.0, 1.0)
    return float(numpy.linalg.norm(seen[:, None] - (a + way * t[..., None]), axis=2).min(axis=1).max())


def play(stage):
    owner = yield from head.prepare(stage, LARGEST_QUAD)

    stage.note("The head, before the remesh.",
               "Whole head, openclare already set up on it (Setup Wizard, Skip). The view then goes close to the eye by "
               "itself; the mouse rests.")
    yield from stage.hold(1.2)
    close = (Vector(head.EYE), stage.looking()[1], CLOSE)
    yield from stage.camera(close, 1.4)

    tool = yield from stage.button('bpy.ops.wm.tool_set_by_id(name="openclare.loops")', "VIEW_3D", "TOOLS")
    stage.note("Draw on Mesh, then Draw.",
               "Left click on the tool Draw on Mesh, at the foot of the toolbar; its column of modes opens beside "
               "it. Left click on Draw, the second button of the column.")
    yield from stage.click(tool)
    yield from stage.click(head.draw_button(stage))

    stage.note("One stroke round the eye, closed on its start.",
               "Left button held from the outer corner of the eye, over the lid, back to the start: the cyan line "
               "is the stroke. Let go on the ring marked Close, it makes a closed curve, with a preview of the "
               "quads on both sides.")
    path = yield from stage.drag(round_the_eye(stage), 4.2)
    yield from stage.hold(0.9)

    drawn = head.curves_of(owner)
    expect(len(drawn) == 1 and drawn[0][1], f"{len(drawn)} curves drawn, closed: {[closed for _, closed in drawn]}")
    curve = drawn[0][0]
    away = off_path(stage, [owner.matrix_world @ Vector(point) for point in curve], path)
    stage.facts["curve to the path of the mouse, in pixels"] = away
    expect(away <= UNDER_MOUSE, f"the curve is {away:.1f} pixels off the path of the mouse")

    button = yield from stage.button("bpy.ops.object.openclare_remesh()")
    stage.note("Remesh to Quads.",
               "Left click on Remesh to Quads, in the panel openclare of the Properties editor. The list Curves above "
               "it counts the curve drawn.")
    yield from stage.click(button)
    expect(head.remeshing(), "the click on Remesh to Quads started nothing")
    yield from stage.wait(
        lambda: not head.remeshing(), 3.5, "The computation, sped up.",
        "The remesh: {real} s of computing, played {speed} times faster. The diagram of its stages, the draft in "
        "white lines, then the refined mesh.")
    expect(head.shown_model(owner) == "Refined", f"the head shows {head.shown_model(owner)}, not the refined mesh")

    found = head.followed(owner, curve)
    stage.facts.update({"gap to the line of edges, in quads": found["gap"] / found["quad"],
                        "tolerance, in quads": TOLERANCE, "edges in that line": found["edges"]})
    head.show_edges(stage)
    stage.note("The edges follow the curve.",
               "The result with its edges shown in white, the curve still over it. The scene turns on the edges "
               "(Wireframe of the viewport), not a click.")
    yield from stage.hold(1.5)
    yield from stage.move(head.rest(stage))
    head.show_curves(owner, False)
    stage.note("Without the curve, the line of edges is there.",
               "The scene hides the curve (the eye of its Mesh Overlay), not a click. The closed line of edges round "
               "the eye stays: the test has checked that it follows the curve all the way round. The view goes "
               "closer and turns by itself, there and back.")
    turned = Quaternion((0.0, 0.0, 1.0), math.radians(-28.0)) @ close[1]
    yield from stage.camera((close[0], turned, CLOSE * 0.72), 2.5)
    yield from stage.camera((close[0], close[1], CLOSE * 0.72), 2.5)
    yield from stage.hold(0.5)
    head.show_curves(owner, True)
    stage.note("The curve again.", "The curve shown again over the line of edges it made, then the end.")
    yield from stage.hold(1.5)
    expect(found["gap"] <= TOLERANCE * found["quad"],
           f"the closest line of edges strays {found['gap'] / found['quad']:.2f} quad from the curve, over {TOLERANCE}")

    # The same check must fail on a remesh that does not follow the curve, or
    # it says nothing of it.
    yield from head.remeshed_without_curves(stage, owner)
    found = head.followed(owner, curve)
    stage.facts["gap without the curve, in quads"] = found["gap"] / found["quad"]
    expect(found["gap"] > 2.0 * TOLERANCE * found["quad"],
           f"without the curve, a line of edges is {found['gap'] / found['quad']:.2f} quad from it: the check proves nothing")
