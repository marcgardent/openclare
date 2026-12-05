# DOM, Draw On Mesh: curves anchored on a mesh and pinned on each other

*[Version française](DOM.fr.md)*

**State: draft, 5 December 2026, for discussion with Blender developers (Modeling and Grease Pencil
modules).** Author: Marc Gardent. Proof of concept: openclare, a GPL-3 retopology add-on and its Rust
engine ([DRAW_ON_MESH.md](DRAW_ON_MESH.md) is its design study).

## Summary

Add to Blender's curve data (`CurvesGeometry`, which Grease Pencil v3 and hair Curves share) two
things, both stored as ordinary point attributes:

1. **A surface anchor per point**: the face of a surface mesh the point lies on and its barycentric
   coordinates there. Positions follow the surface when it deforms, without UVs, and are found
   again when its faces change.
2. **Pins between curves**: two or more points of different curves held as one place, kept when any
   of them moves; where two ends meet, the curves fuse instead (one connection rule, P3).

We call the result **DOM**, for Draw On Mesh (first named GP3.1): the curves of Grease Pencil v3, anchored on a surface, pinned on each
other. It turns a set of strokes drawn on a model into a graph whose regions are patches, a common
base for retopology, masks, Geometry Nodes and painting without UVs.

## Motivation

Drawing on a model is common (Grease Pencil on surface, hair, retopology tools, add-ons such as
openclare), but what is drawn is not *held* by the model:

- **It does not follow the model.** A stroke projected on a surface is stored as 3D positions; sculpt
  the model and the stroke is left in the air or inside. Re-projecting by nearest point loses
  tangential motion: twist a sphere and nearest points do not move at all.
- **Curves do not hold each other.** An end drawn onto another curve, or a crossing of two curves, is
  so only by geometry; move one curve and the junction breaks. Graph-shaped drawings (layouts,
  cages, patch borders) cannot be edited as graphs.
- **What exists is partial.** Hair Curves attach roots by a UV coordinate (`surface_uv_coordinate`,
  `surface` object, UV map name) and follow deformation through *Deform Curves on Surface*: it needs
  a UV map and is lost when UVs change, and holds roots only. Surface Deform binds vertices to faces
  by index and is lost when the faces change. Face Sets partition a sculpt, but along mesh edges, a
  staircase at the mesh resolution.

## Proposal

### Data model

All on the point domain of `CurvesGeometry`, so layers, drawings, Geometry Nodes and the attribute
API keep working unchanged:

| Attribute | Type | Meaning |
|---|---|---|
| `position` | float3 | as now; for an anchored point, the last position evaluated from the anchor (kept: it re-anchors the point when the faces change) |
| `surface_face` | int | the face (or triangle, see Q1) of the surface the point lies on; −1: not anchored |
| `surface_bary` | float2 | barycentric coordinates in that triangle (the third is 1 − u − v) |
| `id` | int | a stable point id, unique in the drawing, never reused (the existing `id` attribute convention of Geometry Nodes) |
| `pin_kind` | int8 | 0 none, 2 pinned (1 is kept free) |
| `pin_target` | int | the `id` of the next point of its pin, round a cycle (A → B → A for two, A → B → C → A for three) |
| `mirror_axis` | int8 | 0 none; 1, 2, 3: the point is held on the mirror plane across X, Y, Z (a mirror pin, M3) |

The surface is the `surface` object already stored on hair Curves (an object per drawing or layer for
Grease Pencil). Handles of Bezier points, when anchored, are read in the frame of their triangle so
they turn with it.

**Pins as point attributes** keep the change to one domain. A point holds at most one pin; three
curves through one point are pinned as one cycle (A → B → C → A). A point on a curve is never pinned
to the curve itself: a control point is put on the curve there, and the two points are pinned. If that proves too narrow,
a separate pin domain is the alternative (Q3).

### Evaluation

- **The surface deforms, faces unchanged** (sculpt without Dyntopo, shape keys, armature): each
  anchored point is evaluated from its triangle; Bezier segments are laid on the surface between
  anchored controls (in openclare: the planar cubic rolled on the mesh across its triangles).
- **The faces change** (Edit Mode, Dyntopo, remesh), detected by a key of the topology (counts and a
  checksum of the corner vertices): each point is re-anchored at the nearest place to its stored
  `position`, then its face and barycentric coordinates are computed again. There is one way, no
  second "projected" mode.
