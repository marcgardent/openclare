#!/usr/bin/env python3
"""The marks of the bench (scripts/scores.py), on made-up measurements. Run
with python3 scripts/test_scores.py (make scores-test)."""

import importlib.util
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("scores", HERE / "scores.py")
scores = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(scores)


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


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
    print("scores: ok")
