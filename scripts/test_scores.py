#!/usr/bin/env python3
"""The marks of the bench (scripts/scores.py) and what its report says of the
times (bench/run.py), on made-up measurements. Run with
python3 scripts/test_scores.py (make scores-test)."""

import importlib.util
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("scores", HERE / "scores.py")
scores = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(scores)

import run  # noqa: E402 (bench/run.py, on the path since scores.py)


def measured(angle, pitches):
    return {"valid": True, "faces": 100, "quads": 100, "angle_deviation_mean": angle, "hausdorff": 0.0,
            "irregular_vertices": 0, "loop_edges_helix_by_pitch": pitches}


def test_a_metric_that_is_a_list_has_no_median():
    marks = scores.scores_of([measured(8.0, [0.1, 0.2]), measured(25.0, None), measured(25.0, [])], 3, 1.0)
    assert marks["shape"] == 0.0
    assert marks["validity"] == 100.0
    assert marks["quads"] == 100


def test_the_median_leaves_out_what_was_not_measured():
    assert scores.median([None, 1.0, 3.0]) == 2.0
    assert scores.median([None, [1.0]]) is None


def test_the_two_threads_of_a_core_are_one_core():
    # Four cores of two threads, as on an i7-7700K: 0 and 4, 1 and 5...
    def core(cpu):
        return f"{cpu % 4},{cpu % 4 + 4}"

    assert run.physical_cores({1, 5}, core) == 1
    assert run.physical_cores({1, 2}, core) == 2
    assert run.physical_cores(range(8), core) == 4


def test_the_report_says_one_core_only_when_every_time_is():
    one, four = {"seconds": 2.0, "cores": 1}, {"seconds": 2.0, "cores": 4}
    assert run.on_one_core({"blob": {"openclare": [one], "handmade": [{"seconds": None}]}}) == "Every tool ran on one core."
    assert run.on_one_core({"blob": {"openclare": [one], "quadriflow": [four]}}) == ""
    assert run.on_one_core({"blob": {"openclare": [one], "quadriflow": [{"seconds": 2.0}]}}) == ""


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
    print("scores: ok")
