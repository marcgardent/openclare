# openclare-slices

A prototype of a remeshing chain by slices, apart from the engine: the engine
does not depend on it. The command line tool hands it to the engine with
`--chain slices`, the C interface (and so the add-on of openclare PRO, the types *Cage Polycount* and *Cage Size*)
with the setting `chain = slices`, through `RemeshConfig::chain`.

The shape is cut by stacks of parallel planes in many pseudo-random
orientations (a Fibonacci spiral over the half sphere); each plane gives
closed contours. Each triangle then votes for the direction whose contour
through it is the best: short, and sliding little from one plane to the next.
Across a limb, those are the rings round it, so the winning direction is the
limb's own.

The second step builds a cage for a Catmull-Clark subdivision on those
directions:

1. **Height.** A height over the surface whose gradient follows the voted
   direction, by least squares (a Poisson equation). Its sign is set by heat
   flowing from one root, the top of the shape along its dominant direction.
   Each voted direction is first refined to the axis of its contours (the
   64 directions are up to 14° apart). Within a part the levels of the
   height are the plane cuts across it; between parts they bend smoothly.
2. **Rings.** The levels of the height at even steps, each a set of closed
   rings; between two levels, pieces of the surface with their rings below
   and above (a tube has one of each, a cap one, a junction more).
3. **Curves.** Each ring fitted with a chain of cubic Bézier curves, its
   corners where it turns sharply over a short length, then sampled at an
   even number of points, a corner on each corner.
4. **Cage.** Ring to ring, quads, and pairs of 3–5 poles where the count
   changes; a cap closes a last ring by a grid with its four poles of
   valence 3 on the ring; at a junction the rings of one side are joined by
   a bridge into one loop. Thin branches ending in a cap are cut off, rings
   shrinking into a cap left for the cap to cover. The cage is smoothed on
   the surface, then fitted so that its limit surface lies on the source.
5. **Creases.** Each edge of the cage between two corners of the Bézier
   rings is creased, weighted by how sharp the corner is (none under 30°,
   full from 70°). By decision of Marc this chain creases on its own, an
   exception to the rule that only the user's sharp edges are creased
   (#455): a cage is made to be subdivided.

## Running it

    cargo build --release -p openclare-slices
    target/release/openclare-slices model.obj --cage cage.obj --quads 1500 --curves rings.obj --creases-out creases.txt
    blender -b --factory-startup --python crates/openclare-slices/render_cage.py -- model.obj cage.obj creases.txt cage.png front,side,back
    target/release/openclare remesh model.obj cage.obj --chain slices --quads 1500 --creases-out creases.txt

The first command says how long each stage took, the levels, rings and
pieces, the poles by valence, the junctions, bridges, caps and creases;
`--no-fit` leaves out the fitting of the limit surface. `render_cage.py`
draws the cage over the source with its creases in red, and below it the
cage under a Subdivision Surface of two levels.

The vote alone:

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

## The cage

Known answers (`cargo test -p openclare-slices --test cage`):

- a capsule (a cylinder four times as long as it is wide, closed by half
  spheres) gives a closed cage of quads with eight poles of valence 3, four
  on the last ring of each end, and none other; its rings across the
  cylinder are flat to 5 % of the radius; the limit surface of the cage is
  within 0.6 % of the spacing of the source on average, 2.2 % at most;
- a torus gives a closed cage of Euler characteristic 0;
- a box four times as long as it is wide is creased along its four long
  edges, 42 of its 43 creases there;
- a T gives a closed cage with one junction and its bridge;
- the chain handed to the engine through `RemeshConfig::chain` gives the
  cage, its creases and poles in the report.

The ogre of the bench (`bench/scenes/ogre.blend`, 199,764 triangles), default settings:

| Asked | Quads | Poles 3 / 5 / 6 / 7 | Junctions | Caps | Creases | Defects |
| ---: | ---: | --- | ---: | ---: | ---: | ---: |
| 1,500 | 1,345 | 62 / 46 / 4 / 0 | 2 | 5 | 20 | 0 |
| 4,000 | 3,709 | 125 / 97 / 7 / 2 | 5 | 10 | 30 | 0 |
| 14,000 | 13,300 | 221 / 183 / 15 / 0 | 10 | 14 | 60 | 0 |

![The cage of the ogre at 14,000 quads: on top over the source, creases in red; below under a Subdivision Surface of two levels](pictures/ogre-cage-14000.jpg)

Each cage is closed, made of quads only, of Euler characteristic 2 (the
pictures: `pictures/ogre-cage-1500.jpg`, `pictures/ogre-cage-4000.jpg`,
`pictures/ogre-cage-14000.jpg`,
rendered by `render_cage.py` without a window). A run
takes about 5 s: the vote about 2.5 s, the height 1.5 s, the rings 0.04 s
and the cage 0.3 to 2.1 s (14,000 quads), on an i7-7700K (4 cores, 8 threads, 2017) with
six threads, the machine shared with other work (load 1 to 4); not
measured on the lab.

What it does not do yet, seen on the ogre and the known answers:

- it follows no hard edge, guide curve, pole, symmetry or material;
- a closed loop (the torus, a handle) cannot have a height that rises all
  the way round: where it tops out and starts again the cage has poles,
  and its limit surface strays further, up to a third of the spacing;
- the fingers come out as thin tubes of four quads, which a subdivision
  makes spiky; at 1,500 quads the hands are cut off as thin branches and
  capped as mitts;
- the shoes, capped from the ankle, come out flat at the toe below 14,000
  quads;
- below 4,000 quads the details of the face (nose, mouth, eyes) are lost:
  the rings cut across the head, nothing follows the features; at 14,000
  the nose, the ears, the warts and the belt are there, the rings still
  plain across them.
