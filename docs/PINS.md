# Pins: use cases

Marc's rules, 4 and 5 December 2026, written as Unified Process use cases: a numbered dialogue between the USER and
the SYSTEM, then the alternatives. The code (`blender/openclare/mesh_overlay/pins.py`, `keyboard.py`, `draw.py`) follows this
file; a change of behaviour changes this file first. Background: [MESH_OVERLAY.md](MESH_OVERLAY.md) (the proposal), [MESH_OVERLAY_IMPLEMENTATION.md](MESH_OVERLAY_IMPLEMENTATION.md),
[DRAW_ON_MESH.md](DRAW_ON_MESH.md) section 3 bis.

## Terms and rules

- **Curve**: a curve of the Draw on Mesh tool, its **points** its control points. An **end**: the first or last point of an
  open curve.
- **Pin**: two or more points held as one place; dragging one drags the others.
- **R1.** A pin holds two points or more, never two points of one curve.
- **R2.** Only points are pinned. A point and a curve: the SYSTEM puts a point on the curve where the first is
  nearest, then pins the two points.
- **R3.** Two points brought together follow the connection rule below: two ends fuse, an end and an inner point
  pin.
- **R4.** A **hard pin** is declared by the USER (UC1 to UC5, UC7), kept in the file, and holds through edits,
  sculpt and re-anchoring. A **soft pin** is a crossing of two curves that no hard pin holds (UC9).
- **R5.** No gesture waits for a second click.

**The connection rule** decides what two points brought together become, whatever the gesture (F, the end of a Draw
stroke, drag and drop, a lasso, Ctrl+click or E landing on a point or a curve):

| A | B | Result |
|---|---|---|
| an end | an end of another curve | the two curves fuse into one (at the same place, one point; apart, a segment) |
| an end | the other end of its own curve | the curve closes (at the same place, one point; apart, a segment) |
| an end | an inner point of another curve | a pin (apart, the curve of the end first goes on to B) |
| an inner point | an inner point of another curve | a pin (apart, a new curve first goes from A to B, pinned to A) |
| two points of one curve, not its two ends | | refused |

A curve taken by a gesture (a lasso through it, a drop or Alt+click on its line, a crossing) first gets a point
there, an inner point; the rule then applies to it.

Actors: USER, the artist; SYSTEM, the add-on. Precondition of every use case: a mesh with curves is the active,
selected object, the Draw on Mesh tool is the active tool.

## UC1. Pin by dragging a point (Pin mode)

1. USER clicks the Pin button in the column of the Draw on Mesh tool.
2. SYSTEM lights the Pin mode.
3. USER presses on a point and drags it.
4. SYSTEM draws a line from the point to the mouse; over a point or a curve it rings it with the word "Pin".
5. USER lets go over a point of another curve.
6. SYSTEM moves the dragged point onto it and pins the two (R1).

Alternatives:
- 5a. USER lets go over a curve: SYSTEM puts a point on that curve where it was let go, and pins the two (R2).
- 5b. USER lets go over an end while dragging an end: SYSTEM merges the two (R3).
- 5c. USER lets go over nothing, or presses Esc or the right button: SYSTEM does nothing.
- 3a. USER presses away from any point: UC2.

## UC2. Pin by a lasso

1. USER presses P (keyboard mode), or presses away from any point (Pin mode).
2. SYSTEM says in the header: draw a lasso; Esc gives up.
3. USER draws a lasso.
4. SYSTEM takes the points inside it, and the other curves whose line runs through it.
5. SYSTEM puts a point on each curve taken, brings all of them to the middle of the points taken, laid on the
   surface, and connects them in the order of docs/MESH_OVERLAY.md CON-08: the two ends of one
   curve close it, the ends left fuse two by two, what is left is pinned as one pin (two ends and a curve: the ends
   fuse, then the point fused is pinned on the curve).

Alternatives:
- 4a. No point inside, two curves crossing inside: SYSTEM puts a point on each at the crossing and pins them.
- 4b. Exactly two ends inside, nothing else: SYSTEM merges them (R3).
- 4c. Two points or more of one curve inside: SYSTEM keeps the one nearest the middle of the points taken and leaves
  the others out (R1); if that leaves fewer than two points, it refuses and says why.
- 5a. The points taken are pinned already, and their pins together hold two points of one curve: SYSTEM refuses and
  says why, nothing moved (R1).
- 5b. Two ends fuse, and a pin held a point of each of the two curves: SYSTEM removes that pin, which would hold two
  points of the curve they make, and says so.
- 4d. Nothing to pin: SYSTEM says so, does nothing.
- 3a. USER presses Esc: SYSTEM does nothing.

## UC3. Join the points chosen (F)