- **A point whose face was deleted** (nearest place further than a tolerance) is removed; a curve left
  under two points is removed; the rest of the curve stays editable through the points left.
- **Pins are imposed after anchoring**: the points of a pin are moved together. A pin goes with any
  point it ties.

### Operations

- Drawing tools: place on surface *and* anchor (today Grease Pencil projects and forgets); a stroke
  connects where it crosses another curve and where an end stops on one, by the connection rule (P3),
  shown under the mouse before the release.
- Edit: moving a pinned point moves the other points of its pin; delete and dissolve keep pins
  consistent through `id`.
- Operators: Anchor to Surface, Re-anchor, Clear Anchors, Pin, Unpin.
- Geometry Nodes: read the anchor fields; a node that gives the graph of a drawing (nodes at pins and
  crossings, edges between them, closed regions as face sets or masks).

### Edge cases

- **Undo**: anchors and pins are attributes of the curves, restored with them; the surface mesh is
  another data-block, so undoing a sculpt stroke without the curves leaves them re-evaluated, which is
  idempotent.
- **Modifiers on the surface**: anchor on the evaluated mesh (what the artist sees) or the original
  (what Sculpt and Edit Mode change)? See Q2.
- **Multires**: changing the level changes the faces; anchoring on the base cage would avoid it (Q4).
- **Shared or linked surface meshes**: one anchor table per drawing; several drawings may anchor on
  one mesh.
- **Cost**: nothing runs while the faces stay the same beyond evaluating anchored points; after a
  topology change, a pass over the faces (key, BVH) plus one nearest query per point, lazily.

## Interaction: one set of use cases

