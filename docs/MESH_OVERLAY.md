# Mesh Overlay: curves anchored on a mesh and pinned on each other

*[Version française](MESH_OVERLAY.fr.md)*

## Summary

Add to the data of a curve (a list of points, each with two handles) two things, both stored as
ordinary point attributes:

1. **A surface anchor per point**. An **anchor** is a reference point defined by barycentric
   coordinates on a face of a mesh (§1.2.1). Positions follow the surface when it deforms, without UVs, and are found
   again when its faces change.
2. **Pins between curves**: two or more points of different curves held as one place, kept when any
   of them moves; where two ends meet, the curves fuse instead (one connection rule, P3).

We call the result a **Mesh Overlay**: ordinary curves, anchored on a surface, pinned on
each other. A mesh may carry several. The gestures that draw and edit them are **Draw On Mesh**
(DOM), the name the whole proposal had first; its use cases keep their ids `DOM-nn`. It turns a set of strokes drawn on a model into a graph whose regions are
patches, a common base for retopology, masks, procedural graphs and painting without UVs.

The proposal has two parts: the **structure** (part 1: the data, its invariants, how it is
evaluated) and the **interaction** (part 2: the gestures that draw and edit it, at the keyboard and
with a pen, and what the artist sees).

## Motivation

Drawing on a model is common (strokes on a surface, retopology tools), but what is drawn
is not *held* by the model:

- **It does not follow the model.** A stroke projected on a surface is stored as 3D positions; sculpt
  the model and the stroke is left in the air or inside. Re-projecting by nearest point loses
  tangential motion: twist a sphere and nearest points do not move at all.
- **Curves do not hold each other.** An end drawn onto another curve, or a crossing of two curves, is
  so only by geometry; move one curve and the junction breaks. Graph-shaped drawings (layouts,
  cages, patch borders) cannot be edited as graphs.
- **What exists is partial.** Binding vertices to faces by index is lost when the faces change. Face
  groups partition a sculpt, but along mesh edges, a staircase at the mesh resolution.

## Applications

- **Retopology**: strokes as patch borders, regions filled with quads (by patterns, or by a global
  quad remesher constrained by the strokes).
- **Masks and regions**: closed regions as smooth borders independent of the mesh resolution, turned
  into face groups or masks on demand.
- **Painting and decals without UVs**, guides for rigging and animation that follow the model.

# Part 1 · Structure

## 1.1 Terms

A **curve** is a Bezier curve laid on the surface; its **points** are its control points, each with
two **handles**; its **line** is the curve on the surface. An **end** is the first or last point of an
open curve, an **inner point** any other. Curves live in **Mesh Overlays** (in short, overlays),
several to a mesh, one of them active: the one the tools draw in.

A **pin** holds two points or more of different curves at one place. A **hard pin** is made by the
user and kept in the file; a **soft pin** is a crossing of two curves that no hard pin holds (P4).

A **mirror**, its **cut** and a **mirror pin** are defined by M1 and M3.

## 1.2 Data model

All on the point domain of the curve data, so layers, drawings, procedural graphs and the attribute
API keep working unchanged:

| Attribute | Type | Meaning |
|---|---|---|
| `position` | float3 | as now; for an anchored point, the last position evaluated from the anchor (kept: it re-anchors the point when the faces change) |
| `surface_face` | int | the face (or triangle, see Q1) of the surface the point lies on; −1: not anchored |
| `surface_bary` | float2 | barycentric coordinates in that triangle (the third is 1 − u − v) |
| `id` | int | a stable point id, unique in the drawing, never reused (a conventional `id` attribute) |
| `pin_kind` | int8 | 0 none, 2 pinned (1 is kept free) |
| `pin_target` | int | the `id` of the next point of its pin, round a cycle (A → B → A for two, A → B → C → A for three) |
| `mirror_axis` | int8 | 0 none; 1, 2, 3: the point is held on the mirror plane across X, Y, Z (a mirror pin, M3) |

The surface is an object stored with the curves (one per drawing or layer). Handles of Bezier points, when anchored, are read in the frame of their triangle so
they turn with it.

**Pins as point attributes** keep the change to one domain. A point holds at most one pin; three
curves through one point are pinned as one cycle (A → B → C → A). A point on a curve is never pinned
to the curve itself: a control point is put on the curve there, and the two points are pinned. If
that proves too narrow, a separate pin domain is the alternative (Q3). Soft pins are not stored.

### 1.2.1 The barycentric anchor

An anchored point is a place in a **triangle**, written with **three weights**, one per corner: `P = wA·A + wB·B + wC·C`, with `wA + wB + wC = 1`. Each weight is the area of the small triangle opposite its corner (P joined to the two other corners), divided by the whole area, so a point at a corner has weight 1 there and 0 elsewhere, and a point in the middle has three positive weights. Only two weights are stored, `u = wB` and `v = wC`, because `wA = 1 − u − v` (the same point is `A + u·AB + v·AC`). Example: in the triangle A(0,0), B(4,0), C(0,3), the point P(1,1) has `wA = 0.42`, `wB = 0.25`, `wC = 0.33`, which add up to 1. A point outside the triangle has a negative weight (Q(5,1) gives `wA = −0.58`, `wB = 1.25`, `wC = 0.33`): that is how a point is known to be out.

Because the weights belong to the corners, not to the position, a point follows its triangle: move or deform the corners and `P` is recomputed from the same weights, with no search. This is what lets positions follow a sculpt without UVs.

**Anchoring a position.** Drawing gives a position, not weights:

1. A nearest-point search on the surface gives the closest place to the position, and the **face** it is on.
2. A face with more than three sides is already split into triangles by the mesh (a convex quad along the diagonal between its vertices 0 and 2, a quad concave at a vertex along the diagonal through that vertex, an n-gon into several triangles; as Blender splits them). Every triangle of that face is tried: the point is projected on the plane of the triangle and its three weights are computed.
3. The triangle kept is the one where the **smallest of the three weights is the largest**, that is, where the point is the most inside. On a quad, a point inside one triangle has a negative weight in the other, so the first wins (example: with vertex 0 at (0,0) and vertex 2 at (4,4), the point (3,1) has weights 0.25, 0.50 and 0.25 in triangle (0,1,2), and one weight of −0.50 in triangle (0,2,3)).
4. The point is put back on that triangle, `P = wA·A + wB·B + wC·C`, so what is stored lies exactly on it. Weights are not clamped to [0, 1] after that. A degenerate (flat) triangle gets weights 0.

