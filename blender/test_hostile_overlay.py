"""A .blend of a stranger may hold anything where a mesh keeps its overlays
(docs/MESH_OVERLAY.md FIC-01 to FIC-07). Each case writes one such file: the
overlays of a sphere, made by openclare, with one thing changed in what is
stored: an index out of the mesh, a number that is not one, a cycle of pins
that is not one, a value of another type. The file is then opened as an
artist would, and used: the look of the timer, the rows of quads, the live
patches, an edit, a remesh. Nothing may fail, wait for long, or take the
memory of the machine; the curves of the file that are sound are kept as
they were; what is left out is said.

Run with blender -b --factory-startup --python-exit-code 1 --python blender/test_hostile_overlay.py
and after `--`, the names of the cases to run alone (`--list` gives them, `--trace` tells where each failed).
A case that waits for ever ends Blender after LONGEST seconds, with where it
was."""

import faulthandler
import math
import pathlib
import sys
import tempfile
import time
import traceback

import bpy
import numpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare import bridge  # noqa: E402
from openclare.base import errors  # noqa: E402
from openclare.mesh_overlay import (  # noqa: E402
    anchor, draw, edit_session, loops, mirror, moving, pin_cycles, pins, point_edits, selection)
from openclare.remesh import curves, live_patches, loop_rows  # noqa: E402

openclare.register()
MARKS = (False, False)
# The longest a file may take to be opened and used, in seconds: a sound one
# takes about one.
LONGEST = 180
FOLDER = pathlib.Path(tempfile.mkdtemp(prefix="openclare-hostile-"))
NAN, INF, HUGE = math.nan, math.inf, 3.0e38
MOST = 2 ** 31 - 1


def ring(z, count=80):
    radius = math.sqrt(1.0 - z * z)
    return [(radius * math.cos(a), radius * math.sin(a), z) for a in (2 * math.pi * k / count for k in range(count))]


def arc(y, count=40):
    radius = math.sqrt(1.0 - y * y)
    return [(radius * math.sin(a), y, radius * math.cos(a)) for a in (0.4 + 2.0 * k / count for k in range(count))]


def looks():
    bpy.context.view_layer.update()
    for _ in range(5):
        anchor.step(bpy.context)
        bpy.context.view_layer.update()


def ball():
    return bpy.data.objects["ball"]


