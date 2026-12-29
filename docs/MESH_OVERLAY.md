# Mesh Overlay: requirements

*[Version française](MESH_OVERLAY.fr.md)*

## Words

- **Curve**: a Bezier curve, open or closed, laid on the surface of a mesh.
- **Point**: a control point of a curve, with two handles.
- **Segment**: the part of a curve between two points that follow each other.
- **Line**: the path of the curve on the surface.
- **End**: the first or last point of an open curve, or its only point.
- **Inner point**: any point that is not an end, hence any point of a closed curve.
- **Corner**: a point whose two handles are free of each other, because at least one is *Vector* or *Free*.
- **Handle types**: *Automatic* follows the neighbouring points and stays in line with the other; *Vector* aims at the neighbouring point; *Aligned* stays in line with the other at its own length; *Free* depends on nothing.
- **Model**: the object DON-02 names.
- **Surface**: the mesh of the model as the view shows it.
- **Size of the model**: the diagonal of its bounding box.
- **Border**: the line where the surface stops.
- **Limb**: a part of the model one can go around, an arm for example.
- **Hard edge**: an edge of the mesh named by DES-12 and DES-13.
- **Overlay**: a set of curves of a mesh, in full a *Mesh Overlay*.
- **Computed overlay**: a set of curves made from the edges of the model, by CPT-02, which no tool edits. It is not one of the overlays of the mesh.
- **Crossing**: a place where the lines of two different curves of the same overlay cut each other.
- **Pin**: two or more points of different curves of the same overlay, held at the same place.
- **Soft pin**: a crossing that no pin holds.
- **Cut**: the line where the plane of the mirror cuts the surface.
- **Drawn side**: the side of the mirror that is drawn on; the other is the side of the images.
- **Mirror pin**: a point held on the cut.
- **Pinned point**: a point held by a pin or by a mirror pin.
- **Tool**: an entry of the table of OUT-05; *Draw On Mesh* is the set that holds them.
- **Gesture**: an action from press to release, or from a key to RAC-16 or RAC-35.
- **Stroke**: what the mouse traces during a gesture of *Draw* or *Ring*.
- **Nothing**: a place of the view with no point, handle or line to take, on the model or off it.
- **Mouse**: the pointer, whether the mouse or the pen moves it.

## Overlays

- **CAL-01** A mesh can carry several overlays.
- **CAL-02** One overlay is active, and the tools draw only in that one and take only its curves.
- **CAL-03** Drawing on a mesh without an overlay creates one, following CAL-09.
- **CAL-04** The properties panel adds, removes, clears, renames, hides and activates an overlay.
- **CAL-05** Clearing an overlay, or removing an overlay that holds curves, asks for confirmation.
- **CAL-06** A hidden overlay is not drawn, and no tool takes its curves.
- **CAL-07** Each overlay keeps its own anchors, even when several overlays lie on the same mesh.
- **CAL-08** Curve settings that belong to one program are outside this specification.
- **CAL-09** An overlay just added becomes active.
- **CAL-10** When the active overlay is removed, the next in the list becomes active, else the last.
- **CAL-11** Every gesture that draws in an active overlay that is hidden is refused by GES-16.
- **CAL-12** The user can make curves of the edges selected on the mesh, in a new overlay, which becomes active by CAL-09, or added to the active one.
- **CAL-13** The selected edges are joined into runs, one curve each, cut where they branch and where their marks change; a run that closes on itself gives a closed curve, and each curve carries the marks of its edges.
- **CAL-14** Adding curves to the active overlay leaves those it has as they are, and is refused while it is hidden, or when there is none.
- **CAL-15** With a mirror, that of the overlay written into, only the curves that reach the drawn side of MIR-05 are made.
- **CAL-16** Making curves of selected edges is a single undo step, and changes neither the mesh, its marks nor the selection.

## Computed overlay

- **CPT-01** An object can carry one computed overlay, added, set and removed as a modifier is, and kept apart from the mesh and from its overlays.
- **CPT-02** Its curves are made of the edges of the model that the sources ticked in this table find.

| Source | The edges it finds | Its settings |
|---|---|---|
| *Marked Edges* | those marked sharp, those marked as seams | which of the two marks, both at first |
| *Degrees* | those whose two faces turn by more than an angle | the angle, 30 degrees at first, and the shape it is measured on, by CPT-03 |
| *Materials* | those between two faces of different materials | none |