No corner is chosen: A, B, C are the corners of the winning triangle, in the order the mesh gives them. The face number kept beside them (§1.4, deleted faces) is only used to know whether the face has been deleted.

## 1.3 Invariants

- **P1.** A pin holds two points or more, never two points of one curve.
- **P2.** Only points are pinned. A point and a curve: a point is put on the curve where the first is
  nearest, then the two points are pinned.
- **P3.** Two points brought together follow one connection rule, whatever the gesture:

  | A | B | Result |
  |---|---|---|
  | an end | an end of another curve | the two curves fuse into one (at the same place, one point; apart, a segment) |
  | an end | the other end of its own curve | the curve closes (at the same place, one point; apart, a segment) |
  | an end | an inner point of another curve | a pin (apart, the curve of the end first goes on to B) |
  | an inner point | an inner point of another curve | a pin (apart, a new curve first goes from A to B, pinned to A) |
  | two points of one curve, not its two ends | | refused |

  A curve taken by a gesture (a lasso through it, a drop or an extrusion on its line, a crossing) first
  gets a point there, an inner point; the rule then applies to it.
- **P4.** A hard pin is kept in the file and holds through edits, sculpts and re-anchoring. A soft
  pin is shown, not kept.
- **P5.** A collection of points brought together at once (a lasso, P, F on more than two points)
  is resolved in one order, whatever the order of its points and curves:
  1. one point per curve is kept, the one nearest the middle of the points taken (P1), save the two
     ends of one curve;
  2. a point is put on each curve taken without a point (P2), and every point goes to one place;
  3. the two ends of one curve close it;
  4. the ends left, of different curves, fuse two by two, in the order of their curves;
  5. what is left (the points fused or closed, the inner points, an end alone) is pinned as one pin.

  Two ends and a curve: the ends fuse, then the point fused is pinned on the curve.
- **M1.** A **mirror** is the plane through the origin of the object across its X, Y or Z axis. Its
  **cut** is the line where the plane cuts the mesh. With no axis set, the mirror follows the remesh's
  Symmetry, else the first Mirror modifier of the object shown in the viewport, until its lit button
  turns it off. The curves are drawn on one side of the plane, the **side drawn on**: set, *Draw +X*
  in the header flipping it, or by itself the side holding most of the curves, else most of the mesh
  as modelled, the half a Mirror modifier mirrors, else +. With a mirror on, the cut is drawn in the
  colour of the axis, the side drawn on tinted in that colour while the tool is, and the image of each
  curve across the plane (2.3).
- **M2.** No curve crosses the cut: every gesture is clipped there, and no curve starts on the side of
  the images. A curve stays on its side, the side it lies on, or for a curve being made, the side drawn on.
  A point a gesture takes beyond the cut lands on it, at its nearest place, and is pinned there (M3); a
  stroke that crosses the cut is cut there, and its parts beyond are dropped.
- **M3.** A **mirror pin** holds a point on the cut: moved, the point slides along the cut; an end held
  there leaves the plane square to it, so that the curve and its image meet without a kink. A pin (P1)
  holding a point on the cut is held there as a whole. Unpin (DOM-20) takes a mirror pin away. With
  the mirror off, mirror pins are kept, not imposed, and hold again when it is turned on.

### 1.3.1 Pins, T junctions and patches

A pin exists to make **T junctions**. In a T, the end of one curve rests on the inside of another, like the stem of a T on its bar. The two curves are then not joined by position only: the end is **pinned** to a point of the other curve (P2 puts a point there if the bar has none), so moving the bar moves the stem's end, and moving the end along the surface moves that point of the bar. A crossing of two curves, an X, is held the same way by a pin between one point of each.

Why it matters: a **patch** is a region of the surface closed by curves, and the curves that bound it are not all drawn from corner to corner. A curve starting from the side of another is how a region is split into two, or how a border is added in the middle of a big one. Without T junctions, every border would have to be one curve running from one corner of its patch to the next, and cutting a patch would mean redrawing curves. With them, a drawing is a **graph**: its nodes are the pins (T and X) and the free ends, its edges are the pieces of curve between nodes, and its closed regions are the patches. Because the junctions are held by pins, not by positions, the graph stays closed while curves are moved, sculpted or re-anchored (P4), and a patch is still a patch afterwards.

Hence the connection rule of P3: an end on an inner point is exactly a T, so it is a pin and not a fusion; two ends meeting are the continuation of one curve, so they fuse.

## 1.4 Evaluation

- **The surface deforms, faces unchanged** (a deformation that keeps the faces: sculpting, blend shapes (morph targets), skeletal animation): each
  anchored point is evaluated from its triangle; Bezier segments are laid on the surface between
  anchored controls (the planar cubic rolled on the mesh across its triangles).
- **The faces change** (mesh regeneration tools, such as remeshing and subdivision), detected by a key of the topology (counts and a
  checksum of the corner vertices): each point is re-anchored at the nearest place to its stored
  `position`, then its face and barycentric coordinates are computed again. There is one way, no
  second "projected" mode.
- **What is drawn on faces deleted goes with them**, as a drawing goes with
  a piece cut out of a sheet, at the end of the editing action. Each face carries a hidden
  number (a per-face integer), which the mesh editing tools copy to the faces cut from it and
  which goes with it; each anchored point keeps the number of its face. A point whose face number
  is no longer the mesh's went with its face, unless a face facing as its face did lies under it
  within a tenth of the object's size, not ending there (a Dissolve keeps one number of the faces it
  merges, and lays a curved region flat). Whatever deleted the faces, and whatever the size of the
  hole, a whole part, or the top of a thin plate. The curve is cut on the rim of what is left, where
  its line leaves it: a control point is put there (the segment split by de Casteljau, its shape
  kept), on the side the face faced. As Delete cuts a curve at its points (DOM-15), a closed curve
  opens there, an open one falls in pieces, each a curve of its own; a curve all on the faces
  deleted, or a piece under two points, is removed. The points left keep their pins. A mesh that
  lost the numbers falls back on the rim: a point goes if it hangs over a hole.
