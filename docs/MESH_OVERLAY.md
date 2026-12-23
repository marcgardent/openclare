# Mesh Overlay: requirements

*[Version française](MESH_OVERLAY.fr.md)*

## Words

- **Curve**: a Bezier curve laid on the surface of a mesh.
- **Point**: a control point of a curve, with two handles.
- **Line**: the path of the curve on the surface.
- **End**: the first or last point of an open curve.
- **Inner point**: any point that is not an end.
- **Overlay**: a set of curves of a mesh, in full a *Mesh Overlay*.
- **Pin**: two or more points of different curves, held at the same place.
- **Soft pin**: a crossing of two curves that no pin holds.
- **Cut**: the line where the plane of the mirror cuts the mesh.
- **Drawn side**: the side of the mirror that is drawn on; the other is the side of the images.
- **Mirror pin**: a point held on the cut.

## Overlays

- **CAL-01** A mesh can carry several overlays.
- **CAL-02** One overlay is active, and the tools draw in that one.
- **CAL-03** Drawing on a mesh without an overlay creates one.
- **CAL-04** The properties panel adds, removes, renames, hides and activates an overlay.
- **CAL-05** Clearing an overlay, or removing an overlay that holds curves, asks for confirmation.
- **CAL-06** A hidden overlay is not drawn, and no tool takes its curves.
- **CAL-07** Each overlay keeps its own anchors, even when several overlays lie on the same mesh.
- **CAL-08** Curve settings that belong to one program are outside this specification.

## Data

- **DON-01** Anchors and pins are ordinary point attributes, those of this table.

| Attribute | Type | Content |
|---|---|---|
| `position` | float3 | last computed position of the point |
| `surface_vertices` | int3 | the three vertices of the triangle the point lies on, −1 if it is not anchored |
| `surface_bary` | float2 | weights `u` and `v` of the second and third corners of the triangle; that of the first is 1 − u − v |
| `surface_face` | int | hidden number of the face, that of FAC-02 |
| `id` | int | identifier of the point, unique in its overlay and never used again |
| `pin_kind` | int8 | 0: free; 2: pinned; 1: reserved |
| `pin_target` | int | `id` of the next point of the same pin, in a loop |
| `mirror_axis` | int8 | 0: none; 1, 2, 3: point held on the cut of the X, Y, Z mirror |

- **DON-02** Each overlay names the object that serves as its surface.
- **DON-03** Handles are stored as points in space.

## Anchoring

- **ARR-01** An anchored point is stored as the three vertices of its triangle and two barycentric coordinates.
- **ARR-02** A position is anchored at the nearest place of the surface as the view shows it.
- **ARR-03** A face of more than three sides is read with the mesh's own division into triangles.
- **ARR-04** A convex quad is divided between its vertices 0 and 2, a concave quad from its concave vertex.
- **ARR-05** The triangle kept is the one where the smallest of the three weights is the largest.
- **ARR-06** The three corners of the triangle keep the order the mesh gives them.
- **ARR-07** The point is put back exactly on the triangle kept.
- **ARR-08** The weights are not clamped between 0 and 1.
- **ARR-09** A flat triangle gives weights of zero.
- **ARR-10** Each handle is read in the frame of the triangle of its point and turns with it.
- **ARR-11** On an edge or a vertex of the mesh, each handle is read in the triangle whose plane holds it best.
- **ARR-12** Every drawing tool anchors the points it puts down.

## Path of the segments