- **CPT-03** *Degrees* measures the angle on the model or, if the program has one and it is turned on, on a smoothed shape of it, made before the computed overlay, as the user chooses; the curves lie on the model either way.
- **CPT-04** An edge that several sources find gives one curve, that of the first of them in the order of CPT-02.
- **CPT-05** The edges a source finds are joined into runs, one curve each, cut where they branch and where their marks change, with a point at each end and corner and as many more as hold the line.
- **CPT-06** A curve of *Marked Edges* carries the marks of its edges; those of the other sources carry none.
- **CPT-07** With a mirror, that of MIR-03, only the curves that reach the drawn side of MIR-05 are kept.
- **CPT-08** The curves are computed when the user asks, with *Compute*, or when an action of the program needs them; changing the mesh or a setting computes nothing.
- **CPT-09** *Compute* leaves the program free meanwhile and can be stopped; stopped, it leaves the curves there were before.
- **CPT-10** Once the mesh, a setting or the smoothed shape of CPT-03 has changed, the computed overlay is said to be out of date, and its curves stay shown until the next *Compute*.
- **CPT-11** The panel says how many curves there are, in all and for each source, or that no edge was found.
- **CPT-12** Computing changes neither the mesh nor its overlays.
- **CPT-13** Computed curves are drawn dashed, without points, in the colour of their marks.
- **CPT-14** No tool takes a computed curve, and a click on one says, by GES-16, that it must be applied to be edited.
- **CPT-15** *Apply* puts the curves, as they are shown, in a new overlay of the mesh, by CAL-09, and removes the computed overlay, in a single undo step.
- **CPT-16** Curves applied are curves like any other: they are edited by every tool, and no longer computed.
- **CPT-17** *Apply* is greyed out while there is no curve, and while they are being computed.
- **CPT-18** The hard edges *Degrees* finds are kept apart from the curves, and applied with them. A mesh made to be subdivided has a full crease where a curve followed runs along one, whatever its angle: a curve of *Degrees*, of a seam or a drawn one. The curves are the same with and without them.

## Data

- **DON-01** Anchors and pins are ordinary point attributes, those of this table.

| Attribute | Type | Content |
|---|---|---|
| `position` | float3 | last computed position of the point, in the space of DON-04 |
| `surface_vertices` | int3 | the three vertices of the triangle kept by ARR-05, −1 three times if the point is not anchored |
| `surface_bary` | float2 | weights `u` and `v` of the second and third vertices of the triangle; that of the first is 1 − u − v |
| `surface_face` | int | hidden number of the face, kept by FAC-02 |
| `id` | int | identifier of the point, from 1, unique in its overlay and never used again |
| `pin_kind` | int8 | 0: no pin; 2: held by a pin; 1: reserved |
| `pin_target` | int | `id` of the next point of the same pin, in a loop; 0 without a pin |
| `mirror_axis` | int8 | 0: none; 1, 2, 3: point held on the cut of the X, Y, Z mirror |

- **DON-02** Each overlay names the object that serves as its model.
- **DON-03** Handles are stored as points in space, computed again by ARR-10 when the surface moves.
- **DON-04** Positions and handles are written in the space of the model of DON-02.
- **DON-05** A point that is not anchored keeps its position until ARR-12 or SUI-04 anchors it.

## Files from elsewhere

- **FIC-01** The overlays of a file opened, and those of what is appended or linked, are looked over before anything uses them.
- **FIC-02** A curve is left out when a coordinate of one of its points or handles is not a number, or is beyond 10¹² in size.
- **FIC-03** A pin whose points do not go round in a loop is undone, as is a mirror pin on none of the three planes. The points stay where they are.
- **FIC-04** An anchor on a vertex the mesh does not have, or with weights no triangle gives, is not followed: the point is anchored again from its position.
- **FIC-05** An `id` two points carry, or one too large for others to follow, is given again; the pins are kept.
- **FIC-06** What FIC-02 and FIC-03 take away is counted in the status bar, once. The file on disk is not changed until it is saved.
- **FIC-07** The curves that are sound are kept as they are, whatever else the file holds.
- **FIC-08** The engine refuses, in words, a curve with a coordinate that is not a number, one far from the mesh, and curves too long or too tangled for it.
- **FIC-09** Past 20,000 places where curves may cross, the soft pins that are left are not looked for.

## Anchoring