- **Pins are imposed after anchoring**: the points of a pin are moved together, and each point
  pinned on the cut is put back on it. A pin goes with any point it ties.

### 1.4.1 Rolled Bezier segments

A segment between two anchored control points is not projected and not interpolated between anchors. It is a Bezier curve drawn on a **flat sheet**, and the sheet is **rolled** over the mesh without slipping, like a wheel on a road. On a part of the mesh that unfolds flat (two faces of a cube), the result is exactly the Bezier of the unfolded faces. On a curved mesh it is the closest the surface allows. Projecting onto the nearest faces the Bezier of the same four points in space would not do this: across the edge of a box that curve goes through the air, and its neighbouring samples can land on faces far apart.

**What a segment is made of.** Two control points, each with a place on the mesh (§1.2), two handles and a flag, *corner*. The handles are stored as points in space and read as vectors from the control point, then **flattened into the plane of that control point's triangle**, so they are tangent vectors. A control point on an edge or a vertex of the mesh, as one snapped to a hard edge, lies on several triangles: each handle is read in the one whose plane holds it best, the face it goes into, and a handle dragged there ends under the mouse. With the flag off, the two handles of a point stay opposite. The four points of a cubic are then the start, the start plus its right handle, the end plus its left handle, and the end.

**Rolling.**

1. *Sheet.* Take a frame in the plane of the start's triangle and write the four points in it: the start at the origin, the handle flattened, and a first guess for the end and the far handle (the chord laid in the plane).
2. *Steps.* Cut the planar cubic into short steps. Each one is walked on the mesh as a geodesic step (§1.4.2), from where the last ended, in the direction it has in the frame carried along with the walk. At each edge crossed, the next triangle is turned about the shared edge and the frame turns with it.
3. *Shooting.* The walk usually misses the end control point. The miss, read in the frame carried to the end, is added to the planar end, and the segment is rolled again, until it ends on its control point and arrives along its handle. The best round is kept.
4. *What is left.* A vertex whose angles do not add up to 360° (every vertex of a sphere) makes the walk jump a little, so a small rest remains; it is spread along the segment.

A flat mesh needs no shooting. On a hinge between two faces the rolled curve is the planar curve folded.

**Where the walk meets a border.** If a handle carries the curve past a border of the mesh, the handles are drawn in (halved, up to 8 times) until the curve stays on the mesh. A border met by the curve itself, a hole in the mesh, or a second separate piece in the way, still tears the segment (when the miss stays above 1% of the distance between its two control points and above half a step of the line, or when a border stopped the walk). Vertices at the very same place are one for the walk: a mesh split along its seams, as many imported ones are, has no border there. There is no second way of laying a line: a torn segment is not made up from the curve in space. The edit that made it is refused, and the curve stays as it was.

**The curve is not a geodesic.** Each step is; the curve is the Bezier of the sheet rolled over the mesh. The more steps, the closer the two.

### 1.4.2 Geodesic steps

A Bezier segment between two anchored points is laid on the surface in many short steps (rolled, §1.4.1). Each step is a **geodesic**: the straightest line a surface allows, going neither left nor right *on the surface*. The curve is not a geodesic, only its steps are.

**On a triangle mesh.** A triangle is a piece of plane, so inside it the geometry is ordinary: straight lines, lengths, angles. A step has a length `L` and a direction `d` in the plane of the current triangle. It goes straight to the first edge, at distance `t`. The next triangle is then turned about that shared edge until it lies in the plane of the first, and the step goes on in the same direction for `L − t`. A geodesic is exactly a path that is one straight line once the triangles it crosses are unfolded this way. Only the strip crossed is unfolded, by rotations: no length or angle changes. This is not a UV unwrap, and no part of the mesh outside the strip is ever flattened.

**At a vertex.** A step that ends exactly on a vertex crosses no edge, and several faces meet there. Go round the vertex over its faces. Each has a corner angle `θᵢ = acos(uᵢ · uᵢ₊₁)`, where `uᵢ` and `uᵢ₊₁` are the unit vectors of its two edges leaving the vertex. Their sum is the total angle `Θ`: 360° on a flat part, 270° at the corner of a cube, more than 360° at a saddle. On a flat part, "straight on" means the angle on the left of the path equals the angle on the right, 180° each. At a vertex the same sentence is kept: each side gets `Θ / 2` (the *straightest path* of Polthier and Schmies). Then:

1. The step arrives in face `a`; the ray back to where it came from makes the angle `φ` with the edge `uₐ`. Its position round the vertex is `α_in = θ₀ + … + θₐ₋₁ + φ`.
2. It leaves at `α_out = α_in + Θ / 2`, modulo `Θ`. The exit face `m` is the one with `θ₀ + … + θₘ₋₁ ≤ α_out < θ₀ + … + θₘ`, and `ψ = α_out − (θ₀ + … + θₘ₋₁)` is the angle inside it.
3. The new direction, in the plane of face `m`, is `cos ψ · uₘ + sin ψ · wₘ`, where `wₘ` is the unit vector of that plane perpendicular to `uₘ`, pointing into the face. The step goes on along it for the length it has left.

Worked case: five faces of 60° meet at a vertex, so `Θ = 300°`. A step arrives in face 0 at `φ = 20°`, so `α_in = 20°`. It leaves at `α_out = 20° + 150° = 170°`. Face 2 covers 120° to 180°, so it exits into face 2, `ψ = 50°` from its edge. Going round the other way gives `20° − 150° = −130°`, which is also 170° modulo 300°: nothing depends on how the mesh is numbered or which side is called left.

The normal of the vertex is not used. Flattening the direction onto the plane perpendicular to the mean normal exits in the same face in this case but at 58.7° instead of 50°; it is exact only for symmetric directions.