def seed():
    """The sound file: two overlays; in the first, a ring, two arcs pinned to
    it, and the curve `sound`, which no case touches."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4)
    bpy.context.active_object.name = "ball"
    owner = ball()
    owner.openclare.quads = 2000
    for name, strokes in (("First", [(ring(0.0), True), (arc(0.2), False), (arc(-0.2), False), (ring(0.7), True)]),
                          ("Second", [(ring(-0.6), True)])):
        loops.add_layer(owner.data, name)
        for points, closed in strokes:
            draw.kept(bpy.context, owner, points, closed, MARKS, None, 0.02)
    owner.data.mesh_overlays.active = 0
    looks()
    first = owner.data.mesh_overlays.items[0].items
    pins.pin_together(bpy.context, owner, [], [0, 1], pins.crossing_of(bpy.context, owner, 0, 1))
    looks()
    for curve, name in zip(first, ("ring", "arc", "other arc", "sound")):
        curve.name = name
    assert [bool(curve.anchored) for curve in first] == [True] * 4
    assert len(pin_cycles.groups(pin_cycles.by_id(owner.data.mesh_overlays.items[0]))) == 1
    bpy.ops.wm.save_as_mainfile(filepath=str(FOLDER / "seed.blend"))


# What each case changes of the stored overlays, given those of the mesh:
# written as the properties are stored, whatever their type.
CASES = {}


def nothing(_overlays):
    """The sound file itself."""


CASES["nothing"] = nothing


def case(function):
    CASES[function.__name__] = function
    return function


def every(name, *values):
    """Cases that set `name` of a point or a control point of the ring:
    `controls.co`, say, of the second one."""
    kept, field = name.split(".")
    for value in values:
        def change(overlays, value=value):
            one = overlays.items[0].items[0][kept][1]
            # Another type is not taken in place of the one kept.
            one.pop(field, None)
            one[field] = value
        label = f"{kept}_{field}_{value}".replace(" ", "")
        CASES[label] = change


every("controls.co", [NAN, 0.0, 0.0], [INF, 0.0, 0.0], [HUGE, 0.0, 0.0], [1e12, 0.0, 0.0], [1e6, 0.0, 0.0], "word", [1.0, 2.0], [1, 2, 3])
every("controls.left", [NAN, 0.0, 0.0], [-INF, 0.0, 0.0], [HUGE, HUGE, HUGE], [1e9, 0.0, 0.0])
every("controls.right", [NAN, 0.0, 0.0], [INF, INF, INF], [HUGE, HUGE, HUGE], [1e9, 0.0, 0.0])
every("controls.anchor_vertices", [MOST, 0, 0], [-1, -2, -3], [-MOST, 1, 2], [0, 0, 0], [0, 100000, 1], [1.5, 2.5, 3.5], "word")
every("controls.anchor_weights", [NAN, 0.0], [INF, -INF], [HUGE, HUGE], [1e9, 0.0])
every("controls.anchor_face", MOST, -1, "word")
every("controls.left_frame", [NAN, NAN, NAN], [INF, 0.0, 0.0], [HUGE, 0.0, 0.0])
every("controls.id", 0, -1, MOST, "word")
every("controls.pin_kind", 1, 3, -1, MOST)
every("controls.pin_target", MOST, -1, 0)
every("controls.mirror_axis", 4, -1, MOST)
every("points.co", [NAN, 0.0, 0.0], [INF, 0.0, 0.0], [HUGE, 0.0, 0.0], [1e12, 0.0, 0.0], "word")
every("points.anchor_vertices", [MOST, 0, 0], [-1, -2, -3], [0, 100000, 1])
every("points.anchor_weights", [NAN, 0.0], [INF, -INF], [HUGE, HUGE], [1e9, 0.0])
every("points.anchor_face", MOST, -1)


@case
def every_point_nan(overlays):
    for curve in overlays.items[0].items[:3]:
        for kept in ("points", "controls"):
            for one in curve[kept]:
                one["co"] = [NAN] * 3


@case
def no_points(overlays):
    overlays.items[0].items[0]["points"] = []


@case
def one_point(overlays):
    ring = overlays.items[0].items[0]
    ring["points"] = [ring["points"][0].to_dict()]


@case
def one_control(overlays):
    ring = overlays.items[0].items[0]
    ring["controls"] = [ring["controls"][0].to_dict()]


@case
def no_controls(overlays):
    overlays.items[0].items[0]["controls"] = []


@case
def points_of_another_curve(overlays):
    ring, arc = overlays.items[0].items[0], overlays.items[0].items[2]
    ring["points"] = [one.to_dict() for one in arc["points"]]


@case
def points_all_at_one_place(overlays):
    for one in overlays.items[0].items[0]["points"]:
        one["co"] = [1.0, 0.0, 0.0]


@case
def controls_all_at_one_place(overlays):
    for one in overlays.items[0].items[0]["controls"]:
        one["co"] = one["left"] = one["right"] = [1.0, 0.0, 0.0]


def handles_long(length):
    """Handles of `length`, on a curve not anchored: nothing puts them back."""
    def change(overlays):
        for curve in overlays.items[0].items[:3]:
            curve["anchored"] = ""
            for one in curve["controls"]:
                one["left"], one["right"] = [0.0, length, 0.0], [length, 0.0, 0.0]
    return change


for length in (1e3, 1e6, 1e12):
    CASES[f"handles_of_{length:.0e}"] = handles_long(length)


@case
def points_all_far(overlays):
    ring = overlays.items[0].items[0]
    ring["anchored"] = ""
    for one in ring["points"]:
        one["co"] = [1e9 * value for value in one["co"]]


@case
def points_a_word(overlays):
    overlays.items[0].items[0]["points"] = "points"


@case
def points_numbers(overlays):
    overlays.items[0].items[0]["points"] = [1, 2, 3]


@case
def points_empty_groups(overlays):
    overlays.items[0].items[0]["points"] = [{"other": 1}] * 9


@case
def many_points(overlays):
    """A line of a million points: nothing may be of the square of it."""
    overlays.items[0].items[0]["points"] = [{"co": [math.cos(k), math.sin(k), 0.0]} for k in range(1_000_000)]


@case
def many_controls(overlays):
    points = [[math.cos(k), math.sin(k), 0.0] for k in range(2000)]
    overlays.items[0].items[0]["controls"] = [{"co": p, "left": p, "right": p} for p in points]


@case
def many_curves(overlays):
    curves = [one.to_dict() for one in overlays.items[0]["items"]]
    overlays.items[0]["items"] = curves + [curves[2]] * 300


@case
def many_overlays(overlays):
    overlays["items"] = [one.to_dict() for one in overlays["items"]] + [{"name": "Second"}] * 3000


@case
def line_back_and_forth(overlays):
    """A line of a few points that is long enough for a billion quads."""
    overlays.items[0].items[0]["points"] = [{"co": [1e7 * (-1) ** k, 0.0, 0.0]} for k in range(2000)]
    overlays.items[0].items[0]["controls"] = []


@case
def ids_the_same(overlays):
    for curve in overlays.items[0].items:
        for one in curve["controls"]:
            one["id"] = 1


@case
def ids_the_same_and_pinned(overlays):
    for curve in overlays.items[0].items[:3]:
        for one in curve["controls"]:
            one["id"], one["pin_kind"], one["pin_target"] = 1, 2, 1


@case
def next_id_at_the_end(overlays):
    overlays.items[0]["next_id"] = MOST
    overlays.items[0].items[0]["controls"][0]["id"] = 0


@case
def next_id_behind(overlays):
    overlays.items[0]["next_id"] = 1
    overlays.items[0].items[0]["controls"][0]["id"] = 0


@case
def next_id_negative(overlays):
    overlays.items[0]["next_id"] = -5
    overlays.items[0].items[0]["controls"][0]["id"] = 0


@case
def pins_to_themselves(overlays):
    for curve in overlays.items[0].items[:3]:
        for one in curve["controls"]:
            one["pin_kind"], one["pin_target"] = 2, one["id"]


@case
def pins_not_a_cycle(overlays):
    """A tail that runs into a cycle: walked from its end, it never comes
    back there."""
    ids = [one["id"] for curve in overlays.items[0].items[:3] for one in curve["controls"]]
    after = dict(zip(ids, ids[1:] + [ids[2]]))
    for curve in overlays.items[0].items[:3]:
        for one in curve["controls"]:
            one["pin_kind"], one["pin_target"] = 2, after[one["id"]]


@case
def pins_many_into_one(overlays):
    target = overlays.items[0].items[0]["controls"][0]["id"]
    for curve in overlays.items[0].items[:3]:
        for one in curve["controls"]:
            one["pin_kind"], one["pin_target"] = 2, target


@case
def pins_of_many(overlays):
    """Twenty thousand points whose pins run one into the other."""
    ring, count = overlays.items[0].items[2], 20_000
    point = ring["controls"][0].to_dict()
    ring["controls"] = [dict(point, id=1000 + k, pin_kind=2, pin_target=1000 + (k + 1 if k + 1 < count else count // 2))
                        for k in range(count)]


@case
def active_out(overlays):
    overlays["active"] = MOST
    overlays.items[0]["active"] = MOST
    overlays.items[0]["control"] = MOST


@case
def active_negative(overlays):
    overlays["active"] = -7
    overlays.items[0]["active"] = -7
    overlays.items[0]["control"] = -7


@case
def curve_and_control_out(overlays):
    overlays.items[0]["active"] = 0
    overlays.items[0]["control"] = MOST


@case
def enums_unknown(overlays):
    overlays.items[0]["mirror"] = 99
    overlays.items[0]["mirror_side"] = -3


@case
def mirrored(overlays):
    """Points held on the cut of a mirror they are far from."""
    overlays.items[0]["mirror"] = 1
    for one in overlays.items[0].items[0]["controls"]:
        one["mirror_axis"] = 1


@case
def items_a_word(overlays):
    overlays["items"] = "items"


@case
def curves_a_number(overlays):
    overlays.items[1]["items"] = 3.5


@case
def names_odd(overlays):
    odd = "a\nb\t\"]\\ '; import os # %s {0} " + "x" * 5000 + "\u202e\U0001f600"
    overlays.items[0].items[0]["name"] = odd
    overlays.items[1]["name"] = odd
    overlays.items[0].items[1]["name"] = ""


@case
def names_the_same(overlays):
    overlays.items[1]["name"] = overlays.items[0]["name"]


@case
def known_name_not_a_word(overlays):
    overlays.items[0]["known_name"] = [1, 2]


@case
def anchored_on_nothing(overlays):
    for curve in overlays.items[0].items[:3]:
        curve["anchored"] = "0:0:0:0:0"


@case
def anchored_a_number(overlays):
    del overlays.items[0].items[0]["anchored"]
    overlays.items[0].items[0]["anchored"] = 12


@case
def unknown_properties(overlays):
    """What a later openclare might add."""
    overlays["version"] = 99
    overlays.items[0]["later"] = {"a": [1.0, 2.0]}
    overlays.items[0].items[0]["later"] = "word"


def faces_numbered(value):
    """A case that sets the hidden numbers of the faces to `value`."""
    def change(overlays):
        attribute = overlays.id_data.attributes[anchor.FACE]
        numbers = numpy.arange(1, len(attribute.data) + 1, dtype=numpy.int32)
        numbers[::7] = value
        attribute.data.foreach_set("value", numbers)
    return change


CASES["faces_numbered_to_the_end"] = faces_numbered(MOST)
CASES["faces_numbered_below"] = faces_numbered(-MOST - 1)


@case
def faces_numbered_by_a_float(overlays):
    mesh = overlays.id_data
    mesh.attributes.remove(mesh.attributes[anchor.FACE])
    mesh.attributes.new(anchor.FACE, "FLOAT_VECTOR", "POINT")


def old(value):
    """A case that puts `value` where an openclare of before kept its curves."""
    def change(overlays):
        mesh = overlays.id_data
        mesh.property_unset("mesh_overlays")
        mesh["openclare_loops"] = value
    return change


for name, value in (("a_word", "loops"), ("a_number", 7), ("numbers", [1, 2, 3]), ("items_a_word", {"items": "ab"}),
                    ("items_numbers", {"items": [1.0, 2.0]}), ("items_empty", {"items": [{}, {}]}),
                    ("items_a_group", {"items": {"points": 3}}),
                    ("name_a_number", {"items": [{"name": 3, "points": 4}], "name": 4, "known_name": 4, "show": "no"}),
                    ("points_nan", {"items": [{"name": "x", "points": [{"co": [NAN] * 3}] * 5}], "active": MOST})):
    CASES[f"old_loops_{name}"] = old(value)


def old_curve(value):
    """A curve object an openclare of before drew, `value` kept in it."""
    def change(_overlays):
        data = bpy.data.curves.new("old", "CURVE")
        spline = data.splines.new("POLY")
        spline.points.add(3)
        for k, point in enumerate(spline.points):
            point.co = (k, 0.0, 0.0, 1.0)
        drawn = bpy.data.objects.new("old", data)
        drawn.parent = ball()
        drawn["openclare_curve"] = value
        bpy.context.scene.collection.objects.link(drawn)
    return change


for name, value in (("a_word", "x"), ("a_number", 3), ("marks_words", {"sharp": "yes", "seam": [1, 2]})):
    CASES[f"old_curve_{name}"] = old_curve(value)


# The cases of which something is left out or unpinned, which is said. The
# others are put right with nothing lost, or were sound.
SAID = {
    "every_point_nan", "old_loops_points_nan", "ids_the_same_and_pinned", "pins_to_themselves", "pins_not_a_cycle",
    "pins_many_into_one", "pins_of_many", "ids_the_same", "no_controls", "one_control", "many_controls",
    "line_back_and_forth",
    *(name for name in CASES if name.startswith(("controls_co_", "controls_left_", "controls_right_", "points_co_"))
      and "frame" not in name and any(word in name for word in ("nan", "inf", "3e+38"))),
    # The point changed is one of the two of the pin.
    *(name for name in CASES if name.startswith(("controls_id_", "controls_pin_", "controls_mirror_axis_"))),
}


def told(curve):
    """A curve as it is kept: its line, its control points, its pins."""
    return (loops.points_of(curve).round(4).tolist(), curve.closed,
            [(tuple(numpy.round(c.co, 4)), tuple(numpy.round(c.left, 4)), tuple(numpy.round(c.right, 4)), c.corner)
             for c in curve.controls])


def tried(what, function, *args):
    """`function(*args)`, which may refuse in words, but not fail."""
    try:
        return function(*args)
    except pins.Refused:
        return None
    except Exception as error:
        raise AssertionError(f"{what}: {type(error).__name__}: {error}") from error


def used(owner):
    """The file open now used: read as the timers, the panels, the tools and
    the remesh do."""
    mesh = owner.data
    for overlay in mesh.mesh_overlays.items:
        for curve in overlay.items:
            assert numpy.isfinite(loops.points_of(curve)).all(), f"a point of {curve.name!r} off in the infinite"
            assert numpy.isfinite([[*c.co, *c.left, *c.right] for c in curve.controls]).all(), (
                f"a control point of {curve.name!r} off in the infinite")
    tried("the look of the timer", looks)
    for overlay in mesh.mesh_overlays.items[:3]:
        loops.summary(overlay)
        mirror.axis_of(owner, overlay)
        tried("the side drawn on", mirror.drawn_side, owner, overlay)
        for curve in overlay.items[:50]:
            for line, *_ in tried("the lines drawn", loops.lines_of, curve, 0):
                assert numpy.isfinite(line).all(), f"a line of {curve.name!r} drawn off in the infinite"
            tried("what the list says", bridge.curve_said, owner, curve, 0)
    # The key of the rows is the same twice: they are not worked out for ever.
    assert loop_rows.quads_key(owner) == loop_rows.quads_key(owner), "the rows would be worked out again for ever"
    tried("the rows of quads", loop_rows.quads_along, bpy.context, owner)
    tried("the live patches", live_patches.fill, bpy.context, owner)
    tried("the crossings", pins.soft_pins, owner)
    project = loops.layer(mesh)
    selection.chosen(owner)
    loops.chosen(mesh)
    # An edit of each curve but the one kept to compare, and of the pins.
    edited = [k for k, curve in enumerate(project.items) if curve.name != "sound"][:3]
    for k in edited:
        with edit_session.quiet():
            session = tried("a curve edited", edit_session.Session, bpy.context, owner, k)
            tried("a curve laid again", session.take, session.curve)
    if edited:
        first = edited[0]
        tried("the pins imposed", edit_session.impose, bpy.context, owner, {first}, False, True)
        tried("the points moved together", moving.with_pins, owner, {first: {0}})
        if len(project.items[first].controls) > 3:
            session = edit_session.Session(bpy.context, owner, first)
            tried("a point deleted", point_edits.delete_points, bpy.context, owner, first, {1}, session)
    # The remesh, or its refusal in words.
    given, _ = tried("the curves of the remesh", curves.loops_of, owner, None)
    assert all(numpy.isfinite(points).all() for points, *_ in given), "the remesh is given a point off in the infinite"
    # Not of thousands of points: it runs apart, and Escape stops it.
    if sum(len(points) for points, *_ in given) < 5000:
        for one in bpy.context.selected_objects:
            one.select_set(False)
        bpy.context.view_layer.objects.active = owner
        owner.select_set(True)
        try:
            bpy.ops.object.openclare_remesh(draft=True)
        except RuntimeError as error:
            assert "Traceback" not in str(error), error


def opened(name):
    """The case `name` written, opened and used."""
    bpy.ops.wm.open_mainfile(filepath=str(FOLDER / "seed.blend"))
    sound = told(ball().data.mesh_overlays.items[0].items[3])
    CASES[name](ball().data.mesh_overlays)
    path = FOLDER / "case.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(path))
    errors.FAULTS.clear()
    began = time.perf_counter()
    bpy.ops.wm.open_mainfile(filepath=str(path))
    assert not errors.FAULTS, "opening the file: " + "; ".join(fault.summary() for fault in errors.FAULTS.values())
    said = anchor.STATE.get("said") or ""
    assert ("damaged" in said) == (name in SAID), f"said on opening the file: {said!r}"
    used(ball())
    assert not errors.FAULTS, "using the file: " + "; ".join(fault.summary() for fault in errors.FAULTS.values())
    kept = [curve for one in ball().data.mesh_overlays.items for curve in one.items if curve.name == "sound"]
    if not name.startswith(("old_loops", "items_a_word", "ids_the_same")):
        assert kept and told(kept[0]) == sound, "the sound curve of the file is not as it was"
    return time.perf_counter() - began


def brought_in(link):
    """A mesh of a hostile file appended to a new file, or linked: looked
    over as those of a file opened."""
    bpy.ops.wm.open_mainfile(filepath=str(FOLDER / "seed.blend"))
    CASES["every_point_nan"](ball().data.mesh_overlays)
    path = FOLDER / "brought.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(path))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    errors.FAULTS.clear()
    (bpy.ops.wm.link if link else bpy.ops.wm.append)(directory=str(path / "Object"), filename="ball")
    brought = ball().data
    assert (brought.library is not None) == link
    assert [curve.name for curve in brought.mesh_overlays.items[0].items] == ["sound"]
    assert "3 curves left out" in (anchor.STATE.get("said") or ""), anchor.STATE.get("said")
    looks()
    assert not errors.FAULTS, "; ".join(fault.summary() for fault in errors.FAULTS.values())


CASES_BROUGHT = {"appended": False, "linked": True}


def main():
    asked = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    traced = "--trace" in asked
    asked = [name for name in asked if name != "--trace"]
    if "--list" in asked:
        print("\n".join(f"CASE {name}" for name in (*CASES, *CASES_BROUGHT)))
        return
    seed()
    failed = []
    asked = asked or [*CASES, *CASES_BROUGHT]
    for name in asked:
        faulthandler.dump_traceback_later(LONGEST, exit=True)
        try:
            if name in CASES_BROUGHT:
                brought_in(CASES_BROUGHT[name])
                print(f"SOUND {name}", flush=True)
            else:
                print(f"SOUND {name}: {opened(name):.1f} s", flush=True)
        except Exception as error:  # noqa: BLE001 - every case is run, then told
            failed.append(name)
            print(f"FAILED {name}: {error}", flush=True)
            if traced:
                traceback.print_exc()
        finally:
            faulthandler.cancel_dump_traceback_later()
    assert not failed, f"{len(failed)} of {len(asked)} hostile files failed: {', '.join(failed)}"
    print(f"HOSTILE: {len(asked)} files opened and used")


main()