- **ARR-01** An anchored point is stored as the three vertices of its triangle and two barycentric coordinates, in the attributes of DON-01.
- **ARR-02** A position is anchored at the nearest place of the surface.
- **ARR-03** A face of more than four sides is read with the mesh's own division into triangles.
- **ARR-04** A convex quad is divided between its first and its third vertex, a concave quad between its concave vertex and the opposite one.
- **ARR-05** Among the triangles of the face given by ARR-02, the triangle kept is the one where the smallest of the three weights of ARR-13 is the largest, and the first in a tie.
- **ARR-06** The three vertices of the triangle keep the order the mesh gives them.
- **ARR-07** The point is put back in the plane of the triangle kept, at the place its weights give.
- **ARR-08** The weights are not clamped between 0 and 1, even when the point then falls outside the triangle.
- **ARR-09** A triangle of zero area gives weights `u` and `v` of zero.
- **ARR-10** Each handle is read in the frame of the triangle of its point, turns with it and stretches with it, except ARR-11.
- **ARR-11** On an edge or a vertex of the mesh, each handle is read in the triangle whose plane holds it best, and in a tie in the one it goes into.
- **ARR-12** Every gesture anchors the points it puts down or moves, following ARR-02.
- **ARR-13** The weights of a point in a triangle are those of its perpendicular projection on the plane of that triangle.

## Path of the segments

- **SEG-01** A segment is a cubic Bezier drawn flat in the triangle where its first handle is read by ARR-10 and ARR-11, then rolled on the surface without slipping.
- **SEG-02** A segment is never projected on the surface, nor interpolated between two anchors.
- **SEG-03** On a part of the surface that unfolds flat, the segment is the Bezier curve of the unfolded faces, to the precision of the steps of SEG-06.
- **SEG-04** Before the path is made, each handle is flattened into the plane of the triangle where it is read by ARR-10 and ARR-11.
- **SEG-05** The two handles of a point stay opposite on the unfolded surface, unless the point is a corner.
- **SEG-06** The cubic is walked in steps of about 1% of the size of the model, at least 8 per segment, each starting where the last one ended.
- **SEG-07** A step goes straight in a triangle, then straight on in the next one, unfolded about the shared edge.
- **SEG-08** A step that reaches a vertex of the mesh leaves it with half of the total angle of the faces around that vertex on each side, except SEG-16.
- **SEG-09** Once the faces are divided by ARR-03 and ARR-04, the path depends neither on the numbering of the mesh, nor on the direction of rotation around a vertex, nor on the vertex normals.
- **SEG-10** The segment is rolled again, corrected by its gap at arrival, until it ends on its point in line with its handle, 40 times at most.
- **SEG-11** If SEG-10 does not get there, the best try is kept, and the gap that remains is spread along the segment by walking on the surface.
- **SEG-12** A segment torn by SEG-13 is laid again with its two handles halved, up to 8 times, and the handles stored do not change.
- **SEG-13** A segment is torn if a border stops the walk, or if the gap of SEG-10 exceeds both 1% of the straight distance between its points and 0.5% of the size of the model.
- **SEG-14** Vertices of the mesh at exactly the same place count as one.
- **SEG-15** A gesture that would leave a curve torn in spite of SEG-12 leaves it at its last place without tearing, and the program says so following GES-16.
- **SEG-16** At a vertex of the border of the mesh, a step leaves with half a turn on one of its sides, and stops there if no face lies that way.
- **SEG-17** A new curve that would stay torn in spite of SEG-12 is not created, and the program says so by GES-16.

## Following the mesh

- **SUI-01** As long as the faces do not change, each point keeps its weights and follows its triangle, without a search.
- **SUI-02** A segment is laid again when one of its points, or a face it crosses, has moved.
- **SUI-03** A change of faces is detected by the counts of the mesh and a checksum of the vertices of its faces.
- **SUI-04** When the faces change, each point is anchored again by ARR-02 from its last position, unless it goes by FAC-03 or FAC-08.
- **SUI-05** There is no other way of following than SUI-01 and SUI-04.
- **SUI-06** Following happens as soon as the action that changes the surface is over, in every overlay, even inactive or hidden.
- **SUI-07** Pins and mirror pins are put back in place after the points of SUI-01 and SUI-04.
- **SUI-08** As long as the faces do not change, the only points computed again are the anchored ones, before the segments of SUI-02.
- **SUI-09** The anchoring of SUI-04 happens only after a change of faces, and costs one pass over the faces and one search per point.
- **SUI-10** Undo restores the anchors and the pins with the curves.
- **SUI-11** Undoing only the deformation of the mesh computes the curves again.
- **SUI-12** Computing twice with no change in between gives the same result.
- **SUI-13** Changing the subdivision level shown is a change of faces, which follows SUI-04.
- **SUI-14** A curve that following leaves torn keeps its points and its best path of SEG-11.

## Deleted faces

