# Editing curves: specification

*[Version française](CURVE_EDITING.fr.md)*

**State (B1 to B4 of section 6 bis: *Move*, *Push* and *Smooth* are gone):** validated on 27 November 2026; milestones 1 to 3 written (add-on 0.29.0); then, on Marc's word, one tool for each action, with Move and Delete brought forward and Smooth added (0.30.0), and Push, a brush where Move grabs (0.31.0); the others not yet. Milestone 2 departs from section 1 and 5 in two ways, for now: with *Sizes* the one size before the analysis is the *Largest*; hard edges do not make a row red.

Before this specification, a line of edges was asked for by drawing a curve object: the old
*Draw Curve* or *Cut Volume* made one, child of the mesh and held on it by a Shrinkwrap, which the engine lays into the work
mesh as a line of edges (`GuideCurve`). The artist edits it as a Blender curve, through its
control points, and sees only after a remesh whether the quad mesh followed it. This
specification is for a tool that edits the curves themselves: put them where the artist wants
them, on the model, see the quads along them while drawing, and move them about until the
result is right.

## 1. The quad and its size

A **quad** is a face of four vertices of the result. Its **size** is the length of its edges,
`h`.

The retopo project of a source asks for a size at each point of its surface, `h(p)`: the one
the engine meshes with. It follows from the settings
of the project, by the analysis of the engine (`engine.Analysis`):

- with *Sizes*, from *Largest* and *Smallest* and the shape (`Analysis.at_vertices`);
- with *Quads*, from the number asked for and the shape (`Analysis.at_vertices_for`).

`h(p)` is read at the vertices of the source and taken between them along the surface. The
analysis is kept while the shape and the settings of the shape stay the same (`shape_sizes`), so
it is measured once; on a sculpt of millions of faces that takes seconds, and is done in a
thread of its own, away from the viewport, as is each reading of it for a number or for sizes.
Until it is ready the size is one for the whole surface, the edge of as many equal squares as
the quads asked for, `sqrt(area / quads)`, or the *Largest* with *Sizes* (decision D1); the
panel says which. Add-on 0.34.0, which removed *Analyse*, drew the rows with that one size
alone: on the camera of the bench, a hard surface, it was within a fifth of `h(p)` over 45 % of
the surface only. The rows take `h(p)` again, measured by themselves.

`h(p)` is what the project asks for, not what the engine makes: the quads of the result are
near that size, not of it.

## 2. What a curve is

A **curve** is a line on the surface of the **source** (the sculpt), open or closed, along which
the quad mesh must have a line of edges. It has the marks a curve has today: *Sharp*, *Crease*,
*Seam*. It is a hard constraint, like a border or a change of material: a remesh holds it or
says, for that curve, that it did not (section 5).

The curve lives on the source because the result is made again at each remesh and the source is
what the engine reads. It is **seen and picked on both**:

- on the source, drawn as a strip of quads (section 5);
- on the result, drawn over it as a line only, and taken from it: an edge loop of the quad mesh
  can be made a curve of the source in one click (gesture *Pick*, section 3). The strip of quads is
  not drawn there: it is the size of the source's quads, which those of the result may not have.

The tool lays every point on the source, even while the artist looks at the result: rays are
cast against the source's tree whether it is shown or not. The two surfaces are close, so the
point lands under the mouse.

**Storage (decision D2).** The curves are data of the source mesh, in its overlays
(`mesh.mesh_overlays`, the tools drawing in the active one), as the poles are (`poles.py`): each curve a list of points in the space of the object, laid on the
surface, `closed`, its marks, and the state of the last remesh. Not curve objects: ten curves are
not ten objects in the outliner, no Shrinkwrap is evaluated against a sculpt of millions of
faces, and the tool edits points, not Bezier handles. Points that stray from the surface after
the artist sculpts are laid on it again at the next remesh (nearest point). Blender's undo
covers this data in Object Mode: each gesture is one step.

The curve objects drawn before keep working: the add-on still reads them (`curves_of`) and sends
them with the curves. *Convert Old Curves* turns them into curves of the overlay, one per stretch,
marks kept. The curves were called loops until 16 December 2026.

## 3. Gestures

