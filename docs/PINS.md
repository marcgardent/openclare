# Pins: the specification

Marc's rules, 4 and 5 December 2026. The code (`blender/openclare/pins.py`, `keyboard.py`, `draw.py`) follows
this file; a change of behaviour changes this file first. Background: [GP3_1.md](GP3_1.md),
[DRAW_ON_MESH.md](DRAW_ON_MESH.md) section 3 bis.

## What a pin is

- A pin holds **control points** together, one place: dragging one drags the others.
- A pin holds **two points or more**, never two points of **one curve**.
- **Only points are pinned.** A point and a curve: a point is put on the curve where the first is nearest, then the
  two points are pinned.
- **Two ends of lines** taken together are **merged**, not pinned: two curves become one, or one curve closes.

## Hard and soft pins

- **Hard pin**: declared by the artist (lasso, drag and drop, F, E, Draw), kept in the file, holds whatever happens
  (edits, sculpt, re-anchoring).
- **Soft pin**: a crossing of two curves that no hard pin holds, found again as the curves move, gone when they no
  longer cross. Shown as a pale dot. A lasso round it makes it a hard pin.

## Gestures

| Where | Gesture | Does |
|---|---|---|
| Pin mode (column) | drag a point, drop it on a point | the two pinned there; two ends: merged |
| Pin mode | drag a point, drop it on a curve | a point put on the curve there, the two pinned |
| Pin mode | press away from a point, draw a lasso | pins what the lasso takes (below) |
| Keyboard mode | P, then a lasso | pins what the lasso takes (below) |
| Keyboard mode | F on the points chosen | the two ends of one curve: the curve closes (a segment between them); two ends of two curves: joined by a segment, one curve; points of different curves: pinned |
| Keyboard mode | Ctrl+click | nothing chosen: a new point, alone, where clicked; a point chosen: extrude from it to the click (from an end: the curve goes on; from inside a curve: a new curve, pinned to the point) |
| Keyboard mode | Alt+click on a curve | a point put on the curve there |
| Keyboard mode | E on the point chosen | extrude, the new point following the mouse: from an end, the curve goes on; from inside a curve, a new curve pinned to the point |
| Keyboard mode | Alt+P | unpins the points chosen |
| Draw mode | a stroke | hard pins at each crossing with another curve; an end that starts or stops on a curve is snapped onto it and pinned |

**What a lasso takes, pinned**: the points inside it, and a point put on each other curve running through it, all at
the middle of the points (on the curve, if a curve is taken). With no point inside, where two curves cross in it.
Two ends alone: merged. Never two points of one curve.

**No two-click system**: no gesture waits for a second click.

## How it is kept

- Each control point has an `id` of its own, never given again; kept through points put in or taken out, curves
  merged, re-anchoring.
- A pin is two attributes of each point it holds: `pin_kind` (0 none, 2 pinned) and `pin_target`, the id of the
  next point round a cycle (A → B → A for two, A → B → C → A for three). No position.
- After every write of a curve by a tool, after a sculpt and after re-anchoring, the pins are imposed again: what was
  dragged leads, the others go to it.

## Testing

- `blender/test_loop_pins.py`: the rules, without a window.
- `blender/test_loop_pins_keys.py`: the gestures, with real events in a Blender under `xvfb-run` (no window on the
  desktop).