- **FAC-01** Each face carries a hidden number, copied to the faces it is cut into until FAC-09.
- **FAC-02** Each anchored point keeps the number of its face, that of FAC-01.
- **FAC-03** A point whose face number no longer exists goes, whatever the way of deleting and the size of the hole, except FAC-04.
- **FAC-04** It stays if, within a tenth of the size of the model, the surface turned the same way to within 100 degrees passes under it, and the nearest place is not on a border.
- **FAC-05** A curve that lost a point, or whose line crosses a deleted face, is cut at the border of what is left, on a point added there without changing its shape.
- **FAC-06** On a thin wall, the point of FAC-05 is put on the side of the wall where the deleted face was.
- **FAC-07** The pieces of the curve cut by FAC-05 follow SUP-02, SUP-03 and SUP-04.
- **FAC-08** If the mesh has lost its numbers, a point goes when it is more than 2% of the size of the model away from the surface and the nearest place is on a border.
- **FAC-09** After the anchoring of SUI-04, each face of the mesh before modifiers gets a number of its own, and each point takes that of its face.

## Pins

- **PIN-01** A pin holds at least two points, never two points of one curve, by CON-05 and PIN-12.
- **PIN-02** A point belongs to one pin at most, and may have a mirror pin besides.
- **PIN-03** To pin a point to a curve, a point is inserted on it at the nearest place by EDI-10, except PIN-11.
- **PIN-04** Moving a pinned point moves every point of its pin to the same place and lays their curves again.
- **PIN-05** A pin is saved in the file and holds through editing, simplifying, sculpting and anchoring again.
- **PIN-06** A soft pin is shown by AFF-05, never saved.
- **PIN-07** When a point goes, its pin keeps the other points, except PIN-08.
- **PIN-08** A pin left with a single point goes.
- **PIN-09** Pinning a crossing puts a point on each of the two curves, except PIN-11, and pins these two points.
- **PIN-10** Pinning a point already pinned makes the two pins one, except CON-05.
- **PIN-11** No point is added where the curve already has one within 0.5% of the size of the model: that one serves.
- **PIN-12** A fusion of CON-01 that would leave two points of one curve in one pin removes that pin, and the program says so in the status bar.

## Connection

When two points A and B are brought together:

| Requirement | A | B | At the same place | Apart |
|---|---|---|---|---|
| **CON-01** | an end | an end of another curve | the curves fuse into one, with a single point, except MIR-25 | the curves fuse into one, by a segment, except MIR-08 |
| **CON-02** | an end | the other end of the same curve | the curve closes, with a single point, except CON-21 | the curve closes, by a segment, except CON-21 |
| **CON-03** | an end | an inner point of another curve | a pin, by PIN-10 | the curve of A goes on to B, then a pin, by PIN-10 |
| **CON-04** | an inner point | an inner point of another curve | a pin, by PIN-10 | a new curve goes from A to B, pinned to both, by PIN-10 |
| **CON-05** | a point | a point of the same curve, other than CON-02 | refused | refused |

- **CON-06** Every gesture that brings points together follows CON-01 to CON-05.
- **CON-07** A curve taken by its line first gets a point there by PIN-03, treated as an inner point unless it is an end already there.
- **CON-08** Joining a group of points gives the same result whatever the order in which the points and curves are taken.
- **CON-09** First, each curve keeps only its point nearest to the middle of the points taken, or its two ends if those are what is taken.
- **CON-10** Next, each curve taken without a point gets one by CON-07, and all the points go to the middle of CON-09, laid on the surface.
- **CON-11** Next, the two ends of one curve close it by CON-02.
- **CON-12** Next, the ends left fuse two by two by CON-01, in the order of their curves in the overlay.
- **CON-13** Last, if two points or more are left, they are held by a single pin.
- **CON-14** With fewer than two points left to join after CON-09 and CON-10, nothing is done, except MIR-17.
- **CON-15** Joining two selected points brings them together without moving them, by CON-01 to CON-05.
- **CON-16** Joining more than two selected points joins them as a group, by CON-09 to CON-14.
- **CON-17** With *Pin*, a point dragged onto another point, or onto another curve by CON-07, is brought there, then joined by the column "At the same place".
- **CON-18** The lasso of *Pin* joins as one group, by CON-09 to CON-14, the points it surrounds and the curves whose line runs through it, except CON-19.
- **CON-19** A lasso of *Pin* that surrounds a crossing without any point follows PIN-09.
- **CON-20** Two points are at the same place when less than a millionth of the size of the model apart.
- **CON-21** A curve that would have fewer than three points once closed does not close.

## Mirror