- **SEG-01** A segment is a cubic Bezier drawn flat in the plane of the starting triangle, then rolled on the mesh without slipping.
- **SEG-02** A segment is never projected on the surface, nor interpolated between two anchors.
- **SEG-03** On a part of the mesh that unfolds flat, the segment is exactly the Bezier curve of the unfolded faces.
- **SEG-04** Before the path is made, each handle is flattened into the plane of its triangle.
- **SEG-05** The two handles of a point stay opposite, unless the point is a corner.
- **SEG-06** The cubic is walked in small steps, each starting where the last one ended.
- **SEG-07** A step goes straight in a triangle, then straight on in the next one, unfolded about the shared edge.
- **SEG-08** A step that reaches a vertex leaves it with half of the total angle of the faces around that vertex on each side.
- **SEG-09** The path depends neither on the numbering of the mesh, nor on the direction of rotation around a vertex, nor on the vertex normals.
- **SEG-10** The segment is rolled again, corrected by its gap at arrival, until it ends on its point in line with its handle.
- **SEG-11** The best try is kept, and the gap that remains is spread along the segment.
- **SEG-12** If a handle carries the segment beyond a border, the handles are halved, up to 8 times.
- **SEG-13** A segment is torn if a border stops the walk, or if the gap exceeds both 1% of the distance between its points and half a step.
- **SEG-14** Vertices at exactly the same place count as one.
- **SEG-15** A curve that cannot be laid without tearing stays at its last possible place, and the program says so.

## Following the mesh

- **SUI-01** As long as the faces do not change, each point keeps its weights and follows its triangle, without a search.
- **SUI-02** The segments are laid again between the points that moved.
- **SUI-03** A change of faces is detected by the counts of the mesh and a checksum of the vertices of its faces.
- **SUI-04** When the faces change, each point is anchored again at the place nearest to its last position.
- **SUI-05** There is no other way of following.
- **SUI-06** Following happens as soon as the action that changes the mesh is over.
- **SUI-07** Pins and mirror pins are put back in place after the anchors.
- **SUI-08** As long as the faces do not change, only the anchored points are computed again.
- **SUI-09** After a change of faces, anchoring again costs one pass over the faces and one search per point, only when needed.
- **SUI-10** Undo restores the anchors and the pins with the curves.
- **SUI-11** Undoing only the deformation of the mesh computes the curves again.
- **SUI-12** Computing twice gives the same result.
- **SUI-13** Changing the subdivision level shown is a change of faces.

## Deleted faces

- **FAC-01** Each face carries a hidden number, copied to the faces it is cut into.
- **FAC-02** Each anchored point keeps the number of its face.
- **FAC-03** A point whose face number no longer exists goes, whatever the way of deleting and the size of the hole.
- **FAC-04** It stays if a face turned the same way passes under it, without stopping there, within a tenth of the size of the object.
- **FAC-05** The curve is cut at the border of what is left of the mesh, on a point added there without changing its shape.
- **FAC-06** This point is put on the side the deleted face was turned to.
- **FAC-07** The pieces of the curve follow SUP-02, SUP-03 and SUP-04.
- **FAC-08** If the mesh has lost its numbers, a point goes when it lies over a hole.

## Pins

- **PIN-01** A pin holds at least two points, never two points of one curve.
- **PIN-02** A point belongs to one pin at most.
- **PIN-03** To pin a point to a curve, a point is put on the curve at the nearest place.
- **PIN-04** Moving a pinned point moves every point of its pin and lays their curves again.
- **PIN-05** A pin is saved in the file and holds through editing, sculpting and anchoring again.
- **PIN-06** A soft pin is shown, never saved.
- **PIN-07** When a point goes, its pin keeps the other points.
- **PIN-08** A pin left with a single point goes.
- **PIN-09** Pinning a crossing puts a point on each of the two curves and pins these two points.

## Connection

When two points A and B are brought together:

| Requirement | A | B | At the same place | Apart |
|---|---|---|---|---|
| **CON-01** | an end | an end of another curve | the curves fuse into one, with a single point, except MIR-25 | the curves fuse into one, by a segment |
| **CON-02** | an end | the other end of the same curve | the curve closes, with a single point | the curve closes, by a segment |
| **CON-03** | an end | an inner point of another curve | a pin | the curve of A goes on to B, then a pin |
| **CON-04** | an inner point | an inner point of another curve | a pin | a new curve goes from A to B, pinned to both |
| **CON-05** | a point | a point of the same curve, other than CON-02 | refused | refused |