On a part that unfolds flat (`Θ = 360°` at every vertex inside), the result is exactly the Bezier of the unfolded sheet. Near a vertex where `Θ ≠ 360°` no flat sheet is exact, so the walk is corrected afterwards and leaves a small rest.

## 1.5 Operations

- Drawing tools: place on surface *and* anchor (today a stroke projected on a surface keeps only positions and forgets where it lies); a stroke
  connects where it crosses another curve and where an end stops on one, by the connection rule (P3),
  shown under the mouse before the release.
- Edit: moving a pinned point moves the other points of its pin; delete and dissolve keep pins
  consistent through `id`.
- Operators: Anchor to Surface, Re-anchor, Clear Anchors, Pin, Unpin.
- Procedural graphs: read the anchor fields; a node that gives the graph of a drawing (nodes at pins and
  crossings, edges between them, closed regions as face groups or masks).

## 1.6 Edge cases

- **Undo**: anchors and pins are attributes of the curves, restored with them; the surface mesh is
  another object, so undoing a deformation of the surface without the curves leaves them re-evaluated, which is
  idempotent.
- **Procedural changes of the surface**: anchor on the mesh as evaluated (what the artist sees) or on
  the original it is made from (what editing changes)? See Q2.
- **Subdivision levels**: changing the level changes the faces; anchoring on the base mesh would avoid it (Q4).
- **Shared or linked surface meshes**: one anchor table per drawing; several drawings may anchor on
  one mesh.
- **Cost**: nothing runs while the faces stay the same beyond evaluating anchored points; after a
  topology change, a pass over the faces (key, BVH) plus one nearest query per point, lazily.

# Part 2 · Interaction

The interaction keeps the name **Draw On Mesh**, **DOM**, in every program. The gestures below are
one proposal for every program that draws the curves of a Mesh Overlay, as a tool or as a mode of
its own.
Each case is a dialogue between the USER and the SYSTEM, in the Unified Process format. Gestures that
do the same thing are one case: a step names them joined by **OR**.

## 2.1 Rules for every case

- **R1.** The wheel and the middle button turn, pan and zoom the view in every state, even during a
  gesture.
- **R2.** The keys of the curves (G, R, S, E, F, V, X, Ctrl X, Y, A, P…) work whatever tool is lit; no
  key of the curves falls through to the object. A tool has no key of its own: only a plain left press
  or click belongs to the tool lit; with a key held (Shift, Ctrl, Alt), it is a key of the curves, in
  every tool. The settings of a tool are in its header. One exception, as in Sculpt Mode: in *Draw Curve* and
  *Pull to Hard Edges*, F sets the radius of the circle round the mouse, the snap's or the brush's; the mouse
  moved from its centre sizes it, its radius written in it, a click keeps it, Esc puts it back.
- **R3.** Everything happens on the surface as the viewport shows it; a place off the model is
  refused or skipped.
- **R4.** Esc OR the right button cancels any gesture and puts everything back, removing what it made.
  During a gesture the status bar shows its keys.
- **R5.** Before a click, the tool lights what it would take and writes its word beside the mouse
  ("Delete", "Add Point", "Pin"…). A click acts on release, so a press dragged away gives up.
- **R6.** A gesture that does nothing says why, in the status bar.
- **R7.** A point, a handle or a line is taken within 12 pixels of the mouse.
- **R8.** What a gesture makes becomes the selection.
- **R9.** No gesture waits for a second click.
- **R10.** One gesture is one undo step, named after it; a change of selection is a step.
- **R11.** A curve that cannot be laid where a gesture puts it stays where it last could, and the
  SYSTEM says so (R6).
- **R12.** The tools work on one kind of thing at a time, as Vertex, Edge and Face in Edit Mode:
  **Points**, **Curves** or **Pins**, picked in the header OR with 1, 2, 3, *Points* by default. A
  click, a lasso and Select All take control points (*Points*), whole curves (*Curves*: a point or the
  line clicked, a curve the lasso touches) or pinned points only (*Pins*). The column shows *Select*
  and *Draw* always, then the tools of the kind picked (2.2); a tool the new kind does not show gives
  way to *Select*. Changing the kind keeps what is selected; the keys of the curves work in every
  kind, on what is selected (R2). The other tools' clicks stay on what they press. A drag selects
  what it deforms, unless it is selected already, as Blender's tweak: the curve whole for its line,
  for *Slide* and in *Curves*, else the point pressed.
- **M4.** An end brought within R7's 12 pixels of the cut snaps onto it and is pinned there (M3); a
  lasso round a point and a stretch of the cut pins the point on the cut.

## 2.2 Tools

The tools, in this order, grouped by what they act on: **Select** (the default, lit whenever the
tools are taken); the curves: **Draw**, **Edit Curve**, **Ring**, **Slide**, **Simplify**, **Delete
Curve**; the points: **Add Point**, **Extrude**, **Delete Point**, **Dissolve Point**; the pins: **Pin**, **Split**. The
column shows *Select* and *Draw*, then the curves' tools, the points' or the pins', as the kind
picked in the header says (R12). *Select* is the gestures of the curves without a tool of their own:
a click selects, a drag moves what it presses, a drag from nothing draws a lasso, and every key of
the curves works (R2). Each tool shows its settings in the header; the header of *Select* also holds
the buttons a pen needs in place of
keys (Set, Extend, Subtract; Move, Rotate, Scale; the menus Select and Curve; Mirror X, Y, Z).

## 2.3 Visual feedback