- **MIR-01** The mirror is the plane through the origin of the model, perpendicular to its X, Y or Z axis.
- **MIR-02** The button of an axis turns the mirror on across that axis, in place of any other axis, and the same button turns it off.
- **MIR-03** With no axis chosen and the mirror not turned off by MIR-02, the mirror follows the symmetry of the program, else the first mirror modifier of the model shown in the view, across its first axis.
- **MIR-04** Only one side of the mirror is drawn on, the drawn side.
- **MIR-05** With no choice made, the drawn side is the one where the distances of the points to the plane add up to the most, else the one with the most vertices before modifiers to within 10%, else the positive side.
- **MIR-06** A button in the header names the drawn side, *Draw +X* for example, and flips it.
- **MIR-07** Flipping the drawn side by MIR-06 leaves the curves already drawn where they are.
- **MIR-08** No curve crosses the cut, and each curve stays on its side, except MIR-24.
- **MIR-09** A point taken beyond the cut stops at the nearest place on it and is pinned there.
- **MIR-10** A point pinned on the cut slides along it, until MIR-14.
- **MIR-11** An end pinned on the cut leaves the plane at a right angle.
- **MIR-12** A pin with a point pinned on the cut is held there as a whole.
- **MIR-13** Two ends pinned on the cut stay there when they fuse by CON-01.
- **MIR-14** Unpinning by SUP-13, or splitting by SUP-08, a point of the cut removes its mirror pin.
- **MIR-15** A mirror pin acts only if the mirror is on across its axis, and is kept otherwise.
- **MIR-16** An end or a new point brought within 12 pixels of the cut lands on it and is pinned there.
- **MIR-17** With *Pin*, a point dropped within 12 pixels of the cut, or surrounded together with a piece of it, is pinned there.
- **MIR-18** A stroke begun on the side of the images starts where the mouse crosses the cut, and its start is pinned there.
- **MIR-19** Released before crossing the cut, the stroke of MIR-18 creates nothing.
- **MIR-20** A stroke loses its parts beyond the cut, and each part left becomes a curve, pinned to the cut where it was cut.
- **MIR-21** A curve of *Ring* that the plane crosses keeps its longest part on the drawn side, open and pinned to the cut by its two ends.
- **MIR-22** A curve of *Ring* made wholly on the side of the images is created on the drawn side, mirrored.
- **MIR-23** Extruding towards the side of the images is refused, except within the distance of MIR-16.
- **MIR-24** A curve that crosses the cut, because the mirror or a change of the mesh came after it, stays whole until the first gesture that takes it, which keeps only the side where it lies most by the measure of MIR-05.
- **MIR-25** Two ends brought together on the cut from the two sides of the mirror are pinned, not fused.
- **MIR-26** Extruding an end on the cut towards the side opposite its curve creates a new curve, pinned to that end.
- **MIR-27** Each overlay has its own mirror and its own drawn side.

## Gestures

- **GES-01** The wheel and the middle button turn, move and zoom the view, even during a gesture.
- **GES-02** A left click with no key held belongs to the active tool; outside a gesture, with Shift, Ctrl or Alt, it does the same thing in every tool.
- **GES-03** The shortcuts of RAC-02 to RAC-33 work with every tool and never reach the object.
- **GES-04** No tool has a shortcut of its own, except F in *Draw* and *Pull*, which sets the radius of the circle around the mouse by GES-05.
- **GES-05** While it is being set, moving the mouse away from the centre enlarges the circle, its radius is written inside it and a click keeps it.
- **GES-06** The settings of a tool are in its header.
- **GES-07** A gesture acts on the surface, at the place nearest to the eye under the mouse.
- **GES-08** No point is put off the model: a click there is refused by GES-16, and a dragged point keeps its last place on the surface.
- **GES-09** Esc or the right button cancels the gesture under way, removes what it created and puts back what it changed.
- **GES-10** A click acts on release, and dragging more than 3 pixels away before releasing gives it up.
- **GES-11** A point, a handle shown by AFF-02 or a line is taken within 12 pixels of the mouse, in this order, the nearest first.
- **GES-12** What a gesture creates becomes the selection.
- **GES-13** No gesture begun by a press on the surface waits for a second click.
- **GES-14** A gesture is a single undo step, which carries its name.
- **GES-15** A change of selection is an undo step.
- **GES-16** A gesture that does nothing says why in the status bar.
- **GES-17** Neither a click nor a lasso takes what the surface hides from the eye.

## Tools

- **OUT-01** When a mesh is active, drawing is done with a tool or a mode named *Draw On Mesh*.
- **OUT-02** When the active object is not a mesh, this tool or mode is greyed out, with the reason.
- **OUT-03** *Select* is on each time *Draw On Mesh* is taken.
- **OUT-04** Clicking the active tool, or pressing Esc outside a gesture, goes back to *Select*.
- **OUT-05** The kind chosen, *Points* by default, sets what *Select* takes and the tools shown, following this table.

