# Features

*[Version française](FEATURES.fr.md)*

The stable features of openclare, in the Blender add-on, on the command line and as a library.
The experimental ones, and what is left to do, are in the [roadmap](../ROADMAP.md).

State on 18 December 2026, add-on 0.44.0. The add-on has two parts: *openclare*, which remeshes,
and *Mesh Overlay*, which draws curves on a mesh. In the add-on, the experimental features carry the
icon of a flask, in red for the Alpha ones, and *Experimental Features*, in its preferences, shows
the stable features only, or up to *Beta*, or up to *Alpha*.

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

The panels *Density*, *openclare* and *Shading* of the Properties editor, on the tab of the modifiers:
*Density* says which faces are made and how large ([DENSITY.md](DENSITY.md)); *openclare* has the
blocks *Input* and *Remesh*, then the button; *Shading*, under it, says how the faces of the result
are shaded ([SHADING.md](SHADING.md)). An object openclare is not used on shows
nothing of it there: the entry *openclare* of the menu *Add Modifier* starts it. *Show openclare In*,
in the preferences of the add-on, puts the panel on the tab of the mesh (*Object Data*) or in the
sidebar of the 3D viewport (N, tab *openclare*) instead; there it is always shown. *Threads*, there
too, bounds the threads openclare computes on, to leave the machine to other work: 0, the default,
is automatic, all of them; the meshes are the same, and take longer. The × in the header
of the panel removes openclare from the object, its settings and its models with it: the mesh and the
curves drawn on it stay.