| What the SYSTEM shows | When | Case, rule |
|---|---|---|
| The curves over the mesh, the active layer in colour, the others faded; hidden layers not drawn | always | DOM-01, DOM-23 |
| The handles of a selected point | a point selected | DOM-06 |
| A curve selected whole: a wide band of the selection colour under its line, lighter for the active one | a whole curve selected | DOM-25, R12 |
| A ring on each pinned point, also on a selected one | always | DOM-21 |
| A pale dot at a soft pin | two curves cross where no hard pin holds them | DOM-18, P4 |
| What a click would take, lit, and its word beside the mouse | before a click | R5 |
| A ring at each place a stroke will connect, with "Pin", "Fuse" or "Mirror"; at its start, "Close" | during a stroke | DOM-03, DOM-24 |
| The snap radius round the mouse | a stroke kept on a hard edge | DOM-04 |
| The circle of the brush round the mouse | in *Pull* | DOM-26 |
| The closed curve a ring would make, or why there is none | during *Ring* | DOM-05 |
| The cut in the colour of the axis, the side drawn on tinted in that colour, and the image of each curve across the plane | the mirror on; the tint while the tool is | DOM-24 |
| The keys of the gesture under way | during a gesture | R4 |
| Why a gesture did nothing, or a curve could not be laid | after the gesture | R6, R11 |
| How many points were lost with their faces | after the mesh changed | DOM-22 |
| No number on the curves (the edges round a curve are counted in the list of the curves) | always | — |
| A tool greyed, with the reason | the active object is not a mesh | DOM-01 |

## 2.4 Index

| Id | Case | Gestures |
|---|---|---|
| DOM-01 | Start drawing on a mesh | tool OR mode |
| DOM-02 | Choose a tool | toolbar OR Shift Space; back: lit tool OR Esc |
| DOM-03 | Draw a curve | Draw, drag |
| DOM-04 | Keep a stroke on a hard edge | header of *Draw* |
| DOM-05 | Ring a limb | Ring, drag |
| DOM-06 | Select | click; Shift+click; line click OR L; Ctrl L; A, Alt A, Ctrl I |
| DOM-07 | Select by lasso | drag from nothing |
| DOM-08 | Move, rotate, scale the selection | drag a point OR G; R; S |
| DOM-09 | Reshape a segment | drag a handle OR the line |
| DOM-10 | Slide a curve | Slide, drag |
| DOM-11 | Set the handle type | V |
| DOM-12 | Insert a point | Alt+click OR Add Point click |
| DOM-13 | Extrude | Ctrl+click OR E then click OR Extrude tap |
| DOM-14 | Join, close | F OR Ctrl P; close: F OR Alt C |
| DOM-15 | Delete, dissolve | X OR Delete; Ctrl X; Delete Point click; Delete Curve click |
| DOM-16 | Simplify a curve | Simplify, click |
| DOM-17 | Pin by dragging a point | Pin, drag |
| DOM-18 | Pin a crossing | Alt+click OR lasso round it |
| DOM-19 | Pin by lasso | P OR drag from nothing in Pin |
| DOM-20 | Unpin, split | Y OR Split click; unpin only: Alt P |
| DOM-21 | Drag a pinned point | as DOM-08 |
| DOM-22 | Curves follow the mesh | (system) |
| DOM-23 | Manage Curve Layers | Properties |
| DOM-24 | Draw with a mirror | header *Mirror* X, Y, Z; every gesture clipped |
| DOM-25 | Choose what to select | header *Points*, *Curves*, *Pins* OR 1, 2, 3 |
| DOM-26 | Pull curves onto the hard edges | Pull, drag over the curves |

## 2.5 Keyboard and pen

Each action with its gesture at the keyboard (a key, or a click with a modifier held) and with a pen
alone (a tool of the toolbar or a button of the header, then a tap or a drag; no key held). "Header"
is that of *Select* (2.2).

| Action | Keyboard | Pen | Case |
|---|---|---|---|
| Choose a tool | Shift Space | tap in the toolbar | DOM-02 |
| Work on points, curves, pins | 1, 2, 3 | header *Points*, *Curves*, *Pins* | DOM-25 |
| Draw a curve | — (Ctrl+click from a point, E) | *Draw*, drag | DOM-03 |
| Keep a stroke on a hard edge | — | header of *Draw* | DOM-04 |
| Set the snap radius | — | header of *Draw* | DOM-04 |
| Ring a limb | — | *Ring*, drag | DOM-05 |
| Select a point; a whole curve | click; click on its line | tap; tap on its line | DOM-06 |
| Add to, take from the selection | Shift+click | header *Extend*, *Subtract*, then tap | DOM-06 |
| Select all; none | A; Alt A, click on nothing | header menu *Select*: All; None, tap on nothing | DOM-06 |
| Select linked, invert | L, Shift L, Ctrl L, Ctrl I | header menu *Select*: Linked, Invert | DOM-06 |
| Select by lasso; add; take away | drag from nothing; Shift; Ctrl | drag from nothing; header *Extend*; *Subtract* | DOM-07 |
| Move | drag a point; G | drag a point | DOM-08 |
| Rotate, scale | R, S | header *Rotate*, *Scale*; a tap keeps | DOM-08 |
| Reshape a segment, a handle | drag the line, a handle | *Edit Curve*, drag | DOM-09 |
| Snap to Hard Edges | Ctrl held while dragging turns it the other way | header of *Edit Curve* | DOM-08 |
| Radius of the snap, of the brush | F, then the mouse; a click keeps it | header of *Draw Curve*, of *Pull* | R2 |
| Slide a curve | — | *Slide*, drag | DOM-10 |
| Pull curves onto the hard edges | — | *Pull*, drag | DOM-26 |
| Set the handle type | V | header: *Handle Type* | DOM-11 |
| Insert a point | Alt+click | *Add Point*, tap | DOM-12 |
| Extrude from a point | Ctrl+click; E | *Extrude*, tap a point, then tap on | DOM-13 |
| Join two curves; close one | F, Ctrl P; Alt C | *Pin*, drag an end onto the other; header menu *Curve*: Toggle Cyclic | DOM-14 |
| Delete points (cut the curve) | X, Delete | *Delete Point*, tap | DOM-15 |
| Dissolve points (keep the line) | Ctrl X | *Dissolve Point*, tap | DOM-15 |
| Delete a curve | — (all its points, X) | *Delete Curve*, tap | DOM-15 |
| Simplify a curve | — | *Simplify*, tap | DOM-16 |
| Pin two points, a point on a curve | P (lasso); Alt+click a crossing | *Pin*, drag onto a point or a curve; lasso | DOM-17 to DOM-19 |
| Unpin | Alt P; Y on a pinned point | *Split*, tap a pinned point; header menu *Curve*: Unpin | DOM-20 |
| Split a curve in two at a point | Y | *Split*, tap a point; header menu *Curve*: Split | DOM-20 |
| Mirror | header *Mirror* X, Y, Z; *Draw +X* flips the side drawn on | header *Mirror* | DOM-24 |
| Cancel a gesture | Esc, right button | the pen's side button (right button) | R4 |