| Kind | A click, a lasso and *All* take | Tools shown, in this order |
|---|---|---|
| *Points* | points | *Select*, *Draw*, *Add Point*, *Extrude*, *Delete Point*, *Dissolve Point* |
| *Curves* | the curves touched, whole | *Select*, *Draw*, *Edit Curve*, *Ring*, *Slide*, *Pull*, *Simplify*, *Delete Curve* |
| *Pins* | pinned points only | *Select*, *Draw*, *Pin*, *Split* |

- **OUT-06** A tool that the new kind does not show by OUT-05 gives way to *Select*.
- **OUT-07** Changing the kind keeps the selection.

## Selection

- **SEL-01** In *Points*, clicking a point selects it alone, and clicking a line selects every point of its curve; the other kinds follow OUT-05.
- **SEL-02** A lasso starts on nothing and takes the points it surrounds, or in *Curves* the curves of which it touches a point or the line, following OUT-05.
- **SEL-03** Dragging an item that is not selected selects it first: its whole curve if it is a line, if the tool is *Slide* or if *Select* is in *Curves*, else the point alone.
- **SEL-04** Dragging an item already selected does not change the selection.
- **SEL-05** The clicks of tools other than *Select* act on what they press, whatever the kind of OUT-05.
- **SEL-06** In the header, *Set*, *Extend* and *Subtract* set whether a click or a lasso replaces, extends or reduces the selection; Shift and Ctrl keep their effect of RAC-06 and RAC-13.

## Drawing

- **DES-01** With *Draw*, pressing on the model and dragging draws a stroke on the surface.
- **DES-02** The point that draws follows the mouse at the end of a rope, adjustable, 30 pixels long by default.
- **DES-03** Going back along the stroke erases it up to there.
- **DES-04** On release, a Bezier curve is fitted to the stroke within 5 pixels, adjustable, laid on the surface and added to the active overlay, except MIR-20.
- **DES-05** This curve is pinned at each crossing by PIN-09.
- **DES-06** An end of the stroke, at its start as on release, put within 12 pixels of another curve connects with it by CON-01, CON-03 and CON-07, except DES-08.
- **DES-07** The connections of DES-06 and DES-09 are judged under the mouse, and releasing on one of them carries the stroke on to the mouse.
- **DES-08** Pressing within 12 pixels of an end takes its curve up again.
- **DES-09** Releasing within 12 pixels of the start of the curve drawn or taken up closes it by CON-02.
- **DES-10** Pressing off the model shows "Draw on the model", by GES-16.
- **DES-11** With *Snap to Hard Edges*, the stroke follows the nearest hard edge within the snap radius, 15 pixels by default, and turns where two hard edges meet.
- **DES-12** Hard edges are those the program finds itself, else the folds of the mesh of more than 30 degrees, and always those of DES-13.
- **DES-13** Edges marked sharp and the borders of the mesh are hard edges.
- **DES-14** *Ring* creates the closed curve where the limb the stroke crosses is cut by the plane through the eye and the two ends of the stroke, except MIR-21 and MIR-22.

## Editing

- **EDI-01** Moving, turning or scaling acts on every selected point, each laid on the surface under its new place on the screen by GES-07 and GES-08, except EDI-03.
- **EDI-02** Turning and scaling are done about the middle of the selection on the screen.
- **EDI-03** When a single point is selected, turning and scaling act on its handles.
- **EDI-04** With *Snap to Hard Edges*, a dragged point lands on the hard edge nearest to the mouse within the snap radius of DES-11; holding Ctrl reverses this setting.
- **EDI-05** The end of a dragged handle follows the mouse on the model.
- **EDI-06** Dragging an *Automatic* handle makes it *Aligned*, and a *Vector* handle becomes *Free*.
- **EDI-07** The other handle stays in line by SEG-05, unless Alt is held, which makes the point a corner.
- **EDI-08** Dragging a line bends the segment so that it passes under the mouse.
- **EDI-09** The type chosen, *Automatic*, *Vector*, *Aligned* or *Free*, applies to both handles of each selected point.
- **EDI-10** Inserting a point on a line keeps the shape of the curve and takes no account of the selection.
- **EDI-11** Inserting a point on a crossing follows PIN-09.
- **EDI-12** *Slide* moves the whole curve along the surface, and only along the limb if it goes around it.
- **EDI-13** Each click of *Simplify* fits the curve with fewer points, until none can go, and keeps the pinned points by PIN-05.
- **EDI-14** At each dab of the brush, *Pull* pulls the parts of curves under its circle, 40 pixels in radius by default, towards their nearest hard edge, by *Strength* at the centre and less towards the rim of the circle.
- **EDI-15** *Pull* puts onto the hard edge a part within 5% of the radius of it, and makes a corner where two hard edges meet.
- **EDI-16** *Pull* moves neither a point outside the circle of the brush nor a pinned point.
- **EDI-17** *Pull* moves nothing if there is no hard edge within the radius of its circle.

