# Features

*[Version française](FEATURES.fr.md)*

Every feature of openclare, in the Blender add-on, on the command line and as a library, and how
far it can be relied on. What is left to do with each is in the [roadmap](../ROADMAP.md).

State on 18 December 2026, add-on 0.44.0. The add-on has two parts: *openclare*, which remeshes,
and *Mesh Overlay*, which draws curves on a mesh. The experimental features carry the icon of a
flask, and *Experimental Features*, in the preferences of the add-on, hides them all.

## Stable or experimental

A feature is **stable** when all of the following hold:

- it is on `main`, and so in the next release;
- a test covers it, the engine's or the add-on's run in Blender;
- it does what it says on the bench, or on a case whose answer is known;
- no issue of severity *high* or *medium* is open against it.

Otherwise it is **experimental**: a curiosity, of very uneven maturity. The issue named beside
it says what it lacks. Issues about the whole chain rather than one feature (small
pieces, deep pockets, sculpts of millions of triangles) are listed apart, under
[Limits of the chain](#limits-of-the-chain): they bound every feature.

## The add-on: remeshing

The panel *openclare* of the Properties editor, on the tab of the modifiers, above the stack: the
blocks *Input*, *Remesh* and *Output*, then the button.

| Name | What it is | State | What it lacks |
|---|---|---|---|
| **Remesh** | *Remesh to Quads*, *Remesh Again*, *Stop* (or Esc, which keeps the best loops found so far), *Select Original* | stable | |
| **Draft** | *Draft*, beside *Remesh to Quads*: the same run with its loops left as they come, to try settings quickly; *Remesh to Quads* shows the draft first, then closes the loops | stable | new on 7 December 2026 |
| **Remesh as a Blender modifier** | The models in the object: *Source*, *Draft* and *Refined* under the settings, shown by the modifier *openclare Show*, last in the stack; the mesh of the object is never touched, and *Apply* makes the model shown its mesh | stable | new on 7 December 2026 |
| **Progress** | What a run shows while it goes: its stages drawn over the object (the cross field and its poles, the traces, the grid being searched), and a diagram of the stages in a corner of the viewport | stable | new on 14 and 16 December 2026 |
| **Error reports** | An error of the add-on caught, said once in the header of the 3D viewport, with *Copy Report* and *Report on GitHub* | stable | new on 10 December 2026 |
| **Followed curves** | *Input*: the *Mesh Overlay* whose curves the remesh follows | stable | new on 16 December 2026 |
| **Hard edges** | *Hard Edges*, *Angle*, and the eye that shows in the viewport the edges they find | stable | |
| **Marked sharp** | *Marked Sharp* | stable | |
| **Painted density** | *Density* (a vertex group) and *Factor* | stable | |
| **Density from shape** | *Density from Shape* | experimental | reads the shape with the sizes (#253) |
| **Symmetry** | *Symmetry* | stable | |
| **Adaptive size** | *Adaptive Size* | stable | |
| **Thin parts** | *Quads Around Thin Parts* | experimental | the bound on size has known limits (#38); parts thinner than a quad at low budgets (#18) |
| **Curvature** | *Follow Curvature* | experimental | noisy scans and terrains (#21, #33) |
| **Fewer poles** | *Fewer Irregular Vertices* | experimental | a reach between 3.2 and 3.7 folds a quad on the male body (#72) |
| **Volume fit** | *Volume Fit* | experimental | the volume after subdivision is not kept; `--fitter limit-surface` keeps it, not yet in the add-on (#448) |
| **Quads** | *Output: Quads* | stable | |
| **Decimated triangles** | *Output: Triangles*, for *Shape* (Blender's *Decimate*) | stable | follows no hard edge, curve or material, as the panel says |
| **Simulation triangles** | *Output: Triangles*, for *Simulation* | experimental | a few triangles cut through another one on 3 models of 12 ([TRIANGLES.md](TRIANGLES.md)) |
| **N-gons** | *Output: N-gons* | experimental | flat parts as faces of many sides, creased all round; measured on six mechanical shapes and a half cylinder, three levels of subdivision; not with curves, poles or a symmetry for the parts that take no quads |
| **SubD cage** | *Output: SubD Cage* | experimental | a prototype chain (`openclare-slices`): a cage for a Subdivision Surface, its loops along the rings planes cut across the shape, creased where a ring turns a corner, delivered with its modifier; follows no hard edge, curve, pole, symmetry or material; a closed curve (a torus, a handle) gets poles where its height tops out; fingers come out spiky and the faces lose their detail |
| **Quad count** | *Ask For: Number* | stable | |
| **Quad sizes** | *Ask For: Sizes* (*Largest*, *Smallest* as a percentage of it), with *Quads per Turn* | stable | stable by decision of Marc, 2 December 2026: the largest is the user's and the fingers are kept (#253), not measured on the bench yet (batch `analyse-sizes`); a cylinder with flat caps gets about two thirds of the quads asked round it with *Quads per Turn* (all of them with *Output: N-gons*) |
| **Quad picker** | *Quad Picker*, the eyedropper beside *Largest*: a square drawn on the face pressed, sized by dragging, its side the *Largest* on release | stable | stable with *Ask For: Sizes*, by decision of Marc, 2 December 2026 |
| **Materials** | *Carry*: *Materials*, each quad the material under it | stable | |
| **Material borders** | *Carry*: *Materials*, a line of edges between two | experimental | mostly let go on a real model (#47) |
| **Sharp edges carried** | *Carry*: *Sharp*, the edges the user marked sharp and the curves marked *Sharp*, nothing else; no crease weights | stable | |
| **Shading** | *Shading* | stable | |
| **Shape presets** | *Shape Presets*: *Default* and one's own | stable | |
| **Live patches** | *Live Patches*, under the button: the patches the curves close, filled with quads as they are drawn, and *Make Mesh* | experimental | broken on many shapes in practice ([PATCHES.md](PATCHES.md)) |
| **Poles** | The poles of the last result, kept and drawn on it (a pole of the mesh as its own edges, one moved or added by hand as a circle with a spoke per edge); those touched imposed on the next remesh; the *Poles* block on a result | experimental | not yet measured on the bench nor tried by artists; the poles the engine added or removed to balance those placed by hand are not shown (#450) |
| **Poles tool** | The *Poles* tool, on the result: drag, add (3, 5), pin (P), remove (X), *Free All*, *Clear* | experimental | the same (#450) |

## The add-on: Mesh Overlay

Curves drawn on a mesh, which follow it ([MESH_OVERLAY.md](MESH_OVERLAY.md)): the tool *Draw on
Mesh* of the 3D viewport, in Object Mode, and the panel *Mesh Overlays* of the Properties editor,
on the tab of the mesh.

| Name | What it is | State | What it lacks |
|---|---|---|---|
| **Several overlays** | Several Mesh Overlays to a mesh: the list, *Add Overlay*, *Remove Overlay*, rename by double click, an eye that hides the curves of one; the tools draw in the active one | stable | new on 16 December 2026 |
| **Overlay mirror** | The *Mirror* of an overlay, X, Y or Z: the cut on the mesh, every gesture kept to one side of it, pins on it; *Draw Curve* shows the side a stroke starts on and what the cut drops | stable | new on 5 and 11 December 2026 |
| **Draw on Mesh** | The *Draw on Mesh* tool (T), one button in the toolbar, its modes in a column beside it, in four blocks: *Select*; *Draw Curve* (with the snap, *Ridge*, *Valley*, *Edge* on the hard edges, radius on F; from an end of a curve to take it up again), *Edit Curve* (control points, handles, or the line bent; *Edge Snap* puts a point on a hard edge; V sets the type of its handles), *Ring Curve* across a limb, *Slide Curve*, *Simplify Curve*, *Delete Curve*; *Add Point*, *Extrude Point*, *Delete Point*; *Pin*, *Split*. *Points*, *Curves* and *Pins* (1, 2, 3) show the modes of what they act on. The curves are Bezier curves laid on the surface ([CURVE_EDITING.md](CURVE_EDITING.md)) | stable | no tool redraws a stretch of a curve or picks one from an edge loop of the result yet; the curves are not counted in the sizes and the budget (#196); not kept everywhere (#44). Stable by decision of Marc, 1 December 2026, the issues named still open |
| **Select mode** | *Select*, the first mode: the keys of Blender's curves (click, Shift+click, lasso, A, G, R, S, E, X and Delete cut the curve at the points chosen, Ctrl+X dissolves them, Ctrl+click extrudes, V sets the handles); a drag selects what it moves, as Blender's tweak; 1, 2, 3 choose what a click or a lasso takes, points, whole curves or pins, as Vertex, Edge, Face; *Shortcuts* lists the keys | stable | stable by decision of Marc, 6 December 2026 |
| **Pins** | Pins: points of curves held together where they meet, by a lasso after P, the *Pin* mode or a stroke that ends on a curve; F joins two ends; *Split* (Y) or Alt+P unpins; where curves cross with no pin, a soft pin ([PINS.md](PINS.md)) | stable | stable by decision of Marc, 6 December 2026 |
| **Anchored curves** | The curves follow the mesh: anchored on its faces, they follow a sculpt and an edit; faces deleted in Edit Mode take what is drawn on them, cut on the rim, while *Dissolve*, *Subdivide* and *Knife* keep it | stable | stable by decision of Marc, 6 December 2026 ([DRAW_ON_MESH.md](DRAW_ON_MESH.md)) |
| **Curves list** | The list of the curves of the active overlay, as the outliner's: per curve *Remesh With*, which takes it out of the remesh when off, its name (rename by double click), an eye that hides it; under it, the curve chosen: *Locked*, *Mark*, *Mirror* X, Y, Z across the planes of the object; *Clear*; curve objects of an older openclare told under the list, with *Convert Old Curves* | stable | |
| **Curve marks** | The marks *Sharp* and *Seam*: set in the header of the tools that draw, before a curve is drawn, or on the curves chosen with *Curve* > *Mark* or Ctrl E; a curve takes the colour of its mark, and the edges of the result along it are marked | stable | |
| **Quad rows** | The quads along the curves: a row either side, of the quad size of the project (one size: the *Largest* with *Sizes*, the edge of as many squares as *Quads*); the number of edges round a closed curve; red where a bend is tighter than a quad or a curve, a border or the curve itself runs alongside closer than one; a dot at each open end; on a result, the curves are drawn as lines alone | stable | hard edges do not make a row red, the engine is not asked for the smaller quads a red row needs (#196). Stable by decision of Marc, 1 December 2026, the issues named still open |

## The add-on: reflection check

The panel *Reflection Check* of the Properties editor, on the tab of the mesh, for an object under a Catmull-Clark *Subdivision Surface*, in Edit Mode.

| Name | What it is | State | What it lacks |
|---|---|---|---|
| **Cage faults** | The faults of the cage, worst first, one angle each: n-gons off their plane, triangles and n-gons that pinch, poles on a curved zone, corner quads that fold or are thin; *Show the N Worst*, the tolerances, a row selects its face or vertex | experimental | new on 16 November 2026, not yet tried on a hand-made car body; the angles are measured on the cage, not on the subdivided surface |
| **Faults overlay** | The overlay of the N worst in the 3D viewport, one colour per kind | experimental | the same; not drawn while the cage is being edited, until it has been still for 0.2 s; a cage of more than about 25 000 faces is checked on demand, with *Check*; nothing is read while a move, a slide or another modal operator runs, only once it has ended; out of X-ray a fault is hidden by the cage alone (its faces hidden in Edit Mode left out), not by another object nor by what a modifier adds, the other half of a Mirror say |
| **Repair in place** | *Repair in Place*: vertices moved to flatten the n-gons and straighten the folded and thin corner quads, every vertex, edge and face kept; creases proposed on edges folding by *Sharp From* (30°) or more, set only with *Apply the Proposed Creases*; no vertex moved beyond *Bound* (10 % of its shortest edge); each repair kept only if the score gets better; the selected faces, or the whole cage; one undo step; the score before and after per kind, and what is left with its reason | experimental | new on 16 November 2026, not yet tried on a hand-made car body; "repaired" means by the check, whose angles are measured on the cage, not on the subdivided surface; an n-gon or a pole on a curved zone is listed, not repaired |

## Platforms

| Name | What it is | State | What it lacks |
|---|---|---|---|
| **Linux** | The add-on on Linux | stable | |
| **Windows** | The add-on on Windows | stable | installed and run in a Blender for Windows on 31 October 2026; stopping a run with Esc not tried there |
| **macOS** | The add-on on macOS | experimental | built and tested as a library, never run in Blender; signed ad hoc, not notarized (#110) |

## The command line

`openclare remesh` and the other commands ([USAGE.md](../USAGE.md)).

| Name | What it is | State | What it lacks |
|---|---|---|---|
| **Remesh** | `remesh` with `--quads`, `--seed`, `--notes` | stable | |
| **Draft** | `--draft` | stable | as *Draft* |
| **Settings files** | `--preset`, `--config`, `--save-config` | stable | |
| **Shipped presets** | The presets shipped, `organic`, `animation`, `hard-surface` (`presets`) | experimental | measured on 22 models, not tuned |
| **Shape settings** | `--adaptivity`, `--crease-angle`, `--density`, `--density-contrast`, `--symmetry` | stable | |
| **Quads per turn** | `--quads-a-turn` | experimental | as *Quads per Turn* |
| **Alignment** | `--alignment` | experimental | as *Follow Curvature* (#21, #33) |
| **Fewer poles** | `--singularity-reach`, `--singularity-tolerance` | experimental | as *Fewer Irregular Vertices* (#72) |
| **Volume fit** | `--volume-fit` | experimental | as *Volume Fit* (#448) |
| **Limit surface fit** | `--fitter limit-surface` | experimental | off by default, on the command line only; creases not taken into account (#448) |
| **Thin parts** | `--quads-around` | experimental | as *Quads Around Thin Parts* (#38, #18) |
| **Quad sizes** | `--largest`, `--smallest`, `--most-quads`, `analyse` | experimental | as *Ask For: Sizes* (#253) |
| **Edge length** | `--edge-length` | experimental | older than sizes, not on the bench |
| **Groups** | `--groups`: the group of each quad | stable | |
| **Group borders** | `--groups`: a line of edges between two | experimental | as *Materials* (#47) |
| **Curves** | `--curves` | experimental | as the curves (#196, #44) |
| **Poles** | `--poles`, `--poles-out` | experimental | as the poles of the add-on (#450) |
| **N-gons** | `--faces ngons`, `--creases-out` | experimental | as *Output: N-gons* |
| **SubD cage** | `--chain slices` | experimental | as *Output: SubD Cage* |
| **Sharp work edges** | `--edge-angle` | experimental | sharp edges of the work mesh, off by default, not yet the add-on's |
| **Triangles** | `--method triangles` | experimental | as *Output: Triangles*, for *Simulation* (#449) |
| **Other chains** | `--method integer-grid`, `--method instant-meshes` | experimental | other chains, kept for comparison (#9) |
| **Slow quality** | `--quality slow`, `--slow-work-limit`, `--slow-time-limit` | experimental | a research track, on the command line only (#138, #144) |
| **Closing bound** | `--closing-work` | experimental | a bound on the work of closing the loops, in millions of states |
| **Run inspection** | `--skip-pieces-under`, `--no-close-loops` | experimental | tools to look into a run |
| **Merged poles** | `--merge-singularities` | experimental | a 3 and a 5 merged across a strip of no width, off by default; measured on 13 models, fewer arcs held open and no mesh broken |
| **Measures** | `measure`, `layout`, `primitive` | stable | |
| **Multires baseline** | `detail`, `level`: what a subdivision level misses of its source, and a level placed on its source | experimental | the measure and the projection of the Multires of openclare PRO ([USAGE.md](../USAGE.md)) |
| **Reflection repair** | `repair`: the reflection repair of a cage in place, `--bound`, `--crease-fold`, `--apply-creases`, `--creases`, `--creases-out` | experimental | as *Repair in Place* |
| **Reflection check** | `measure`: the reflection check, `--creases` | experimental | as *Reflection Check*; an OBJ carries no crease: without `--creases`, only borders are sharp |
| **Stages** | `field`, `parametrize`, `tmesh`, `quantize`, `preprocess` | experimental | stages of the chain one at a time: their options follow the chain |
| **Recording** | `--record`, `--record-still`, `openclare-view` (Rerun) | experimental | a version of Rerun behind, stages not shown (#35) |

## Libraries

| Name | What it is | State | What it lacks |
|---|---|---|---|
| **C library** | The C library, `openclare-capi`, in each release | stable | `quality = slow` is the standard quality through it |
| **Rust library** | The Rust library, `openclare` | experimental | version 0: its interface changes from one version to the next |
| **Blender files** | The Rust library `blendfile`: the mesh objects of a Blender file read and written, without Blender | experimental | new on 17 December 2026, version 0 |

## Limits of the chain

What bounds every feature, and is not one feature's to fix. Severity *high* first.

- Small separate pieces: a few still go through the fallback chain, or do not come out of it
  (#34).
- Deep pockets and cavities are closed over by the mesh (#36).
- Sculpts of millions of triangles: most of the time goes to preprocessing (#45).
- The work mesh has triangles of one size: what is finer is lost first (#48).
- Narrow strips of quads where arcs are kept open (#5), and a base complex doubled by
  T-junctions (#20).
- Inversions: two of the three lines of defence are not written (#10).
- No bound on computing time for inputs made to break it (#27).