One tool in the toolbar (T) in Object Mode, *Draw on Mesh*, on the mesh selected and active. While it is
the active tool, a column beside the toolbar holds its modes, one for each action, in three blocks:
drawn (*Draw Curve*, *Ring Curve*, *Delete Curve*), reshaped (*Edit Curve*, *Slide Curve*), points
(*Add Point*, *Delete Point*, *Simplify Curve*). A click there picks what a press does; the mouse over
a mode gives its name and help. The column and its icons are drawn on the GPU (`column.py`,
`glyphs.py`), as Blender draws the brushes of Sculpt Mode beside its toolbar; the mode is kept on
the tool, one for each workspace.

The button of the tool itself is its keyboard mode, *Select* (`keyboard.py`), the first button of
the column, lit when the tool is taken: a click on the tool's button, on *Select*, or on the mode lit
in the column, comes back to it. *Shortcuts*, in the header
of the tool, lists its keys in groups, read from the tool's keymap: a key changed in the
Preferences shows as it is (`shortcuts.py`). The curves are then edited
with the keys of Blender's curves in Edit Mode, the keymap of the tool coming before that of Object
Mode: a click chooses a control point (Shift+click adds or takes away), the line the whole curve,
nothing none; A all, Alt+A none; a drag moves what it presses, as *Edit Curve*. G moves the points
chosen on the surface, R turns them round their middle, S scales them from it (one point alone:
its handles); each point is laid back on the surface under its place on the screen, and stays where
it was last on the object when it leaves it. A click or Enter keeps it, Esc or the right button
puts it back. X or Delete deletes the points chosen, a curve left with fewer than two going.
Ctrl+click, as in Blender: with nothing chosen, a new point alone where clicked; with a point
chosen, an extrusion from it to the click (from an end, the curve goes on; from inside a curve, a new
curve pinned to it); landed on a point or on the line of another curve, the connection rule
applies. Alt+click puts a point on the curve clicked, or pins the curves at a soft pin clicked,
whatever is chosen. E extrudes from the point chosen, the new point following the mouse (from inside a
curve, a new curve pinned to it). The pins: [MESH_OVERLAY.md](MESH_OVERLAY.md), PIN-01 to PIN-12.
V sets the handles.
A drag from nothing draws a lasso: the points inside are chosen, Shift adds them, Ctrl takes them
away. P then a lasso pins what the lasso takes ([MESH_OVERLAY.md](MESH_OVERLAY.md), `pins.py`). Only points
are pinned, two or more, never two of one curve: made one place, ringed blue, dragging one drags
the others. The lasso pins the points inside it and a control point put on each other curve running
through it; with no point inside, where two curves cross in it. Two ends of lines taken alone are
merged, not pinned: the two curves become one, or one curve closes. Alt+P unpins the points chosen.
F joins two points chosen, in every mode but *Draw Curve* and *Pull to Hard Edges*, where F sets the radius
of the circle round the mouse as in Sculpt Mode and Ctrl P joins: the two ends of a curve close it; of two curves, the curve of one is
completed by a new point at the other, pinned with it ([MESH_OVERLAY.md](MESH_OVERLAY.md) CON-15). These are **hard pins**, declared and
kept in the file; where curves cross with no hard pin is a **soft pin**, a pale dot found again as
the curves move and gone when they no longer cross; a lasso round it makes it hard. A pin names its points by ids of their own, never by a position: it outlives the points put
in or taken out, a sculpt and the anchoring again after a change of faces, the pins imposed again
after it.
The modes of the column stay for a pen and the gestures used less. In them, no modifier key, no shortcut to learn beyond those Blender's own tools have (F for
a radius, Esc to undo a drag). What a press would do is shown before it is done: the snap
circle of *Draw Curve*, the brush of *Pull to Hard Edges*, the point, handle or line *Edit Curve* and the others would take, ringed, the curve in red under
the mouse for *Delete Curve*.