The interaction keeps the name **Draw On Mesh**, **DOM**, in every program. The gestures below are one proposal for every program that draws DOM curves on a mesh: openclare
(a tool in Blender's Object Mode) and Blade (a mode of its own) today, Blender's Grease Pencil and hair
Curves if they take DOM. Each case is a dialogue between the USER and the SYSTEM, in the Unified
Process format of [UX_USE_CASES.md](UX_USE_CASES.md) and of Blade's
`docs/ux/draw-on-mesh-use-cases.md`. What each program does today, and why each choice below was
made, is in [UX_COMPARISON_BLADE.md](UX_COMPARISON_BLADE.md); the pins follow [PINS.md](PINS.md).

Gestures that do the same thing are one case: a step names them joined by **OR**.

### Words

A **curve** is a Bezier curve laid on the surface; its **points** are its control points, each with
two **handles**; its **line** is the curve on the surface. An **end** is the first or last point of an
open curve, an **inner point** any other. Curves live in **Curve Layers**, one of them active. A
**pin** holds two points or more of different curves at one place (rules P1 to P4 below).

### Rules for every case

- **R1.** The wheel and the middle button turn, pan and zoom the view in every state, even during a
  gesture.
- **R2.** The keys of the curves (G, R, S, E, F, V, X, Ctrl X, Y, A, P…) work whatever tool is lit; no key of
  the curves falls through to the object. Only a plain left press or click belongs to the tool lit;
  with a key held (Shift, Ctrl, Alt) it is a key of the curves, in every tool.
- **R3.** Everything happens on the surface as the viewport shows it; a place off the model is
  refused or skipped.
- **R4.** Esc OR the right button cancels any gesture and puts everything back, removing what it made. During a gesture
  the status bar shows its keys.
- **R5.** Before a click, the tool lights what it would take and writes its word beside the mouse
  ("Delete", "Add Point", "Pin"…). A click acts on release, so a press dragged away gives up.
- **R6.** A gesture that does nothing says why, in the status bar.
- **R7.** A point, a handle or a line is taken within 12 pixels of the mouse.
- **R8.** What a gesture makes becomes the selection.
- **R9.** No gesture waits for a second click.
- **R10.** One gesture is one undo step, named after it; a change of selection is a step.
- **R11.** A curve that cannot be laid where a gesture puts it stays where it last could, and the
  SYSTEM says so (R6).
- **P1.** A pin holds two points or more, never two points of one curve.
- **P2.** Only points are pinned. A point and a curve: the SYSTEM puts a point on the curve where the
  first is nearest, then pins the two points.
- **P3.** Two points brought together follow one connection rule, whatever the gesture: two ends of
  two curves fuse them into one; the two ends of one curve close it; an end and an inner point, or
  two inner points, are pinned; two points of one curve, not its ends, are refused. The table is in
  PINS.md, "The connection rule".
- **P4.** A **hard pin** is made by the USER and kept in the file. A **soft pin** is a crossing of
  two curves that no hard pin holds; it is shown, not kept.
- **M1.** A **mirror** is the plane through the origin of the object across its X, Y or Z axis (in
  openclare, the plane of the remesh's *Symmetry*: one setting for both). With a mirror on, SYSTEM
  draws its **cut**, the line where the plane cuts the mesh, in the colour of the axis, and the image
  of each curve across the plane.
- **M2.** No curve crosses the cut: every gesture is clipped there. A curve stays on its side, the
  side it lies on, or for a curve being made, the side it starts on. A point a gesture takes beyond the
  cut lands on it, at its nearest place, and is pinned there (M3); a stroke that crosses the cut is cut
  there, and its parts beyond are dropped.
- **M3.** A **mirror pin** holds a point on the cut: moved, the point slides along the cut; an end held
  there leaves the plane square to it, so that the curve and its image meet without a kink. A pin (P1)
  holding a point on the cut is held there as a whole. Unpin (DOM-20) takes a mirror pin away.
- **M4.** An end brought within R7's 12 pixels of the cut snaps onto it and is pinned there (M3); a
  lasso round a point and a stretch of the cut pins the point on the cut.

### Index

| Id | Case | Gestures | openclare now | Blade now |
|---|---|---|---|---|
| DOM-01 | Start drawing on a mesh | tool OR mode | `LOOPS-TOOL` | `UC-DOM-01`, `UC-DOM-02` |
| DOM-02 | Choose a tool | toolbar OR Shift Space; back: lit tool OR Esc | `LOOPS-TOOL` | `UC-DOM-04` |
| DOM-03 | Draw a curve | Draw, drag | `LOOPS-DRAW` | `UC-DOM-24` |
| DOM-04 | Keep a stroke on a crease or a hard edge | S menu OR V, R, E; F | `LOOPS-DRAW-SNAP`, `LOOPS-RADIUS` | — |
| DOM-05 | Ring a limb | Ring, drag | `LOOPS-RING` | — |
| DOM-06 | Select | click; Shift+click; line click OR L; Ctrl L; A, Alt A, Ctrl I | `KEYS-SELECT` | `UC-DOM-05` to `UC-DOM-09` |
| DOM-07 | Select by lasso | drag from nothing | PINS.md (#414) | `UC-DOM-08` (box) |
| DOM-08 | Move, rotate, scale the selection | drag a point OR G; R; S | `LOOPS-EDIT`, `KEYS-DRAG`, `KEYS-TRANSFORM` | `UC-DOM-10` to `UC-DOM-12` |
| DOM-09 | Reshape a segment | drag a handle OR the line | `LOOPS-EDIT` | `UC-DOM-13` |
| DOM-10 | Slide a curve | Slide, drag | `LOOPS-SLIDE` | — |
| DOM-11 | Set the handle type | V | `LOOPS-HANDLE-TYPE` | `UC-DOM-21`, `UC-DOM-22` |
| DOM-12 | Insert a point | Alt+click OR Add Point click | `LOOPS-ADD-POINT`, `KEYS-ADD` | `UC-DOM-23` |
| DOM-13 | Extrude | Ctrl+click OR E then click OR Extrude tap | `KEYS-ADD`, `KEYS-EXTRUDE`, PINS UC4 | `UC-DOM-14`, `UC-DOM-17` |
| DOM-14 | Join, close | F OR Ctrl P; close: F OR Alt C | PINS UC3 | `UC-DOM-18`, `UC-DOM-19` |
| DOM-15 | Delete, dissolve | X OR Delete; Ctrl X; Delete Point click; Delete Curve click | `KEYS-DELETE`, `KEYS-DISSOLVE`, `LOOPS-DELETE-POINT`, `LOOPS-DELETE` | `UC-DOM-20`, `UC-DOM-25`, `UC-DOM-26` |
| DOM-16 | Simplify a curve | Simplify, click | `LOOPS-SIMPLIFY` | — |
| DOM-17 | Pin by dragging a point | Pin, drag | PINS UC1 | `UC-DOM-28` |
| DOM-18 | Pin a crossing | Alt+click OR lasso round it | PINS UC2, UC9 | `UC-DOM-16`, `UC-DOM-29` |
| DOM-19 | Pin by lasso | P OR drag from nothing in Pin | PINS UC2 | `UC-DOM-29` |
| DOM-20 | Unpin, split | Y OR Split click; unpin only: Alt P | PINS UC6 | `UC-DOM-30`, `UC-DOM-31` |
| DOM-21 | Drag a pinned point | as DOM-08 | PINS UC8 | `UC-DOM-10` |
| DOM-22 | Curves follow the mesh | (system) | `LOOPS-FOLLOW` | `UC-DOM-33` |
| DOM-23 | Manage Curve Layers | Properties | `LIST-*` | `UC-DOM-03`, `UC-DOM-34` |
| DOM-24 | Draw with a mirror | header *Mirror* X, Y, Z; every gesture clipped | `LOOPS-MIRROR` | — |

### Keyboard and pen

Each action with its gesture at the keyboard (a key, or a click with a modifier held) and with a pen
alone (a mode of the column or a button of the header, then a tap or a drag; no key held). In
openclare on main; "header" is that of the keyboard mode.

| Action | Keyboard | Pen | Case |
|---|---|---|---|
| Choose a mode | Shift Space | tap in the column | DOM-02 |
| Draw a curve | — (Ctrl+click from a point, E) | *Draw*, drag | DOM-03 |
| Keep a stroke on a ridge, valley, edge | in *Draw*: S menu; R, V, E | header of *Draw* | DOM-04 |
| Set the snap radius | in *Draw*: F | header of *Draw* | DOM-04 |
| Ring a limb | — | *Ring*, drag | DOM-05 |
| Select a point; a whole curve | click; click on its line | tap; tap on its line | DOM-06 |
| Add to, take from the selection | Shift+click | header *Extend*, *Subtract*, then tap | DOM-06 |
| Select all; none | A; Alt A, click on nothing | header menu *Select*: All; None, tap on nothing | DOM-06 |
| Select linked, invert | L, Shift L, Ctrl L, Ctrl I | header menu *Select*: Linked, Invert | DOM-06 |
| Select by lasso; add; take away | drag from nothing; Shift; Ctrl | drag from nothing; header *Extend*; *Subtract* | DOM-07 |
| Move | drag a point; G | drag a point | DOM-08 |
| Rotate, scale | R, S | header *Rotate*, *Scale*; a tap keeps | DOM-08 |
| Reshape a segment, a handle | drag the line, a handle | *Edit*, drag | DOM-09 |
| Edge Snap | in *Edit*: E | header of *Edit* | DOM-09 |
| Slide a curve | — | *Slide*, drag | DOM-10 |
| Set the handle type | V | header: *Handle Type* | DOM-11 |
| Insert a point | Alt+click | *Add Point*, tap | DOM-12 |
| Extrude from a point | Ctrl+click; E | *Extrude*, tap a point, then tap on | DOM-13 |
| Join two curves; close one | F, Ctrl P; Alt C | *Pin*, drag an end onto the other; header menu *Curve*: Toggle Cyclic | DOM-14 |
| Delete points (cut the curve) | X, Delete | *Delete Point* set to *Delete*, tap | DOM-15 |
| Dissolve points (keep the line) | Ctrl X | *Delete Point* set to *Dissolve*, tap | DOM-15 |
| Delete a curve | — (all its points, X) | *Delete Curve*, tap | DOM-15 |
| Simplify a curve | — | *Simplify*, tap | DOM-16 |
| Pin two points, a point on a curve | P (lasso); Alt+click a crossing | *Pin*, drag onto a point or a curve; lasso | DOM-17 to DOM-19 |
| Unpin | Alt P; Y on a pinned point | *Split*, tap a pinned point; header menu *Curve*: Unpin | DOM-20 |
| Split a curve in two at a point | Y | *Split*, tap a point; header menu *Curve*: Split | DOM-20 |
| Mirror | header *Mirror* X, Y, Z | header *Mirror* | DOM-24 |
| Cancel a gesture | Esc, right button | the pen's side button (right button) | R4 |

### DOM-01 · Start drawing on a mesh

1. USER makes a mesh active and takes the curve tool (openclare: *Draw On Mesh* in the toolbar of
   Object Mode) OR the mode (Blade: *Draw On Mesh*, Ctrl Tab).
2. SYSTEM draws the curves of the mesh over it, the active layer in colour, and lights the tool
   *Edit Curve*.

- 1a. The active object is not a mesh: the tool or mode is greyed, with the reason.

### DOM-02 · Choose a tool

1. USER clicks a tool, OR picks it from the list Shift Space opens.
2. SYSTEM lights it and shows its settings in the header.

Tools, in this order: **Draw**, **Ring**, **Delete Curve**; **Edit Curve** (the default), **Slide**;
**Add Point**, **Delete Point**, **Simplify**, **Extrude**; **Pin**, **Split**.

- 1a. USER clicks the lit tool, OR presses Esc out of a gesture: SYSTEM goes back to *Edit Curve*.
- 1b. In openclare, Shift Space lists the modes of the column and *Keys* (the keyboard mode); a click
  takes one.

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

### DOM-04 · Keep a stroke on a crease or a hard edge

1. USER, in *Draw*, picks *Ridge*, *Valley* or *Edge* from the menu S opens, OR presses R, V or E,
   which switch one on or off, also during a stroke.
2. SYSTEM keeps the drawing point on that feature within the snap radius, drawn round the mouse.
3. USER presses F to set the radius with the mouse.

### DOM-05 · Ring a limb

1. USER, in *Ring*, drags a line across a limb.
2. SYSTEM shows the closed curve the plane of the view cuts round the limb, or why there is none.
3. USER releases: SYSTEM adds that curve, closed.

### DOM-06 · Select

1. USER clicks a point: SYSTEM selects it alone and shows its handles.
2. USER Shift+clicks another: SYSTEM adds it, or takes it away if it was selected.

- 1a. USER clicks the line of a curve, OR points at it and presses L: SYSTEM selects
  every point of that curve (a click: alone; L: added to the selection).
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

1. USER, in *Edit Curve*, presses on nothing and drags a lasso.
2. SYSTEM selects the points inside it (Shift: adds; Ctrl: takes away; with a pen, the header's
   Extend and Subtract, DOM-06 1f).

### DOM-08 · Move, rotate, scale the selection

1. USER, in *Edit Curve*, drags a point, OR presses G.
2. SYSTEM moves the selected points with the mouse (a point dragged is selected first if it was
   not), each laid on the surface under its new place on the screen, each curve laid again; pins are
   imposed (DOM-21).
3. USER releases the drag, OR clicks, OR presses Enter OR Space: SYSTEM keeps it.

- 1a. USER presses R OR S: SYSTEM turns OR scales the selection round its middle on the screen; with
  one point alone, its handles.
- 1b. With a pen: USER taps **Move**, **Rotate** OR **Scale** in the header: SYSTEM starts G, R OR S
  on the selection; the pen moves it, a tap keeps it, the side button (the right one) puts it back.
- 2a. Edge Snap on (E in the header, Ctrl held turns it the other way): a dragged point lands on the
  hard edge near the mouse.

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
2. SYSTEM puts a point on the curve there, keeping its shape, and selects it.

- 1a. The click is on a crossing of two curves: DOM-18.
- 1b. In Blender, *Emulate 3 Button Mouse* on Alt makes Alt+click a middle click before any tool
  sees it. openclare takes that middle click, on a line or a soft pin, as the Alt+click; an Alt+drag,
  or a press elsewhere, still turns the view. With the emulation on the OS key, Alt+click comes
  through as it is.

### DOM-13 · Extrude

1. USER selects points, then Ctrl+clicks on the model, OR presses E then clicks.
2. SYSTEM extrudes as Blender's *Extrude to Cursor or Add* and *Extrude* do: each selected end grows
   its curve by a point; from each selected inner point, a new curve starts, its first point pinned
   to that point. With E the new points follow the mouse until the click.
3. SYSTEM selects the new points, one step "Extrude".

- 1a. Nothing selected, Ctrl+click: SYSTEM makes a lone point, a new curve to go on from.
- 1d. With a pen, in *Extrude* (Blender's *Extrude to Cursor* tool): a tap on a point not selected
  selects it alone; any other tap is a Ctrl+click (1, 1a), the new point selected, so that tap after
  tap the curve goes on. Beside the mouse, SYSTEM writes "Choose", "Extrude" or "New Point" (R5).
- 1b. The click is on the line of another curve or a crossing: the same; the new point does not catch
  on it. Pins to other curves are DOM-12, DOM-14, DOM-17 to DOM-19.
- 1c. The new point lands on a point (within R7's 12 pixels): the two connect by P3 (two ends fuse, an
  end and an inner point pin).

### DOM-14 · Join, close

1. USER selects a point A of one curve and a point B of another, and presses F OR Ctrl P.
2. SYSTEM completes the curve of A with a new point at the place of B: from an end, the curve goes on
   to it; from an inner point, a new curve goes from A to it, pinned to A. No point is merged or
   moved.
3. SYSTEM pins the new point with B (P1).

- 1a. Only B is an end: SYSTEM completes the curve of B towards A instead, and pins the new point
  with A.
- 1e. A and B are both ends: SYSTEM fuses the two curves into one, a segment from A to B; no pin.
- 1f. F works in every mode of the tool (R2), on the points selected; in *Draw* and *Edit*, F with
  fewer than two points selected still sets the radius (DOM-04).
- 1b. USER selects the two ends of one curve and presses F, OR selects a point of an open curve and
  presses Alt C OR picks *Toggle Cyclic* in the header's menu **Curve** (a pen): SYSTEM closes it
  (Blender's Toggle Cyclic). Alt C on a closed curve opens it between its last point and its first.
  The menu **Curve** also holds Split, Unpin, Dissolve and Delete, for a pen.
- 1c. Two points of one curve, not its ends: SYSTEM refuses (P1).
- 1d. More than two points: SYSTEM pins them as a lasso would (DOM-19, 2).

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
- 1d. With a pen, no keyboard: USER, in *Delete Point*, clicks a point. SYSTEM dissolves it (1c), OR
  deletes it (2) when the header of the tool says *Delete* instead of *Dissolve*, the default. Before
  the click the tool writes "Dissolve" or "Delete" beside the mouse (R5).
- 1e. X, Delete and Ctrl X work in every mode of the tool (R2).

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
   taken, moves them all to their middle and pins them (P1, P2).

- 2a. No point inside, curves crossing inside: DOM-18.
- 2b. Two ends alone: SYSTEM merges them (P3).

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
- 1c. Y works in every mode of the tool (R2).

### DOM-21 · Drag a pinned point

1. USER moves a pinned point (DOM-08).
2. SYSTEM moves the other points of its pin with it, each curve laid again.

Pins are drawn as a ring, also on a selected point.

### DOM-22 · Curves follow the mesh

1. USER sculpts OR edits the mesh.
2. SYSTEM, once the change ends, carries each point with its triangle (faces unchanged) or re-anchors it
   at the nearest place (faces changed), then imposes the pins.

- 2a. Points lost with their faces: SYSTEM says how many, in the status bar.

### DOM-23 · Manage Curve Layers

1. USER, in the Properties, adds (+), removes (−, after asking if it holds curves), renames (double
   click), hides (eye) OR makes active (click) a Curve Layer.
2. SYSTEM draws the active layer in colour, the others faded; hidden layers are not drawn and no tool
   takes them.

Settings a program needs per curve (openclare's marks, mirror, *Locked* for the remesh) are its own and
outside this proposal.

### DOM-24 · Draw with a mirror

1. USER turns the mirror on: X, Y or Z in the header of the tool (openclare: the same as *Symmetry*
   in the panel *Remesh*); the same button again turns it off.
2. SYSTEM draws the cut on the mesh in the colour of the axis, and the image of each curve across the
   plane (M1).
3. USER draws, edits and pins as in DOM-03 to DOM-21.
4. SYSTEM clips each gesture at the cut (M2) and pins on the cut what reaches it (M3, M4):

| Gesture | At the cut |
|---|---|
| Draw (DOM-03) | the stroke stops at the cut: its parts beyond are dropped, each part left on the side it started on is a curve; an end on the cut, or let go within 12 pixels of it, is pinned there. Before the release, SYSTEM rings the place with the word "Mirror". |
| Ring (DOM-05) | a ring the plane cuts keeps the side that holds most of it: an open curve, both ends pinned on the cut |
| Move, rotate, scale (DOM-08), reshape (DOM-09), slide (DOM-10) | a point taken beyond the cut stops on it and is pinned there; a point pinned there slides along the cut |
| Extrude (DOM-13) | a new point beyond the cut, or within 12 pixels of it, lands on it and is pinned there; a new curve from a point on the cut may go either side |
| Join (DOM-14), pins (DOM-17 to DOM-19) | a pin with a point on the cut is held on it; two ends on the cut fused stay on it |
| Drag and drop in *Pin* (DOM-17) | a point dropped on the cut goes onto it and is pinned there |
| Lasso (DOM-19) | a point inside with a stretch of the cut goes onto the cut and is pinned there |
| Unpin (DOM-20) | the mirror pin goes too; the point stays where it is |
| Curves follow the mesh (DOM-22) | each point pinned on the cut is put back on it |

- 1a. The mirror is turned off: the mirror pins are kept, not imposed, and hold again when it is
  turned on.
- 4a. A curve made before the mirror crosses the cut: SYSTEM leaves it until a gesture takes it; it
  is then clipped on the side that holds most of it.

## Use cases

- **Retopology**: strokes as patch borders, regions filled with quads (by patterns, or by a global
  quad remesher constrained by the strokes).
- **Masks and regions**: closed regions as smooth borders independent of the mesh resolution, turned
  into Face Sets or masks on demand.
- **Painting and decals without UVs**, guides for rigging and animation that follow the model.
- **Hair** roots without a UV map.

## Proof of concept: openclare

openclare (GPL-3, [github.com/marcgardent/openclare](https://github.com/marcgardent/openclare)) implements
DOM as an add-on over its own loop data, with the geometry in Rust (`openclare::surface`):

- anchoring per point, handles in the triangle's frame, a topology key, following Sculpt Mode and
  Edit Mode, re-anchoring after a change of faces and removing points whose faces went (add-on
  0.39.0, PRs #402 and #406), with tests: a twisted sphere carries the curves round within 2.5e-4, on
  the surface within 1e-7;
- Bezier segments rolled on the mesh, handles ended on the model by the exponential map
  ([SURFACE_BEZIER.md](SURFACE_BEZIER.md));
- `at` and `along` on a segment (PR #409), and the pins themselves (milestone G1 bis of
  [DRAW_ON_MESH.md](DRAW_ON_MESH.md), PRs #414 and #421): stable point ids, pins of two or more
  points as a cycle of point attributes, never two of one curve; a point pinned on a curve by a
  control point put on the curve there; one connection rule (P3) behind every gesture that brings
  two points together (F, Ctrl P, the end of a Draw stroke, drag and drop, lasso, Alt+click, Ctrl+click
  or E landing on a point), checked by a test that crosses each gesture with each case; F and the
  other keys of the curves in every mode of the tool (R2); in Draw, where the stroke will connect
  lit under the mouse with "Pin" or "Fuse"; soft pins shown at the crossings no pin holds; pins
  imposed again after every edit, sculpt and re-anchoring;
- the mirror (DOM-24): the cut drawn on the mesh, every gesture clipped there by the one function
  that writes a curve, mirror pins imposed with the other pins, checked by a test that crosses each
  gesture with the cut.

## Open questions

- **Q1.** Anchor on a face (polygon index, barycentric over which triangle?) or on a triangle of the
  tessellation (which can change with positions for non-planar quads)? openclare stores the three
  vertex indices of the triangle, independent of the tessellation.
- **Q2.** Original or evaluated surface mesh?
- **Q3.** Pins as point attributes (one pin per point) or a pin domain?
- **Q4.** Multires: base cage or displayed level?
- **Q5.** One implementation shared by hair Curves and Grease Pencil, or Grease Pencil first?
- **Q6.** Where the graph and patches live: a core feature, Geometry Nodes, or add-ons only?
- **Q7.** In the interaction above, a pin holds points only (P2), so an end pinned on a curve moves a
  control point of that curve. Blade's T pin lets the end slide along the curve instead. Is sliding
  wanted, as a mode of a pin?