- **CON-06** Every gesture that brings points together follows this rule.
- **CON-07** A curve taken by its line first gets a point there, treated as an inner point.
- **CON-08** Joining a group of points gives the same result whatever the order of the points and curves.
- **CON-09** First, each curve keeps only its point nearest to the middle of the points taken, or its two ends if those are what is taken.
- **CON-10** Next, each curve taken without a point gets one, and all the points go to the middle.
- **CON-11** Next, the two ends of one curve close it.
- **CON-12** Next, the ends left fuse two by two, in the order of their curves.
- **CON-13** Last, all that is left is held by a single pin.
- **CON-14** With fewer than two points to join, nothing is done.
- **CON-15** Joining two selected points brings them together without moving them.
- **CON-16** Joining more than two selected points joins them as a group.
- **CON-17** With *Pin*, a point dragged onto another point or onto a curve is brought there and joined.
- **CON-18** The lasso of *Pin* joins as one group the points it surrounds and the curves whose line runs through it.
- **CON-19** A lasso of *Pin* that surrounds a crossing without any point follows PIN-09.

## Mirror

- **MIR-01** The mirror is the plane through the origin of the object, perpendicular to its X, Y or Z axis.
- **MIR-02** The button of an axis turns the mirror on, and the same button turns it off.
- **MIR-03** With no axis chosen and the mirror not turned off, the mirror follows the symmetry of the program, else the first mirror modifier of the object shown in the view.
- **MIR-04** Only one side of the mirror is drawn on, the drawn side.
- **MIR-05** With no choice made, the drawn side is the one that holds the most curves, else the most mesh before modifiers, else the positive side.
- **MIR-06** A button in the header names the drawn side, *Draw +X* for example, and flips it.
- **MIR-07** Flipping the drawn side leaves the curves already drawn where they are.
- **MIR-08** No curve crosses the cut, and each curve stays on its side.
- **MIR-09** A point taken beyond the cut stops at the nearest place on it and is pinned there.
- **MIR-10** A point pinned on the cut slides along it.
- **MIR-11** An end pinned on the cut leaves the plane at a right angle.
- **MIR-12** A pin with a point pinned on the cut is held there as a whole.
- **MIR-13** Two ends pinned on the cut stay there when they fuse.
- **MIR-14** Unpinning or splitting a point of the cut removes its mirror pin.
- **MIR-15** With the mirror off, mirror pins are kept without acting, and act again when it is turned back on.
- **MIR-16** An end or a new point brought within 12 pixels of the cut lands on it and is pinned there.
- **MIR-17** With *Pin*, a point dropped on the cut, or surrounded together with a piece of it, is pinned there.
- **MIR-18** A stroke begun on the side of the images starts where the mouse crosses the cut, and its start is pinned there.
- **MIR-19** Released before crossing the cut, this stroke creates nothing.
- **MIR-20** A stroke loses its parts beyond the cut, and each part left becomes a curve.
- **MIR-21** A curve of *Ring* that the plane crosses keeps the drawn side, open and pinned to the cut by its two ends.
- **MIR-22** A curve of *Ring* made on the side of the images is created on the drawn side, mirrored.
- **MIR-23** Extruding towards the side of the images is refused.
- **MIR-24** A curve older than the mirror that crosses the cut stays whole until the first gesture that takes it, which cuts it on the side where most of it lies.
- **MIR-25** Two ends brought together on the cut from the two sides of the mirror are pinned, not fused.

## Gestures