| Mode | Input | What it does |
|---|---|---|
| **Draw Curve** | drag | a new curve along the stroke, with everything *Draw Curve* has: the rope, back along the stroke to undo, *Snap to Hard Edges* and its radius, set in the header (the keys stay those of the curves, docs/MESH_OVERLAY.md GES-04): the stroke keeps to the hard edges of the mesh, as those of a cube, and turns at their corners; the hard edges are those openclare finds on the *Forms* when the object has some, as *Openclare Inspect › Hard Edges* shows them, else where the faces of the mesh fold; the edges marked sharp and the borders always. From an end of an open curve, takes it up again. Let go with the mouse on its start (not the point on the rope, which lags): closed; a ring round the start fills while letting go would close it. Marks of the curves to come in the header. The stroke let go is pinned at each crossing with another curve, and an end that starts or stops on a curve is snapped onto it and pinned there. |
| **Ring Curve** | drag across a limb | a closed curve all round it, as *Cut Volume* makes it. Marks in the header. |
| **Edit Curve** | drag a point, a handle, or the line | the control point follows the mouse on the surface; a handle ends on the model (walked from its point along the surface, `docs/SURFACE_BEZIER.md`) and is dragged there, turning the curve at its point, its other handle in line unless it is a corner; the line between two points bends through the mouse. With *Snap to Hard Edges* on in the header (Ctrl held while dragging turns it the other way), a dragged control point lands on the hard edge near the mouse, the same hard edges as *Draw Curve*, on a corner of them first, within the radius set in the header. The control point pressed last is drawn orange; V (or *Handle Type* in the header) sets its handles: *Automatic*, *Vector*, *Aligned*, *Free*, as Blender's. A curve converted from the edges of the mesh has its control points at once, a corner at each corner of the edges. One with none yet, as one an older version converted, shows its two ends as points: they are clicked, dragged and lassoed as any other, and the curve gets its control points when it is taken, its line left where it is until it is dragged. |
| **Slide Curve** | drag a curve | the whole curve moves along the surface with the mouse; a curve round a limb goes along it only. |
| **Pull to Hard Edges** | brush over curves | an experimental Alpha feature, in the column only while those are shown. A brush: under its circle, each curve goes toward the hard edge nearest it, the same hard edges as *Draw Curve*, more at the centre, by *Strength* at each pass; a part that comes near enough is put on the edge. The part moved is fitted again, with a corner where the edges meet. Control points outside the circle and pinned points stay. *Radius* and *Strength* in the header; one stroke is one step of undo, Esc puts the curves back. |
| **Add Point**, **Delete Point** | click | a control point on the line where it is clicked; the one clicked goes, a curve keeping two. |
| **Simplify Curve** | click a curve | fewer control points, the shape smoothed a little. |
| **Pin** | drag a point, or a lasso | a point dragged and dropped on another point: the two pinned there (two ends: merged); dropped on another curve: a point put on the curve there, and the two pinned. Pressed elsewhere, a lasso pins what it takes, as P then a lasso in the keyboard mode. |
| **Delete Curve** | click a curve | the curve goes. |
| **Cut Curve** | click a curve | an open curve becomes two; a closed one is opened there. A stretch goes by cutting twice and deleting the middle. |
| **Redraw Curve** | drag from a curve to it | the stretch between the two places is replaced by the stroke. |
| **Pick Curve** | click an edge of the result | the edge loop of the quad mesh through that edge becomes a curve: walked through vertices of four edges, stopped at a pole or a border, closed if it comes back. Each click past a pole carries it on to the next one. |
| **Join, Close** | a stroke or a Move that ends on an end | an end let go on the end of another curve joins the two; on the curve's own start, closes it. |

Where the line cannot be laid on the surface, the curve stays where it was and the header says so.
Esc or the right button puts it back. Each action is one step of undo. The *Curves* panel lists the curves as the outliner lists
collections, one row each: a checkbox that takes the curve out of the remesh (kept, drawn grey, no quads along it), its
name (double click renames it), its count of edges, and an eye that hides it in the viewport (still remeshed, no tool
takes it). The curve chosen in the list shows its handles, and the *Curve* panel below the list sets the rest of it: its
name, *Follow*, *Strict* or *Loose* (see section 4), its marks (*Sharp*, *Seam*, *Crease*), and *Mirror* X, Y, Z: copies of the curve across
those planes of the object, through its origin, as the Mirror modifier makes them, drawn and followed by the remesh
with the marks of the curve; not across a plane the curve crosses, where it is its own mirror. The cross beside the list
deletes the curve chosen, *Clear* deletes them all. The marks *Sharp* and *Seam* are also set on every
curve that holds a point chosen, at once: the menu *Curve* > *Mark* of the header of *Select*, or
Ctrl E, as Blender's Edge menu marks the edges chosen (*Mark Sharp*, *Clear Sharp*, *Mark Seam*,
*Clear Seam*). Curve objects of an older openclare,
which a remesh no longer reads, are told below the list with *Convert Old Curves*.