## 2.6 Use cases

### DOM-01 · Start drawing on a mesh

1. USER makes a mesh active and takes the *Draw On Mesh* tool OR mode.
2. SYSTEM draws the curves of the mesh over it, the active layer in colour, and lights the tool
   *Select*.

- 1a. The active object is not a mesh: the tool or mode is greyed, with the reason.

### DOM-02 · Choose a tool

1. USER clicks a tool, OR picks it from the list Shift Space opens.
2. SYSTEM lights it and shows its settings in the header.

- 1a. USER clicks the lit tool, OR presses Esc out of a gesture: SYSTEM goes back to *Select*.

### DOM-03 · Draw a curve

1. USER, in *Draw*, presses on the model and drags.
2. SYSTEM draws the stroke on the surface; the point that draws follows the mouse on a rope, which
   leaves out the shake of the hand. Before the release, SYSTEM rings each place the stroke will
   connect (a crossing with another curve, an end on a curve), with the word of the connection rule,
   "Pin" or "Fuse" (R5, P3). It judges under the mouse, not at the point that lags on the rope: the
   stroke as if it went on to the mouse; a release there takes the stroke on to the mouse.
3. USER drags back along the stroke: SYSTEM erases it back to there.
4. USER releases.
5. SYSTEM fits a Bezier curve to the stroke, lays it on the surface, adds it to the active layer
   (made if there is none) and selects it. It pins the new curve at each crossing with another curve,
   and where an end stops on a curve, snaps it there and pins it (P2).

- 1a. The press is off the model: SYSTEM says "Draw on the model".
- 1b. The press is near an open end: SYSTEM takes that curve up from there.
- 2a. The stroke comes back near its start: SYSTEM rings the start, filled with "Close" when the mouse
  is on it; a release there closes the curve.

### DOM-04 · Keep a stroke on a hard edge

Alpha: the snap heaps points and slows Blender down yet, so it is shown, with the icon of the
experimental features in red, only while the Alpha ones are; hidden, it is off, in Draw and in Edit
alike.

1. USER, in *Draw*, turns on *Snap to Hard Edges* in the header, and sets the snap radius.
2. SYSTEM keeps the drawing point on the hard edge nearest it within the snap radius, drawn round the
   mouse, and turns at the corner where two hard edges meet.

- 2a. The host finds hard edges of its own (openclare: on the *Forms*): SYSTEM keeps to those, and to
  the edges marked sharp and the borders, in place of the folds of the mesh.

### DOM-05 · Ring a limb

1. USER, in *Ring*, drags a line across a limb.
2. SYSTEM shows the closed curve the plane of the view cuts round the limb, or why there is none.
3. USER releases: SYSTEM adds that curve, closed.

### DOM-06 · Select

1. USER clicks a point: SYSTEM selects it alone and shows its handles.
2. USER Shift+clicks another: SYSTEM adds it, or takes it away if it was selected.

- 1a. USER clicks the line of a curve, OR points at it and presses L: SYSTEM selects every point of
  that curve (a click: alone; L: added to the selection).
- 1b. USER Shift+clicks the line, OR points at it and presses Shift+L: SYSTEM switches the points of
  that curve in or out of the selection.
- 1c. USER presses Ctrl L: SYSTEM selects every point of the curves that hold a selected point.
- 1d. USER clicks on nothing, OR presses Alt A: SYSTEM selects none.
- 1e. A selects all, Ctrl I inverts.
- 1f. With a pen, no key held: the header's buttons **Set**, **Extend**, **Subtract** (those of
  Blender's select tools) say what a tap and a lasso do: a new selection, added to it, taken from it;
  Shift and Ctrl held still add and take away. The header's menu **Select** has All, None, Invert and
  Linked (Ctrl L).

### DOM-07 · Select by lasso

1. USER, in *Select*, presses on nothing and drags a lasso.
2. SYSTEM selects the points inside it (Shift: adds; Ctrl: takes away; with a pen, the header's
   Extend and Subtract, DOM-06 1f).

### DOM-08 · Move, rotate, scale the selection

1. USER, in *Select* OR *Edit Curve*, drags a point, OR presses G.
2. SYSTEM moves the selected points with the mouse (a point dragged is selected first if it was
   not), each laid on the surface under its new place on the screen, each curve laid again; pins are
   imposed (DOM-21).
3. USER releases the drag, OR clicks, OR presses Enter OR Space: SYSTEM keeps it.

- 1a. USER presses R OR S: SYSTEM turns OR scales the selection round its middle on the screen; with
  one point alone, its handles.
- 1b. With a pen: USER taps **Move**, **Rotate** OR **Scale** in the header: SYSTEM starts G, R OR S
  on the selection; the pen moves it, a tap keeps it, the side button (the right one) puts it back.
- 2a. Snap to Hard Edges on (in the header, Ctrl held turns it the other way): a dragged point lands
  on the hard edge near the mouse, the hard edges of DOM-04.

### DOM-09 · Reshape a segment

1. USER, in *Edit Curve*, drags a handle end of a selected point, OR drags the line between two
   points.
2. SYSTEM bends the segment: a handle ends under the mouse on the model and turns the curve at its
   point; a line bends through the mouse.

- 2a. A handle dragged: an Automatic handle becomes Aligned, a Vector one Free; the other handle stays
  in line unless Alt is held or the point is a corner.

### DOM-10 · Slide a curve

1. USER, in *Slide*, drags a curve: SYSTEM moves the whole curve along the surface; round a limb, along
   the limb only.

### DOM-11 · Set the handle type

1. USER presses V.
2. SYSTEM offers *Automatic*, *Vector*, *Aligned*, *Free*.
3. USER picks one: SYSTEM sets both handles of every selected point.

### DOM-12 · Insert a point

