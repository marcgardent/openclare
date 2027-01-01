"""The measure of `follow.py` and the voice script of `voice_script.py`,
without Blender: python3 video_scenes/test_follow.py"""

import math

import numpy

import follow
import voice_script


def polar(rings, around, centre=(0.0, 0.0)):
    """A flat mesh of rings of quads, a hole in its middle."""
    vertices = [(centre[0] + r * math.cos(2 * math.pi * k / around), centre[1] + r * math.sin(2 * math.pi * k / around), 0.0)
                for r in rings for k in range(around)]
    edges = [(i * around + k, i * around + (k + 1) % around) for i in range(len(rings)) for k in range(around)]
    edges += [(i * around + k, (i + 1) * around + k) for i in range(len(rings) - 1) for k in range(around)]
    return numpy.array(vertices), numpy.array(edges)


def circle(radius, count=200):
    return numpy.array([(radius * math.cos(a), radius * math.sin(a), 0.0)
                        for a in (2 * math.pi * k / count for k in range(count))])


def grid(count, size):
    """A square grid, which no ring of edges rounds."""
    at = numpy.linspace(-size, size, count)
    vertices = numpy.array([(x, y, 0.0) for y in at for x in at])
    edges = [(j * count + i, j * count + i + 1) for j in range(count) for i in range(count - 1)]
    edges += [(j * count + i, (j + 1) * count + i) for j in range(count - 1) for i in range(count)]
    return vertices, numpy.array(edges)


def test_follow():
    vertices, edges = polar([0.4, 0.6, 0.8, 1.0, 1.2, 1.4], 32)
    found = follow.along_curve(vertices, edges, circle(1.0))
    # A chord of a 32nd of a turn strays from the circle by 1 - cos(pi / 32).
    assert found["edges"] == 32 and abs(found["gap"] - (1 - math.cos(math.pi / 32))) < 1e-3, found
    between = follow.along_curve(vertices, edges, circle(1.1))
    assert 0.09 < between["gap"] < 0.12, between
    print(f"FOLLOW: on a ring {found['gap'] / found['quad']:.3f} quad, between two {between['gap'] / between['quad']:.3f}")


def test_cut():
    """A ring with one edge missing is no line round the curve: the closest
    one goes by the next ring."""
    vertices, edges = polar([0.8, 1.0, 1.2], 32)
    cut = numpy.array([edge for edge in edges if tuple(edge) != (32 + 5, 32 + 6)])
    found = follow.along_curve(vertices, cut, circle(1.0))
    assert found["gap"] > 0.19, found
    print(f"FOLLOW: one edge missing, {found['gap'] / found['quad']:.3f} quad")


def test_grid():
    found = follow.along_curve(*grid(21, 2.0), circle(1.0))
    assert found["gap"] > 0.35 * found["quad"], found
    print(f"FOLLOW: a square grid, {found['gap'] / found['quad']:.3f} quad")


def test_script():
    notes = [{"start": 0.0, "said": "The head.", "details": "First."},
             {"start": 4.0, "said": "The tool is picked.", "details": "Second."}]
    script = voice_script.written("scene", 10.0, notes)
    assert script.late == [0.0, 0.0] and script.end < 10.0
    spoken = voice_script.seconds_of("The head.")
    assert f"[[pause {4.0 - spoken:.2f}] The tool is picked.]" in script.text, script.text
    assert "# 00:04.000 to 00:10.000. Second." in script.text, script.text
    notes[0]["said"] = "A line far too long to be said before the next one starts, four seconds after it does."
    late = voice_script.written("scene", 10.0, notes).late
    assert late[1] > 1.0, late
    for wrong in ("one | two", "[word]", "Note: this", "x ^id"):
        try:
            voice_script.written("scene", 10.0, [{"start": 0.0, "said": wrong, "details": ""}])
        except ValueError:
            continue
        raise AssertionError(f"{wrong!r} was taken")
    print("SCRIPT: pauses, late lines and markup")


if __name__ == "__main__":
    test_follow()
    test_cut()
    test_grid()
    test_script()
    print("OK")