## Extruding and closing

- **EXT-01** Extruding acts on each selected point, by EXT-02 or EXT-03, and only once for the points of one pin.
- **EXT-02** Extruding an end carries its curve on by one point, except MIR-26.
- **EXT-03** Extruding an inner point creates a new curve, whose first point is pinned to it.
- **EXT-04** After E, the new points follow the mouse until the click, and each curve is at every moment the one Ctrl+click would make there.
- **EXT-05** With no selection, Ctrl+click creates a point alone, the start of a new curve.
- **EXT-06** A new point put within 12 pixels of a point of another curve, or of the other end of its own, connects with it by CON-01 to CON-03.
- **EXT-07** A new point that EXT-06 does not connect, put within 12 pixels of the line of another curve, is pinned to it by PIN-03, to the nearest if there are several.
- **EXT-08** With the *Extrude* tool, clicking a point that is not selected selects it alone, and any other click with no key held acts as Ctrl+click.
- **EXT-09** *Toggle Cyclic* acts on each curve with a selected point, closes an open curve by a segment, and opens a closed curve between its last point and its first.
- **EXT-10** With Ctrl+click, the new points keep their layout on the screen, their middle under the mouse, each laid by GES-07 and GES-08.

## Deleting and splitting

- **SUP-01** Deleting a point also removes the segments on both sides of it.
- **SUP-02** An open curve is then cut into pieces, and a closed curve opens.
- **SUP-03** Each piece becomes a curve, and the first keeps the place of the old one in the overlay.
- **SUP-04** After a deletion, a dissolve or a cut, a curve of fewer than two points goes.
- **SUP-05** Dissolving an inner point closes the curve up between its neighbours, whose handles keep their direction and take the length that best leaves the line in place, except SUP-04.
- **SUP-06** Dissolving an end shortens the curve to the next point, except SUP-04.
- **SUP-07** *Delete Curve* deletes the curve clicked.
- **SUP-08** Splitting a pinned point takes it out of its pin by PIN-07 and leaves it in place.
- **SUP-09** Splitting an inner point that is not pinned of an open curve gives two curves that end there, each with its own point.
- **SUP-10** Splitting a point that is not pinned of a closed curve opens the curve there, with an end on each side.
- **SUP-11** Splitting removes no point and moves no line.
- **SUP-12** An end that is not pinned cannot be split, and the program says so by GES-16.
- **SUP-13** Unpinning takes the points out of their pin by PIN-07, without ever splitting.

## Display

| Requirement | What is shown | When |
|---|---|---|
| **AFF-01** | the active overlay in colour, the others faded | always, except CAL-06 |
| **AFF-02** | the handles of each selected point | a point is selected |
| **AFF-03** | a wide band in the selection colour under the line, lighter for the active curve | a whole curve is selected |
| **AFF-04** | a ring on each pinned point, even when selected | always |
| **AFF-05** | a pale dot on each soft pin | always |
| **AFF-06** | no number on the curves | always |
| **AFF-07** | what the click would take by GES-11, lit, and by the mouse the verb and the noun of the action, *Select point*, *Extrude point* or *Split curve* for example | before a click |
| **AFF-08** | a ring at each connection to come of DES-05, DES-06 and MIR-16, with *Pin*, *Fuse* or *Mirror* | during a stroke of *Draw* |
| **AFF-09** | a ring at the start of the stroke, full and with *Close* when releasing would close the curve by DES-09 | the stroke comes back near its start |
| **AFF-10** | the snap radius around the mouse | *Snap to Hard Edges* is on in *Draw* |
| **AFF-11** | the circle of the brush around the mouse | in *Pull* |
| **AFF-12** | the closed curve to come, or why there is none | during *Ring* |
| **AFF-13** | the cut in the colour of the axis, and the image of each curve | the mirror is on |
| **AFF-14** | the drawn side, tinted with the colour of the axis | the mirror is on and *Draw On Mesh* is taken |
| **AFF-15** | an arrow towards the drawn side, with *Mirror: +X* | in *Draw*, on the drawn side, within 60 pixels of the cut |
| **AFF-16** | the arrow of AFF-15, with *Mirror: starts on +X* | in *Draw*, on the side of the images |
| **AFF-17** | the part lost by MIR-20 faded in the colour of the axis, a ring where the stroke stops, tied to the mouse, and *Mirror: stops here* | a stroke goes beyond the cut |
| **AFF-18** | the keys of the gesture, in the status bar | during a gesture |
| **AFF-19** | the number of points gone with their faces by FAC-03 and FAC-08, in the status bar | after faces are deleted |