The rules of these gestures (where a stroke joins, what Redraw replaces, what Cut leaves, where
the quads along a curve fall) go in a module that knows nothing of Blender, as `trace.py` does
for a stroke, so that they are tested without a window. The surface, the BVH tree kept while
the shape stays the same, the rope, the snap, the ribbon and the cutter of *Cut Volume* are
those of `draw.py`, moved where both tools reach them.

**Decision D3.** The tools of the curves take over *Draw Curve* and *Cut Volume*: *Draw Curve* and
*Ring Curve* are theirs. The two tools are removed from the toolbar once curves are drawn
(milestone 3), and the curve objects stay readable.

## 4. What goes to the engine

Nothing new at first. A curve is a `GuideCurve` (`points`, `closed`, `sharp`) in
`Guides::curves`, as a curve is now; the crease and the seam stay marks the add-on puts on the
result from the index of the curve of each edge (`curve_edges`). The add-on sends the curves and
the curve objects in one list, in that order, and keeps the index of each. The size of
section 1 is the engine's own; the tool reads it and sends nothing more.

Two additions to the report, small and in the engine:

- per curve, the places where the line is broken (`Laid::gaps` is counted for all curves now;
  `Laid::curve` already knows the curve of each stretch);
- per curve, whether it was let go, and why (`guides_let_go` and `line_causes` count pieces
  now, not curves).

What the engine does with a curve is not in this specification: holding every curve, always, is
the work of #44, #47 and #196 and of the branch `claude/curve-on-edges` (a curve through a vertex
of the work mesh). The tool's part is to never let a curve go unseen.

**Locked and free (0.35.0, #389).** Each curve is locked or free (`GuideCurve::free`, the flag
`OPENCLARE_CURVE_FREE` of the C interface), shown as *Follow*: *Strict* or *Loose* since 20 December
2026. A locked curve, the default,
is never let go of: where the map folds with it, the hard edges found by their angle near the
fold give way first; if it is still let go, those within two quads of it are let go of, then all
of them, each time on the other work meshes too. A locked curve that nothing holds makes no mesh:
the remesh fails and names the curve. A free curve is tried on the first work mesh and let go of
where it cannot be followed, as all curves were before. A curve is given only to the piece of the
mesh it lies on (a curve round a head that passes over the eyes is cut there), and a try that
lets go of a locked curve stops before the quantization, where the time went.

## 5. What is shown

**The quads along a curve.** Each curve is drawn as one row of quads on either side of it, laid on
the surface: edges along the curve on it and at `h` either side, edges across it every `h` along
it, `h` read where they fall. The artist sees, while drawing, how many quads the curve takes and
how close to it the next line of edges runs. The number of edges round a closed curve is in the
*Curves* list only, not written in the viewport (Marc, 6 December 2026).

On a hard edge, as a floor meets a wall, the row folds over the edge: one side on each face, each
`h` wide, walked on the surface. The way the surface faces at a station is the mean of the faces
round it, so that the face found nearest, one or the other at random, does not choose the side.

Where the quads cannot be laid, they are drawn in red:

- a bend tighter than `h` (the row inside the bend folds);
- two curves, or a curve and a border or a hard edge, closer than `h` (their rows overlap): the
  engine would need a smaller quad there, which #196 is to ask for;
- an open end, which needs a pole where the line stops, marked by a dot.

These quads are what the size asks for, not the engine's: after a remesh, the result's own
edges along the curve are what tell whether it was held.