- **GES-01** The wheel and the middle button turn, move and zoom the view, even during a gesture.
- **GES-02** A left click with no key held belongs to the active tool; with Shift, Ctrl or Alt, it does the same thing in every tool.
- **GES-03** The shortcuts of the curves work with every tool and never reach the object.
- **GES-04** No tool has a shortcut of its own, except F in *Draw* and *Pull*, which sets the radius of the circle around the mouse.
- **GES-05** While it is being set, moving the mouse away from the centre enlarges the circle, its radius is written inside it and a click keeps it.
- **GES-06** The settings of a tool are in its header.
- **GES-07** A gesture acts on the surface as the view shows it.
- **GES-08** A place off the model is refused or ignored.
- **GES-09** Esc or the right button cancels the gesture under way and removes what it created.
- **GES-10** A click acts on release, and dragging away before releasing gives it up.
- **GES-11** A point, a handle or a line is taken within 12 pixels of the mouse.
- **GES-12** What a gesture creates becomes the selection.
- **GES-13** No gesture waits for a second click.
- **GES-14** A gesture is a single undo step, which carries its name.
- **GES-15** A change of selection is an undo step.
- **GES-16** A gesture that does nothing says why in the status bar.

## Tools

- **OUT-01** When a mesh is active, drawing is done with a tool or a mode named *Draw On Mesh*.
- **OUT-02** When the active object is not a mesh, this tool or mode is greyed out, with the reason.
- **OUT-03** *Select* is on each time *Draw On Mesh* is taken.
- **OUT-04** Clicking the active tool, or pressing Esc outside a gesture, goes back to *Select*.
- **OUT-05** The tools act on one kind at a time, *Points* by default, following this table.

| Kind | A click, a lasso and *All* take | Tools shown, in this order |
|---|---|---|
| *Points* | points | *Select*, *Draw*, *Add Point*, *Extrude*, *Delete Point*, *Dissolve Point* |
| *Curves* | the curves touched, whole | *Select*, *Draw*, *Edit Curve*, *Ring*, *Slide*, *Pull*, *Simplify*, *Delete Curve* |
| *Pins* | pinned points only | *Select*, *Draw*, *Pin*, *Split* |

- **OUT-06** A tool that the new kind does not show gives way to *Select*.
- **OUT-07** Changing the kind keeps the selection.

## Selection

- **SEL-01** Clicking a point selects it alone; clicking a line selects every point of its curve.
- **SEL-02** A lasso starts on nothing and takes what it surrounds.
- **SEL-03** Dragging an item that is not selected selects it: the whole curve for a line, with *Slide* and in *Curves*, else the point pressed.
- **SEL-04** Dragging an item already selected does not change the selection.
- **SEL-05** The clicks of tools other than *Select* act on what they press, whatever the kind.
- **SEL-06** In the header, *Set*, *Extend* and *Subtract* set whether a click or a lasso replaces, extends or reduces the selection; Shift and Ctrl keep their effect.

## Drawing

- **DES-01** With *Draw*, pressing on the model and dragging draws a stroke on the surface.
- **DES-02** The point that draws follows the mouse at the end of a rope.
- **DES-03** Going back along the stroke erases it up to there.
- **DES-04** On release, a Bezier curve is fitted to the stroke, laid on the surface and added to the active overlay.
- **DES-05** This curve is pinned at each crossing with another curve.
- **DES-06** An end released on another curve snaps to it and connects with it.
- **DES-07** Connections are judged under the mouse, and releasing on one of them carries the stroke on to the mouse.
- **DES-08** Pressing near an open end takes its curve up again.
- **DES-09** Releasing near the start of the stroke closes the curve.
- **DES-10** Pressing off the model shows "Draw on the model".
- **DES-11** With *Snap to Hard Edges*, the stroke follows the nearest hard edge within the snap radius and turns at the corner of two hard edges.
- **DES-12** Hard edges are those the program finds itself, else the folds of the mesh.
- **DES-13** Edges marked sharp and the borders of the mesh are always hard edges.
- **DES-14** *Ring* creates the closed curve that the plane of the view cuts around the limb the stroke crosses.

## Editing