## Shortcuts

| Requirement | Action | Keyboard and mouse | Pen |
|---|---|---|---|
| **RAC-01** | Choose a tool | Shift Space | tap the tool |
| **RAC-02** | Choose the kind | 1, 2, 3 | header *Points*, *Curves*, *Pins* |
| **RAC-03** | Draw a curve | – | *Draw*, drag |
| **RAC-04** | Go around a limb | – | *Ring*, drag |
| **RAC-05** | Select a point or a curve | click the point or the line | tap |
| **RAC-06** | Add to the selection, or take out what is already in it | Shift+click | header *Extend* or *Subtract*, tap |
| **RAC-07** | Select all | A | menu *Select*, *All* |
| **RAC-08** | Select nothing | Alt A, click on nothing | menu *Select*, *None*; tap on nothing |
| **RAC-09** | Invert the selection | Ctrl I | menu *Select*, *Invert* |
| **RAC-10** | Select every point of the curves the selection already touches | Ctrl L | menu *Select*, *Linked* |
| **RAC-11** | Add the curve under the mouse | L | – |
| **RAC-12** | Add or take out the curve under the mouse | Shift L | – |
| **RAC-13** | Select with a lasso; add; take out | drag from nothing; with Shift; with Ctrl | drag from nothing; *Extend*; *Subtract* |
| **RAC-14** | Move the selection, by EDI-01 | drag a point, G | drag a point, header *Move* |
| **RAC-15** | Turn, scale | R, S | header *Rotate*, *Scale* |
| **RAC-16** | Keep the gesture | release, click, Enter, Space | release, tap |
| **RAC-17** | Bend a segment, or move a handle | drag the line or the handle | *Edit Curve*, drag |
| **RAC-18** | Change the handle type | V | header *Handle Type* |
| **RAC-19** | Set the radius of the circle of *Draw* or *Pull*, by GES-04 | F | header of *Draw* or *Pull* |
| **RAC-20** | Slide a curve | – | *Slide*, drag |
| **RAC-21** | Pull onto the hard edges | – | *Pull*, drag |
| **RAC-22** | Insert a point | Alt+click on a line | *Add Point*, tap |
| **RAC-23** | Extrude | Ctrl+click, E | *Extrude*, tap |
| **RAC-24** | Join the selected points, by CON-15 and CON-16 | Ctrl P; F except in *Draw* and *Pull* | menu *Curve*, *Join* |
| **RAC-25** | Close or open a curve | Alt C; F with its two ends selected, except in *Draw* and *Pull* | menu *Curve*, *Toggle Cyclic* |
| **RAC-26** | Delete points | X, Del | *Delete Point*, tap; menu *Curve*, *Delete* |
| **RAC-27** | Dissolve points | Ctrl X | *Dissolve Point*, tap; menu *Curve*, *Dissolve* |
| **RAC-28** | Delete a curve | all its points, X | *Delete Curve*, tap |
| **RAC-29** | Simplify a curve | – | *Simplify*, tap |
| **RAC-30** | Pin with a lasso | P, lasso | *Pin*, drag from nothing |
| **RAC-31** | Pin a crossing, by PIN-09 | Alt+click on it | *Pin*, lasso around it |
| **RAC-32** | Unpin | Alt P | *Split*, tap a pinned point; menu *Curve*, *Unpin* |
| **RAC-33** | Split | Y | *Split*, tap; menu *Curve*, *Split* |
| **RAC-34** | Turn the mirror on or off | header *Mirror* X, Y, Z | header *Mirror* X, Y, Z |
| **RAC-35** | Cancel a gesture, by GES-09 | Esc, right button | side button |

- **RAC-36** The column "Pen" holds for the pen and for the mouse, with no key held.
- **RAC-37** A dash says that the action has no way in that column.
- **RAC-38** The clicks and drags with no key held of the column "Keyboard and mouse" are those of *Select*.

## Procedural graphs

- **GRA-01** Procedural graphs can read the attributes of DON-01.
- **GRA-02** A node gives the graph of an overlay: its nodes are the pins, the soft pins and the free ends, its edges the pieces of curve between them, and a closed curve without a node is an edge in a loop.
- **GRA-03** The graph of GRA-02 gives the closed regions, as face groups or masks.