**The state of each curve**, after a remesh, in the *Curves* panel (a row per curve: name, marks,
state) and on the strip: **held** (n edges along it), **broken** (k places, drawn as red dots
where the line breaks), **let go** (dashed, red, with the cause). The report of the remesh says
how many curves were held, broken and let go, as it says today how many edges run along the
curves.

Curves are drawn in the colour of their marks (`CURVE_COLOURS`).

## 6. Milestones

One at a time, each its own review, each with `make version`, `FEATURES.md`, `USE_CASES.md` and
the experimental flask.

1. **Curves as data.** `mesh.openclare_loops`, drawn as lines on the source and on its results;
   sent to the engine with the curve objects; *Convert Old Curves*. Done when, on the cube of #195
   and on the ogre, a converted curve gives the same edges as the curve did.
2. **The size and the quads along the curves.** `h(p)` of section 1, from the analysis or uniform
   until it is ready; the strips of quads, the count round a closed curve and the red of
   section 5. Done when, on a sphere of known radius `r` with a size asked for, the count round
   its equator is `2πr / h`, and two curves drawn closer than `h` are red where they are.
3. **Draw and Ring.** The strokes of *Draw Curve* and *Cut Volume* make curves; D3 applied.
   Brought forward by Marc on 27 November 2026, once he had drawn a curve where he wanted a curve.
4. **Pick.** An edge loop of the result made a curve of the source. (Delete written with the tools, 0.30.0.)
   With the states of section 5 (and the two additions of section 4) from here, since a picked
   curve is only worth something if the next remesh says whether it held it. Done when a curve
   picked on a result of the ogre is held by *Remesh Again*, or is said not to be.
5. **Redraw.** Done when the module of rules covers it in tests. (Move and Smooth written with
   the tools, 0.30.0.)
6. **Cut, Join, Close.** (The marks of a curve are set in the panel since 0.30.0.)

## 6 bis. Rewrite as Bezier curves (Marc, 1 December 2026)

The tools are made again on Bezier curves. A curve is a few control points, edited, and the line they make is laid on the surface (`bezier.py`). *Move*, *Push* and *Smooth* go; *Edit Curve*, *Slide Curve*, *Add Point*, *Delete Point* and *Simplify Curve* come, one tool for each action. Section 3 is now that of these tools.

- **B1** (written, no interface): the fit of a stroke on the surface, the line laid on it, and the moves of a control point, of the whole curve and of a segment. A line that cannot be laid is said torn and is never made up; the tools are to keep the last whole one.
- **B2** (written): *Draw Curve* and *Ring Curve* make these curves. A curve drawn before has no curve: it is fitted the first time it is edited. A stroke no curve holds is kept as it was drawn.
- **B3** (written): *Edit Curve* and *Slide Curve*; *Move*, *Push* and *Smooth* removed.
- **B4** (written): *Add Point*, *Delete Point*, *Simplify Curve*.

## 7. Out of scope, for later

- The number of edges along a curve asked for (12 round an eye), which needs the engine: the
  count of section 5 says what the size gives, it does not ask for another.
- The number of quads between two curves (an edge ring), the same.
- A v2 with a setting of several curves: the rows either side held too, not only the line in the middle (asked by Marc on 27 November 2026). Until then only the curve itself goes to the engine; the rows are what the size asks for.
- A curve mirrored by *Symmetry* itself; until then, *Mirror* of each curve (section 3) makes the
  copies, and the curves go through the cut as the curves do.

## 8. Decisions for review

- **D1**: the quad size of the project is the engine's size field `h(p)`, uniform until the
  analysis is ready (section 1), not one size set by hand for the whole project.
- **D2**: curves as data of the mesh, not curve objects (section 2).
- **D3**: the tools of the curves replace *Draw Curve* and *Cut Volume* at milestone 3 (section 3).
- **D4**: the order of the milestones; Draw first, then Pick (changed by Marc on 27 November
  2026: Pick came before Draw).
- **D5**: one tool for each action, no modifier key (Marc, 27 November 2026: "not a demanding pipeline that asks for many shortcuts, all the more since it is an add-on"). Before: one *Curves* tool with Ctrl, Shift and keys for its gestures; before that, Alt, which *Emulate 3 Button Mouse* takes to orbit.