- **EDI-01** Moving, turning or scaling acts on every selected point, each laid on the surface under its new place on the screen.
- **EDI-02** Turning and scaling are done about the middle of the selection on the screen.
- **EDI-03** When a single point is selected, turning and scaling act on its handles.
- **EDI-04** With *Snap to Hard Edges*, a dragged point lands on the hard edge near the mouse; holding Ctrl reverses this setting.
- **EDI-05** The end of a dragged handle follows the mouse on the model.
- **EDI-06** Dragging an *Automatic* handle makes it *Aligned*, and a *Vector* handle becomes *Free*.
- **EDI-07** The other handle stays in line, unless Alt is held or the point is a corner.
- **EDI-08** Dragging a line bends the segment so that it passes under the mouse.
- **EDI-09** The type chosen, *Automatic*, *Vector*, *Aligned* or *Free*, applies to both handles of each selected point.
- **EDI-10** Inserting a point keeps the shape of the curve and takes no account of the selection.
- **EDI-11** Inserting a point on a crossing follows PIN-09.
- **EDI-12** *Slide* moves the whole curve along the surface, and only along the limb if it goes around it.
- **EDI-13** Each click of *Simplify* fits the curve with fewer points, until none can go.
- **EDI-14** At each touch, *Pull* pulls the parts of curves under the brush towards their nearest hard edge, by *Strength* at the centre and less towards the border.
- **EDI-15** *Pull* puts a part close enough onto the hard edge, and gives the curve a corner where two hard edges meet.
- **EDI-16** *Pull* moves neither a point outside the brush nor a pinned point.
- **EDI-17** *Pull* moves nothing if there is no hard edge within its radius.

## Extruding and closing

- **EXT-01** Extruding acts on each selected point.
- **EXT-02** Extruding an end carries its curve on by one point.
- **EXT-03** Extruding an inner point creates a new curve, whose first point is pinned to it.
- **EXT-04** After E, the new points follow the mouse until the click, and each curve is at every moment the one Ctrl+click would make there.
- **EXT-05** With no selection, Ctrl+click creates a point alone, the start of a new curve.
- **EXT-06** A new point put within 12 pixels of another point connects with it.
- **EXT-07** A new point put within 12 pixels of another line is pinned to it, to the nearest if there are several.
- **EXT-08** With the *Extrude* tool, clicking a point that is not selected selects it alone, and any other click acts as Ctrl+click.
- **EXT-09** *Toggle Cyclic* closes an open curve, and opens a closed curve between its last point and its first.

## Deleting and splitting

- **SUP-01** Deleting a point also removes the segments on both sides of it.
- **SUP-02** An open curve is then cut into pieces, and a closed curve opens.
- **SUP-03** Each piece becomes a curve, and the first keeps the place of the old one in the overlay.
- **SUP-04** After a deletion, a dissolve or a cut, a curve of fewer than two points goes.
- **SUP-05** Dissolving a point closes the curve up between its neighbours, whose handles keep their direction and take the length that leaves the line in place.
- **SUP-06** Dissolving an end shortens the curve to the next point.
- **SUP-07** *Delete Curve* deletes the curve clicked.
- **SUP-08** Splitting a pinned point takes it out of its pin and leaves it in place.
- **SUP-09** Splitting an inner point that is not pinned gives two curves that end there, each with its own point.
- **SUP-10** Splitting a point that is not pinned of a closed curve opens the curve there.
- **SUP-11** Splitting removes no point and moves no line.
- **SUP-12** An end that is not pinned cannot be split.
- **SUP-13** Unpinning takes the points out of their pin, without ever splitting.

## Display

