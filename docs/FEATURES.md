# Features

*[Version française](FEATURES.fr.md)*

The stable features of openclare, in the Blender add-on, on the command line and as a library.
The experimental ones, and what is left to do, are in the [roadmap](../ROADMAP.md).

State on 18 December 2026, add-on 0.44.0. The add-on has two parts: *openclare*, which remeshes,
and *Mesh Overlay*, which draws curves on a mesh. In the add-on, the experimental features carry the
icon of a flask, and *Experimental Features*, in its preferences, hides them all.

## Stable

A feature is **stable** when all of the following hold:

- it is on `main`, and so in the next release;
- a test covers it, the engine's or the add-on's run in Blender;
- it does what it says on the bench, or on a case whose answer is known;
- no issue of severity *high* or *medium* is open against it.

The others are **experimental**: curiosities of very uneven maturity, listed in the
[roadmap](../ROADMAP.md) with what each lacks. Issues about the whole chain rather than one
feature (small pieces, deep pockets, sculpts of millions of triangles) are listed apart, under
[Limits of the chain](#limits-of-the-chain): they bound every feature.

## The add-on: remeshing

The panel *openclare* of the Properties editor, on the tab of the modifiers, above the stack: the
blocks *Input*, *Remesh* and *Output*, then the button.

| Name | What it is | Notes |
|---|---|---|
| **Remesh** | *Remesh to Quads*, *Remesh Again*, *Stop* (or Esc, which keeps the best loops found so far), *Select Original* |  |
| **Draft** | *Draft*, beside *Remesh to Quads*: the same run with its loops left as they come, to try settings quickly; *Remesh to Quads* shows the draft first, then closes the loops | new on 7 December 2026 |
| **Remesh as a Blender modifier** | The models in the object: *Source*, *Draft* and *Refined* under the settings, shown by the modifier *openclare Show*, last in the stack; the mesh of the object is never touched, and *Apply* makes the model shown its mesh | new on 7 December 2026 |
| **Progress** | What a run shows while it goes: its stages drawn over the object (the cross field and its poles, the traces, the grid being searched), and a diagram of the stages in a corner of the viewport | new on 14 and 16 December 2026 |
| **Error reports** | An error of the add-on caught, said once in the header of the 3D viewport, with *Copy Report* and *Report on GitHub* | new on 10 December 2026 |
| **Followed curves** | *Input*: the *Mesh Overlay* whose curves the remesh follows | new on 16 December 2026 |
| **Hard edges** | *Hard Edges*, *Angle*, and the eye that shows in the viewport the edges they find |  |
| **Marked sharp** | *Marked Sharp*: the edges marked sharp on the object followed by the quads and kept hard, whatever their angle |  |
| **Painted density** | *Density* and *Factor*: a vertex group painted in Weight Paint, the quads smallest where its weight is 1; *Factor* says how many times more quads a weight of 1 gets |  |
| **Symmetry** | *Symmetry*: the quads the same on both sides of a plane of the object, X, Y or Z |  |
| **Adaptive size** | *Adaptive Size*: with a number of quads, how far their size follows the curvature, smaller where the shape bends, larger where it is flat |  |
| **Quads** | *Output: Quads*: quads only, with edge loops that follow the shape, to model, sculpt on and animate |  |
| **Decimated triangles** | *Output: Triangles*, for *Shape*: fewer triangles keeping closest to the shape, made by Blender's *Decimate* (Collapse) | follows no hard edge, curve or material, as the panel says |
| **Quad count** | *Ask For: Number*: the number of quads asked for, or its share of the faces of the object |  |
| **Quad sizes** | *Ask For: Sizes* (*Largest*, *Smallest* as a percentage of it), with *Quads per Turn* | stable by decision of Marc, 2 December 2026: the largest is the user's and the fingers are kept (#253), not measured on the bench yet (batch `analyse-sizes`); a cylinder with flat caps gets about two thirds of the quads asked round it with *Quads per Turn* (all of them with *Output: N-gons*) |
| **Quad picker** | *Quad Picker*, the eyedropper beside *Largest*: a square drawn on the face pressed, sized by dragging, its side the *Largest* on release | stable with *Ask For: Sizes*, by decision of Marc, 2 December 2026 |
| **Materials** | *Carry*: *Materials*, each quad the material under it |  |
| **Sharp edges carried** | *Carry*: *Sharp*, the edges the user marked sharp and the curves marked *Sharp*, nothing else; no crease weights |  |
| **Shading** | *Shading*: the faces of the result smooth, flat, or smooth up to the angle of the hard edges |  |
| **Shape presets** | *Shape Presets*, in the header of the panel: the settings of the shape saved under a name, *Default* and one's own |  |

## The add-on: Mesh Overlay

Curves drawn on a mesh, which follow it ([MESH_OVERLAY.md](MESH_OVERLAY.md)): the tool *Draw on
Mesh* of the 3D viewport, in Object Mode, and the panel *Mesh Overlays* of the Properties editor,
on the tab of the mesh.

| Name | What it is | Notes |
|---|---|---|
| **Several overlays** | Several Mesh Overlays to a mesh: the list, *Add Overlay*, *Remove Overlay*, rename by double click, an eye that hides the curves of one; the tools draw in the active one | new on 16 December 2026 |
| **Overlay mirror** | The *Mirror* of an overlay, X, Y or Z: the cut on the mesh, every gesture kept to one side of it, pins on it; *Draw Curve* shows the side a stroke starts on and what the cut drops | new on 5 and 11 December 2026 |
| **Draw on Mesh** | The *Draw on Mesh* tool (T), one button in the toolbar, its modes in a column beside it, in four blocks: *Select*; *Draw Curve* (with the snap, *Ridge*, *Valley*, *Edge* on the hard edges, radius on F; from an end of a curve to take it up again), *Edit Curve* (control points, handles, or the line bent; *Edge Snap* puts a point on a hard edge; V sets the type of its handles), *Ring Curve* across a limb, *Slide Curve*, *Simplify Curve*, *Delete Curve*; *Add Point*, *Extrude Point*, *Delete Point*; *Pin*, *Split*. *Points*, *Curves* and *Pins* (1, 2, 3) show the modes of what they act on. The curves are Bezier curves laid on the surface ([CURVE_EDITING.md](CURVE_EDITING.md)) | no tool redraws a stretch of a curve or picks one from an edge loop of the result yet; the curves are not counted in the sizes and the budget (#196); not kept everywhere (#44). Stable by decision of Marc, 1 December 2026, the issues named still open |
| **Select mode** | *Select*, the first mode: the keys of Blender's curves (click, Shift+click, lasso, A, G, R, S, E, X and Delete cut the curve at the points chosen, Ctrl+X dissolves them, Ctrl+click extrudes, V sets the handles); a drag selects what it moves, as Blender's tweak; 1, 2, 3 choose what a click or a lasso takes, points, whole curves or pins, as Vertex, Edge, Face; *Shortcuts* lists the keys | stable by decision of Marc, 6 December 2026 |
| **Pins** | Pins: points of curves held together where they meet, by a lasso after P, the *Pin* mode or a stroke that ends on a curve; F joins two ends; *Split* (Y) or Alt+P unpins; where curves cross with no pin, a soft pin ([PINS.md](PINS.md)) | stable by decision of Marc, 6 December 2026 |
| **Anchored curves** | The curves follow the mesh: anchored on its faces, they follow a sculpt and an edit; faces deleted in Edit Mode take what is drawn on them, cut on the rim, while *Dissolve*, *Subdivide* and *Knife* keep it | stable by decision of Marc, 6 December 2026 ([DRAW_ON_MESH.md](DRAW_ON_MESH.md)) |
| **Curves list** | The list of the curves of the active overlay, as the outliner's: per curve *Remesh With*, which takes it out of the remesh when off, its name (rename by double click), an eye that hides it; under it, the curve chosen: *Locked*, *Mark*, *Mirror* X, Y, Z across the planes of the object; *Clear*; curve objects of an older openclare told under the list, with *Convert Old Curves* |  |
| **Curve marks** | The marks *Sharp* and *Seam*: set in the header of the tools that draw, before a curve is drawn, or on the curves chosen with *Curve* > *Mark* or Ctrl E; a curve takes the colour of its mark, and the edges of the result along it are marked |  |
| **Quad rows** | The quads along the curves: a row either side, of the quad size of the project (one size: the *Largest* with *Sizes*, the edge of as many squares as *Quads*); the number of edges round a closed curve; red where a bend is tighter than a quad or a curve, a border or the curve itself runs alongside closer than one; a dot at each open end; on a result, the curves are drawn as lines alone | hard edges do not make a row red, the engine is not asked for the smaller quads a red row needs (#196). Stable by decision of Marc, 1 December 2026, the issues named still open |

## Measure: the reflection check

A measure of the quality of a remesh: where a cage will make a bad reflection once subdivided. The bench records it for every model (`bench/run.py`, the columns marked (R)), to follow the remeshing from one version to the next. The same check shows in the add-on, on the panel *Reflection Check* of the Properties editor, tab of the mesh, for an object under a Catmull-Clark *Subdivision Surface*, in Edit Mode.

| Name | What it is | Notes |
|---|---|---|
| **Reflection measure** | `openclare measure`: the reflection check of a cage, kind by kind, `--creases` | an OBJ carries no crease: without `--creases`, only borders are sharp |
| **Cage faults** | The faults of the cage, worst first, one angle each: n-gons off their plane, triangles and n-gons that pinch, poles on a curved zone, corner quads that fold or are thin; *Show the N Worst*, the tolerances, a row selects its face or vertex | new on 16 November 2026, not yet tried on a hand-made car body; the angles are measured on the cage, not on the subdivided surface |
| **Faults overlay** | The overlay of the N worst in the 3D viewport, one colour per kind | the same; not drawn while the cage is being edited, until it has been still for 0.2 s; a cage of more than about 25 000 faces is checked on demand, with *Check*; nothing is read while a move, a slide or another modal operator runs, only once it has ended; out of X-ray a fault is hidden by the cage alone (its faces hidden in Edit Mode left out), not by another object nor by what a modifier adds, the other half of a Mirror say |

## Platforms

| Name | What it is | Notes |
|---|---|---|
| **Linux** | The add-on on Linux |  |
| **Windows** | The add-on on Windows | installed and run in a Blender for Windows on 31 October 2026; stopping a run with Esc not tried there |

## The command line

`openclare remesh` and the other commands ([USAGE.md](../USAGE.md)).

| Name | What it is | Notes |
|---|---|---|
| **Remesh** | `remesh`: an OBJ remeshed into quads, `--quads` of them; `--seed` the random seed, `--notes` what the stages remark on |  |
| **Draft** | `--draft`: a run that ends soon, the first layout kept, as *Draft* | as *Draft* |
| **Settings files** | `--preset`, `--config`, `--save-config`: start from a shipped preset or a saved configuration, and save the one used |  |
| **Shape settings** | `--adaptivity`, `--crease-angle`, `--density`, `--density-contrast`, `--symmetry` |  |
| **Groups** | `--groups`: a group per input triangle (its material, say), and the group of each quad written next to the result |  |
| **Measures** | `measure` the quality of a quad mesh, `layout` its patches, `primitive` a test shape (torus, sphere, cube…) |  |

## Libraries

| Name | What it is | Notes |
|---|---|---|
| **C library** | The C library, `openclare-capi`, in each release | `quality = slow` is the standard quality through it |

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
