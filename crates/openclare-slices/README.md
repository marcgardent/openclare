# openclare-slices

A prototype of a remeshing chain by slices, apart from the engine: it is a
member of the workspace but not one of its default members, so today's builds
and tests do not see it.

The shape is cut by stacks of parallel planes in many pseudo-random
orientations (a Fibonacci spiral over the half sphere); each plane gives
closed contours. Each triangle then votes for the direction whose contour
through it is the best: short, and sliding little from one plane to the next.
Across a limb, those are the rings round it, so the winning direction is the
limb's own.

This first step only votes: it remeshes nothing.

## Running it

    cargo build --release -p openclare-slices
    target/release/openclare-slices model.obj --out votes.txt
    blender -b --python crates/openclare-slices/render_votes.py -- model.obj votes.txt votes.png front,side,back
    python3 crates/openclare-slices/check_parts.py ogre.obj votes.txt

`--directions` (64), `--planes` (200), `--max-tilt` (30°), `--drift-weight`
(1), `--smoothing` (20) and `--normal-smoothing` (10) change the vote.
`votes.txt` has one line per triangle: the voted direction and the margin of
the vote. `check_parts.py` compares the vote with the axes of the ogre's
limbs, measured on the mesh; it only knows the ogre.

## What it gives

Known answers (`cargo test -p openclare-slices`): on a torus, every triangle
votes within 20° of the circle at the core of the tube; on a cylinder four
times as long as it is wide, every triangle of the side votes within 20° of
the axis.

The ogre of the bench (199,764 triangles), with the default settings: the
angle between each triangle's vote and the axis of its part, measured by
`check_parts.py`.

| Part | Triangles | Median angle | Within 25° |
| --- | ---: | ---: | ---: |
| left forearm | 9,598 | 12.5° | 84.5 % |
| right forearm | 9,585 | 13.6° | 88.3 % |
| belly | 16,242 | 16.9° | 78.2 % |
| left foot | 2,416 | 14.7° | 70.4 % |
| right foot | 2,395 | 17.4° | 71.6 % |
| left leg | 7,631 | 20.2° | 64.2 % |
| right leg | 7,760 | 20.8° | 64.7 % |

A direction drawn at random lies within 25° of a given axis 9.4 % of the
time (1 − cos 25°). Every direction lies within 14.1° of one of the 64
(7.2° at the median), which bounds how close a vote can get. The head, the
shoulders and the scales of the trousers are where the vote is least settled.