1. USER chooses two points of two curves, A and B (click, Shift+click, lasso).
2. USER presses F, or Ctrl+P.
3. SYSTEM completes the curve of A with a new point at the place of B: from an end, the curve goes on to it; from
   inside the curve, a new curve from A to it, pinned to A. The existing points are never merged nor moved.
4. SYSTEM pins the new point with B (R1).

Alternatives:
- 1a. Only B is an end: SYSTEM completes the curve of B towards A instead, and pins the new point with A.
- 1e. A and B are both ends: SYSTEM fuses the two curves into one, a segment from A to B; no pin (R3).
- 1f. F (or Ctrl+P) works in every mode of the Draw on Mesh tool, on the points chosen; in Draw and Edit, F with fewer
  than two points chosen still sets the radius.
- 1b. The two ends of one curve: SYSTEM closes it with a segment from its last point to its first.
- 1c. Two points of one curve, not its ends: SYSTEM refuses (R1).
- 1d. More than two points: SYSTEM pins them as a lasso would (UC2 5).

## UC4. Extrude a point (Ctrl+click), as in Blender

Ctrl+click follows Blender's curves: it extrudes. Where the new point lands on a point or on the line of another
curve, the connection rule applies (R2, R3): on a line, a point is put there and the two are pinned.

1. USER chooses one point.
2. USER Ctrl+clicks on the surface.
3. SYSTEM adds a point there, joined to the chosen point, and chooses the new point.

Alternatives:
- 1a. Nothing is chosen: SYSTEM makes a point alone where clicked, a new curve to extrude from.
- 3a. The chosen point is an end: the curve goes on to the new point.
- 3b. The chosen point is inside a curve: SYSTEM starts a new curve from it to the new point, and pins its first point
  to the chosen one (hard pin).

## UC4 bis. Extrude a point (E)

1. USER chooses one point, presses E.
2. SYSTEM adds a point joined to it, following the mouse until a click; Esc or the right button puts it back.

Alternatives:
- 2a. The chosen point is an end: the curve goes on to the new point.
- 2b. The chosen point is inside a curve: SYSTEM starts a new curve from it, and pins its first point to the chosen
  one (hard pin).

## UC5. Points and pins on curves (Alt+click)

Alt+click is the click that puts points on curves and pins them.

1. USER Alt+clicks on a curve.
2. SYSTEM puts a point on the curve there and chooses it.

Alternatives:
- 1a. USER Alt+clicks on a soft pin (a crossing): SYSTEM puts a point on each curve there and pins them (hard pin).
- 1c. Not on a curve nor a soft pin: SYSTEM does nothing.

## UC6. Unpin (Alt+P), split (Y)

1. USER chooses pinned points, presses Alt+P.
2. SYSTEM takes them out of their pins; a pin left with one point goes.

- 1a. USER presses Y, OR clicks a point in the Split mode (a pen): SYSTEM unpins the pinned points as in 2, and
  splits the curve at each other point chosen that is not an end (docs/MESH_OVERLAY.md SUP-09).

## UC7. Draw a curve (Draw mode)

1. USER draws a stroke.
2. While USER draws, before the release, SYSTEM rings each place where the stroke will connect (a crossing with
   another curve, an end on a curve) in the colour of a pin, with the word the connection rule gives: "Pin" or
   "Fuse". It judges under the mouse, not at the point that lags on the rope: the stroke as if it went on to the
   mouse; a release there takes the stroke on to the mouse.
3. USER lets go.
4. SYSTEM makes a curve of it.
5. SYSTEM pins it at each crossing with another curve: a point on each, a hard pin.
6. Where the stroke starts or ends on a curve, SYSTEM snaps the end onto it and pins it there.

## UC8. Drag a pinned point

1. USER drags a pinned point (any mode that drags points, G).
2. SYSTEM moves the other points of its pin with it, each curve laid again on the surface.

Alternative: 1a. A sculpt or an edit of the mesh moves the curves: SYSTEM puts the pins right afterwards, the points
found again on the surface.

## UC9. See and harden a soft pin

1. USER moves curves so that two of them cross where no pin holds them.
2. SYSTEM shows a pale dot at the crossing: a soft pin.
3. USER draws a lasso round it (UC2).
4. SYSTEM makes it a hard pin (UC2 4a).

Alternative: 1a. The curves no longer cross: SYSTEM no longer shows the soft pin.

## How it is kept

- Each point has an `id` of its own, never given again, kept through points put in or taken out, curves merged,
  re-anchoring.
- A pin is two attributes of each point it holds: `pin_kind` (0 none, 2 pinned) and `pin_target`, the id of the next
  point round a cycle (A → B → A, or A → B → C → A). No position. Soft pins are not stored.

## Tests

- `blender/test_loop_pins.py`: the rules, without a window.
- `blender/test_loop_pins_keys.py`: the use cases, with real events in a Blender under `xvfb-run`, off the desktop.