| Name | What it is | Notes |
|---|---|---|
| **Remesh** | *Remesh to Quads*, *Remesh Again*, *Stop* (or Esc, which keeps the best loops found so far), *Select Original* |  |
| **Draft** | *Draft*, beside *Remesh to Quads*: the same run with its loops left as they come, to try settings quickly; *Remesh to Quads* shows the draft first, then closes the loops; a draft the object holds already is kept, and only the refined mesh is made | new on 7 December 2026 |
| **Remesh as a Blender modifier** | The models in the object: *Source*, *Forms* when a *Detail Size* is set, *Draft* and *Refined* under the settings, shown by the modifier *openclare Show*, last in the stack; the mesh of the object is never touched, and *Apply* makes the model shown its mesh; a duplicate keeps the models and shows them where it is, and what is then made on one object leaves those of the other as they are | new on 7 December 2026 |
| **Progress** | What a run shows while it goes: its stages drawn over the object (the cross field and its poles, the traces, the grid being searched), and a diagram of the stages in a corner of the viewport, with its loops: the passes, the searches of the quantization, and the tries of a piece laid out again where its map let go of a line, each with why | new on 14 and 16 December 2026; the tries on 18 December 2026 |
| **Error reports** | An error of the add-on caught, said once in the header of the 3D viewport, with *Copy Report* and *Report on GitHub* | new on 10 December 2026 |
| **Followed curves** | *Input › Curves*: the *Mesh Overlays* whose curves the remesh follows, ticked one by one, several at once | new on 16 December 2026; several on 20 December 2026 |
| **Edges made curves** | *Computed Mesh Overlay*, a panel of its own that *Add Modifier* adds and the cross of its header removes; added once the object is set up. Three sources, each with its *Follow*: *Marked Edges* (sharp, seams), *Degrees* (sharper than an angle, measured on the source or on its *Forms*) and *Materials* (between two materials). *Compute* finds the curves without blocking Blender and can be stopped; the panel counts them and says when they are out of date; they are drawn dashed, and no tool edits them. *Apply* makes them a new Mesh Overlay, to edit. The remesh follows them, and computes them first when they are out of date. The questions of *Enable Remesh Project* add this panel and *Forms* as their answers need, and write no curve; *Skip* on the first step adds neither | the panel new on 25 December 2026; the edges made curves on 20 December 2026, in place of the settings *Hard Edges*, *Marked Sharp* and *Marked Seams*, which a file of before still has and the panel says are no longer read; a border between two materials is mostly let go on a real model (#47) |
| **Curves let go** | A remesh that cannot hold its Strict curves says so in the block *Input* until the next one: *Too many constraints for this quad size*, with what to do and the curves' names; *Openclare Inspect › Let Go* draws them on a red band, and the Loose curves a remesh made no edge along | new on 20 December 2026 |
| **Hard edges shown** | *Openclare Inspect › Inputs › Hard Edges*, with its *Angle*: the edges the conversion would make curves of, and those left out | moved from the *Input* block on 20 December 2026 |
| **Forms** | A panel of its own: *Add Modifier* adds it once the object is set up, the cross of its header removes it, its checkbox turns the Forms off and keeps them. With its *Detail Size*: the hard edges sought on the forms of the object, its shape with the details smaller than that smoothed out, and laid back on it; the forms made by the button *Forms* on a thread of their own, which *Stop Forms* interrupts, and shown by the menu *Show*; *Edit Forms* sculpts them by hand ([INSPECT.md](INSPECT.md)) | new on 20 December 2026; sculpted by hand since 21 December 2026 |
| **Density** | *Density*, a panel of its own that comes with *openclare*: the type of the faces, picked in its header, their number or their size, and *Adaptive*, which makes them smaller where the shape calls for it (*Auto*) or where a vertex group is painted (*Manual*) | the panel, new on 25 December 2026 |
| **Density shown** | *Show Density*: the size aimed at, on the object, in the colours of Weight Paint, measured without blocking Blender | new on 25 December 2026 |
| **Density made editable** | *Make Editable*: the density of *Auto* written into a new vertex group, to paint on top; its arrow picks a group of the object; *Back to Auto* goes back to the shape | stable by decision of Marc, 25 December 2026 |
| **Painted density** | *Manual*: a vertex group painted in Weight Paint, the faces smallest where its weight is 1; by number, *Factor* says how many times more faces a weight of 1 gets |  |
| **Symmetry** | *Symmetry*: the quads the same on both sides of a plane of the object, X, Y or Z |  |
| **Adaptive size** | *Adaptive Size*: by number, how far the size of the faces follows the curvature, smaller where the shape bends, larger where it is flat |  |
| **Thin parts** | *Quads Around Thin Parts*: the fewest quads round a finger or the tip of an ear, for it to keep its volume | stable by decision of Marc, 25 December 2026; the bound on size has known limits (#38); parts thinner than a quad at low budgets (#18) |
| **Quads** | *Quad Polycount*, *Quad Size*: quads only, with edge loops that follow the shape, to model, sculpt on and animate |  |
| **Even triangles** | *Triangle Polycount*, *Triangle Size*: triangles made by openclare, close to equilateral, for simulation | stable by decision of Marc, 25 December 2026; a few triangles cut through another one on 3 models of 12 ([TRIANGLES.md](TRIANGLES.md), #449) |
| **Decimated triangles** | *Decimate*: fewer triangles keeping closest to the shape, made by Blender's *Decimate* (Collapse) | follows no hard edge, curve or material, as the panel says |
| **Quad count** | The types *Polycount*: the number of quads asked for, or its share of the faces of the object |  |
| **Quad sizes** | The types *Size* (*Largest*, *Smallest* as a percentage of it), with *Quads per Turn* | stable by decision of Marc, 2 December 2026: the largest is the user's and the fingers are kept (#253; batch `analyse-sizes`, 7 December 2026: 6.3 to 6.8 quads round the thin parts at the median, on the two bodies and the ogre); a cylinder with flat caps gets about two thirds of the quads asked round it with *Quads per Turn* (all of them with *N-gons*) |
| **Quad picker** | *Quad Picker*, the eyedropper beside *Largest*: a square drawn on the face pressed, sized by dragging, its side the *Largest* on release | stable with the sizes, by decision of Marc, 2 December 2026 |
| **Materials** | Each face of the result takes the material of the surface it lies on, whatever the type | stable by decision of Marc, 25 December 2026 |
| **Sharp edges carried** | The edges along a curve marked *Sharp* are marked sharp, nothing else; an edge marked sharp on the object is carried by the curve *Marked Edges* makes of it; no crease weights | not with *Decimate*, which follows no curve |
| **Shading** | *Shading*, a panel of its own: *By Angle*, *Smooth* or *Flat*, seen at once on the draft and the refined mesh, kept by the next remesh, written into the mesh by *Apply* | the panel new on 26 December 2026; of a *SubD Cage*, an edge sharp only inside a face of the cage is no longer sharp once applied |
| **Shape presets** | *Shape Presets*, in the header of the panel: the settings of the shape saved under a name: those shipped, *Default*, *Organic*, *Hard Surface*, *Animation*, *Scan* and *Low Poly*, and one's own | values of the shipped ones chosen by reasoning on what each setting does, not tuned on the bench (#13); new on 18 December 2026 |

## The add-on: Mesh Overlay

Curves drawn on a mesh, which follow it ([MESH_OVERLAY.md](MESH_OVERLAY.md)): the tool *Draw on
Mesh* of the 3D viewport, in Object Mode, and the panel *Mesh Overlays* of the Properties editor,
on the tab of the mesh.

| Name | What it is | Notes |
|---|---|---|
| **Several overlays** | Several Mesh Overlays to a mesh: the list, *Add Overlay*, *Remove Overlay*, rename by double click, an eye that hides the curves of one; the tools draw in the active one | new on 16 December 2026 |
| **Selected edges made curves** | In Edit Mode, the menu *Edge* (Ctrl+E) and the right click menu: *New Overlay from Edges* and *Add Edges to Overlay* make *Strict* curves of the selected edges, one per run, with their *Sharp* and *Seam* marks. Blender 5.3 or later | new on 25 December 2026 |
| **Overlay mirror** | The *Mirror* of an overlay, X, Y or Z: the cut on the mesh, every gesture kept to one side of it, pins on it; *Draw Curve* shows the side a stroke starts on and what the cut drops | new on 5 and 11 December 2026 |
| **Draw on Mesh** | The *Draw on Mesh* tool (T), one button in the toolbar, its modes in a column beside it, in four blocks: *Select*; *Draw Curve* (*Snap to Hard Edges* keeps the stroke on the hard edges, those of the *Forms* when the object has some, its radius in the header; from an end of a curve to take it up again), *Edit Curve* (control points, handles, or the line bent; *Snap to Hard Edges* puts a point on a hard edge; V sets the type of its handles), *Ring Curve* across a limb, *Slide Curve*, *Pull to Hard Edges* (experimental Alpha, in the column only while those are shown: a brush that pulls the curves under it onto the hard edges), *Simplify Curve*, *Delete Curve*; *Add Point*, *Extrude Point*, *Delete Point*, *Dissolve Point*; *Pin*, *Split*. *Points*, *Curves* and *Pins* (1, 2, 3) show the modes of what they act on. The curves are Bezier curves laid on the surface ([MESH_OVERLAY.md](MESH_OVERLAY.md)) | no tool redraws a stretch of a curve or picks one from an edge loop of the result yet; the curves are not counted in the sizes and the budget (#196); not kept everywhere (#44). Stable by decision of Marc, 1 December 2026, the issues named still open |
| **Select mode** | *Select*, the first mode: the keys of Blender's curves (click, Shift+click, lasso, A, G, R, S, E, X and Delete cut the curve at the points chosen, Ctrl+X dissolves them, Ctrl+click extrudes, V sets the handles); a drag selects what it moves, as Blender's tweak; 1, 2, 3 choose what a click or a lasso takes, points, whole curves or pins, as Vertex, Edge, Face; *Shortcuts* lists the keys | stable by decision of Marc, 6 December 2026 |
| **Pins** | Pins: points of curves held together where they meet, by a lasso after P, the *Pin* mode or a stroke that ends on a curve; F joins two ends; *Split* (Y) or Alt+P unpins; where curves cross with no pin, a soft pin ([MESH_OVERLAY.md](MESH_OVERLAY.md)) | stable by decision of Marc, 6 December 2026 |
| **Anchored curves** | The curves follow the mesh: anchored on its faces, they follow a sculpt and an edit; faces deleted in Edit Mode take what is drawn on them, cut on the rim, while *Dissolve*, *Subdivide* and *Knife* keep it | stable by decision of Marc, 6 December 2026 ([MESH_OVERLAY.md](MESH_OVERLAY.md)) |
| **Curves list** | The list of the curves of the active overlay, as the outliner's: per curve *Remesh With*, which takes it out of the remesh when off, its name (rename by double click), an eye that hides it; under it, the curve chosen: *Follow* (*Strict* or *Loose*), *Mark*, *Mirror* X, Y, Z across the planes of the object; *Clear*; curve objects of an older openclare told under the list, with *Convert Old Curves* |  |
| **Curve marks** | The marks *Sharp* and *Seam*: set in the header of the tools that draw, before a curve is drawn, or on the curves chosen with *Curve* > *Mark* or Ctrl E; a curve takes the colour of its mark, and the edges of the result along it are marked |  |
| **Quad rows** | The quads along the curves, on an object with a Remesh Project: a row either side, of the quad size of the project as the engine reads it from the shape, smaller in bends and round thin parts (one size until it is read: the *Largest* by size, the edge of as many squares as *Quads* by number); the number of edges round a closed curve; red where a bend is tighter than a quad or a curve, a border or the curve itself runs alongside closer than one; a dot at each open end; on a result, the curves are drawn as lines alone | hard edges do not make a row red, the engine is not asked for the smaller quads a red row needs (#196). Stable by decision of Marc, 1 December 2026, the issues named still open |

## Platforms

| Name | What it is | Notes |
|---|---|---|
| **Linux** | The add-on on Linux |  |
| **Windows** | The add-on on Windows | installed and run in a Blender for Windows on 31 October 2026; stopping a run with Esc not tried there |

## The command line

`openclare remesh` and the other commands ([USAGE.md](../USAGE.md)).

| Name | What it is | Notes |
|---|---|---|
| **Remesh** | `remesh`: an OBJ remeshed into quads, `--quads` of them; `--seed` another draw of the engine's random choices, for another layout of the quads (two seeds may give the same mesh), `--notes` what the stages remark on |  |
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