1. USER Alt+clicks on a line (any tool), OR clicks it in *Add Point*.
2. SYSTEM puts a point on the curve there, keeping its shape, and selects it. What was selected
   before does not count.

- 1a. The click is on a crossing of two curves: DOM-18.

### DOM-13 · Extrude

1. USER selects points, then Ctrl+clicks on the model, OR presses E then clicks.
2. SYSTEM extrudes as Blender's *Extrude to Cursor or Add* and *Extrude* do: each selected end grows
   its curve by a point; from each selected inner point, a new curve starts, its first point pinned
   to that point. With E the new points follow the mouse until the click.
3. SYSTEM selects the new points, one step "Extrude".

- 1a. Nothing selected, Ctrl+click: SYSTEM makes a lone point, a new curve to go on from.
- 1b. The new point lands on the line of another curve (within R7's 12 pixels): a point is put on that
  curve there and the two are pinned (P2); at a crossing, on the nearest line.
- 1c. The new point lands on a point (within R7's 12 pixels): the two connect by P3 (two ends fuse, an
  end and an inner point pin).
- 1d. With a pen, in *Extrude* (Blender's *Extrude to Cursor* tool): a tap on a point not selected
  selects it alone; any other tap is a Ctrl+click (1, 1a), the new point selected, so that tap after
  tap the curve goes on. Beside the mouse, SYSTEM writes "Choose", "Extrude" or "New Point" (R5).

### DOM-14 · Join, close

1. USER selects a point A of one curve and a point B of another, and presses F OR Ctrl P.
2. SYSTEM completes the curve of A with a new point at the place of B: from an end, the curve goes on
   to it; from an inner point, a new curve goes from A to it, pinned to A. No point is merged or
   moved.
3. SYSTEM pins the new point with B (P1).

- 1a. Only B is an end: SYSTEM completes the curve of B towards A instead, and pins the new point
  with A.
- 1b. USER selects the two ends of one curve and presses F, OR selects a point of an open curve and
  presses Alt C OR picks *Toggle Cyclic* in the header's menu **Curve** (a pen): SYSTEM closes it
  (Blender's Toggle Cyclic). Alt C on a closed curve opens it between its last point and its first.
  The menu **Curve** also holds Split, Unpin, Dissolve and Delete, for a pen.
- 1c. Two points of one curve, not its ends: SYSTEM refuses (P1).
- 1d. More than two points: SYSTEM pins them as a lasso would (DOM-19, 2).
- 1e. A and B are both ends: SYSTEM fuses the two curves into one, a segment from A to B; no pin.
- 1f. F works in every tool (R2), on the points selected, but in *Draw Curve* and *Pull to Hard Edges*,
  where it sets the radius of the circle round the mouse (R2); Ctrl P joins there.

### DOM-15 · Delete, dissolve

As Blender's curves and meshes: Delete takes a point with its segments, Dissolve takes the point and
keeps the line.

1. USER presses X OR Delete.
2. SYSTEM removes the selected points and the segments on either side of each: an open curve is cut
   there in pieces, a closed one opens there; a piece left under two points goes. Each piece is a
   curve of its own, the first keeping the curve's place in its layer; the pins of the points left
   stay on them, those of the points removed go with them.

- 1a. USER clicks a curve in *Delete Curve*: SYSTEM removes that curve.
- 1b. More than one curve at once (a layer, *Clear*): SYSTEM asks first.
- 1c. USER presses Ctrl X: SYSTEM dissolves the selected points: each goes, and the curve closes
  between the points left on either side, whose handles keep their way and take the lengths that
  keep the line where it was (Blender's Dissolve Vertices). An end dissolved is cut off. A curve left
  under two points goes; the pins of the points dissolved go with them.
- 1d. With a pen, no keyboard: USER, in *Dissolve Point*, clicks a point. SYSTEM dissolves it (1c), OR
  deletes it (2) when the header of the tool says *Delete* instead of *Dissolve*, the default. Before
  the click the tool writes "Dissolve" or "Delete" beside the mouse (R5).
- 1e. X, Delete and Ctrl X work in every tool (R2).

### DOM-16 · Simplify a curve

1. USER, in *Simplify*, clicks a curve: SYSTEM fits it again with fewer points; each click removes
   more, until none can go.

### DOM-17 · Pin by dragging a point

1. USER, in *Pin*, drags a point and lets go over a point of another curve.
2. SYSTEM moves the point there and pins the two.

- 1a. Over a curve: SYSTEM puts a point on it there and pins the two (P2).
- 1b. An end over an end: SYSTEM merges them (P3).
- 1c. A press away from any point: DOM-19.

### DOM-18 · Pin a crossing

1. USER Alt+clicks where two curves cross, OR draws a lasso round the crossing (DOM-19).
2. SYSTEM puts a point on each curve there, pins them and selects them.

- 1a. The crossing is a soft pin (P4), drawn as a pale dot: it becomes hard.

### DOM-19 · Pin by lasso

1. USER presses P, OR presses on nothing in *Pin*, and draws a lasso.
2. SYSTEM takes the points inside and the curves whose line runs through it, puts a point on each curve
   taken, moves them all to their middle and connects them (P5).

- 2a. No point inside, curves crossing inside: DOM-18.
- 2b. Two ends alone: SYSTEM merges them (P3).
- 2c. Two points or more of one curve inside: SYSTEM keeps the one nearest the middle of the points
  taken and leaves the others out (P1); with fewer than two points left, it does nothing and says
  why (R6).

### DOM-20 · Unpin, split

Y detaches, as Blender's Split (Y): a point from the curves it is pinned to, or a curve from itself.

1. USER selects points and presses Y, OR, with a pen, clicks a point in *Split*.
2. SYSTEM takes each pinned point out of its pin (a pin left with one point goes; a mirror pin goes
   too); the point stays where it is.
3. SYSTEM splits each curve at each of its points selected that was not pinned and is not an end:
   two curves, each ending at that place, the second with a point of its own there. A closed curve
   opens there. Nothing is removed, the line stays where it was; the pins of the other points stay.

- 1a. USER presses Alt P: SYSTEM only unpins (2), never splits.
- 1b. Before a click in *Split*, the tool writes "Unpin" or "Split" beside the point under the mouse
  (R5); on an end that is not pinned, nothing: SYSTEM says why (R6).
- 1c. Y works in every tool (R2).

### DOM-21 · Drag a pinned point

1. USER moves a pinned point (DOM-08).
2. SYSTEM moves the other points of its pin with it, each curve laid again.

Pins are drawn as a ring, also on a selected point.

### DOM-22 · Curves follow the mesh

1. USER sculpts OR edits the mesh.
2. SYSTEM, once the change ends, carries each point with its triangle (faces unchanged) or re-anchors it
   at the nearest place (faces changed), then imposes the pins (1.4).

- 2a. Faces deleted under curves: SYSTEM cuts the curves there (1.4) and says how many points went, in
  the status bar.

### DOM-23 · Manage Curve Layers

1. USER, in the Properties, adds (+), removes (−, after asking if it holds curves), renames (double
   click), hides (eye) OR makes active (click) a Curve Layer.
2. SYSTEM draws the active layer in colour, the others faded; hidden layers are not drawn and no tool
   takes them.

Settings a program needs per curve are its own and outside this proposal.

### DOM-24 · Draw with a mirror

1. USER turns the mirror on: X, Y or Z in the header of the tool; the same button again turns it off.
2. SYSTEM draws the cut on the mesh in the colour of the axis, tints the side drawn on in that colour,
   names it in the header, *Draw +X* or *Draw -X*, and draws the image of each curve across the plane
   (M1).
3. USER draws, edits and pins as in DOM-03 to DOM-21.
4. SYSTEM clips each gesture at the cut (M2) and pins on the cut what reaches it (M3, M4):

| Gesture | At the cut |
|---|---|
| Draw (DOM-03) | a stroke pressed on the side of the images starts where the mouse comes onto the side drawn on, on the cut, its start pinned there; let go before, it makes nothing; the stroke stops at the cut: its parts beyond are dropped, each part left on the side drawn on is a curve; an end on the cut, or let go within 12 pixels of it, is pinned there. Before the press, within 60 pixels of the cut, the cursor shows by an arrow and "Mirror: +X" the side drawn on; on the side of the images, the arrow and "Mirror: starts on +X". Before the release, SYSTEM rings the place with the word "Mirror"; while the stroke goes beyond the cut, SYSTEM draws what is dropped faded in the colour of the axis, rings where it stops on the cut and ties the mouse to it, "Mirror: stops here". A stroke taken up from an end held on the cut and drawn to the other side stops at the cut. |
| Ring (DOM-05) | a ring the plane cuts keeps the side drawn on: an open curve, both ends pinned on the cut; a ring all on the side of the images makes its image, on the side drawn on |
| Move, rotate, scale (DOM-08), reshape (DOM-09), slide (DOM-10) | a point taken beyond the cut stops on it and is pinned there; a point pinned there slides along the cut |
| Extrude (DOM-13) | a new point on the side of the images is refused; one within 12 pixels of the cut lands on it and is pinned there |
| Join (DOM-14), pins (DOM-17 to DOM-19) | a pin with a point on the cut is held on it; two ends on the cut fused stay on it |
| Drag and drop in *Pin* (DOM-17) | a point dropped on the cut goes onto it and is pinned there |
| Lasso (DOM-19) | a point inside with a stretch of the cut goes onto the cut and is pinned there |
| Unpin (DOM-20) | the mirror pin goes too; the point stays where it is |
| Curves follow the mesh (DOM-22) | each point pinned on the cut is put back on it |

- 1a. The mirror is turned off: the mirror pins are kept, not imposed, and hold again when it is
  turned on (M3).
- 1b. USER clicks *Draw +X*: the side drawn on is now -X, tinted. The curves already drawn on +X stay
  there, with their images.
- 4a. A curve made before the mirror crosses the cut: SYSTEM leaves it until a gesture takes it; it
  is then clipped on the side that holds most of it.

### DOM-25 · Choose what to select

1. USER clicks *Curves* in the header, OR presses 2.
2. SYSTEM lights it, shows *Select*, *Draw* and the curves' tools in the column, and keeps of the
   selection the curves that hold a selected point, whole, each drawn on a band of the selection
   colour.
3. USER clicks a point or the line of a curve, OR draws a lasso: SYSTEM selects the curves touched,
   whole.

- 1a. *Points*, OR 1: a click and a lasso select control points (DOM-06, DOM-07).
- 1b. *Pins*, OR 3: a click and a lasso select pinned points only; the others are left; the column
  shows *Select*, *Draw*, *Pin* and *Split*.
- 2a. The tool lit is not in the column of the new kind: SYSTEM lights *Select*.

### DOM-26 · Pull curves onto the hard edges

1. USER, in *Pull*, sets *Radius* and *Strength* in the header, and drags over curves.
2. SYSTEM draws the circle of the brush round the mouse; at each dab, the part of every curve under it
   goes toward the hard edge nearest it (those of DOM-04), by *Strength* at the centre and less
   toward the rim; a part near enough is put on the edge; where two edges meet, the curve gets a
   corner.
3. USER releases: SYSTEM keeps the curves, one step of undo.

- 2a. A control point outside the circle, or pinned, does not move.
- 2b. No hard edge within the radius: nothing moves.
- 3a. USER presses Esc OR the right button: SYSTEM puts the curves back as they were.

# Open questions

- **Q1.** Anchor on a face (polygon index, barycentric over which triangle?) or on a triangle of the
  tessellation (which can change with positions for non-planar quads)? Storing the three vertex
  indices of the triangle keeps the anchor independent of the tessellation.
- **Q2.** Original or evaluated surface mesh?
- **Q3.** Pins as point attributes (one pin per point) or a pin domain?
- **Q4.** Subdivision levels: base mesh or displayed level?
- **Q5.** One implementation shared by all curve data, or one kind of curve first?
- **Q6.** Where the graph and patches live: a core feature, procedural graphs, or add-ons only?
- **Q7.** A pin holds points only (P2), so an end pinned on a curve moves a control point of that
  curve. Should an end be allowed to slide along the curve instead (a T pin), as a mode of a pin?