| Requirement | What is shown | When |
|---|---|---|
| **AFF-01** | the active overlay in colour, the others faded | always |
| **AFF-02** | the handles of the point | a point is selected |
| **AFF-03** | a wide band in the selection colour under the line, lighter for the active curve | a whole curve is selected |
| **AFF-04** | a ring on each pinned point, even when selected | always |
| **AFF-05** | a pale dot on each soft pin | always |
| **AFF-06** | no number on the curves; the edge count is in the list of curves | always |
| **AFF-07** | what the click would take, lit, and by the mouse the verb and the noun of the action, *Select point*, *Extrude point* or *Split curve* for example | before a click |
| **AFF-08** | a ring at each connection to come, with *Pin*, *Fuse* or *Mirror* | during a stroke |
| **AFF-09** | a ring at the start of the stroke, full and with *Close* when the mouse is over it | the stroke comes back near its start |
| **AFF-10** | the snap radius around the mouse | *Snap to Hard Edges* is on in *Draw* |
| **AFF-11** | the circle of the brush around the mouse | in *Pull* |
| **AFF-12** | the closed curve to come, or why there is none | during *Ring* |
| **AFF-13** | the cut in the colour of the axis, and the image of each curve | the mirror is on |
| **AFF-14** | the drawn side, tinted with the colour of the axis | the mirror is on and the tool active |
| **AFF-15** | an arrow towards the drawn side, with *Mirror: +X* | in *Draw*, within 60 pixels of the cut |
| **AFF-16** | the same arrow, with *Mirror: starts on +X* | in *Draw*, on the side of the images |
| **AFF-17** | the part lost faded in the colour of the axis, a ring where the stroke stops, tied to the mouse, and *Mirror: stops here* | a stroke goes beyond the cut |
| **AFF-18** | the keys of the gesture, in the status bar | during a gesture |
| **AFF-19** | the number of points gone with their faces, in the status bar | after faces are deleted |

## Shortcuts

Each action is done with keyboard and mouse, or with the pen alone and no key held, except where the table has a dash.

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
| **RAC-14** | Move the selection | drag a point, G | drag a point, header *Move* |
| **RAC-15** | Turn, scale | R, S | header *Rotate*, *Scale* |
| **RAC-16** | Keep the move | release, click, Enter, Space | release, tap |
| **RAC-17** | Bend a segment or a handle | drag the line or the handle | *Edit Curve*, drag |
| **RAC-18** | Change the handle type | V | header *Handle Type* |
| **RAC-19** | Set the radius of the circle | F | header of *Draw* or *Pull* |
| **RAC-20** | Slide a curve | – | *Slide*, drag |
| **RAC-21** | Pull onto the hard edges | – | *Pull*, drag |
| **RAC-22** | Insert a point | Alt+click on a line | *Add Point*, tap |
| **RAC-23** | Extrude | Ctrl+click, E | *Extrude*, tap |
| **RAC-24** | Join the selected points | Ctrl P; F except in *Draw* and *Pull* | *Pin*, drag one point onto the other |
| **RAC-25** | Close or open a curve | Alt C; F with its two ends selected | menu *Curve*, *Toggle Cyclic* |
| **RAC-26** | Delete points | X, Del | *Delete Point*, tap; menu *Curve*, *Delete* |
| **RAC-27** | Dissolve points | Ctrl X | *Dissolve Point*, tap; menu *Curve*, *Dissolve* |
| **RAC-28** | Delete a curve | all its points, X | *Delete Curve*, tap |
| **RAC-29** | Simplify a curve | – | *Simplify*, tap |
| **RAC-30** | Pin with a lasso | P, lasso | *Pin*, drag from nothing |
| **RAC-31** | Pin a crossing | Alt+click on it | *Pin*, lasso around it |
| **RAC-32** | Unpin | Alt P | *Split*, tap a pinned point; menu *Curve*, *Unpin* |
| **RAC-33** | Split | Y | *Split*, tap; menu *Curve*, *Split* |
| **RAC-34** | Turn the mirror on or off | header *Mirror* X, Y, Z | header *Mirror* X, Y, Z |
| **RAC-35** | Cancel a gesture | Esc, right button | side button |

## Procedural graphs

- **GRA-01** Procedural graphs can read the anchor attributes.
- **GRA-02** A node gives the graph of an overlay: its nodes are the pins, the crossings and the free ends, its edges the pieces of curve between them.
- **GRA-03** This graph gives the closed regions, as face groups or masks.
